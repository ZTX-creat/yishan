# -*- coding: utf-8 -*-
"""为「明天」生成一批选餐记录，让配餐端的份数/采购汇总有真实量级

真实流程是：老人提前一天选餐 → 截止后配餐汇总次日份数。
历史 21 天的数据用于训练协同过滤，这里补的是「明天的订单」。

用法：python scripts/gen_tomorrow_orders.py [--rate 0.85]
"""
import argparse
import datetime as dt
import os
import random
import sys

from sqlalchemy import delete, select

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.db import SessionLocal
from backend.models import (Dish, ElderlyProfile, Interaction, InteractionType,
                            MealOrder, MealType, Menu, MenuItem, MenuStatus,
                            OrderItem, OrderStatus, SourceType)
from backend.services.combos import caps_for
from backend.services.restrictions import check_dish, compile_for

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

COLD = {"zhang", "wang"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rate", type=float, default=0.85, help="参与选餐的老人比例")
    ap.add_argument("--seed", type=int, default=11)
    args = ap.parse_args()
    rnd = random.Random(args.seed)

    db = SessionLocal()
    d = dt.date.today() + dt.timedelta(days=1)

    # 清掉明天已有的订单与对应交互，避免重复
    old = db.scalars(select(MealOrder).where(MealOrder.menu_date == d)).all()
    if old:
        for o in old:
            db.execute(delete(OrderItem).where(OrderItem.order_id == o.id))
            db.execute(delete(MealOrder).where(MealOrder.id == o.id))
        db.commit()
        print("已清空明天原有订单 %d 条" % len(old))

    elders = [e for e in db.scalars(select(ElderlyProfile)).all()
              if (e.user and e.user.username not in COLD)]
    picked_elders = rnd.sample(elders, int(len(elders) * args.rate))

    n_order = n_item = 0
    for meal in (MealType.breakfast, MealType.lunch, MealType.dinner):
        menu = db.scalar(select(Menu).where(Menu.menu_date == d, Menu.meal_type == meal))
        if not menu:
            print("  跳过 %s：明天没有该餐菜单" % meal.value)
            continue
        items = [mi for mi in db.scalars(
            select(MenuItem).where(MenuItem.menu_id == menu.id)).all()
            if mi.removed_at is None]
        avail = [mi.dish for mi in items]

        for e in picked_elders:
            c = compile_for(db, e.id)
            ok = [x for x in avail if check_dish(c, x)[0]]
            if not ok:
                continue
            # 遵守组合约束（一餐荤≤1 等），否则会造出「两荤」的假数据
            caps = caps_for(meal.value)
            rnd.shuffle(ok)
            chosen, used = [], {}
            target = min(len(ok), rnd.choice([2, 3, 3, 4]))
            for dish in ok:
                cap = caps.get(dish.category)
                if cap is not None and used.get(dish.category, 0) >= cap:
                    continue
                used[dish.category] = used.get(dish.category, 0) + 1
                chosen.append(dish)
                if len(chosen) >= target:
                    break
            if not chosen:
                continue
            order = MealOrder(elder_id=e.id, menu_date=d, meal_type=meal,
                              status=OrderStatus.submitted,
                              submitted_at=dt.datetime.now(), source=SourceType.self_)
            db.add(order)
            db.flush()
            for dish in chosen:
                db.add(OrderItem(order_id=order.id, dish_id=dish.id))
                db.add(Interaction(user_id=e.user_id, dish_id=dish.id,
                                   type=InteractionType.order, weight=3.0,
                                   menu_date=d, meal_type=meal, ts=dt.datetime.now()))
                n_item += 1
            n_order += 1
    db.commit()

    total = db.scalar(select(__import__("sqlalchemy").func.count())
                      .select_from(OrderItem)
                      .join(MealOrder, MealOrder.id == OrderItem.order_id)
                      .where(MealOrder.menu_date == d))
    print("明天（%s）：订单 %d 条，菜品份数 %d 份" % (d.isoformat(), n_order, int(total or 0)))
    db.close()


if __name__ == "__main__":
    main()

