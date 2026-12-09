# -*- coding: utf-8 -*-
"""数据字典查询（前端下拉用）"""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models import DictItem, User

router = APIRouter(prefix="/dict", tags=["字典"])

ALLOWED = {"allergen", "restriction", "disease", "taste", "texture", "dish_category"}


@router.get("/{dict_type}", summary="按类型取字典项")
def get_dict(dict_type: str, db: Session = Depends(get_db),
             user: User = Depends(get_current_user)):
    if dict_type not in ALLOWED:
        return {"items": []}
    rows = db.scalars(select(DictItem)
                      .where(DictItem.dict_type == dict_type, DictItem.is_active == True)  # noqa: E712
                      .order_by(DictItem.sort_no)).all()
    return {"dict_type": dict_type,
            "items": [{"code": r.code, "name": r.name} for r in rows]}
