# -*- coding: utf-8 -*-
"""融合排序：CF + 内容 + 热度 + 营养，再做一餐内的组合重排

对应方案 7.1 / 7.6：
    S = w_cf·ŝ_cf + w_ct·ŝ_ct + w_pop·ŝ_pop + w_nut·ŝ_nut − repeat
    冷启动：w_cf(n) = 0.55 · n/(n+8)，让出的权重转移给内容相似
    组合约束：主食≤1、荤≤1、汤≤1、粥≤1、蛋≤1，素菜不设上限
"""
import datetime as dt

import numpy as np
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import Dish, ElderlyProfile, Interaction, MealOrder, OrderItem
from .cf import get_model
from .combos import caps_for
from .restrictions import CompiledRestriction, nutrition_fit, meal_energy_target

W_BASE = {"cf": 0.55, "content": 0.25, "pop": 0.10, "nutrition": 0.10}
COLDSTART_N0 = 8



def _minmax(x: np.ndarray) -> np.ndarray:
    lo, hi = np.nanmin(x), np.nanmax(x)
    if not np.isfinite(lo) or hi - lo < 1e-9:
        return np.full_like(x, 0.5, dtype=np.float32)
    return ((x - lo) / (hi - lo)).astype(np.float32)


def _category_affinity(db: Session, elder_id: int) -> dict[str, float]:
    rows = db.execute(
        select(Dish.category, func.count())
        .select_from(OrderItem)
        .join(MealOrder, MealOrder.id == OrderItem.order_id)
        .join(Dish, Dish.id == OrderItem.dish_id)
        .where(MealOrder.elder_id == elder_id)
        .group_by(Dish.category)
    ).all()
    if not rows:
        return {}
    mx = max(r[1] for r in rows)
    return {c: n / mx for c, n in rows}


def _recent_popularity(db: Session, since: dt.date) -> dict[int, int]:
    rows = db.execute(
        select(OrderItem.dish_id, func.count())
        .select_from(OrderItem)
        .join(MealOrder, MealOrder.id == OrderItem.order_id)
        .where(MealOrder.menu_date >= since)
        .group_by(OrderItem.dish_id)
    ).all()
    return {int(d): int(n) for d, n in rows}


def _recent_dishes(db: Session, elder_id: int, since: dt.date) -> set[int]:
    rows = db.execute(
        select(OrderItem.dish_id)
        .select_from(OrderItem)
        .join(MealOrder, MealOrder.id == OrderItem.order_id)
        .where(MealOrder.elder_id == elder_id, MealOrder.menu_date >= since)
    ).all()
    return {int(r[0]) for r in rows}


def rank(db: Session, elder: ElderlyProfile, dishes: list[Dish],
         c: CompiledRestriction, menu_date: dt.date, meal_type: str,
         top_k: int = 3) -> tuple[list[dict], dict]:
    """返回 (排序后的条目, 本次使用的权重)"""
    if not dishes:
        return [], {}

    dish_ids = [d.id for d in dishes]

    # ---- 1) 协同过滤 ----
    cf_raw = get_model().scores(elder.user_id, dish_ids)
    if cf_raw is None:
        cf_norm = np.full(len(dishes), 0.5, dtype=np.float32)
        cf_used = False
    else:
        cf_norm = _minmax(np.nan_to_num(cf_raw, nan=np.nanmin(cf_raw) if np.isfinite(cf_raw).any() else 0.0))
        cf_used = True

    # ---- 2) 内容相似（类别亲和度） ----
    aff = _category_affinity(db, elder.id)
    ct = np.array([aff.get(d.category, 0.0) for d in dishes], dtype=np.float32)
    if ct.max() <= 0:
        ct = np.full(len(dishes), 0.5, dtype=np.float32)
    else:
        ct = ct / ct.max()

    # ---- 3) 热度（近 7 天机构范围） ----
    pop_cnt = _recent_popularity(db, dt.date.today() - dt.timedelta(days=7))
    pop_arr = np.array([pop_cnt.get(d.id, 0) for d in dishes], dtype=np.float32)
    pop_norm = _minmax(pop_arr) if pop_arr.max() > 0 else np.full(len(dishes), 0.5, dtype=np.float32)

    # ---- 4) 营养达标度 ----
    e_target = meal_energy_target(
        float(elder.health.target_energy_kcal) if elder.health and elder.health.target_energy_kcal else None,
        meal_type)
    nut = np.array([nutrition_fit(d, c, e_target) for d in dishes], dtype=np.float32)

    # ---- 5) 冷启动权重自适应 ----
    n_hist = db.scalar(select(func.count()).select_from(Interaction)
                       .where(Interaction.user_id == elder.user_id)) or 0
    w_cf = W_BASE["cf"] * (n_hist / (n_hist + COLDSTART_N0)) if cf_used else 0.0
    w = {"cf": round(w_cf, 3), "content": round(W_BASE["content"] + (W_BASE["cf"] - w_cf), 3),
         "pop": W_BASE["pop"], "nutrition": W_BASE["nutrition"]}

    score = (w["cf"] * cf_norm + w["content"] * ct + w["pop"] * pop_norm
             + w["nutrition"] * nut).astype(np.float32)

    # ---- 6) 近 3 天重复惩罚 ----
    recent = _recent_dishes(db, elder.id, dt.date.today() - dt.timedelta(days=3))
    for i, d in enumerate(dishes):
        if d.id in recent:
            score[i] *= 0.4

    # ---- 7) 一餐内组合重排（多样性 + 上限）----
    # 只按分数排会出问题：素菜往往分最高，Top-3 全是素菜。
    # 两阶段：① 每个类别各取最优（保证一餐有主食/荤/素/汤）
    #        ② 再按分数补满剩余名额（同时守类别上限）
    caps = caps_for(meal_type)
    picked, used_cat, seen_cat = [], {}, set()
    order = list(np.argsort(-score))

    def _take(i):
        d = dishes[i]
        used_cat[d.category] = used_cat.get(d.category, 0) + 1
        picked.append({
            "dish": d,
            "score": float(score[i]),
            "components": {"cf": float(cf_norm[i]), "content": float(ct[i]),
                           "pop": float(pop_norm[i]), "nutrition": float(nut[i])},
            "popularity": int(pop_arr[i]),
            "recent": d.id in recent,
        })

    for i in order:                                   # 阶段一：类别不重复
        if len(picked) >= top_k:
            break
        d = dishes[i]
        if d.category in seen_cat:
            continue
        cap = caps.get(d.category)
        if cap is not None and used_cat.get(d.category, 0) >= cap:
            continue
        _take(i)
        seen_cat.add(d.category)

    taken = {p["dish"].id for p in picked}
    for i in order:                                   # 阶段二：按分数补满
        if len(picked) >= top_k:
            break
        if dishes[i].id in taken:
            continue
        cap = caps.get(dishes[i].category)
        if cap is not None and used_cat.get(dishes[i].category, 0) >= cap:
            continue
        _take(i)
        taken.add(dishes[i].id)
    meta = {"weights": w, "cf_ready": cf_used, "n_history": int(n_hist), "coldstart_n0": COLDSTART_N0}
    return picked, meta





