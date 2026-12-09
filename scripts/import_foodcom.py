# -*- coding: utf-8 -*-
"""Food.com 数据集导入管道
    RAW_recipes.csv / RAW_interactions.csv  →  训练用的干净表 + 统计报告

用法：
    python scripts/import_foodcom.py --data-dir data --out-dir data/processed
    python scripts/import_foodcom.py --data-dir data/mock --out-dir data/processed_mock
"""
import argparse
import ast
import json
import os
import sys
import time

import numpy as np
import pandas as pd

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# ---------------------------------------------------------------- 常量

# FDA 每日参考摄入量（用于把 Food.com 的 %DV 换算成绝对值）
DV = {"fat_g": 78.0, "sugar_g": 50.0, "sodium_mg": 2300.0,
      "protein_g": 50.0, "satfat_g": 20.0, "carbs_g": 275.0}

# rating → 行为权重（见 data/README.md 的坑 2）
RATING_WEIGHT = {5: 3.0, 4: 2.0, 3: 0.0, 2: -2.0, 1: -3.0, 0: 0.3}

REQUIRED_RECIPE_COLS = ["id", "name", "minutes", "tags", "nutrition",
                        "n_steps", "ingredients", "n_ingredients"]
REQUIRED_INTER_COLS = ["user_id", "recipe_id", "date", "rating"]

# 菜谱 → 12 类菜品（按优先级匹配 name + tags + ingredients 前 8 项）
CATEGORY_RULES = [
    ("dessert",  ["dessert", "cake", "cookie", "pie", "candy", "brownie", "pudding", "fudge", "tart"]),
    ("drink",    ["beverage", "drink", "smoothie", "juice", "cocktail", "tea", "coffee", "shake"]),
    ("soup",     ["soup", "stew", "chowder", "broth", "bisque", "chili"]),
    ("porridge", ["porridge", "oatmeal", "congee", "grits", "cereal"]),
    ("staple",   ["rice", "noodle", "pasta", "bread", "bun", "dumpling", "pizza",
                  "sandwich", "tortilla", "pancake", "waffle", "muffin", "biscuit"]),
    ("meat",     ["chicken", "beef", "pork", "lamb", "turkey", "bacon", "sausage",
                  "meat", "steak", "wing", "rib", "ham", "duck", "shrimp", "fish", "salmon"]),
    ("vegetable", ["vegetable", "salad", "veggie", "broccoli", "spinach", "carrot",
                   "potato", "tomato", "onion", "cabbage", "mushroom", "zucchini"]),
    ("fruit",    ["fruit", "apple", "banana", "berry", "orange", "peach", "mango"]),
    ("egg",      ["egg", "omelet", "frittata", "quiche"]),
    ("bean",     ["bean", "tofu", "lentil", "chickpea", "soy", "pea"]),
    ("dairy",    ["milk", "cheese", "yogurt", "cream", "butter"]),
]


def log(msg):
    print(("[%s] %s" % (time.strftime("%H:%M:%S"), msg)), flush=True)


def die(msg, code=2):
    print("\n[错误] " + msg, file=sys.stderr)
    sys.exit(code)


# ---------------------------------------------------------------- 解析

def parse_list(x):
    """把 "['a', 'b']" 解析成 list；解析失败返回 []"""
    if isinstance(x, list):
        return x
    if not isinstance(x, str) or not x.strip():
        return []
    try:
        v = ast.literal_eval(x)
        return v if isinstance(v, list) else []
    except Exception:
        return []


def convert_nutrition(x):
    """[calories, fat_pdv, sugar_pdv, sodium_pdv, protein_pdv, satfat_pdv, carbs_pdv] → 绝对量"""
    vals = parse_list(x)
    if len(vals) != 7:
        return dict(calories=np.nan, fat_g=np.nan, sugar_g=np.nan, sodium_mg=np.nan,
                    protein_g=np.nan, satfat_g=np.nan, carbs_g=np.nan, is_estimated=1)
    try:
        cal, fat, sugar, sodium, protein, satfat, carbs = [float(v) for v in vals]
    except Exception:
        return dict(calories=np.nan, fat_g=np.nan, sugar_g=np.nan, sodium_mg=np.nan,
                    protein_g=np.nan, satfat_g=np.nan, carbs_g=np.nan, is_estimated=1)
    return dict(
        calories=cal,
        fat_g=round(fat / 100.0 * DV["fat_g"], 2),
        sugar_g=round(sugar / 100.0 * DV["sugar_g"], 2),
        sodium_mg=round(sodium / 100.0 * DV["sodium_mg"], 2),
        protein_g=round(protein / 100.0 * DV["protein_g"], 2),
        satfat_g=round(satfat / 100.0 * DV["satfat_g"], 2),
        carbs_g=round(carbs / 100.0 * DV["carbs_g"], 2),
        is_estimated=1,   # 由 %DV 反算，一律标记为估算值
    )


