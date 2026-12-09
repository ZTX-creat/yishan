# -*- coding: utf-8 -*-
"""推荐接口：规则过滤 → 融合打分（CF/内容/热度/营养）→ 一餐内组合重排

M4 版本：BPR 因子模型接入（backend/services/cf.py），
        工件缺失或用户冷启动时自动降级为内容+热度，接口形状不变。
"""
import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models import ElderlyProfile, MealType, Menu, MenuStatus, User
from ..services.access import ensure_read
from ..services.restrictions import compile_for, filter_menu
from ..services.ranker import rank
from ..services.serialize import dish_dict

router = APIRouter(tags=["推荐"])

CATEGORY_CN = {"staple": "主食", "meat": "荤菜", "vegetable": "素菜", "soup": "汤羹",
               "porridge": "粥类", "egg": "蛋类", "bean": "豆制品", "dessert": "点心"}


def _reasons(item: dict, c, meta: dict, w: dict) -> list[str]:
    out = []
    comp = item["components"]
    if w.get("cf", 0) > 0.15:
        out.append("和口味相近的老人常点同类菜")
    if comp["content"] > 0.5:
        out.append("您常点%s类" % CATEGORY_CN.get(item["dish"].category, item["dish"].category))
    if item["popularity"] > 0:
        out.append("近 7 天被选 %d 次" % item["popularity"])

    n = item["dish"].nutrition
    if n is not None:
        for _code, fld, mx, cn in c.limits:
            val = getattr(n, fld, None)
            if val is not None and float(val) <= mx:
                out.append("%s %.0f%s，低于您 %.0f 的上限"
                           % (cn, float(val), "mg" if "mg" in fld else "g", mx))
                break
    if item["dish"].texture_level and c.texture_cap:
        out.append("质地 %d 级，符合您的 %d 级上限" % (item["dish"].texture_level, c.texture_cap))
    if item["recent"]:
        out.append("最近 3 天点过，已降低排序")
    return out


@router.get("/recommend", summary="为某老人推荐次日某餐（规则过滤 + 融合排序）")
def recommend(elder_id: int = Query(..., description="老人档案 ID"),
              menu_date: dt.date | None = Query(None, description="默认明天"),
              meal_type: MealType = Query(MealType.lunch),
              top_k: int = Query(3, ge=1, le=10),
              db: Session = Depends(get_db),
              user: User = Depends(get_current_user)):
    ensure_read(user, elder_id)
    elder = db.get(ElderlyProfile, elder_id)
    if not elder:
        raise HTTPException(404, "老人档案不存在")

    d = menu_date or (dt.date.today() + dt.timedelta(days=1))
    menu = db.scalar(select(Menu).where(Menu.menu_date == d, Menu.meal_type == meal_type))
    if not menu:
        raise HTTPException(404, "该日该餐没有菜单（%s %s）" % (d.isoformat(), meal_type.value))
    if menu.status == MenuStatus.draft:
        raise HTTPException(409, "菜单尚未发布，暂不可推荐")

    c = compile_for(db, elder_id)
    dishes = [mi.dish for mi in sorted(menu.items, key=lambda x: (x.sort_no, x.id))
              if mi.removed_at is None and (mi.remain is None or mi.remain > 0)]
    ok, excluded = filter_menu(dishes, c)

    if not ok:
        return {
            "elder_id": elder_id, "menu_id": menu.id, "status": "NO_ELIGIBLE_DISH",
            "message": "该餐全部菜品均不满足硬约束，需护理人员人工安排",
            "constraints": c.summary(),
            "excluded": [{"dish_id": x["dish"].id, "name": x["dish"].name,
                          "reasons": x["reasons"]} for x in excluded],
            "items": [],
        }

    picked, meta = rank(db, elder, ok, c, d, meal_type.value, top_k=top_k)
    w = meta["weights"]

    items = [{
        "dish": dish_dict(p["dish"]),
        "score": round(p["score"], 4),
        "components": {k: round(v, 4) for k, v in p["components"].items()},
        "popularity": p["popularity"],
        "reasons": _reasons(p, c, meta, w),
    } for p in picked]

    return {
        "elder_id": elder_id,
        "menu_id": menu.id,
        "menu_date": d.isoformat(),
        "meal_type": meal_type.value,
        "status": "OK",
        "model": meta,
        "constraints": c.summary(),
        "candidate_count": len(dishes),
        "eligible_count": len(ok),
        "items": items,
        "excluded": [{"dish_id": x["dish"].id, "name": x["dish"].name,
                      "reasons": x["reasons"]} for x in excluded],
    }
