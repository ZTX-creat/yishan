# -*- coding: utf-8 -*-
"""老人档案与饮食硬约束接口"""
import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models import (AuditLog, DictItem, ElderlyProfile, HealthProfile, RestrictionSource,
                      Severity, User, UserAllergen, UserDisease, UserRestriction)
from ..services.access import ensure_read, ensure_write, roles_of
from ..services.restrictions import compile_for
from ..services.serialize import elder_brief, elder_detail

router = APIRouter(prefix="/elders", tags=["老人档案"])


# ---------------------------------------------------------------- 入参

class HealthIn(BaseModel):
    height_cm: float | None = Field(None, gt=0, lt=250)
    weight_kg: float | None = Field(None, gt=0, lt=300)
    chewing_level: int | None = Field(None, ge=1, le=4)
    swallow_risk: bool | None = None
    appetite_level: int | None = Field(None, ge=1, le=3)
    target_energy_kcal: float | None = None
    target_protein_g: float | None = None
    target_sodium_mg: float | None = None
    nutrition_note: str | None = None


class DiseaseIn(BaseModel):
    disease_code: str = Field(min_length=1, max_length=32)
    diagnosed_at: dt.date | None = None
    severity: str | None = Field(None, pattern="^(mild|moderate|severe)$")
    note: str | None = Field(None, max_length=300)


class AllergenIn(BaseModel):
    allergen_code: str = Field(min_length=1, max_length=32)
    severity: Severity = Severity.must
    reaction: str | None = None


class RestrictionIn(BaseModel):
    restriction_code: str = Field(min_length=1, max_length=32)
    source: RestrictionSource
    severity: Severity = Severity.must
    expire_at: dt.datetime | None = None
    note: str | None = Field(None, max_length=500, description="医嘱原文摘录")


# ---------------------------------------------------------------- 查询

