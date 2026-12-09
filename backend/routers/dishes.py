# -*- coding: utf-8 -*-
"""菜品接口"""
import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models import Dish, MealType, Menu, User
from ..services.access import ensure_read
from ..services.nutrition_sim import find_alternatives
from ..services.restrictions import compile_for, filter_menu
from ..services.serialize import dish_dict

router = APIRouter(prefix="/dishes", tags=["菜品"])


@router.get("", summary="菜品列表")
def list_dishes(q: str | None = Query(None, description="菜名模糊搜索"),
                category: str | None = None,
                texture_max: int | None = Query(None, description="质地等级上限（IDDSI）"),
                limit: int = Query(50, le=200),
                offset: int = 0,
                db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    sql = select(Dish).where(Dish.status == "active")
    if q:
        sql = sql.where(or_(Dish.name.contains(q), Dish.description.contains(q)))
    if category:
        sql = sql.where(Dish.category == category)
    if texture_max is not None:
        sql = sql.where(Dish.texture_level <= texture_max)
    total = len(db.scalars(sql).all())
    rows = db.scalars(sql.order_by(Dish.id).offset(offset).limit(limit)).all()
    return {"total": total, "offset": offset, "limit": limit,
            "items": [dish_dict(d) for d in rows]}


@router.get("/{dish_id}", summary="菜品详情")
def get_dish(dish_id: int, db: Session = Depends(get_db),
             user: User = Depends(get_current_user)):
    d = db.get(Dish, dish_id)
    if not d:
        raise HTTPException(404, "菜品不存在")
    return dish_dict(d)


@router.get("/{dish_id}/alternatives", summary="营养相近的替代菜（换菜）")
def alternatives(dish_id: int,
                 elder_id: int = Query(..., description="老人档案 ID，用于硬约束过滤"),
                 menu_date: dt.date | None = Query(None, description="默认明天"),
                 meal_type: MealType = Query(MealType.lunch),
                 top_k: int = Query(5, ge=1, le=20),
                 same_category: bool = Query(True, description="只找同类菜（荤换荤）"),
                 db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    ensure_read(user, elder_id)
    src = db.get(Dish, dish_id)
    if not src:
        raise HTTPException(404, "菜品不存在")

    d = menu_date or (dt.date.today() + dt.timedelta(days=1))
    menu = db.scalar(select(Menu).where(Menu.menu_date == d, Menu.meal_type == meal_type))
    if menu is not None:
        pool = [mi.dish for mi in menu.items
                if mi.removed_at is None and (mi.remain is None or mi.remain > 0)]
        scope = "menu:%d" % menu.id
    else:
        pool = db.scalars(select(Dish).where(Dish.status == "active")).all()
        scope = "all"

    c = compile_for(db, elder_id)
    ok, excluded = filter_menu(pool, c)

    # 标准化基准取全库（小候选集上方差会退化，见 nutrition_sim 模块注释）
    reference = db.scalars(select(Dish).where(Dish.status == "active")).all()
    rows = find_alternatives(src, ok, reference, top_k=top_k, same_category_only=same_category)
    return {
        "dish": dish_dict(src),
        "scope": scope,
        "menu_date": d.isoformat(),
        "meal_type": meal_type.value,
        "candidate_count": len(pool),
        "eligible_count": len(ok),
        "excluded_count": len(excluded),
        "alternatives": [{
            "dish": dish_dict(r["dish"]),
            "distance": r["distance"],
            "similarity": r["similarity"],
            "diffs": r["diffs"],
        } for r in rows],
    }
