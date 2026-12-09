# -*- coding: utf-8 -*-
"""统一的训练 / 评测流程

协议（写进论文第 5 章）：
  - 数据划分：每用户按时间留最后 20%（1~20 条）为 test
  - 候选集：该用户的全部 test 正样本 + 100 个随机负样本（从未交互菜品中均匀抽）
  - 指标：Recall@10 / NDCG@10 / Precision@10，按用户平均（macro）
  - 每个模型用多个评测种子重复采样负样本，报 均值 ± 标准差
  - 训练耗时：单次训练 wall-clock，同一机器、单进程、无 GPU
"""
import numpy as np

from .data import Dataset, sample_candidates
from .metrics import compute


def evaluate(model, ds: Dataset, seeds, k: int = 10, n_neg: int = 100,
             max_users: int = 0, eval_seed_base: int = 1000, neg_mode: str = "uniform"):
    per_seed = []
    users = [u for u in range(ds.n_users) if len(ds.test_pos[u]) > 0]
    if max_users:
        users = users[:max_users]

    for s in seeds:
        rng = np.random.default_rng(eval_seed_base + s)
        rec, ndcg, prec = [], [], []
        for u in users:
            cands, mask = sample_candidates(ds, u, n_neg, rng, mode=neg_mode)
            scores = model.predict(u, cands)
            r, n, p = compute(scores, mask, k)
            rec.append(r)
            ndcg.append(n)
            prec.append(p)
        per_seed.append({
            "seed": s,
            "n_users": len(users),
            "recall": float(np.mean(rec)),
            "ndcg": float(np.mean(ndcg)),
            "precision": float(np.mean(prec)),
        })

    def agg(key):
        vals = [x[key] for x in per_seed]
        return float(np.mean(vals)), float(np.std(vals))

    r_m, r_s = agg("recall")
    n_m, n_s = agg("ndcg")
    p_m, p_s = agg("precision")
    return {
        "model": model.name,
        "params": model.params,
        "recall@10": round(r_m, 4), "recall@10_std": round(r_s, 4),
        "ndcg@10": round(n_m, 4), "ndcg@10_std": round(n_s, 4),
        "precision@10": round(p_m, 4), "precision@10_std": round(p_s, 4),
        "train_sec": round(model.train_sec, 2),
        "n_users": per_seed[0]["n_users"],
        "neg_mode": neg_mode,
        "seeds": per_seed,
    }