@router.get("", summary="老人列表")
def list_elders(floor_no: int | None = None,
                with_restriction: bool | None = Query(None, description="只看有硬约束的"),
                db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    sql = select(ElderlyProfile).join(User, User.id == ElderlyProfile.user_id).where(User.is_active == True)  # noqa: E712
    if not (roles_of(user) & {"nurse", "admin"}):
        if user.elder is None:
            return {"total": 0, "items": []}
        sql = sql.where(ElderlyProfile.id == user.elder.id)
    if floor_no is not None:
        sql = sql.where(ElderlyProfile.floor_no == floor_no)

    rows = db.scalars(sql.order_by(ElderlyProfile.floor_no, ElderlyProfile.bed_no)).all()
    items = []
    for e in rows:
        brief = elder_brief(e)
        active_r = [r for r in e.restrictions if r.is_active]
        brief["restriction_count"] = len(active_r)
        brief["allergen_count"] = len([a for a in e.allergens if a.is_active])
        brief["has_must"] = len(active_r) > 0
        items.append(brief)
    if with_restriction:
        items = [i for i in items if i["restriction_count"] > 0]
    return {"total": len(items), "items": items}


@router.get("/{elder_id}", summary="老人档案详情")
def get_elder(elder_id: int, db: Session = Depends(get_db),
              user: User = Depends(get_current_user)):
    ensure_read(user, elder_id)
    e = db.get(ElderlyProfile, elder_id)
    if not e:
        raise HTTPException(404, "老人档案不存在")
    return elder_detail(e)


@router.get("/{elder_id}/constraints", summary="编译后的硬约束（推荐/选餐共用）")
def get_constraints(elder_id: int, db: Session = Depends(get_db),
                    user: User = Depends(get_current_user)):
    ensure_read(user, elder_id)
    if not db.get(ElderlyProfile, elder_id):
        raise HTTPException(404, "老人档案不存在")
    return compile_for(db, elder_id).summary()


# ---------------------------------------------------------------- 修改

@router.put("/{elder_id}/health", summary="更新健康基础信息")
def put_health(elder_id: int, body: HealthIn, db: Session = Depends(get_db),
               user: User = Depends(get_current_user)):
    ensure_write(user, elder_id)
    e = db.get(ElderlyProfile, elder_id)
    if not e:
        raise HTTPException(404, "老人档案不存在")
    h = e.health or HealthProfile(elder_id=elder_id)
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(h, k, v)
    h.updated_by = user.id
    db.add(h)
    db.commit()
    db.refresh(e)
    return elder_detail(e)


@router.post("/{elder_id}/diseases", summary="新增疾病情况")
def add_disease(elder_id: int, body: DiseaseIn, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    ensure_write(user, elder_id)
    e = db.get(ElderlyProfile, elder_id)
    if not e:
        raise HTTPException(404, "老人档案不存在")

    item = db.scalar(select(DictItem).where(DictItem.dict_type == "disease",
                                           DictItem.code == body.disease_code))
    if item is None:
        raise HTTPException(400, "未知病种：%s（请从数据字典中选择）" % body.disease_code)

    dup = db.scalar(select(UserDisease).where(UserDisease.elder_id == elder_id,
                                              UserDisease.disease_code == body.disease_code,
                                              UserDisease.is_active == True))  # noqa: E712
    if dup:
        raise HTTPException(409, "该疾病已存在")

    db.add(UserDisease(elder_id=elder_id, disease_code=body.disease_code,
                       disease_name=item.name, diagnosed_at=body.diagnosed_at,
                       severity=body.severity, note=body.note))
    db.add(AuditLog(operator_id=user.id, action="disease.add", target_type="elder",
                    target_id=elder_id, after_data={"code": body.disease_code,
                                                    "name": item.name}))
    db.commit()
    db.refresh(e)
    return elder_detail(e)


@router.post("/{elder_id}/diseases/{disease_id}/disable", summary="停用疾病记录")
def disable_disease(elder_id: int, disease_id: int, db: Session = Depends(get_db),
                    user: User = Depends(get_current_user)):
    ensure_write(user, elder_id)
    d = db.get(UserDisease, disease_id)
    if not d or d.elder_id != elder_id:
        raise HTTPException(404, "疾病记录不存在")
    d.is_active = False
    db.add(AuditLog(operator_id=user.id, action="disease.disable", target_type="elder",
                    target_id=elder_id, before_data={"id": d.id, "code": d.disease_code}))
    db.commit()
    return {"ok": True, "id": disease_id}


@router.get("/{elder_id}/diseases/dict", summary="可选病种")
def disease_dict(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.scalars(select(DictItem).where(DictItem.dict_type == "disease",
                                             DictItem.is_active == True)).all()  # noqa: E712
    return {"items": [{"code": r.code, "name": r.name} for r in rows]}


@router.post("/{elder_id}/allergens", summary="新增过敏信息")
def add_allergen(elder_id: int, body: AllergenIn, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    ensure_write(user, elder_id)
    e = db.get(ElderlyProfile, elder_id)
    if not e:
        raise HTTPException(404, "老人档案不存在")

    # 注意：表上有 UNIQUE(elder_id, allergen_code)，而停用是软删（is_active=False）。
    # 所以重新添加同一种过敏必须「复活」旧行，不能直接 insert，否则撞唯一约束。
    row = db.scalar(select(UserAllergen).where(
        UserAllergen.elder_id == elder_id,
        UserAllergen.allergen_code == body.allergen_code))
    if row is not None:
        if row.is_active:
            raise HTTPException(409, "该过敏原已存在")
        row.is_active = True
        row.severity = body.severity
        row.reaction = body.reaction
        row.confirmed_by = user.id
        action = "allergen.reactivate"
    else:
        db.add(UserAllergen(elder_id=elder_id, allergen_code=body.allergen_code,
                            severity=body.severity, reaction=body.reaction,
                            confirmed_by=user.id))
        action = "allergen.add"

    db.add(AuditLog(operator_id=user.id, action=action, target_type="elder",
                    target_id=elder_id, after_data=body.model_dump(mode="json")))
    db.commit()
    db.refresh(e)
    return elder_detail(e)


@router.delete("/{elder_id}/allergens/{allergen_code}", summary="停用过敏信息")
def remove_allergen(elder_id: int, allergen_code: str, db: Session = Depends(get_db),
                    user: User = Depends(get_current_user)):
    ensure_write(user, elder_id)
    a = db.scalar(select(UserAllergen).where(
        UserAllergen.elder_id == elder_id,
        UserAllergen.allergen_code == allergen_code,
        UserAllergen.is_active == True))  # noqa: E712
    if not a:
        raise HTTPException(404, "没有这条过敏记录")
    a.is_active = False
    db.add(AuditLog(operator_id=user.id, action="allergen.remove", target_type="elder",
                    target_id=elder_id, before_data={"allergen_code": allergen_code}))
    db.commit()
    return {"ok": True, "allergen_code": allergen_code}


@router.post("/{elder_id}/restrictions", summary="新增专业确认的饮食限制")
def add_restriction(elder_id: int, body: RestrictionIn, db: Session = Depends(get_db),
                    user: User = Depends(get_current_user)):
    ensure_write(user, elder_id)
    e = db.get(ElderlyProfile, elder_id)
    if not e:
        raise HTTPException(404, "老人档案不存在")
    if body.expire_at and body.expire_at <= dt.datetime.now():
        raise HTTPException(400, "有效期必须晚于当前时间")

    # 同一种限制只能有一条生效记录：护士重复点保存不应该产生 5 条「低钠」
    dup = db.scalar(select(UserRestriction).where(
        UserRestriction.elder_id == elder_id,
        UserRestriction.restriction_code == body.restriction_code,
        UserRestriction.is_active == True))  # noqa: E712
    if dup is not None:
        raise HTTPException(409, "「%s」已存在生效记录（id=%d，有效期至 %s），如需修改请先停用"
                            % (body.restriction_code, dup.id,
                               dup.expire_at.strftime("%Y-%m-%d") if dup.expire_at else "长期"))

    r = UserRestriction(elder_id=elder_id, restriction_code=body.restriction_code,
                        source=body.source, severity=body.severity,
                        confirmed_by=user.id, confirmed_at=dt.datetime.now(),
                        expire_at=body.expire_at, note=body.note)
    db.add(r)
    db.flush()
    db.add(AuditLog(operator_id=user.id, action="restriction.add", target_type="elder",
                    target_id=elder_id, after_data={
                        "id": r.id,
                        "code": body.restriction_code, "source": body.source.value,
                        "severity": body.severity.value,
                        "expire_at": body.expire_at.isoformat() if body.expire_at else None,
                    }))
    db.commit()
    db.refresh(e)
    return elder_detail(e)


@router.post("/{elder_id}/restrictions/{restriction_id}/disable", summary="停用饮食限制")
def disable_restriction(elder_id: int, restriction_id: int, reason: str | None = None,
                        db: Session = Depends(get_db),
                        user: User = Depends(get_current_user)):
    ensure_write(user, elder_id)
    r = db.get(UserRestriction, restriction_id)
    if not r or r.elder_id != elder_id:
        raise HTTPException(404, "限制记录不存在")
    if not r.is_active:
        return {"ok": True, "already_inactive": True}
    r.is_active = False
    db.add(AuditLog(operator_id=user.id, action="restriction.disable", target_type="elder",
                    target_id=elder_id, reason=reason,
                    before_data={"id": r.id, "code": r.restriction_code}))
    db.commit()
    return {"ok": True, "id": restriction_id}


