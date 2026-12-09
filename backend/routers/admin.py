# -*- coding: utf-8 -*-
"""管理端：模型对比结果 / 在线状态 / 审计日志

数据来源是真实的：
  - 模型对比读 results/metrics_full_*.json（M3 跑出来的实验结果）
  - 在线状态读 var/cf_bpr.npz 的元信息（在机构数据上训练的工件）
不造假数据，页面上显示的就是跑出来的数。
"""
import json
import os
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models import (Adjustment, AdjustmentStatus, AuditLog, Dish, ElderlyProfile,
                      Interaction, MealOrder, Menu, Role, User, UserRole)
from ..security import hash_password
from ..services.access import roles_of
from ..services.cf import get_model

router = APIRouter(prefix="/admin", tags=["管理"])

PROJECT_DIR = Path(__file__).resolve().parent.parent.parent
RESULTS_DIR = PROJECT_DIR / "results"


def _ensure_admin(user: User):
    if "admin" not in roles_of(user):
        raise HTTPException(403, "仅管理员可访问")


def _load(name: str):
    p = RESULTS_DIR / name
    if not p.exists():
        return None
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


@router.get("/metrics", summary="离线模型对比结果（两种负采样协议）")
def metrics(user: User = Depends(get_current_user)):
    _ensure_admin(user)
    out = {}
    for tag, fname in [("pop075", "metrics_full_pop075.json"),
                       ("uniform", "metrics_full_uniform.json")]:
        d = _load(fname)
        if not d:
            continue
        rows = []
        for r in d["results"]:
            rows.append({
                "model": r["model"],
                "params": r.get("params", ""),
                "recall": r["recall@10"],
                "recall_std": r.get("recall@10_std", 0),
                "ndcg": r["ndcg@10"],
                "ndcg_std": r.get("ndcg@10_std", 0),
                "precision": r["precision@10"],
                "precision_std": r.get("precision@10_std", 0),
                "train_sec": r.get("train_sec", 0),
                "n_users": r.get("n_users", 0),
            })
        rows.sort(key=lambda x: -x["recall"])
        out[tag] = {
            "generated_at": d.get("generated_at"),
            "dataset": d.get("dataset"),
            "protocol": d.get("protocol"),
            "elapsed_sec": d.get("elapsed_sec"),
            "rows": rows,
            "best": rows[0]["model"] if rows else None,
        }
    return out


@router.get("/status", summary="系统与在线模型状态")
def status(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _ensure_admin(user)
    m = get_model()
    return {
        "online": {
            "algorithm": "BPR",
            "note": "机构自有菜品数据上训练（Food.com 的模型不能直接用于本系统，两套 ID）",
            "ready": m.is_ready,
            "trained_at": getattr(m, "trained_at", ""),
            "artifact_meta": getattr(m, "meta", ""),
            "n_users": int(len(m.user_ids)) if m.is_ready else 0,
            "n_dishes": int(len(m.dish_ids)) if m.is_ready else 0,
        },
        "counts": {
            "elders": db.scalar(select(func.count()).select_from(ElderlyProfile)),
            "dishes": db.scalar(select(func.count()).select_from(Dish)),
            "orders": db.scalar(select(func.count()).select_from(MealOrder)),
            "interactions": db.scalar(select(func.count()).select_from(Interaction)),
            "menus": db.scalar(select(func.count()).select_from(Menu)),
            "pending_adjustments": db.scalar(
                select(func.count()).select_from(Adjustment)
                .where(Adjustment.status == AdjustmentStatus.pending)),
        },
    }


@router.get("/audit", summary="最近操作日志")
def audit(limit: int = Query(30, ge=1, le=200),
          db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _ensure_admin(user)
    rows = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)).all()
    names = {u.id: u.real_name for u in db.scalars(select(User)).all()}
    return {"total": len(rows), "items": [{
        "id": r.id,
        "action": r.action,
        "operator": names.get(r.operator_id, "系统"),
        "target": "%s#%s" % (r.target_type, r.target_id),
        "reason": r.reason,
        "created_at": r.created_at.isoformat(timespec="seconds") if r.created_at else None,
    } for r in rows]}


