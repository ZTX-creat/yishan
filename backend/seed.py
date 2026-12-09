# -*- coding: utf-8 -*-
"""初始化种子数据：角色、字典、系统配置、演示账号、示例菜品。
幂等：已存在就跳过。"""
import datetime as dt

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import (Dish, DishAllergen, DishNutrition, DictItem, ElderlyProfile,
                     HealthProfile, Menu, MenuItem, MealType, MenuStatus, Role,
                     SysConfig, UserAllergen, UserRestriction, User, Severity,
                     RestrictionSource)
from .security import hash_password

DICT = [
    ("allergen", "gluten", "含麸质谷物", 1), ("allergen", "crustacean", "甲壳类", 2),
    ("allergen", "fish", "鱼类", 3), ("allergen", "egg", "蛋类", 4),
    ("allergen", "peanut", "花生", 5), ("allergen", "soybean", "大豆", 6),
    ("allergen", "milk", "乳及乳制品", 7), ("allergen", "nuts", "坚果", 8),
    ("restriction", "low_sodium", "低钠（限盐）", 1), ("restriction", "low_sugar", "低糖", 2),
    ("restriction", "low_fat", "低脂", 3), ("restriction", "low_purine", "低嘌呤", 4),
    ("restriction", "low_potassium", "低钾", 5), ("restriction", "low_protein", "低蛋白", 6),
    ("restriction", "high_protein", "高蛋白", 7), ("restriction", "diabetic", "糖尿病饮食", 8),
    ("restriction", "soft_texture", "软食", 9), ("restriction", "liquid", "流质", 10),
    ("disease", "hypertension", "高血压", 1), ("disease", "diabetes_t2", "2 型糖尿病", 2),
    ("disease", "hyperlipidemia", "高脂血症", 3), ("disease", "gout", "痛风", 4),
    ("disease", "ckd", "慢性肾病", 5), ("disease", "chd", "冠心病", 6),
    ("taste", "light", "清淡", 1), ("taste", "salty", "咸鲜", 2), ("taste", "sweet", "甜", 3),
    ("taste", "spicy", "辣", 4), ("taste", "soft", "软烂", 5),
    ("texture", "4", "糊状 IDDSI 4", 4), ("texture", "5", "细碎 IDDSI 5", 5),
    ("texture", "6", "软食 IDDSI 6", 6), ("texture", "7", "常规 IDDSI 7", 7),
    ("dish_category", "staple", "主食", 1), ("dish_category", "meat", "荤菜", 2),
    ("dish_category", "vegetable", "素菜", 3), ("dish_category", "soup", "汤羹", 4),
    ("dish_category", "porridge", "粥类", 5), ("dish_category", "dessert", "点心", 6),
]

CONFIG = [
    ("recall.n", 20, "召回候选数量"),
    ("rank.top_k", 3, "每餐展示推荐数"),
    ("weight.cf", 0.55, "协同过滤权重（满交互后）"),
    ("weight.content", 0.25, "内容相似权重"),
    ("weight.pop", 0.10, "热度权重"),
    ("weight.nutrition", 0.10, "营养达标权重"),
    ("coldstart.n0", 8, "冷启动过渡点"),
    ("explore.epsilon", 0.10, "探索流量比例"),
    ("purchase.loss_rate", 0.08, "食材损耗率"),
    ("decay.half_life_days", 30, "行为时间衰减半衰期"),
]

USERS = [
    ("admin", "admin123", "系统管理员", "admin"),
    ("nurse01", "nurse123", "赵护理", "nurse"),
    ("cater01", "cater123", "陈配餐", "caterer"),
    ("zhang", "123456", "张阿姨", "elder"),
    ("wang", "123456", "王伯伯", "elder"),
]

DISHES = [
    ("清蒸鲈鱼", "meat", 6, dict(energy_kcal=186, protein_g=24.5, fat_g=8.2, sodium_mg=380,
                              carb_g=1.2, sugar_g=0.4, potassium_mg=320, fiber_g=0.1,
                              purine_mg=110), ["fish"]),
    ("红烧肉", "meat", 7, dict(energy_kcal=472, protein_g=18.0, fat_g=40.5, sodium_mg=890,
                             carb_g=6.0, sugar_g=4.8, potassium_mg=210, fiber_g=0.2,
                             purine_mg=95), ["soybean"]),
    ("清炒时蔬", "vegetable", 5, dict(energy_kcal=88, protein_g=2.4, fat_g=5.6, sodium_mg=210,
                                   carb_g=6.8, sugar_g=2.1, potassium_mg=260, fiber_g=2.4,
                                   purine_mg=20), []),
    ("小米粥", "porridge", 4, dict(energy_kcal=98, protein_g=2.8, fat_g=1.1, sodium_mg=15,
                                 carb_g=19.5, sugar_g=0.3, potassium_mg=90, fiber_g=0.9,
                                 purine_mg=25), []),
    ("番茄蛋汤", "soup", 5, dict(energy_kcal=72, protein_g=5.1, fat_g=3.8, sodium_mg=320,
                               carb_g=4.2, sugar_g=2.6, potassium_mg=180, fiber_g=0.7,
                               purine_mg=30), ["egg"]),
    ("南瓜蒸蛋", "egg", 5, dict(energy_kcal=112, protein_g=7.6, fat_g=4.9, sodium_mg=180,
                              carb_g=9.1, sugar_g=3.4, potassium_mg=240, fiber_g=1.1,
                              purine_mg=28), ["egg"]),
]