def map_category(name, tags, ingredients):
    text = " ".join([str(name)] + [str(t) for t in tags] +
                    [str(i) for i in ingredients[:8]]).lower()
    for cat, kws in CATEGORY_RULES:
        if any(k in text for k in kws):
            return cat
    return "other"


# ---------------------------------------------------------------- 主流程

def load_recipes(path):
    log("读取菜谱 %s" % path)
    df = pd.read_csv(path)
    miss = [c for c in REQUIRED_RECIPE_COLS if c not in df.columns]
    if miss:
        die("RAW_recipes.csv 缺列: %s\n实际列: %s" % (miss, list(df.columns)))
    df["tags"] = df["tags"].map(parse_list)
    df["ingredients"] = df["ingredients"].map(parse_list)
    nut = df["nutrition"].map(convert_nutrition).apply(pd.Series)
    df = pd.concat([df, nut], axis=1)
    df["category"] = [map_category(n, t, i) for n, t, i in
                      zip(df["name"], df["tags"], df["ingredients"])]
    return df


def load_interactions(path):
    log("读取交互 %s" % path)
    df = pd.read_csv(path)
    miss = [c for c in REQUIRED_INTER_COLS if c not in df.columns]
    if miss:
        die("RAW_interactions.csv 缺列: %s\n实际列: %s" % (miss, list(df.columns)))
    df["rating"] = df["rating"].fillna(0).astype(int).clip(0, 5)
    df["ts"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["ts"])
    df["weight"] = df["rating"].map(RATING_WEIGHT).fillna(0.0)
    return df[["user_id", "recipe_id", "rating", "weight", "ts"]]


def k_core(df, k, label=""):
    """迭代 k-core 过滤，直到用户数、物品数稳定"""
    n = 0
    while True:
        n += 1
        uc = df["user_id"].value_counts()
        ic = df["recipe_id"].value_counts()
        keep_u = uc[uc >= k].index
        keep_i = ic[ic >= k].index
        before = len(df)
        df = df[df["user_id"].isin(keep_u) & df["recipe_id"].isin(keep_i)]
        if len(df) == before or len(df) == 0:
            break
    log("  %s k-core=%d: 迭代 %d 轮 → %d 条" % (label, k, n, len(df)))
    return df


