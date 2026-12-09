# -*- coding: utf-8 -*-
"""诊断：各模型把正样本排在多少个负样本之前（平均名次）
随机排序 ≈ 50；PopRec 应该明显优于此；若某模型接近 50 说明它没学到东西。
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from algorithms import data as D
from algorithms.models import ALS, BPR, ItemKNN, PopRec, SVD

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def mean_rank(model, ds, n_users=300, k_neg=100, seed=7):
    rng = np.random.default_rng(seed)
    ranks = []
    for u in range(min(n_users, ds.n_users)):
        if len(ds.test_pos[u]) == 0:
            continue
        cands, mask = D.sample_candidates(ds, u, k_neg, rng, mode="pop075")
        s = model.predict(u, cands)
        pos_score = s[mask].mean()
        ranks.append(int((s[~mask] > pos_score).sum()))
    return float(np.mean(ranks))


ds = D.load("data/processed", sample_users=2000)
print("数据：%d 用户 / %d 菜品 / 训练 %d 条\n" % (ds.n_users, ds.n_items, ds.n_train))
print("%-10s %10s %10s" % ("模型", "平均名次", "命中@10"))
print("-" * 34)

for name, m in [("PopRec", PopRec()), ("ItemKNN", ItemKNN())]:
    m.fit(ds)
    r = mean_rank(m, ds)
    print("%-10s %10.1f %10s" % (name, r, "是" if r < 10 else "否"))

for name, m in [("SVD", SVD(factors=64))]:
    m.fit(ds)
    r = mean_rank(m, ds)
    print("%-10s %10.1f %10s" % (name, r, "是" if r < 10 else "否"))

for name, m in [("ALS-32", ALS(factors=32, reg=0.05, alpha=15, iters=12)),
                ("ALS-128", ALS(factors=128, reg=0.1, alpha=40, iters=8))]:
    m.fit(ds)
    r = mean_rank(m, ds)
    print("%-10s %10.1f %10s" % (name, r, "是" if r < 10 else "否"))

for name, m in [("BPR-64", BPR(factors=64, lr=0.1, reg=0.001, epochs=30))]:
    m.fit(ds)
    r = mean_rank(m, ds)
    print("%-10s %10.1f %10s" % (name, r, "是" if r < 10 else "否"))

print("\n参考：完全随机 ≈ 50")
