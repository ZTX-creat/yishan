# -*- coding: utf-8 -*-
"""菜单接口：查询、发布（带数据完整性校验）、截止锁定、可选项"""
import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models import (AuditLog, Dish, ElderlyProfile, MealOrder, Menu, MenuItem,
                      MealType, MenuStatus, OrderItem, OrderStatus, User)
from ..services.access import ensure_read, roles_of
from ..services.restrictions import compile_for, filter_menu
from ..services.serialize import dish_dict, menu_dict

router = APIRouter(prefix="/menus", tags=["菜单"])

CATER_ROLES = {"caterer", "admin"}
MEAL_ORDER = [MealType.breakfast, MealType.lunch, MealType.dinner]

# 发布前必须具备的营养字段。缺任何一项，规则引擎就无法核验该菜是否合规，
# 所以要在发布环节拦住，而不是等到老人选餐时才发现"一道都不能吃"。
REQUIRED_NUTRIENTS = ["energy_kcal", "protein_g", "fat_g", "carb_g", "sugar_g", "sodium_mg"]
NUTRIENT_CN = {"energy_kcal": "能量", "protein_g": "蛋白质", "fat_g": "脂肪",
               "carb_g": "碳水", "sugar_g": "糖", "sodium_mg": "钠"}


def _validate_publishable(m: Menu) -> tuple[list[str], list[str]]:
    """发布前校验：营养字段缺失 = 阻断；质地未标注 = 警告"""
    errors, warnings = [], []
    for mi in m.items:
        if mi.removed_at is not None:
            continue
        d = mi.dish
        if d.nutrition is None:
            errors.append("「%s」缺少营养数据" % d.name)
            continue
        missing = [NUTRIENT_CN[f] for f in REQUIRED_NUTRIENTS
                   if getattr(d.nutrition, f, None) is None]
        if missing:
            errors.append("「%s」缺营养字段：%s" % (d.name, "、".join(missing)))
        if d.texture_level is None:
            warnings.append("「%s」未标注食物质地等级" % d.name)
        if not getattr(d, "allergen_checked", True):
            errors.append("「%s」过敏原未核验（空清单不等于没有过敏原）" % d.name)
    return errors, warnings


@router.get("", summary="按日期查菜单")
def list_menus(start: dt.date | None = None, end: dt.date | None = None,
               meal_type: MealType | None = None,
               db: Session = Depends(get_db),
               user: User = Depends(get_current_user)):
    sql = select(Menu)
    if start:
        sql = sql.where(Menu.menu_date >= start)
    if end:
        sql = sql.where(Menu.menu_date <= end)
    if meal_type:
        sql = sql.where(Menu.meal_type == meal_type)
    rows = db.scalars(sql.order_by(Menu.menu_date, Menu.meal_type)).all()
    return {"total": len(rows), "items": [menu_dict(m, include_items=False) for m in rows]}


