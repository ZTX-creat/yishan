# -*- coding: utf-8 -*-
"""协同过滤对比实验入口

用法：
    python scripts/run_experiment.py --processed data/processed --models all \\
        --seeds 1,2,3 --out results

先做小规模验证（2000 用户）：
    python scripts/run_experiment.py --sample-users 2000 --models pop,itemknn,svd
"""
import argparse
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from algorithms import data as D
from algorithms.models import ALS, BPR, ItemKNN, NCF, PopRec, SVD
from algorithms.runner import evaluate

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ALL = {
    "pop": lambda: PopRec(),
    "itemknn": lambda: ItemKNN(),
    "svd": lambda: SVD(factors=64),
    "als": lambda: ALS(factors=32, reg=0.05, alpha=15, iters=10),
    "bpr": lambda: BPR(factors=64, lr=0.1, reg=0.001, epochs=30),
    "ncf": lambda: NCF(factors=64, hidden=128, lr=1e-3, epochs=10, neg=2),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--processed", default="data/processed")
    ap.add_argument("--models", default="all")
    ap.add_argument("--seeds", default="1,2,3")
    ap.add_argument("--k", type=int, default=10)
    ap.add_argument("--n-neg", type=int, default=100)
    ap.add_argument("--sample-users", type=int, default=0)
    ap.add_argument("--max-eval-users", type=int, default=0)
    ap.add_argument("--neg-sampling", default="uniform", choices=["uniform", "pop075"])
    ap.add_argument("--out", default="results")
    args = ap.parse_args()

    names = list(ALL) if args.models == "all" else [m.strip() for m in args.models.split(",") if m.strip()]
    unknown = [n for n in names if n not in ALL]
    if unknown:
        print("未知模型:", unknown, "可选:", list(ALL))
        sys.exit(2)
    seeds = [int(s) for s in args.seeds.split(",")]

    t0 = time.time()
    ds = D.load(args.processed, sample_users=args.sample_users)
    print("=" * 78)
    print(" 数据：%d 用户 / %d 菜品 / 训练交互 %d / 测试正样本 %d"
          % (ds.n_users, ds.n_items, ds.n_train, sum(len(x) for x in ds.test_pos)))
    print(" 协议：Recall@%d / NDCG@%d / Precision@%d，每用户 1 正 + %d 负，评测种子 %s"
          % (args.k, args.k, args.k, args.n_neg, seeds))
    print("=" * 78)

    rows = []
    for name in names:
        print("\n>>> %s 训练中 ..." % name, flush=True)
        m = ALL[name]()
        m.fit(ds)
        print("    训练耗时 %.1f s" % m.train_sec, flush=True)
        r = evaluate(m, ds, seeds, k=args.k, n_neg=args.n_neg,
                     max_users=args.max_eval_users, neg_mode=args.neg_sampling)
        r["train_sec_total"] = round(m.train_sec, 2)
        rows.append(r)
        print("    Recall@%d %.4f ± %.4f | NDCG@%d %.4f ± %.4f | Precision@%d %.4f ± %.4f"
              % (args.k, r["recall@10"], r["recall@10_std"],
                 args.k, r["ndcg@10"], r["ndcg@10_std"],
                 args.k, r["precision@10"], r["precision@10_std"]), flush=True)

    # ---------------- 汇总表 ----------------
    print("\n" + "=" * 78)
    print(" 结果汇总  （%d 用户 / %d 菜品 / 训练 %d 条）" % (ds.n_users, ds.n_items, ds.n_train))
    print("=" * 78)
    print("| 模型 | 参数 | Recall@10 | NDCG@10 | Precision@10 | 训练耗时(s) |")
    print("|---|---|---:|---:|---:|---:|")
    for r in rows:
        print("| %s | %s | %.4f ± %.4f | %.4f ± %.4f | %.4f ± %.4f | %.1f |"
              % (r["model"], r["params"], r["recall@10"], r["recall@10_std"],
                 r["ndcg@10"], r["ndcg@10_std"], r["precision@10"], r["precision@10_std"],
                 r["train_sec"]))

    os.makedirs(args.out, exist_ok=True)
    meta = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "dataset": {"n_users": ds.n_users, "n_items": ds.n_items, "n_train": ds.n_train,
                    "n_test_pos": int(sum(len(x) for x in ds.test_pos))},
        "protocol": {"k": args.k, "negatives": args.n_neg, "seeds": seeds, "neg_sampling": args.neg_sampling,
                     "sample_users": args.sample_users,
                     "max_eval_users": args.max_eval_users},
        "elapsed_sec": round(time.time() - t0, 1),
        "results": rows,
    }
    tag = ("sample%d" % args.sample_users if args.sample_users else "full") + "_" + args.neg_sampling
    jpath = os.path.join(args.out, "metrics_%s.json" % tag)
    with open(jpath, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print("\n结果已写入 %s（总耗时 %.1f s）" % (jpath, meta["elapsed_sec"]))


if __name__ == "__main__":
    main()


