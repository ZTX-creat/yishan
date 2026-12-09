# -*- coding: utf-8 -*-
"""颐膳 YiShan API 入口
启动（在 yishan 目录下）：
    python -m uvicorn backend.main:app --reload --port 8000
"""
import datetime as dt
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select

from .config import API_PORT, DATABASE_URL, PROJECT_DIR
from .db import SessionLocal, engine
from .migrate import ensure_schema
from .models import Base, Dish, ElderlyProfile, Menu, User
from .routers import (adjustments, admin, auth, dicts, dishes, elders, menus, nurse,
                      orders, recommend, summary)
from .seed import seed_all


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    changed = ensure_schema()
    if changed:
        print("[migrate] 已补字段: %s" % ", ".join(changed))
    with SessionLocal() as db:
        seed_all(db)
    yield


app = FastAPI(title="颐膳 YiShan API", version="0.1.0",
              description="智慧康养个性化膳食推荐系统 · 后端", lifespan=lifespan)

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"],
                   allow_headers=["*"], allow_credentials=False)

app.include_router(auth.router)
app.include_router(elders.router)
app.include_router(dishes.router)
app.include_router(menus.router)
app.include_router(recommend.router)
app.include_router(orders.router)
app.include_router(summary.router)
app.include_router(adjustments.router)
app.include_router(admin.router)
app.include_router(dicts.router)
app.include_router(nurse.router)

# 老人端 H5（纯静态，无需构建）
WEB_DIR = PROJECT_DIR / "web"
if WEB_DIR.exists():
    app.mount("/app", StaticFiles(directory=str(WEB_DIR), html=True), name="web")


@app.get("/", include_in_schema=False)
def index():
    return RedirectResponse("/app/")


@app.get("/health", tags=["系统"], summary="健康检查")
def health():
    with SessionLocal() as db:
        return {
            "ok": True,
            "service": "yishan-api",
            "version": app.version,
            "database": DATABASE_URL.split("///")[-1],
            "counts": {
                "users": db.scalar(select(func.count()).select_from(User)),
                "elders": db.scalar(select(func.count()).select_from(ElderlyProfile)),
                "dishes": db.scalar(select(func.count()).select_from(Dish)),
                "menus": db.scalar(select(func.count()).select_from(Menu)),
            },
            "server_time": dt.datetime.now().isoformat(timespec="seconds"),
        }


@app.get("/api", tags=["系统"], include_in_schema=False)
def api_info():
    return {"service": "颐膳 YiShan", "docs": "/docs", "health": "/health", "web": "/app/"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="127.0.0.1", port=API_PORT, reload=False)






