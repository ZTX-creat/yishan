# -*- coding: utf-8 -*-
"""配餐端汇总：份数 → BOM 展开 → 食材需求 → 采购量；以及特殊配餐清单

采购量取整规则（可按机构调整）：
  - 以 kg/L 计量的：向上取整到 0.5
  - 以「个」计量的（鸡蛋）：向上取整到 1
损耗率默认 8%，来自 sys_config.purchase.loss_rate
"""
import math

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import (Adjustment, AdjustmentStatus, DictItem, Dish, DishIngredient, ElderlyProfile, Ingredient,
                      MealOrder, MealType, OrderItem, OrderStatus, Severity, UserAllergen,
                      UserRestriction)

DEFAULT_LOSS = 0.08
MEAL_ORDER = [MealType.breakfast, MealType.lunch, MealType.dinner]
STEPS = {0: 0.5, 1: 0.5}          # 取整步长：kg/L 用 0.5，个 用 1


def _loss_rate(db: Session) -> float:
    from ..models import SysConfig
    row = db.scalar(select(SysConfig).where(SysConfig.config_key == "purchase.loss_rate"))
    if row and isinstance(row.config_value, (int, float)):
        return float(row.config_value)
    return DEFAULT_LOSS


def _active_orders(db: Session, menu_date):
    return (select(MealOrder.id)
            .where(MealOrder.menu_date == menu_date,
                   MealOrder.status != OrderStatus.cancelled))


def daily_counts(db: Session, menu_date) -> dict:
    """按餐次统计每道菜的份数，以及未选餐人数"""
    out = {}
    for meal in MEAL_ORDER:
        rows = db.execute(
            select(Dish.id, Dish.name, Dish.category, func.sum(OrderItem.qty))
            .select_from(OrderItem)
            .join(MealOrder, MealOrder.id == OrderItem.order_id)
            .join(Dish, Dish.id == OrderItem.dish_id)
            .where(MealOrder.menu_date == menu_date,
                   MealOrder.meal_type == meal,
                   MealOrder.status != OrderStatus.cancelled)
            .group_by(Dish.id, Dish.name, Dish.category)
            .order_by(func.sum(OrderItem.qty).desc())
        ).all()
        dishes = [{"dish_id": r[0], "name": r[1], "category": r[2], "qty": int(r[3])} for r in rows]
        total = sum(d["qty"] for d in dishes)

        ordered_elders = db.scalar(
            select(func.count(func.distinct(MealOrder.elder_id)))
            .where(MealOrder.menu_date == menu_date,
                   MealOrder.meal_type == meal,
                   MealOrder.status != OrderStatus.cancelled)) or 0
        total_elders = db.scalar(select(func.count()).select_from(ElderlyProfile)) or 0

        out[meal.value] = {
            "meal_type": meal.value,
            "total_qty": total,
            "dish_kinds": len(dishes),
            "ordered_elders": int(ordered_elders),
            "unordered_elders": max(0, int(total_elders) - int(ordered_elders)),
            "total_elders": int(total_elders),
            "dishes": dishes,
        }
    return out


def ingredient_demand(db: Session, menu_date, loss: float | None = None) -> dict:
    """份数 × BOM → 食材需求 → 采购量"""
    loss = _loss_rate(db) if loss is None else loss
    rows = db.execute(
        select(Ingredient.id, Ingredient.name, Ingredient.category, Ingredient.unit,
               func.sum(OrderItem.qty * DishIngredient.amount_g))
        .select_from(OrderItem)
        .join(MealOrder, MealOrder.id == OrderItem.order_id)
        .join(DishIngredient, DishIngredient.dish_id == OrderItem.dish_id)
        .join(Ingredient, Ingredient.id == DishIngredient.ingredient_id)
        .where(MealOrder.menu_date == menu_date,
               MealOrder.status != OrderStatus.cancelled)
        .group_by(Ingredient.id, Ingredient.name, Ingredient.category, Ingredient.unit)
        .order_by(Ingredient.category, func.sum(OrderItem.qty * DishIngredient.amount_g).desc())
    ).all()

    items = []
    for iid, name, cat, unit, amount in rows:
        amount = float(amount or 0)
        if unit == "个":
            demand_display = amount                      # 个
            with_loss = amount * (1 + loss)
            purchase = math.ceil(with_loss)
            demand_g = None
        else:
            demand_g = amount                            # 克
            with_loss = amount * (1 + loss)
            purchase = math.ceil(with_loss / 1000 / 0.5) * 0.5   # 向上取整到 0.5 kg/L
            demand_display = round(amount / 1000, 2)     # kg/L

        items.append({
            "ingredient_id": iid,
            "name": name,
            "category": cat,
            "unit": unit,
            "demand": round(demand_display, 2),
            "demand_with_loss": round((with_loss / 1000) if unit != "个" else with_loss, 2),
            "purchase_qty": purchase,
            "purchase_unit": unit,
        })

    by_cat = {}
    for it in items:
        by_cat.setdefault(it["category"], []).append(it)

    return {
        "menu_date": menu_date.isoformat(),
        "loss_rate": loss,
        "items": items,
        "by_category": by_cat,
        "total_items": len(items),
    }