# ---------------------------------------------------------------- 账号与权限

class RolesIn(BaseModel):
    roles: list[str] = Field(min_length=1)


class ActiveIn(BaseModel):
    is_active: bool


class PasswordIn(BaseModel):
    password: str = Field(min_length=6, max_length=64)


def _user_dict(u: User) -> dict:
    return {
        "id": u.id,
        "username": u.username,
        "real_name": u.real_name,
        "roles": [r.code for r in u.roles],
        "role_names": [r.name for r in u.roles],
        "is_active": u.is_active,
        "last_login_at": u.last_login_at.isoformat(timespec="seconds") if u.last_login_at else None,
        "elder_id": u.elder.id if u.elder else None,
        "bed_no": u.elder.bed_no if u.elder else None,
    }


@router.get("/users", summary="账号列表")
def list_users(q: str | None = None, role: str | None = None,
               db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _ensure_admin(user)
    rows = db.scalars(select(User).order_by(User.id)).all()
    items = []
    for u in rows:
        d = _user_dict(u)
        if q and (q not in d["username"] and q not in d["real_name"]):
            continue
        if role and role not in d["roles"]:
            continue
        items.append(d)
    return {"total": len(items), "items": items}


@router.get("/roles", summary="可选角色")
def list_roles(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _ensure_admin(user)
    rows = db.scalars(select(Role)).all()
    return {"items": [{"code": r.code, "name": r.name} for r in rows]}


@router.put("/users/{user_id}/roles", summary="调整角色")
def set_roles(user_id: int, body: RolesIn, db: Session = Depends(get_db),
              user: User = Depends(get_current_user)):
    _ensure_admin(user)
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(404, "账号不存在")
    roles = db.scalars(select(Role).where(Role.code.in_(body.roles))).all()
    if len(roles) != len(set(body.roles)):
        raise HTTPException(400, "存在无效角色")

    # 不能把自己的管理员角色摘掉，否则没人能管理系统
    if target.id == user.id and "admin" not in body.roles:
        raise HTTPException(400, "不能移除自己的管理员角色")

    before = [r.code for r in target.roles]
    db.execute(delete(UserRole).where(UserRole.user_id == user_id))
    for r in roles:
        db.add(UserRole(user_id=user_id, role_id=r.id))
    db.add(AuditLog(operator_id=user.id, action="user.roles", target_type="user",
                    target_id=user_id, before_data={"roles": before},
                    after_data={"roles": list(body.roles)}))
    db.commit()
    db.refresh(target)
    return _user_dict(target)


@router.put("/users/{user_id}/active", summary="启用 / 停用账号")
def set_active(user_id: int, body: ActiveIn, db: Session = Depends(get_db),
               user: User = Depends(get_current_user)):
    _ensure_admin(user)
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(404, "账号不存在")
    if target.id == user.id and not body.is_active:
        raise HTTPException(400, "不能停用自己")
    before = target.is_active
    target.is_active = body.is_active
    db.add(AuditLog(operator_id=user.id, action="user.active", target_type="user",
                    target_id=user_id, before_data={"is_active": before},
                    after_data={"is_active": body.is_active}))
    db.commit()
    return _user_dict(target)


@router.post("/users/{user_id}/password", summary="重置密码")
def reset_password(user_id: int, body: PasswordIn, db: Session = Depends(get_db),
                   user: User = Depends(get_current_user)):
    _ensure_admin(user)
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(404, "账号不存在")
    target.password_hash = hash_password(body.password)
    db.add(AuditLog(operator_id=user.id, action="user.reset_password", target_type="user",
                    target_id=user_id, after_data={"note": "密码已重置，不记录明文"}))
    db.commit()
    return {"ok": True, "id": user_id}
