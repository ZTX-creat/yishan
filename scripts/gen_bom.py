# -*- coding: utf-8 -*-
"""生成食材库与菜品 BOM（配方）

没有 BOM 就没法把「份数」展开成「买多少斤菜」，这是配餐端汇总的前提。

用法：python scripts/gen_bom.py [--reset]
"""
import argparse
import os
import sys

from sqlalchemy import delete, func, select

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.db import SessionLocal, engine
from backend.models import Base, Dish, DishIngredient, Ingredient

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# 食材：(code, 名称, 类别, 计量单位)
INGREDIENTS = [
    ("rice", "大米", "谷薯", "kg"), ("millet", "小米", "谷薯", "kg"),
    ("flour", "面粉", "谷薯", "kg"), ("noodle", "面条", "谷薯", "kg"),
    ("sweet_potato", "红薯", "谷薯", "kg"), ("corn", "玉米", "谷薯", "kg"),
    ("pumpkin", "南瓜", "蔬菜", "kg"), ("broccoli", "西兰花", "蔬菜", "kg"),
    ("cabbage", "娃娃菜", "蔬菜", "kg"), ("greens", "青菜", "蔬菜", "kg"),
    ("eggplant", "茄子", "蔬菜", "kg"), ("tomato", "番茄", "蔬菜", "kg"),
    ("wintermelon", "冬瓜", "蔬菜", "kg"), ("carrot", "胡萝卜", "蔬菜", "kg"),
    ("mushroom", "香菇", "蔬菜", "kg"), ("seaweed", "紫菜", "蔬菜", "kg"),
    ("pork", "猪肉", "肉类", "kg"), ("pork_rib", "排骨", "肉类", "kg"),
    ("chicken", "鸡肉", "肉类", "kg"), ("beef", "牛肉", "肉类", "kg"),
    ("fish_bass", "鲈鱼", "水产", "kg"), ("tofu", "豆腐", "豆制品", "kg"),
    ("egg", "鸡蛋", "蛋类", "个"),
    ("garlic", "大蒜", "调味", "kg"), ("ginger", "生姜", "调味", "kg"),
    ("scallion", "小葱", "调味", "kg"), ("soy_sauce", "生抽", "调味", "L"),
    ("salt", "食盐", "调味", "kg"), ("oil", "食用油", "调味", "L"),
    ("sugar", "白糖", "调味", "kg"), ("starch", "淀粉", "调味", "kg"),
    ("pepper", "胡椒粉", "调味", "kg"),
]

# 菜品 → [(食材 code, 每份克数, 是否主料)]
RECIPES = {
    "清蒸鲈鱼": [("fish_bass", 180, True), ("ginger", 5, False), ("scallion", 5, False), ("soy_sauce", 10, False)],
    "红烧肉": [("pork", 120, True), ("soy_sauce", 15, False), ("sugar", 8, False), ("ginger", 3, False)],
    "白切鸡": [("chicken", 150, True), ("ginger", 6, False), ("scallion", 6, False), ("salt", 2, False)],
    "香菇滑鸡": [("chicken", 100, True), ("mushroom", 40, True), ("soy_sauce", 10, False), ("starch", 5, False)],
    "番茄炒蛋": [("tomato", 120, True), ("egg", 1.2, True), ("oil", 8, False), ("salt", 2, False)],
    "南瓜蒸蛋": [("pumpkin", 100, True), ("egg", 1.2, True), ("salt", 1, False)],
    "清炒时蔬": [("greens", 150, True), ("garlic", 4, False), ("oil", 6, False), ("salt", 2, False)],
    "蒜蓉西兰花": [("broccoli", 150, True), ("garlic", 6, False), ("oil", 6, False), ("salt", 2, False)],
    "上汤娃娃菜": [("cabbage", 150, True), ("chicken", 20, False), ("salt", 2, False)],
    "冬瓜烧豆腐": [("wintermelon", 120, True), ("tofu", 80, True), ("soy_sauce", 8, False), ("oil", 5, False)],
    "肉末茄子": [("eggplant", 140, True), ("pork", 40, False), ("soy_sauce", 8, False), ("oil", 8, False)],
    "清蒸南瓜": [("pumpkin", 180, True)],
    "番茄蛋汤": [("tomato", 60, True), ("egg", 0.6, True), ("salt", 1.5, False), ("oil", 3, False)],
    "紫菜蛋花汤": [("seaweed", 3, True), ("egg", 0.6, True), ("salt", 1.5, False)],
    "冬瓜排骨汤": [("wintermelon", 100, True), ("pork_rib", 60, True), ("salt", 2, False)],
    "玉米排骨汤": [("corn", 100, True), ("pork_rib", 60, True), ("salt", 2, False)],
    "小米粥": [("millet", 35, True)],
    "白米粥": [("rice", 35, True)],
    "瘦肉粥": [("rice", 35, True), ("pork", 25, True)],
    "南瓜粥": [("rice", 30, True), ("pumpkin", 40, True)],
    "软米饭": [("rice", 80, True)],
    "馒头": [("flour", 80, True)],
    "全麦面条": [("noodle", 90, True)],
    "蒸红薯": [("sweet_potato", 150, True)],
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true")
    args = ap.parse_args()

    Base.metadata.create_all(bind=engine)   # 新表（食材/BOM）先建出来
    db = SessionLocal()
    if args.reset:
        db.execute(delete(DishIngredient))
        db.execute(delete(Ingredient))
        db.commit()
        print("已清空食材与配方")

    if db.scalar(select(func.count()).select_from(Ingredient)) == 0:
        for code, name, cat, unit in INGREDIENTS:
            db.add(Ingredient(code=code, name=name, category=cat, unit=unit,
                              data_source="manual"))
        db.commit()
        print("食材：新增 %d 项" % len(INGREDIENTS))

    ing = {i.code: i for i in db.scalars(select(Ingredient)).all()}
    dishes = {d.name: d for d in db.scalars(select(Dish)).all()}

    added, missing = 0, []
    for dname, items in RECIPES.items():
        d = dishes.get(dname)
        if d is None:
            missing.append(dname)
            continue
        have = {r.ingredient_id for r in
                db.scalars(select(DishIngredient).where(DishIngredient.dish_id == d.id)).all()}
        for k, (code, grams, is_main) in enumerate(items):
            it = ing.get(code)
            if it is None or it.id in have:
                continue
            db.add(DishIngredient(dish_id=d.id, ingredient_id=it.id,
                                  amount_g=grams, is_main=is_main, sort_no=k))
            added += 1
    db.commit()

    print("配方：新增 %d 条" % added)
    if missing:
        print("以下菜品库里没有，跳过：%s" % "、".join(missing))

    n_dish = db.scalar(select(func.count(func.distinct(DishIngredient.dish_id))))
    n_row = db.scalar(select(func.count()).select_from(DishIngredient))
    print("覆盖：%d 道菜 / %d 条配方" % (n_dish, n_row))

    print("\n示例：清蒸鲈鱼")
    d = dishes.get("清蒸鲈鱼")
    if d:
        for r in db.scalars(select(DishIngredient).where(DishIngredient.dish_id == d.id)).all():
            i = db.get(Ingredient, r.ingredient_id)
            print("  %-6s %6.1f %s%s" % (i.name, float(r.amount_g), "个" if i.unit == "个" else "g", "  (主料)" if r.is_main else ""))
    db.close()


if __name__ == "__main__":
    main()


