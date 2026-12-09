# -*- coding: utf-8 -*-
"""生成与 Food.com 完全同格式的模拟数据，用于在真实数据到位前跑通整条管道。
   输出：RAW_recipes.csv / RAW_interactions.csv（列名、列表字符串、营养 %DV 格式均一致）

用法：
    python scripts/make_mock_data.py --out-dir data/mock --users 2000 --recipes 600
"""
import argparse
import os
import sys

import numpy as np
import pandas as pd

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# 每类的菜名模板 / 标签 / 主料（保证导入脚本的关键词映射能命中）
POOLS = {
    "staple": (["{a} Fried Rice", "{a} Noodle Soup", "Steamed {a} Bread", "{a} Pasta"],
               ["rice", "noodle", "main-dish"],
               ["rice", "noodle", "flour"]),
    "meat": (["Grilled {a} Breast", "Braised {a}", "{a} Stew", "Roast {a}"],
             ["meat", "main-dish"],
             ["chicken", "beef", "pork", "fish"]),
    "vegetable": (["Sauteed {a}", "{a} Salad", "Steamed {a} Greens"],
                  ["vegetable", "side-dish"],
                  ["broccoli", "spinach", "cabbage", "carrot"]),
    "soup": (["{a} Soup", "Cream of {a} Soup", "{a} Broth"],
             ["soup", "comfort-food"],
             ["broth", "onion", "celery"]),
    "porridge": (["{a} Porridge", "Oatmeal with {a}", "{a} Congee"],
                 ["porridge", "breakfast"],
                 ["oats", "rice", "millet"]),
    "dessert": (["{a} Cake", "{a} Cookies", "{a} Pudding"],
                ["dessert", "sweet"],
                ["flour", "sugar", "butter"]),
    "drink": (["{a} Smoothie", "Iced {a} Tea", "{a} Juice"],
              ["beverage", "drink"],
              ["milk", "juice", "tea"]),
    "egg": (["{a} Omelet", "Scrambled {a}", "{a} Frittata"],
            ["egg", "breakfast"],
            ["egg", "cheese"]),
    "bean": (["{a} Tofu Bowl", "Lentil {a}", "{a} Bean Stew"],
             ["bean", "vegetarian"],
             ["tofu", "lentil", "bean"]),
    "fruit": (["{a} Fruit Salad", "Baked {a}", "{a} Compote"],
              ["fruit", "dessert"],
              ["apple", "banana", "berry"]),
    "dairy": (["{a} Yogurt Cup", "{a} Cheese Plate", "{a} Milk Pudding"],
              ["dairy", "snack"],
              ["yogurt", "cheese", "milk"]),
    "other": (["{a} Special", "Grandma {a}", "{a} Surprise"],
              ["misc"],
              ["seasoning", "sauce"]),
}
ADJ = ["Lemon", "Garlic", "Honey", "Spicy", "Ginger", "Savory", "Sweet", "Rustic",
       "Tender", "Crispy", "Mild", "Herb", "Smoky", "Fresh", "Warm"]
