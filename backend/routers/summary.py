# -*- coding: utf-8 -*-
"""配餐端汇总接口：份数 / 食材需求 / 特殊配餐 / 采购单导出"""
import datetime as dt
import io

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models import User
from ..services.access import roles_of
from ..services.summary import (daily_counts, extra_quantities, ingredient_demand,
                                overview, special_needs)

router = APIRouter(prefix="/summary", tags=["配餐汇总"])

CATER_ROLES = {"caterer", "admin"}


def _ensure_cater(user: User):
    if not (roles_of(user) & CATER_ROLES):
        raise HTTPException(403, "仅配餐人员或管理员可查看汇总")


def _date(menu_date: dt.date | None) -> dt.date:
    return menu_date or (dt.date.today() + dt.timedelta(days=1))


@router.get("/overview", summary="汇总总览（KPI）")
def get_overview(menu_date: dt.date | None = Query(None, description="默认明天"),
                 db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _ensure_cater(user)
    return overview(db, _date(menu_date))


@router.get("/daily", summary="按餐次的菜品份数")
def get_daily(menu_date: dt.date | None = Query(None),
              db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _ensure_cater(user)
    d = _date(menu_date)
    return {"menu_date": d.isoformat(), "meals": daily_counts(db, d)}


@router.get("/ingredients", summary="食材需求与采购量（BOM 展开）")
def get_ingredients(menu_date: dt.date | None = Query(None),
                    loss: float | None = Query(None, ge=0, le=0.5, description="覆盖损耗率"),
                    db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _ensure_cater(user)
    return ingredient_demand(db, _date(menu_date), loss)


@router.get("/special", summary="特殊配餐清单（质地 / 过敏 / 医嘱限制）")
def get_special(menu_date: dt.date | None = Query(None),
                db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _ensure_cater(user)
    return special_needs(db, _date(menu_date))


@router.get("/extra", summary="截止后计划外增量")
def get_extra(menu_date: dt.date | None = Query(None),
              db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _ensure_cater(user)
    d = _date(menu_date)
    rows = extra_quantities(db, d)
    return {"menu_date": d.isoformat(), "items": rows,
            "total_extra": sum(x["delta"] for x in rows if x["delta"] > 0)}


@router.get("/purchase.csv", summary="导出采购单（CSV）")
def purchase_csv(menu_date: dt.date | None = Query(None),
                 db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _ensure_cater(user)
    d = _date(menu_date)
    data = ingredient_demand(db, d)
    buf = io.StringIO()
    buf.write("类别,食材,理论用量,含损耗,采购量,单位\n")
    for it in data["items"]:
        buf.write("%s,%s,%s,%s,%s,%s\n" % (
            it["category"], it["name"], it["demand"], it["demand_with_loss"],
            it["purchase_qty"], it["purchase_unit"]))
    buf.write("\n合计食材种类,%d\n" % data["total_items"])
    buf.write("损耗率,%s\n" % data["loss_rate"])
    content = "\ufeff" + buf.getvalue()          # BOM，Excel 打开不乱码
    return Response(content=content.encode("utf-8"), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition":
                             "attachment; filename=purchase_%s.csv" % d.isoformat()})

