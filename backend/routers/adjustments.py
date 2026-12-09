# -*- coding: utf-8 -*-
"""截止后临时调整

流程（方案 11.3）：
    护理发起（原因必填） → 配餐确认 → 写审计 → 汇总标记「计划外」

三条硬规矩：
  1. 只有「已截止」的餐次才走调整单；没截止请直接改，别绕流程
  2. 同一订单同时只能有一张待处理单（数据库部分唯一索引兜底）
  3. 确认时再次校验硬约束——申请单可能是昨天提的，档案今天变了
"""
import datetime as dt
from collections import Counter

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models import (Adjustment, AdjustmentStatus, AuditLog, Dish, ElderlyProfile,
                      Interaction, InteractionType, MealOrder, Menu, MenuItem, MenuStatus,
                      OrderItem, OrderStatus, SourceType, User)
from ..services.access import roles_of
from ..services.combos import check_combo
from ..services.restrictions import check_dish, compile_for
from ..services.serialize import dish_dict

router = APIRouter(prefix="/adjustments", tags=["截止后调整"])

NURSE_ROLES = {"nurse", "admin"}
CATER_ROLES = {"caterer", "admin"}
REASON_TYPES = {"new_admission": "新入院", "condition_change": "病情变化",
                "hospital": "送医", "family_request": "家属要求", "other": "其他"}


class AdjustIn(BaseModel):
    order_id: int
    dish_ids: list[int] = Field(min_length=1, max_length=5)
    reason_type: str = Field(description="new_admission / condition_change / hospital / family_request / other")
    reason: str = Field(min_length=2, max_length=300, description="必须写清楚为什么改")


class ReviewIn(BaseModel):
    note: str | None = Field(None, max_length=300)


def _items_of(order: MealOrder) -> list[int]:
    return [i.dish_id for i in order.items]


def _adj_dict(a: Adjustment, db: Session) -> dict:
    elder = db.get(ElderlyProfile, a.elder_id)
    req = db.get(User, a.requested_by)
    rev = db.get(User, a.reviewed_by) if a.reviewed_by else None
    dish_names = {d.id: d.name for d in db.scalars(select(Dish)).all()}
    before = a.before_items or []
    after = a.after_items or []
    added = [i for i in after if i not in before]
    removed = [i for i in before if i not in after]
    return {
        "id": a.id,
        "order_id": a.order_id,
        "elder_id": a.elder_id,
        "elder_name": elder.user.real_name if elder and elder.user else "",
        "bed_no": elder.bed_no if elder else "",
        "menu_date": a.menu_date.isoformat(),
        "meal_type": a.meal_type.value,
        "status": a.status.value,
        "reason_type": a.reason_type,
        "reason_type_label": REASON_TYPES.get(a.reason_type, a.reason_type),
        "reason": a.reason,
        "requested_by_name": req.real_name if req else "",
        "requested_at": a.requested_at.isoformat(timespec="seconds") if a.requested_at else None,
        "reviewed_by_name": rev.real_name if rev else None,
        "reviewed_at": a.reviewed_at.isoformat(timespec="seconds") if a.reviewed_at else None,
        "review_note": a.review_note,
        "before": [{"dish_id": i, "name": dish_names.get(i, "")} for i in before],
        "after": [{"dish_id": i, "name": dish_names.get(i, "")} for i in after],
        "added": [{"dish_id": i, "name": dish_names.get(i, "")} for i in added],
        "removed": [{"dish_id": i, "name": dish_names.get(i, "")} for i in removed],
    }


@router.post("", summary="护理发起调整申请")
def create(body: AdjustIn, db: Session = Depends(get_db),
           user: User = Depends(get_current_user)):
    if not (roles_of(user) & NURSE_ROLES):
        raise HTTPException(403, "仅护理人员或管理员可发起调整")
    if body.reason_type not in REASON_TYPES:
        raise HTTPException(400, "原因类型不合法，可选：%s" % "、".join(REASON_TYPES))

    order = db.get(MealOrder, body.order_id)
    if not order:
        raise HTTPException(404, "订单不存在")
    menu = db.scalar(select(Menu).where(Menu.menu_date == order.menu_date,
                                        Menu.meal_type == order.meal_type))
    if not menu:
        raise HTTPException(404, "该餐菜单不存在")

    # 规矩 1：没截止就别走流程
    past = menu.status == MenuStatus.locked or dt.datetime.now() >= menu.deadline_at
    if not past:
        raise HTTPException(409, "该餐尚未截止，可直接在老人端修改，无需提交调整申请")

    # 规矩 2：一单同时只能有一张待处理申请
    dup = db.scalar(select(Adjustment).where(Adjustment.order_id == order.id,
                                             Adjustment.status == AdjustmentStatus.pending))
    if dup:
        raise HTTPException(409, "该订单已有一张待处理申请（id=%d）" % dup.id)

    # 菜品必须在这份菜单里，且仍然通过硬约束
    items = {mi.dish_id: mi for mi in
             db.scalars(select(MenuItem).where(MenuItem.menu_id == menu.id)).all()}
    c = compile_for(db, order.elder_id)
    blocked = []
    for did in dict.fromkeys(body.dish_ids):
        mi = items.get(did)
        if mi is None or mi.removed_at is not None:
            raise HTTPException(400, "菜品 %d 不在本餐菜单中" % did)
        ok, reasons = check_dish(c, mi.dish)
        if not ok:
            blocked.append({"dish_id": did, "name": mi.dish.name, "reasons": reasons})
    if blocked:
        raise HTTPException(400, detail={"message": "所选菜品违反饮食限制", "blocked": blocked})

    a = Adjustment(order_id=order.id, elder_id=order.elder_id, menu_date=order.menu_date,
                   meal_type=order.meal_type, status=AdjustmentStatus.pending,
                   reason_type=body.reason_type, reason=body.reason,
                   requested_by=user.id, requested_at=dt.datetime.now(),
                   before_items=_items_of(order),
                   after_items=list(dict.fromkeys(body.dish_ids)))
    db.add(a)
    db.commit()
    db.refresh(a)
    return _adj_dict(a, db)


