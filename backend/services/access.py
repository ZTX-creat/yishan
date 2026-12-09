# -*- coding: utf-8 -*-
"""访问控制：老人档案的数据域隔离

规则（见方案 5.1 / 14 节）：
  - 老人只能看自己
  - 护理 / 管理员可读写所有老人
  - 配餐人员不读健康档案明细，只能用菜单与汇总接口
"""
from fastapi import HTTPException

from ..models import User

WRITE_ROLES = {"nurse", "admin"}
READ_ROLES = {"nurse", "admin"}


def roles_of(user: User) -> set[str]:
    return {r.code for r in user.roles}


def can_read_elder(user: User, elder_id: int) -> bool:
    if roles_of(user) & READ_ROLES:
        return True
    return user.elder is not None and user.elder.id == elder_id


def ensure_read(user: User, elder_id: int) -> None:
    if not can_read_elder(user, elder_id):
        raise HTTPException(403, "无权访问该老人档案")


def ensure_write(user: User, elder_id: int) -> None:
    if not (roles_of(user) & WRITE_ROLES):
        raise HTTPException(403, "仅护理人员或管理员可修改饮食档案")
