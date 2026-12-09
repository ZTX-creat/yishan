# -*- coding: utf-8 -*-
"""数据库引擎与会话。"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from .config import DATABASE_URL

# SQLite 需要 check_same_thread=False 才能在多线程（FastAPI 线程池）里用
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def get_db():
    """FastAPI 依赖：每请求一个会话"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
