# -*- coding: utf-8 -*-
"""演示前重置：把未来几天的菜单改回可推荐、可提交状态

为什么要这个：菜单截止时间设的是「前一天 20:00」。
晚上 8 点之后演示，明天的菜单就已经截止了，老人端会拒绝提交（这是正确行为）。
本脚本把未来 N 天的截止时间顺延到「现在 + hours」，让演示随时可做。

用法：python scripts/demo_reset.py [--days 3] [--hours 12]
"""
import argparse
import datetime as dt
import os
import sys

from sqlalchemy import select

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.db import SessionLocal
from backend.models import Menu, MenuStatus

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=3)
    ap.add_argument("--hours", type=int, default=12)
    args = ap.parse_args()

    db = SessionLocal()
    deadline = dt.datetime.now() + dt.timedelta(hours=args.hours)
    n = 0
    for delta in range(1, args.days + 1):
        d = dt.date.today() + dt.timedelta(days=delta)
        for m in db.scalars(select(Menu).where(Menu.menu_date == d)).all():
            m.status = MenuStatus.published
            m.deadline_at = deadline
            m.locked_at = None
            n += 1
    db.commit()
    print("已重置 %d 份菜单：状态=published，截止时间顺延到 %s"
          % (n, deadline.strftime("%m-%d %H:%M")))
    db.close()


if __name__ == "__main__":
    main()
