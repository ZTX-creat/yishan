# -*- coding: utf-8 -*-
"""小规模超参搜索（只在抽样用户上跑，选出配置后再上全量）

用法：python scripts/tune.py --sample-users 2000 --models als,bpr
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from algorithms import data as D
from algorithms.models import ALS, BPR, NCF
from algorithms.runner import evaluate

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

GRID = {
    "als": [
        dict(factors=32, reg=0.05, alpha=15, iters=12),
        dict(factors=64, reg=0.10, alpha=40, iters=20),
        dict(factors=64, reg=0.05, alpha=10, iters=25),
        dict(factors=128, reg=0.10, alpha=40, iters=20),
    ],
    "bpr": [
        dict(factors=32, lr=0.05, reg=0.01, epochs=15),
        dict(factors=64, lr=0.10, reg=0.001, epochs=30),
        dict(factors=64, lr=0.05, reg=0.0001, epochs=50),
        dict(factors=32, lr=0.10, reg=0.001, epochs=40),
    ],
    "ncf": [
        dict(factors=32, hidden=64, lr=0.01, epochs=6, neg=1),
        dict(factors=32, hidden=64, lr=0.005, epochs=20, neg=1),
        dict(factors=64, hidden=128, lr=0.005, epochs=20, neg=1),
    ],
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--processed", default="data/processed")
    ap.add_argument("--models", default="als,bpr")
    ap.add_argument("--sample-users", type=int, default=2000)
    ap.add_argument("--neg-sampling", default="pop075", choices=["uniform", "pop075"])
    ap.add_argument("--seeds", default="1")
    args = ap.parse_args()

    ds = D.load(args.processed, sample_users=args.sample_users)
    seeds = [int(s) for s in args.seeds.split(",")]
    print("抽样 %d 用户 / %d 菜品 / 训练 %d 条 | 负采样=%s"
          % (ds.n_users, ds.n_items, ds.n_train, args.neg_sampling))

    for name in args.models.split(","):
        print("\n" + "=" * 70)
        print(" %s 超参搜索" % name.upper())
        print("=" * 70)
        best = None
        for cfg in GRID[name]:
            t0 = time.time()
            m = (ALS(**cfg) if name == "als" else BPR(**cfg) if name == "bpr" else NCF(**cfg))
            m.fit(ds)
            r = evaluate(m, ds, seeds, n_neg=100, neg_mode=args.neg_sampling)
            flag = ""
            if best is None or r["recall@10"] > best[1]:
                best = (cfg, r["recall@10"])
                flag = "  <-- best"
            print("  %-58s R@10 %.4f  N@10 %.4f  P@10 %.4f  %5.1fs%s"
                  % (str(cfg), r["recall@10"], r["ndcg@10"], r["precision@10"],
                     m.train_sec, flag), flush=True)
        print("  最佳配置: %s  (R@10 %.4f)" % (best[0], best[1]))


if __name__ == "__main__":
    main()