@router.get("", summary="调整申请列表")
def list_adj(status: str | None = Query(None, description="pending / approved / rejected"),
             menu_date: dt.date | None = None,
             db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not (roles_of(user) & (NURSE_ROLES | CATER_ROLES)):
        raise HTTPException(403, "无权限")
    sql = select(Adjustment)
    if status:
        sql = sql.where(Adjustment.status == status)
    if menu_date:
        sql = sql.where(Adjustment.menu_date == menu_date)
    rows = db.scalars(sql.order_by(Adjustment.requested_at.desc())).all()
    return {"total": len(rows), "items": [_adj_dict(a, db) for a in rows]}


@router.post("/{adj_id}/approve", summary="配餐确认调整（可改菜品）")
def approve(adj_id: int, body: ReviewIn | None = None,
            dish_ids: list[int] | None = Query(None, description="配餐可覆盖为别的菜"),
            db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not (roles_of(user) & CATER_ROLES):
        raise HTTPException(403, "仅配餐人员或管理员可确认调整")
    a = db.get(Adjustment, adj_id)
    if not a:
        raise HTTPException(404, "申请不存在")
    if a.status != AdjustmentStatus.pending:
        raise HTTPException(409, "该申请已处理（%s）" % a.status.value)

    order = db.get(MealOrder, a.order_id)
    if not order:
        raise HTTPException(404, "订单不存在")

    final = list(dict.fromkeys(dish_ids)) if dish_ids else list(a.after_items or [])
    if not final:
        raise HTTPException(400, "调整后不能为空")

    # 规矩 3：确认时再校验一次硬约束（档案可能在申请后被修改）
    menu = db.scalar(select(Menu).where(Menu.menu_date == a.menu_date,
                                        Menu.meal_type == a.meal_type))
    items = {mi.dish_id: mi for mi in
             db.scalars(select(MenuItem).where(MenuItem.menu_id == menu.id)).all()}
    c = compile_for(db, a.elder_id)
    for did in final:
        mi = items.get(did)
        if mi is None:
            raise HTTPException(400, "菜品 %d 不在本餐菜单中" % did)
        ok, reasons = check_dish(c, mi.dish)
        if not ok:
            raise HTTPException(400, detail={"message": "调整后的菜品违反饮食限制",
                                             "blocked": [{"dish_id": did, "name": mi.dish.name,
                                                          "reasons": reasons}]})

    combo = check_combo([items[d].dish for d in final], a.meal_type.value)
    if combo:
        raise HTTPException(400, detail={"message": "调整后的搭配不合理", "errors": combo})

    before = _items_of(order)
    for it in list(order.items):
        db.delete(it)
    db.flush()
    for did in final:
        db.add(OrderItem(order_id=order.id, dish_id=did, qty=1, is_replacement=True))
    order.status = OrderStatus.adjusted

    # 新增的菜补一条交互，协同过滤应该学到「护士也给他加了这个」
    for did in final:
        if did not in before:
            db.add(Interaction(user_id=(db.get(ElderlyProfile, a.elder_id)).user_id,
                               dish_id=did, type=InteractionType.order, weight=3.0,
                               source=SourceType.nurse, menu_date=a.menu_date,
                               meal_type=a.meal_type, ts=dt.datetime.now()))

    a.status = AdjustmentStatus.approved
    a.reviewed_by = user.id
    a.reviewed_at = dt.datetime.now()
    a.review_note = (body.note if body else None)
    if dish_ids:
        a.after_items = final

    db.add(AuditLog(operator_id=user.id, action="adjustment.approve", target_type="order",
                    target_id=order.id, reason=a.reason,
                    before_data={"items": before}, after_data={"items": final}))
    db.commit()
    db.refresh(a)
    return _adj_dict(a, db)


@router.post("/{adj_id}/reject", summary="配餐拒绝调整")
def reject(adj_id: int, body: ReviewIn | None = None,
           db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not (roles_of(user) & CATER_ROLES):
        raise HTTPException(403, "仅配餐人员或管理员可处理调整")
    a = db.get(Adjustment, adj_id)
    if not a:
        raise HTTPException(404, "申请不存在")
    if a.status != AdjustmentStatus.pending:
        raise HTTPException(409, "该申请已处理（%s）" % a.status.value)
    if body is None or not (body.note or "").strip():
        raise HTTPException(400, "拒绝必须填写说明，否则护理不知道该怎么办")

    a.status = AdjustmentStatus.rejected
    a.reviewed_by = user.id
    a.reviewed_at = dt.datetime.now()
    a.review_note = body.note
    db.add(AuditLog(operator_id=user.id, action="adjustment.reject", target_type="order",
                    target_id=a.order_id, reason=body.note))
    db.commit()
    db.refresh(a)
    return _adj_dict(a, db)


def extra_quantities(db: Session, menu_date) -> dict:
    """截止后调整带来的「计划外增量」：按菜品统计 +N 份"""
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
    return dict(delta)

