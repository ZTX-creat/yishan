# -*- coding: utf-8 -*-
"""护理端：未选餐名单

截止后护理最关心两件事：谁还没选、为什么没选。
「无合适菜品」要单独标出来——那不是催一下能解决的，得人工安排。
"""
import datetime as dt

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models import (ElderlyProfile, MealOrder, MealType, Menu, MenuStatus, OrderStatus, User)
from ..services.access import roles_of
from ..services.restrictions import compile_for, filter_menu

router = APIRouter(prefix="/nurse", tags=["护理端"])

MEALS = [MealType.breakfast, MealType.lunch, MealType.dinner]
NURSE_ROLES = {"nurse", "admin"}


@router.get("/unordered", summary="未选餐名单（按楼层分组，标注原因）")
def unordered(menu_date: dt.date | None = Query(None),
              meal_type: MealType | None = Query(None),
              db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not (roles_of(user) & NURSE_ROLES):
        raise _err(403, "仅护理人员或管理员可查看")

    d = menu_date or (dt.date.today() + dt.timedelta(days=1))
    elders = db.scalars(select(ElderlyProfile)).all()

    # 硬约束每人只编译一次，三餐复用（避免 120×3 次查库）
    compiled = {}
    for e in elders:
        try:
            compiled[e.id] = compile_for(db, e.id)
        except Exception:
            compiled[e.id] = None

    meals = [meal_type] if meal_type else MEALS
    out = []
    for meal in meals:
        menu = db.scalar(select(Menu).where(Menu.menu_date == d, Menu.meal_type == meal))
        if menu is None:
            out.append({"meal_type": meal.value, "menu": None, "hint": "该餐未发布菜单"})
            continue

        dishes = [mi.dish for mi in menu.items if mi.removed_at is None]
        ordered = {int(x) for x in db.scalars(
            select(MealOrder.elder_id).where(MealOrder.menu_date == d,
                                             MealOrder.meal_type == meal,
                                             MealOrder.status != OrderStatus.cancelled)).all()}

        groups, blocked = {}, []
        for e in elders:
            if e.id in ordered:
                continue
            c = compiled.get(e.id)
            if c is None:
                reason, text = "unknown", "档案异常"
            else:
                ok, _ = filter_menu(dishes, c)
                if not ok:
                    reason, text = "no_dish", "无合适菜品"
                elif e.user and e.user.last_login_at is None:
                    reason, text = "never_login", "从未登录过"
                elif e.user and (dt.datetime.now() - e.user.last_login_at).days >= 7:
                    reason, text = "inactive", "超过 7 天未登录"
                else:
                    reason, text = "not_ordered", "还没选"

            item = {"elder_id": e.id, "name": e.user.real_name if e.user else "",
                    "bed_no": e.bed_no, "floor_no": e.floor_no,
                    "reason": reason, "reason_text": text}
            if reason == "no_dish":
                blocked.append(item)
            groups.setdefault(e.floor_no or 0, []).append(item)

        out.append({
            "meal_type": meal.value,
            "menu_id": menu.id,
            "menu_status": menu.status.value,
            "deadline_at": menu.deadline_at.isoformat(timespec="seconds") if menu.deadline_at else None,
            "total_elders": len(elders),
            "ordered": len(ordered & {e.id for e in elders}),
            "unordered": len(elders) - len(ordered & {e.id for e in elders}),
            "blocked_count": len(blocked),
            "blocked": blocked,
            "groups": [{"floor_no": f,
                        "count": len(groups[f]),
                        "items": sorted(groups[f], key=lambda x: x["bed_no"] or "")}
                       for f in sorted(groups)],
        })

    return {"menu_date": d.isoformat(), "meals": out}


def _err(code: int, msg: str):
    from fastapi import HTTPException
    return HTTPException(code, msg)

