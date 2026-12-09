# -*- coding: utf-8 -*-
"""FastAPI 依赖：取当前用户、角色校验"""
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .db import get_db
from .models import User
from .security import decode_token

bearer = HTTPBearer(auto_error=False)


def get_current_user(cred: HTTPAuthorizationCredentials | None = Depends(bearer),
                     db: Session = Depends(get_db)) -> User:
    if cred is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "缺少 Bearer token")
    payload = decode_token(cred.credentials)
    if not payload:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "token 无效或已过期")
    user = db.get(User, int(payload["sub"]))
    if not user or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "用户不存在或已停用")
    return user


def require_roles(*codes: str):
    """require_roles('nurse','admin') —— 任一角色即可"""
    def _dep(user: User = Depends(get_current_user)) -> User:
        mine = {r.code for r in user.roles}
        if mine.isdisjoint(codes):
            raise HTTPException(status.HTTP_403_FORBIDDEN,
                                "需要角色 %s，当前 %s" % (list(codes), sorted(mine)))
        return user
    return _dep
