# -*- coding: utf-8 -*-
"""生成机构侧演示数据：扩充菜品库、批量老人、21 天真实形态的选餐记录

目的：让协同过滤在「机构自己的菜品目录」上有数据可学。
     Food.com 上的模型用的是 recipe_id，和系统的 dish.id 是两套 ID，
     不能直接搬过来给老人推荐（这一点必须写进论文）。

用法：python scripts/gen_institution_data.py --elders 120 --days 21 --reset
"""
import argparse
import datetime as dt
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import delete, func, select

from backend.db import SessionLocal
from backend.models import (Base, Dish, DishAllergen, DishNutrition, ElderlyProfile,
                            HealthProfile, Interaction, InteractionType, MealOrder,
                            MealType, Menu, MenuItem, MenuStatus, OrderItem, OrderStatus,
                            SourceType, User, UserAllergen, UserRestriction,
                            RestrictionSource, Severity)
from backend.security import hash_password
from backend.services.restrictions import check_dish, compile_for

# 24 道菜：(名称, 类别, 质地, 能量, 蛋白, 脂肪, 碳水, 糖, 钠, 过敏原)
DISHES = [
    ("清蒸鲈鱼", "meat", 6, 186, 24.5, 8.2, 1.2, 0.4, 380, ["fish"]),
    ("红烧肉", "meat", 7, 472, 18.0, 40.5, 6.0, 4.8, 890, ["soybean"]),
    ("白切鸡", "meat", 6, 220, 26.0, 11.5, 0.5, 0.2, 420, []),
    ("香菇滑鸡", "meat", 6, 198, 22.4, 9.1, 4.2, 1.6, 510, ["soybean"]),
    ("番茄炒蛋", "egg", 6, 132, 8.2, 9.0, 5.1, 3.2, 340, ["egg"]),
    ("南瓜蒸蛋", "egg", 5, 112, 7.6, 4.9, 9.1, 3.4, 180, ["egg"]),
    ("清炒时蔬", "vegetable", 5, 88, 2.4, 5.6, 6.8, 2.1, 210, []),
    ("蒜蓉西兰花", "vegetable", 5, 96, 3.8, 5.2, 7.4, 1.8, 240, []),
    ("上汤娃娃菜", "vegetable", 5, 78, 2.1, 4.8, 5.9, 1.5, 190, []),
    ("冬瓜烧豆腐", "bean", 6, 118, 8.9, 6.2, 6.1, 1.2, 260, ["soybean"]),
    ("肉末茄子", "vegetable", 6, 165, 4.2, 12.0, 9.8, 4.1, 460, ["soybean"]),
    ("清蒸南瓜", "vegetable", 5, 62, 1.1, 0.3, 14.2, 6.8, 8, []),
    ("番茄蛋汤", "soup", 5, 72, 5.1, 3.8, 4.2, 2.6, 320, ["egg"]),
    ("紫菜蛋花汤", "soup", 5, 48, 3.9, 2.1, 2.8, 0.9, 390, ["egg"]),
    ("冬瓜排骨汤", "soup", 6, 152, 11.8, 9.4, 3.1, 0.8, 480, []),
    ("玉米排骨汤", "soup", 6, 178, 12.6, 10.8, 8.4, 2.1, 450, []),
    ("小米粥", "porridge", 4, 98, 2.8, 1.1, 19.5, 0.3, 15, []),
    ("白米粥", "porridge", 4, 92, 2.1, 0.4, 20.1, 0.2, 10, []),
    ("瘦肉粥", "porridge", 4, 128, 8.4, 3.2, 15.8, 0.4, 180, []),
    ("南瓜粥", "porridge", 4, 106, 2.2, 0.6, 22.4, 5.1, 12, []),
    ("软米饭", "staple", 5, 174, 4.0, 0.5, 38.2, 0.2, 4, []),
    ("馒头", "staple", 5, 210, 6.2, 1.4, 43.1, 1.8, 180, ["gluten"]),
    ("全麦面条", "staple", 6, 226, 8.1, 1.8, 44.6, 2.4, 210, ["gluten"]),
    ("蒸红薯", "staple", 5, 118, 1.6, 0.2, 27.4, 9.1, 28, []),
]
CATS = ["staple", "meat", "vegetable", "soup", "porridge", "egg", "bean"]
SURNAMES = "张王李赵刘陈杨黄周吴徐孙马朱胡郭何高林罗郑".replace("", " ").split()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--elders", type=int, default=120)
    ap.add_argument("--days", type=int, default=21)
    ap.add_argument("--reset", action="store_true", help="先清空演示数据")
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    rnd = random.Random(args.seed)

    Base.metadata.create_all(bind=None) if False else None
    db = SessionLocal()

    if args.reset:
        for m in [OrderItem, MealOrder, Interaction]:
            db.execute(delete(m))
        db.commit()
        print("已清空订单与交互（菜单保留）")

    # ---------------- 菜品 ----------------
    existing = {d.name for d in db.scalars(select(Dish)).all()}
    added = 0
    for name, cat, tex, kcal, pro, fat, carb, sugar, sodium, allerg in DISHES:
        if name in existing:
            continue
        d = Dish(name=name, category=cat, texture_level=tex, unit_price=rnd.choice([8, 10, 12, 15]),
                        allergen_checked=True)
        d.nutrition = DishNutrition(serving_size_g=200, energy_kcal=kcal, protein_g=pro,
                                    fat_g=fat, carb_g=carb, sugar_g=sugar, sodium_mg=sodium,
                                    data_source="calc", is_estimated=True)
        d.allergens = [DishAllergen(allergen_code=a) for a in allerg]
        db.add(d)
        added += 1
    db.commit()
    dishes = db.scalars(select(Dish).where(Dish.status == "active")).all()
    dish_ids = [d.id for d in dishes]
    print("菜品：新增 %d，合计 %d" % (added, len(dishes)))

    # ---------------- 老人 ----------------
    have = db.scalar(select(func.count()).select_from(ElderlyProfile))
    nurse = db.scalar(select(User).where(User.username == "nurse01"))
    role_elder = None
    from backend.models import Role
    role_elder = db.scalar(select(Role).where(Role.code == "elder"))

    need = max(0, args.elders - have)
    created = 0
    used_beds = {b for (b,) in db.execute(select(ElderlyProfile.bed_no)).all() if b}

    def next_bed(floor):
        """按楼层递增分配，保证床号唯一（原来随机分配会出现两个 201 床）"""
        seq = 0
        while True:
            seq += 1
            cand = "%d%02d" % (floor, seq)
            if cand not in used_beds:
                used_beds.add(cand)
                return cand
    for i in range(need):
        name = "%s%s" % (rnd.choice(SURNAMES), rnd.choice(["阿姨", "伯伯", "奶奶", "爷爷", "叔", "姨"]))
        u = User(username="elder%03d" % (have + i + 1), password_hash=hash_password("123456"),
                 real_name=name)
        u.roles = [role_elder]
        db.add(u)
        db.flush()
        fl = rnd.randint(2, 5)
        bed = next_bed(fl)
        e = ElderlyProfile(user_id=u.id, bed_no=bed, room_no=bed, floor_no=fl,
                           care_level=rnd.randint(1, 4),
                           gender=rnd.choice("MF"), check_in_date=dt.date(2023, 1, 1) + dt.timedelta(days=rnd.randint(0, 900)))
        db.add(e)
        db.flush()
        db.add(HealthProfile(elder_id=e.id, height_cm=rnd.randint(150, 178),
                             weight_kg=rnd.randint(45, 78), chewing_level=rnd.randint(1, 4),
                             swallow_risk=rnd.random() < 0.25, appetite_level=rnd.randint(1, 3),
                             target_energy_kcal=rnd.choice([1400, 1500, 1600, 1700]),
                             target_protein_g=rnd.choice([50, 55, 60]),
                             target_sodium_mg=rnd.choice([1500, 2000])))
        # 随机慢病与限制
        if rnd.random() < 0.45:
            db.add(UserRestriction(elder_id=e.id, restriction_code="low_sodium",
                                   source=RestrictionSource.doctor_order, severity=Severity.must,
                                   confirmed_by=nurse.id, expire_at=dt.datetime(2027, 12, 31),
                                   note="医嘱：每日食盐 <5g"))
        if rnd.random() < 0.30:
            db.add(UserRestriction(elder_id=e.id, restriction_code="diabetic",
                                   source=RestrictionSource.dietitian, severity=Severity.must,
                                   confirmed_by=nurse.id, expire_at=dt.datetime(2027, 6, 30)))
        if rnd.random() < 0.18:
            db.add(UserRestriction(elder_id=e.id, restriction_code="soft_texture",
                                   source=RestrictionSource.nurse_assessed, severity=Severity.must,
                                   confirmed_by=nurse.id, expire_at=dt.datetime(2027, 12, 31)))
        for code, p in [("fish", 0.12), ("egg", 0.08), ("soybean", 0.10), ("gluten", 0.05)]:
            if rnd.random() < p:
                db.add(UserAllergen(elder_id=e.id, allergen_code=code, severity=Severity.must,
                                    confirmed_by=nurse.id))
        created += 1
    db.commit()
    print("老人：新增 %d，合计 %d" % (created, db.scalar(select(func.count()).select_from(ElderlyProfile))))

    # ---------------- 菜单 + 订单 ----------------
    elders = db.scalars(select(ElderlyProfile)).all()
    COLD_USERNAMES = {"zhang", "wang"}          # 这两个保持零历史，用于演示冷启动
    by_cat = {}
    for d in dishes:
        by_cat.setdefault(d.category, []).append(d)

    # 每个老人的潜在偏好（协同过滤就是从这里学）
    prefs = {e.id: {c: rnd.gammavariate(2.0, 1.0) for c in CATS} for e in elders}
    start = dt.date.today() - dt.timedelta(days=args.days)
    n_orders = 0
    n_items = 0

    for day in range(args.days):
        menu_date = start + dt.timedelta(days=day)
        deadline = dt.datetime.combine(menu_date - dt.timedelta(days=1), dt.time(20, 0))
        for meal in (MealType.breakfast, MealType.lunch, MealType.dinner):
            menu = db.scalar(select(Menu).where(Menu.menu_date == menu_date, Menu.meal_type == meal))
            if not menu:
                menu = Menu(menu_date=menu_date, meal_type=meal, status=MenuStatus.locked,
                            deadline_at=deadline, published_at=deadline - dt.timedelta(hours=2),
                            locked_at=deadline)
                db.add(menu)
                db.flush()
                pool = [d for d in dishes
                        if (meal == MealType.breakfast and d.category in ("porridge", "staple", "egg", "vegetable"))
                        or (meal == MealType.lunch and d.category in ("staple", "meat", "vegetable", "soup", "egg"))
                        or (meal == MealType.dinner and d.category in ("staple", "vegetable", "soup", "porridge", "meat"))]
                for k, d in enumerate(pool[:14]):
                    db.add(MenuItem(menu_id=menu.id, dish_id=d.id, capacity=200, remain=150, sort_no=k))
                db.flush()

            items = db.scalars(select(MenuItem).where(MenuItem.menu_id == menu.id)).all()
            avail = [it.dish for it in items]

            for e in elders:
                if e.user.username in COLD_USERNAMES:
                    continue
                c = compile_for(db, e.id)
                ok = [d for d in avail if check_dish(c, d)[0]]
                if not ok:
                    continue
                w = [prefs[e.id][d.category] * (1.0 + 0.2 * rnd.random()) for d in ok]
                k = min(len(ok), rnd.choice([2, 2, 3]))
                picked = set()
                for _ in range(k):
                    tot = sum(w)
                    if tot <= 0:
                        break
                    r = rnd.random() * tot
                    acc = 0
                    for d, wi in zip(ok, w):
                        acc += wi
                        if acc >= r:
                            picked.add(d)
                            break
                    if d in picked:
                        w[ok.index(d)] = 0
                if not picked:
                    continue
                picked = list(picked)[:3]
                order = MealOrder(elder_id=e.id, menu_date=menu_date, meal_type=meal,
                                  status=OrderStatus.locked, submitted_at=deadline - dt.timedelta(hours=3),
                                  locked_at=deadline, source=SourceType.self_)
                db.add(order)
                db.flush()
                for d in picked:
                    db.add(OrderItem(order_id=order.id, dish_id=d.id))
                    db.add(Interaction(user_id=e.user_id, dish_id=d.id,
                                       type=InteractionType.order, weight=3.0,
                                       menu_date=menu_date, meal_type=meal,
                                       ts=dt.datetime.combine(menu_date - dt.timedelta(days=1), dt.time(18, 0))))
                    n_items += 1
                n_orders += 1
            if day % 7 == 6:
                db.commit()
                print("  第 %d 天，累计订单 %d" % (day + 1, n_orders), flush=True)
    db.commit()

    print("\n完成：%d 天 × 3 餐，订单 %d 条，交互 %d 条"
          % (args.days, n_orders, n_items))
    print("平均每个老人 %d 次选餐" % (n_items // max(1, len(elders))))
    db.close()


if __name__ == "__main__":
    main()





