# -*- coding: utf-8 -*-
"""补齐未来两天的菜单（把 24 道菜按餐次分好），并重置为可推荐状态

用途：演示/测试时让「明日午餐」有足够候选，才能看出个性化差异。
      seed.py 只放了 3 道菜做冒烟用。

用法：python scripts/fill_future_menus.py [--days 2]
"""
import argparse
import datetime as dt
import os
import sys

from sqlalchemy import func, select

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.db import SessionLocal
from backend.models import Dish, Menu, MenuItem, MealType, MenuStatus

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

POOL = {
    MealType.breakfast: ("porridge", "staple", "egg", "vegetable"),
    MealType.lunch: ("staple", "meat", "vegetable", "soup", "egg"),
    MealType.dinner: ("staple", "vegetable", "soup", "porridge", "meat"),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=2)
    ap.add_argument("--capacity", type=int, default=200)
    args = ap.parse_args()

    db = SessionLocal()
    dishes = db.scalars(select(Dish).where(Dish.status == "active")).all()
    print("菜品库：%d 道" % len(dishes))

    for delta in range(1, args.days + 1):
        d = dt.date.today() + dt.timedelta(days=delta)
        deadline = dt.datetime.combine(dt.date.today(), dt.time(20, 0)) + dt.timedelta(days=delta - 1)
        for meal, cats in POOL.items():
            menu = db.scalar(select(Menu).where(Menu.menu_date == d, Menu.meal_type == meal))
            if menu is None:
                menu = Menu(menu_date=d, meal_type=meal, status=MenuStatus.published,
                            deadline_at=deadline, published_at=dt.datetime.now())
                db.add(menu)
                db.flush()
            else:
                menu.status = MenuStatus.published
                menu.deadline_at = deadline
                menu.locked_at = None

            have = {mi.dish_id for mi in
                    db.scalars(select(MenuItem).where(MenuItem.menu_id == menu.id)).all()}
            pool = [x for x in dishes if x.category in cats]
            added = 0
            for k, dish in enumerate(pool):
                if dish.id in have:
                    continue
                db.add(MenuItem(menu_id=menu.id, dish_id=dish.id,
                                capacity=args.capacity, remain=args.capacity, sort_no=k))
                added += 1
            db.flush()
            n = db.scalar(select(func.count()).select_from(MenuItem)
                          .where(MenuItem.menu_id == menu.id))
            print("  %s %-9s 补 %2d 道 → 共 %2d 道，状态=%s，截止 %s"
                  % (d, meal.value, added, n, menu.status.value,
                     deadline.strftime("%m-%d %H:%M")))
    db.commit()
    db.close()
    print("完成")


if __name__ == "__main__":
    main()