@router.post("", summary="新建菜单草稿")
def create_menu(menu_date: dt.date, meal_type: MealType, deadline_at: dt.datetime,
                db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not (roles_of(user) & CATER_ROLES):
        raise HTTPException(403, "仅配餐人员或管理员可创建菜单")
    if deadline_at <= dt.datetime.now():
        raise HTTPException(400, "选餐截止时间必须晚于当前时间")
    exists = db.scalar(select(Menu).where(Menu.menu_date == menu_date,
                                          Menu.meal_type == meal_type))
    if exists:
        raise HTTPException(409, "该日该餐的菜单已存在（id=%d）" % exists.id)
    m = Menu(menu_date=menu_date, meal_type=meal_type, deadline_at=deadline_at,
             status=MenuStatus.draft)
    db.add(m)
    db.commit()
    db.refresh(m)
    return menu_dict(m)


@router.post("/{menu_id}/items", summary="向菜单加菜")
def add_item(menu_id: int, dish_id: int, capacity: int | None = None,
             sort_no: int = 0, db: Session = Depends(get_db),
             user: User = Depends(get_current_user)):
    if not (roles_of(user) & CATER_ROLES):
        raise HTTPException(403, "仅配餐人员或管理员可编排菜单")
    m = db.get(Menu, menu_id)
    if not m:
        raise HTTPException(404, "菜单不存在")
    if m.status not in (MenuStatus.draft, MenuStatus.published):
        raise HTTPException(409, "菜单已锁定，不能再加菜")
    if not db.get(Dish, dish_id):
        raise HTTPException(404, "菜品不存在")
    if db.scalar(select(MenuItem).where(MenuItem.menu_id == menu_id,
                                        MenuItem.dish_id == dish_id)):
        raise HTTPException(409, "该菜品已在菜单中")
    mi = MenuItem(menu_id=menu_id, dish_id=dish_id, capacity=capacity,
                  remain=capacity, sort_no=sort_no)
    db.add(mi)
    db.commit()
    db.refresh(m)
    return menu_dict(m)


@router.delete("/{menu_id}/items/{item_id}", summary="从菜单撤菜（下架，不物理删除）")
def remove_item(menu_id: int, item_id: int, force: bool = False,
                db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    if not (roles_of(user) & CATER_ROLES):
        raise HTTPException(403, "仅配餐人员或管理员可编排菜单")
    mi = db.get(MenuItem, item_id)
    if not mi or mi.menu_id != menu_id:
        raise HTTPException(404, "菜单项不存在")
    menu = db.get(Menu, menu_id)
    if menu and menu.status in (MenuStatus.locked, MenuStatus.archived):
        raise HTTPException(409, "菜单已锁定，不能撤菜；如需调整请走截止后调整流程")

    # 已发布菜单撤菜：如果已经有人选了这道菜，必须先确认影响面
    affected = 0
    if menu and menu.status == MenuStatus.published:
        affected = db.scalar(
            select(func.count(func.distinct(MealOrder.elder_id)))
            .select_from(OrderItem)
            .join(MealOrder, MealOrder.id == OrderItem.order_id)
            .where(MealOrder.menu_date == menu.menu_date,
                   MealOrder.meal_type == menu.meal_type,
                   MealOrder.status != OrderStatus.cancelled,
                   OrderItem.dish_id == mi.dish_id)) or 0
        if affected > 0 and not force:
            raise HTTPException(409, detail={
                "message": "已有 %d 位老人选了「%s」" % (affected, mi.dish.name),
                "affected": affected,
                "dish": mi.dish.name,
                "hint": "确认撤下会让他们需要重选，请先在老人端通知或由护理代选",
            })

    mi.removed_at = dt.datetime.now()
    db.add(AuditLog(operator_id=user.id, action="menu.item.remove", target_type="menu",
                    target_id=menu_id, reason=("强制撤下，影响 %d 人" % affected) if affected else None,
                    before_data={"dish_id": mi.dish_id, "affected_elders": affected}))
    db.commit()
    return {"ok": True, "item_id": item_id, "affected_elders": affected}


@router.get("/tomorrow", summary="次日三餐（老人端首页）")
def tomorrow(meal_type: MealType | None = None,
             db: Session = Depends(get_db),
             user: User = Depends(get_current_user)):
    d = dt.date.today() + dt.timedelta(days=1)
    sql = select(Menu).where(Menu.menu_date == d)
    if meal_type:
        sql = sql.where(Menu.meal_type == meal_type)
    rows = db.scalars(sql).all()
    by_meal = {m.meal_type: m for m in rows}
    out = []
    for mt in MEAL_ORDER:
        m = by_meal.get(mt)
        if m is None:
            out.append({"meal_type": mt.value, "menu": None,
                        "hint": "配餐尚未发布该餐菜单"})
        else:
            out.append({"meal_type": mt.value, "menu": menu_dict(m)})

    deadlines = [m.deadline_at for m in rows if m.deadline_at]
    earliest = min(deadlines) if deadlines else None
    return {"date": d.isoformat(), "meals": out,
            "deadline_at": earliest.isoformat(timespec="seconds") if earliest else None}


@router.post("/{menu_id}/publish", summary="发布菜单（校验营养数据完整性）")
def publish(menu_id: int, db: Session = Depends(get_db),
            user: User = Depends(get_current_user)):
    if not (roles_of(user) & CATER_ROLES):
        raise HTTPException(403, "仅配餐人员或管理员可发布菜单")
    m = db.get(Menu, menu_id)
    if not m:
        raise HTTPException(404, "菜单不存在")
    if m.status != MenuStatus.draft:
        raise HTTPException(409, "只有草稿状态可以发布，当前=%s" % m.status.value)
    if not m.items:
        raise HTTPException(400, "菜单为空，不能发布")

    errors, warnings = _validate_publishable(m)
    if errors:
        raise HTTPException(400, detail={"message": "发布前校验未通过", "errors": errors,
                                         "warnings": warnings})

    m.status = MenuStatus.published
    m.published_at = dt.datetime.now()
    m.published_by = user.id
    db.add(AuditLog(operator_id=user.id, action="menu.publish", target_type="menu",
                    target_id=m.id, after_data={"menu_date": m.menu_date.isoformat(),
                                                "meal_type": m.meal_type.value}))
    db.commit()
    db.refresh(m)
    return {"ok": True, "warnings": warnings, "menu": menu_dict(m, include_items=False)}


@router.post("/{menu_id}/lock", summary="截止：锁定菜单")
def lock(menu_id: int, db: Session = Depends(get_db),
         user: User = Depends(get_current_user)):
    if not (roles_of(user) & CATER_ROLES):
        raise HTTPException(403, "仅配餐人员或管理员可锁定菜单")
    m = db.get(Menu, menu_id)
    if not m:
        raise HTTPException(404, "菜单不存在")
    if m.status not in (MenuStatus.published, MenuStatus.locked):
        raise HTTPException(409, "只有已发布的菜单可以锁定")
    if m.status == MenuStatus.locked:
        return {"ok": True, "already_locked": True}
    m.status = MenuStatus.locked
    m.locked_at = dt.datetime.now()
    db.add(AuditLog(operator_id=user.id, action="menu.lock", target_type="menu", target_id=m.id))
    db.commit()
    return {"ok": True, "locked_at": m.locked_at.isoformat(timespec="seconds")}


@router.get("/{menu_id}", summary="菜单详情（含菜品）")
def get_menu(menu_id: int, db: Session = Depends(get_db),
             user: User = Depends(get_current_user)):
    m = db.get(Menu, menu_id)
    if not m:
        raise HTTPException(404, "菜单不存在")
    return menu_dict(m)


@router.get("/{menu_id}/eligible", summary="某老人在这份菜单里能选的菜（含被排除原因）")
def eligible(menu_id: int, elder_id: int = Query(..., description="老人档案 ID"),
             db: Session = Depends(get_db),
             user: User = Depends(get_current_user)):
    ensure_read(user, elder_id)
    m = db.get(Menu, menu_id)
    if not m:
        raise HTTPException(404, "菜单不存在")
    if m.status == MenuStatus.draft:
        raise HTTPException(409, "菜单尚未发布")
    if not db.get(ElderlyProfile, elder_id):
        raise HTTPException(404, "老人档案不存在")

    c = compile_for(db, elder_id)
    dishes = [mi.dish for mi in sorted(m.items, key=lambda x: (x.sort_no, x.id))
              if mi.removed_at is None]
    ok, excluded = filter_menu(dishes, c)
    return {
        "elder_id": elder_id,
        "menu_id": menu_id,
        "constraints": c.summary(),
        "eligible_count": len(ok),
        "excluded_count": len(excluded),
        "eligible": [dish_dict(d) for d in ok],
        "excluded": [{"dish_id": x["dish"].id, "name": x["dish"].name,
                      "reasons": x["reasons"]} for x in excluded],
    }