def special_needs(db: Session, menu_date) -> dict:
    """特殊配餐清单：有硬约束、且有选餐的老人"""
    names = {d.code: d.name for d in db.scalars(select(DictItem)).all()}
    orders = db.scalars(
        select(MealOrder).where(MealOrder.menu_date == menu_date,
                                MealOrder.status != OrderStatus.cancelled)).all()

    by_elder = {}
    for o in orders:
        by_elder.setdefault(o.elder_id, []).append(o)

    items = []
    for elder_id, olist in by_elder.items():
        e = db.get(ElderlyProfile, elder_id)
        if e is None:
            continue
        rs = [r for r in e.restrictions if r.is_active and r.severity == Severity.must]
        al = [a for a in e.allergens if a.is_active]
        if not rs and not al:
            continue

        texture = None
        for r in rs:
            if r.restriction_code in ("soft_texture", "liquid"):
                texture = r.restriction_code
        items.append({
            "elder_id": elder_id,
            "name": e.user.real_name if e.user else "",
            "bed_no": e.bed_no,
            "floor_no": e.floor_no,
            "restrictions": [{"code": r.restriction_code,
                              "name": names.get(r.restriction_code, r.restriction_code),
                              "source": r.source.value} for r in rs],
            "allergens": [{"code": a.allergen_code,
                           "name": names.get(a.allergen_code, a.allergen_code)} for a in al],
            "texture": texture,
            "meals": [{
                "meal_type": o.meal_type.value,
                "dishes": [{"name": i.dish.name, "category": i.dish.category} for i in o.items],
            } for o in sorted(olist, key=lambda x: MEAL_ORDER.index(x.meal_type))],
        })

    texture_groups = {}
    for it in items:
        if it["texture"]:
            texture_groups.setdefault(it["texture"], []).append(it)

    return {
        "menu_date": menu_date.isoformat(),
        "total": len(items),
        "texture_groups": {
            k: {"label": names.get(k, k), "count": len(v),
                "elders": [{"name": x["name"], "bed_no": x["bed_no"]} for x in v]}
            for k, v in texture_groups.items()
        },
        "items": items,
    }


def extra_quantities(db: Session, menu_date) -> list[dict]:
    """截止后调整带来的计划外增量（正数为加做，负数为少做）"""
    from collections import Counter
    rows = db.scalars(select(Adjustment).where(
        Adjustment.menu_date == menu_date,
        Adjustment.status == AdjustmentStatus.approved)).all()
    delta = Counter()
    for a in rows:
        before = Counter(a.before_items or [])
        after = Counter(a.after_items or [])
        for did, n in (after - before).items():
            delta[did] += n
        for did, n in (before - after).items():
            delta[did] -= n
    names = {d.id: d.name for d in db.scalars(select(Dish)).all()}
    return [{"dish_id": did, "name": names.get(did, str(did)), "delta": n}
            for did, n in sorted(delta.items()) if n != 0]


def overview(db: Session, menu_date) -> dict:
    counts = daily_counts(db, menu_date)
    demand = ingredient_demand(db, menu_date)
    special = special_needs(db, menu_date)
    total_qty = sum(v["total_qty"] for v in counts.values())
    extra = extra_quantities(db, menu_date)
    return {
        "extra": {"count": len(extra), "total": sum(x["delta"] for x in extra if x["delta"] > 0),
                  "dishes": extra},
        "menu_date": menu_date.isoformat(),
        "total_qty": total_qty,
        "meals": counts,
        "ingredient_kinds": demand["total_items"],
        "loss_rate": demand["loss_rate"],
        "special_count": special["total"],
        "unordered_total": sum(v["unordered_elders"] for v in counts.values()),
    }