CATS = list(POOLS.keys())
CAT_P = np.array([0.14, 0.16, 0.14, 0.10, 0.05, 0.11, 0.05,
                  0.04, 0.04, 0.03, 0.02, 0.12])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default="data/mock")
    ap.add_argument("--users", type=int, default=2000)
    ap.add_argument("--recipes", type=int, default=600)
    ap.add_argument("--avg-interactions", type=float, default=20.0)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    rng = np.random.default_rng(args.seed)

    # ---------------- 菜谱 ----------------
    rows = []
    for rid in range(1, args.recipes + 1):
        cat = CATS[rng.choice(len(CATS), p=CAT_P / CAT_P.sum())]
        tpl, tags, ings = POOLS[cat]
        name = rng.choice(tpl).format(a=rng.choice(ADJ))
        n_ing = int(rng.integers(3, 12))
        ing = list(rng.choice(ings, size=min(len(ings), n_ing), replace=True))
        ing += list(rng.choice(["salt", "oil", "pepper", "water"], size=max(0, n_ing - len(ing))))
        # nutrition：calories + 6 个 %DV（模拟 Food.com 的格式与量级）
        cal = int(rng.integers(80, 700))
        pdv = [int(np.clip(rng.normal(18, 12), 0, 90)) for _ in range(6)]
        rows.append({
            "id": rid,
            "name": name,
            "minutes": int(rng.integers(5, 180)),
            "contributor_id": int(rng.integers(1, 5000)),
            "submitted": str(pd.Timestamp("2010-01-01") + pd.Timedelta(days=int(rng.integers(0, 3000))))[:10],
            "tags": str(tags + ["60-minutes-or-less"]),
            "nutrition": "[%d, %d, %d, %d, %d, %d, %d]" % (cal, *pdv),
            "n_steps": int(rng.integers(2, 15)),
            "steps": str(["mix", "cook", "serve"]),
            "description": "Mock recipe for pipeline testing.",
            "ingredients": str(ing),
            "n_ingredients": len(ing),
            "_cat": cat,
        })
    recipes = pd.DataFrame(rows)

    # ---------------- 用户口味 & 交互 ----------------
    # 每个用户对 12 类有一个偏好分布；被点概率 ∝ 偏好^2，评分 ∝ 偏好 + 噪声
    item_cat = recipes["_cat"].values
    item_ids = recipes["id"].values
    cat_index = {c: i for i, c in enumerate(CATS)}

    inter = []
    start = pd.Timestamp("2018-01-01")
    for uid in range(1, args.users + 1):
        pref = rng.dirichlet(np.full(len(CATS), 0.6))
        n = max(3, int(rng.poisson(args.avg_interactions)))
        p_item = pref[[cat_index[c] for c in item_cat]]
        p_item = p_item ** 2
        p_item = p_item / p_item.sum()
        picked = rng.choice(item_ids, size=min(n, len(item_ids)), replace=False, p=p_item)
        offset = int(rng.integers(0, 900))
        pref_max = max(float(pref.max()), 1e-9)
        for j, rid in enumerate(picked):
            c = item_cat[np.where(item_ids == rid)[0][0]]
            # 真实 Food.com 的评分明显偏高（4~5 星为主），用偏好归一化值抬升基线
            score = pref[cat_index[c]] / pref_max            # 0~1
            base = 2.9 + 1.9 * score                          # 2.9~4.8
            rating = int(np.clip(round(base + rng.normal(0, 0.75)), 1, 5))
            if rng.random() < 0.10:                         # 10% 只评论不打分
                rating = 0
            inter.append({
                "user_id": uid,
                "recipe_id": int(rid),
                "date": str(start + pd.Timedelta(days=offset + j * 3))[:10],
                "rating": rating,
                "review": "mock review" if rating else "no rating, comment only",
            })
    interactions = pd.DataFrame(inter)

    os.makedirs(args.out_dir, exist_ok=True)
    recipes.drop(columns=["_cat"]).to_csv(os.path.join(args.out_dir, "RAW_recipes.csv"), index=False)
    interactions.to_csv(os.path.join(args.out_dir, "RAW_interactions.csv"), index=False)

    print("模拟数据已生成 → %s" % os.path.abspath(args.out_dir))
    print("  菜谱 %d 条，用户 %d 个，交互 %d 条" % (len(recipes), args.users, len(interactions)))
    print("  评分分布: " + "  ".join("%d星:%d" % (k, v) for k, v in
                                  sorted(interactions["rating"].value_counts().items())))
    print("  类别分布: " + "  ".join("%s:%d" % (k, v) for k, v in
                                  recipes["_cat"].value_counts().items()))
    print("\n下一步：python scripts/import_foodcom.py --data-dir %s --out-dir data/processed_mock"
          % args.out_dir)


if __name__ == "__main__":
    main()
