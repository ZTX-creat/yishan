# -*- coding: utf-8 -*-
"""数据文件体检：确认 RAW_recipes.csv / RAW_interactions.csv 是否就位、格式是否对。

用法：
    python scripts/check_data.py                # 检查 data/
    python scripts/check_data.py --data-dir data/mock
"""
import argparse
import os
import sys

import pandas as pd

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

RECIPE_COLS = ["id", "name", "minutes", "tags", "nutrition", "n_steps",
               "steps", "description", "ingredients", "n_ingredients",
               "contributor_id", "submitted"]
INTER_COLS = ["user_id", "recipe_id", "date", "rating", "review"]

GUIDE = """
请按以下任一方式获取两个 CSV，放到 {d} 目录下：

  A. 浏览器（推荐）
     1) 打开 https://www.kaggle.com/datasets/shuyangli94/food-com-recipes-and-user-interactions
     2) 登录 Kaggle（邮箱注册即可，下载数据集不强制手机验证）
     3) 在 Files 列表里单独下载 RAW_recipes.csv 和 RAW_interactions.csv
        （整包 892 MB 含 8 个文件，大部分是你不需要的 PP_recipes.csv）

  B. Kaggle 命令行（需要能装 kaggle 包的环境）
     pip install kaggle
     kaggle datasets download -d shuyangli94/food-com-recipes-and-user-interactions -f RAW_recipes.csv
     kaggle datasets download -d shuyangli94/food-com-recipes-and-user-interactions -f RAW_interactions.csv

  C. 先不下载，用同格式模拟数据跑通全链路
     python scripts/make_mock_data.py --out-dir data/mock --users 2000 --recipes 600
"""


def check_file(path, required, label):
    print("\n--- %s ---" % label)
    if not os.path.exists(path):
        print("  [缺失] %s" % path)
        return None, False
    size_mb = os.path.getsize(path) / 1024 / 1024
    print("  文件: %s  (%.1f MB)" % (os.path.basename(path), size_mb))
    try:
        df = pd.read_csv(path, nrows=2000000)
    except Exception as e:
        print("  [读取失败] %s" % e)
        return None, False

    print("  行数: %s   列数: %d" % (format(len(df), ","), df.shape[1]))
    print("  列名: %s" % list(df.columns))

    miss = [c for c in required if c not in df.columns]
    if miss:
        print("  [缺列] %s  —— 可能下成了别的版本（如 DSC 80 子集或 PP_* 预处理版）" % miss)
        return df, False
    if len(df) == 0:
        print("  [空表] 文件存在但没有数据行")
        return df, False

    extra = [c for c in df.columns if c not in required]
    if extra:
        print("  额外列: %s" % extra)
    return df, True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data")
    args = ap.parse_args()
    d = args.data_dir

    rp = os.path.join(d, "RAW_recipes.csv")
    ip = os.path.join(d, "RAW_interactions.csv")

    recipes, ok_r = check_file(rp, RECIPE_COLS, "RAW_recipes.csv（菜谱）")
    inter, ok_i = check_file(ip, INTER_COLS, "RAW_interactions.csv（交互）")

    if not (ok_r and ok_i):
        print(GUIDE.format(d=os.path.abspath(d)))
        print("\n结果：还不能开始导入。")
        sys.exit(2)

    # ---- 深度体检 ----
    print("\n--- 内容抽样 ---")
    print("  菜谱前 3 行:")
    print(recipes[["id", "name", "minutes"]].head(3).to_string(index=False))
    print("  交互前 3 行:")
    print(inter[["user_id", "recipe_id", "date", "rating"]].head(3).to_string(index=False))

    print("\n--- 一致性 ---")
    n_u = inter["user_id"].nunique()
    n_i = inter["recipe_id"].nunique()
    print("  用户 %s 人 / 被交互菜谱 %s 道 / 交互 %s 条"
          % (format(n_u, ","), format(n_i, ","), format(len(inter), ",")))
    orphan = (~inter["recipe_id"].isin(set(recipes["id"]))).sum()
    print("  交互里指向不存在菜谱的记录: %s 条" % format(int(orphan), ","))

    print("\n--- 评分分布 ---")
    dist = inter["rating"].value_counts().sort_index()
    for k, v in dist.items():
        print("  %s 星: %s  (%.1f%%)" % (k, format(v, ","), 100.0 * v / len(inter)))

    print("\n--- 日期范围 ---")
    dt = pd.to_datetime(inter["date"], errors="coerce")
    print("  %s ~ %s （无法解析 %d 条）" % (dt.min(), dt.max(), int(dt.isna().sum())))

    absd = os.path.abspath(d)
    base, parent = os.path.basename(absd), os.path.dirname(absd)
    if base == "data":
        out_dir = os.path.join(absd, "processed")          # data → data/processed
    else:
        out_dir = os.path.join(parent, "processed_" + base)  # data/mock → data/processed_mock
    print("\n[OK] 两个文件都正常，可以导入：")
    print("     python scripts/import_foodcom.py --data-dir %s --out-dir %s" % (d, out_dir))


if __name__ == "__main__":
    main()
