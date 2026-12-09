# -*- coding: utf-8 -*-
"""排序指标：Recall@K / NDCG@K / Precision@K"""
import numpy as np


def _dcg(hits: np.ndarray, k: int) -> float:
    idx = np.where(hits[:k])[0]
    return float(np.sum(1.0 / np.log2(idx + 2)))


def compute(scores: np.ndarray, pos_mask: np.ndarray, k: int = 10) -> tuple[float, float, float]:
    """单个用户：返回 (recall@k, ndcg@k, precision@k)"""
    n_pos = int(pos_mask.sum())
    if n_pos == 0:
        return 0.0, 0.0, 0.0
    order = np.argsort(-scores, kind="stable")[:k]
    hits = pos_mask[order]
    n_hit = int(hits.sum())
    recall = n_hit / n_pos
    precision = n_hit / k
    dcg = _dcg(hits, k)
    idcg = float(np.sum(1.0 / np.log2(np.arange(min(n_pos, k)) + 2)))
    ndcg = dcg / idcg if idcg > 0 else 0.0
    return recall, ndcg, precision