def seed_all(db: Session) -> None:
    if db.scalar(select(func.count()).select_from(Role)) == 0:
        db.add_all([Role(code="elder", name="老年用户"),
                    Role(code="nurse", name="护理人员"),
                    Role(code="caterer", name="配餐人员"),
                    Role(code="admin", name="管理员")])
        db.flush()

    if db.scalar(select(func.count()).select_from(DictItem)) == 0:
        db.add_all([DictItem(dict_type=t, code=c, name=n, sort_no=s) for t, c, n, s in DICT])

    if db.scalar(select(func.count()).select_from(SysConfig)) == 0:
        db.add_all([SysConfig(config_key=k, config_value=v, description=d) for k, v, d in CONFIG])

    if db.scalar(select(func.count()).select_from(User)) == 0:
        roles = {r.code: r for r in db.scalars(select(Role))}
        for username, pwd, real_name, role in USERS:
            u = User(username=username, password_hash=hash_password(pwd), real_name=real_name)
            u.roles = [roles[role]]
            db.add(u)
        db.flush()

        zhang = db.scalar(select(User).where(User.username == "zhang"))
        wang = db.scalar(select(User).where(User.username == "wang"))
        e1 = ElderlyProfile(user_id=zhang.id, bed_no="302", room_no="302", floor_no=3,
                            care_level=2, gender="F", check_in_date=dt.date(2024, 5, 6))
        e2 = ElderlyProfile(user_id=wang.id, bed_no="305", room_no="305", floor_no=3,
                            care_level=3, gender="M", check_in_date=dt.date(2025, 11, 20))
        db.add_all([e1, e2])
        db.flush()

        db.add_all([
            HealthProfile(elder_id=e1.id, height_cm=158, weight_kg=52, chewing_level=2,
                          swallow_risk=False, appetite_level=2,
                          target_energy_kcal=1500, target_protein_g=55, target_sodium_mg=1500),
            HealthProfile(elder_id=e2.id, height_cm=170, weight_kg=64, chewing_level=1,
                          swallow_risk=True, appetite_level=1,
                          target_energy_kcal=1700, target_protein_g=60, target_sodium_mg=2000),
        ])
        nurse = db.scalar(select(User).where(User.username == "nurse01"))
        db.add_all([
            UserAllergen(elder_id=e1.id, allergen_code="fish", severity=Severity.must, confirmed_by=nurse.id),
            UserRestriction(elder_id=e1.id, restriction_code="low_sodium", source=RestrictionSource.doctor_order,
                            severity=Severity.must, confirmed_by=nurse.id,
                            expire_at=dt.datetime(2027, 6, 30), note="医嘱：每日食盐不超过 5g"),
            UserRestriction(elder_id=e1.id, restriction_code="diabetic", source=RestrictionSource.dietitian,
                            severity=Severity.must, confirmed_by=nurse.id,
                            expire_at=dt.datetime(2027, 3, 1)),
            UserRestriction(elder_id=e2.id, restriction_code="soft_texture", source=RestrictionSource.nurse_assessed,
                            severity=Severity.must, confirmed_by=nurse.id,
                            expire_at=dt.datetime(2027, 12, 31), note="吞咽功能评估 3 级，需软食"),
        ])

    if db.scalar(select(func.count()).select_from(Dish)) == 0:
        for name, cat, tex, nut, allerg in DISHES:
            d = Dish(name=name, category=cat, texture_level=tex, unit_price=12.0, allergen_checked=True)
            d.nutrition = DishNutrition(serving_size_g=200, data_source="calc",
                                        is_estimated=True, **nut)
            d.allergens = [DishAllergen(allergen_code=a) for a in allerg]
            db.add(d)
        db.flush()

        tomorrow = dt.date.today() + dt.timedelta(days=1)
        deadline = dt.datetime.combine(dt.date.today(), dt.time(20, 0))
        for meal in (MealType.breakfast, MealType.lunch, MealType.dinner):
            m = Menu(menu_date=tomorrow, meal_type=meal, status=MenuStatus.published,
                     deadline_at=deadline, published_at=dt.datetime.now())
            db.add(m)
            db.flush()
            picks = {MealType.breakfast: ["小米粥", "南瓜蒸蛋"],
                     MealType.lunch: ["清蒸鲈鱼", "清炒时蔬", "番茄蛋汤"],
                     MealType.dinner: ["小米粥", "清炒时蔬"]}[meal]
            for i, name in enumerate(picks):
                dish = db.scalar(select(Dish).where(Dish.name == name))
                db.add(MenuItem(menu_id=m.id, dish_id=dish.id, capacity=50, remain=50, sort_no=i))

    db.commit()

