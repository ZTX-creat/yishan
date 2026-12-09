# -*- coding: utf-8 -*-
"""认证接口：登录、当前用户"""
import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models import User
from ..security import create_token, verify_password

router = APIRouter(prefix="/auth", tags=["认证"])


class LoginIn(BaseModel):
    username: str = Field(min_length=2, max_length=64)
    password: str = Field(min_length=4, max_length=128)


class UserOut(BaseModel):
    id: int
    username: str
    real_name: str
    roles: list[str]
    elder_id: int | None = None

    @classmethod
    def of(cls, u: User) -> "UserOut":
        return cls(id=u.id, username=u.username, real_name=u.real_name,
                   roles=[r.code for r in u.roles],
                   elder_id=u.elder.id if u.elder else None)


class LoginOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


@router.post("/login", response_model=LoginOut, summary="登录，返回 JWT")
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == body.username))
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "用户名或密码错误")
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "账号已停用")

    user.last_login_at = dt.datetime.now()
    db.commit()
    db.refresh(user)

    token = create_token(user.id, [r.code for r in user.roles])
    return LoginOut(access_token=token, user=UserOut.of(user))


@router.get("/me", response_model=UserOut, summary="当前登录用户")
def me(user: User = Depends(get_current_user)):
    return UserOut.of(user)