def split_leave_n_out(df, frac=0.2, min_test=1, max_test=20):
    """每用户按时间切分：最后 N 条做 test，再往前 1 条做 valid，其余 train。

    为什么不是 leave-one-out：每用户只有 1 个正样本时，
    Precision@10 恒等于 Recall@10/10（推荐 10 个、命中率分母固定），
    两个指标退化成同一个东西。留多条正样本才能让 Recall / Precision / NDCG 各自有意义。
    """
    df = df.sort_values(["user_id", "ts"], kind="mergesort")
    cnt = df.groupby("user_id")["recipe_id"].transform("size")
    n_test = (cnt * frac).round().astype(int).clip(min_test, max_test)
    df["rank_desc"] = df.groupby("user_id").cumcount(ascending=False)
    df["split"] = np.where(df["rank_desc"] < n_test, "test",
                    np.where(df["rank_desc"] == n_test, "valid", "train"))
    return df.drop(columns=["rank_desc"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--out-dir", default="data/processed")
    ap.add_argument("--k-core", type=int, default=5)
    ap.add_argument("--min-interactions", type=int, default=3,
                    help="每用户最少交互数（leave-one-out 需要 ≥3：1 训练 + 1 验证 + 1 测试）")
    ap.add_argument("--sample-users", type=int, default=0, help=">0 时只保留随机 N 个用户（调试用）")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    rpath = os.path.join(args.data_dir, "RAW_recipes.csv")
    ipath = os.path.join(args.data_dir, "RAW_interactions.csv")
    for p in (rpath, ipath):
        if not os.path.exists(p):
            die("找不到 %s\n\n请按 data/README.md 下载后放到该位置；"
                "或先跑 python scripts/make_mock_data.py 生成同格式模拟数据。" % p)

    t0 = time.time()
    recipes = load_recipes(rpath)
    inter = load_interactions(ipath)
    log("原始：%d 条菜谱 / %d 条交互 / %d 个用户 / 稀疏度 %.5f%%"
        % (len(recipes), len(inter), inter["user_id"].nunique(),
           100.0 * len(inter) / max(1, inter["user_id"].nunique() * recipes["id"].nunique())))

    # 只保留菜谱表里存在的 recipe_id
    before = len(inter)
    inter = inter[inter["recipe_id"].isin(set(recipes["id"]))]
    if len(inter) != before:
        log("剔除菜谱表里不存在的 recipe_id: %d 条" % (before - len(inter)))

    if args.sample_users > 0:
        rng = np.random.default_rng(args.seed)
        users = inter["user_id"].unique()
        pick = rng.choice(users, size=min(args.sample_users, len(users)), replace=False)
        inter = inter[inter["user_id"].isin(pick)]
        log("采样用户 %d 个 → %d 条交互" % (len(pick), len(inter)))

    # k-core
    inter = k_core(inter, args.k_core, "交互表")

    # 每用户 ≥ min-interactions
    uc = inter["user_id"].value_counts()
    keep = uc[uc >= args.min_interactions].index
    inter = inter[inter["user_id"].isin(keep)]
    log("保留交互数 ≥%d 的用户：%d 人 / %d 条" % (args.min_interactions, len(keep), len(inter)))
    if len(inter) == 0:
        die("过滤后没有数据了。请降低 --k-core 或 --min-interactions。")

    inter = split_leave_n_out(inter)

    # 只输出被交互过的菜谱
    used = set(inter["recipe_id"])
    recipes_out = recipes[recipes["id"].isin(used)].copy()

    # ---------------- 统计 ----------------
    split_cnt = inter["split"].value_counts().to_dict()
    rstat = inter["rating"].value_counts().sort_index().to_dict()
    cat = recipes_out["category"].value_counts().to_dict()
    n_u = inter["user_id"].nunique()
    n_i = inter["recipe_id"].nunique()
    density = len(inter) / max(1, n_u * n_i)
    per_user = inter.groupby("user_id").size()

    stats = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "source": {"recipes": rpath, "interactions": ipath},
        "params": {"k_core": args.k_core, "min_interactions": args.min_interactions,
                   "seed": args.seed, "sample_users": args.sample_users},
        "raw": {"n_recipes": int(len(recipes)), "n_interactions": int(len(inter))},
        "filtered": {
            "n_users": int(n_u), "n_items": int(n_i), "n_interactions": int(len(inter)),
            "density": round(density, 8),
            "interactions_per_user_mean": round(float(per_user.mean()), 2),
            "interactions_per_user_median": float(per_user.median()),
            "interactions_per_user_max": int(per_user.max()),
        },
        "split": {k: int(v) for k, v in split_cnt.items()},
        "rating_dist": {str(k): int(v) for k, v in rstat.items()},
        "category_dist": cat,
        "category_other_ratio": round(cat.get("other", 0) / max(1, len(recipes_out)), 4),
        "nutrition_missing_ratio": round(float(recipes_out["calories"].isna().mean()), 4),
        "elapsed_sec": round(time.time() - t0, 1),
        "eval_protocol": {
            "split": "leave-last-N-out by time per user (N = 20%% of interactions, 1~20)",
            "negatives_per_user": 100,
            "negative_sampling": "uniform over unseen items, seed=%d" % args.seed,
            "metrics": ["Recall@10", "NDCG@10", "Precision@10"],
        },
    }

    os.makedirs(args.out_dir, exist_ok=True)
    inter_out = inter[["user_id", "recipe_id", "rating", "weight", "ts", "split"]]
    inter_out.to_csv(os.path.join(args.out_dir, "interactions.csv"), index=False)
    recipes_out[["id", "name", "category", "minutes", "n_steps", "n_ingredients",
                 "calories", "fat_g", "sugar_g", "sodium_mg", "protein_g",
                 "satfat_g", "carbs_g", "is_estimated"]].to_csv(
        os.path.join(args.out_dir, "recipes.csv"), index=False)
    with open(os.path.join(args.out_dir, "stats.json"), "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)

    # ---------------- 打印 ----------------
    print("\n" + "=" * 62)
    print("  导入完成  %.1f 秒" % stats["elapsed_sec"])
    print("=" * 62)
    print("  用户 %-10d 菜品 %-10d 交互 %d" % (n_u, n_i, len(inter)))
    print("  稀疏度 %.5f%%   人均交互 %.1f（中位 %.0f，最多 %d）"
          % (density * 100, per_user.mean(), per_user.median(), per_user.max()))
    print("  切分   train %d / valid %d / test %d"
          % (split_cnt.get("train", 0), split_cnt.get("valid", 0), split_cnt.get("test", 0)))
    print("  评分分布 " + "  ".join("%d星:%d" % (k, v) for k, v in sorted(rstat.items())))
    print("  类别分布 " + "  ".join("%s:%d" % (k, v) for k, v in
                                  sorted(cat.items(), key=lambda kv: -kv[1])))
    print("  未归类占比 %.1f%%   营养缺失 %.1f%%"
          % (stats["category_other_ratio"] * 100, stats["nutrition_missing_ratio"] * 100))
    print("\n  输出 → %s" % os.path.abspath(args.out_dir))
    print("    interactions.csv  recipes.csv  stats.json")
    if stats["category_other_ratio"] > 0.25:
        print("\n  [警告] 未归类菜品超过 25%%，需要补充 CATEGORY_RULES 关键词")
    print()


if __name__ == "__main__":
    main()

