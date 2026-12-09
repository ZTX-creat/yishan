# -*- coding: utf-8 -*-
"""实验数据加载与候选集采样"""
from dataclasses import dataclass

import numpy as np
import pandas as pd
import scipy.sparse as sp


@dataclass
class Dataset:
    n_users: int
    n_items: int
    user_ids: np.ndarray          # 原 ID ↔ 索引
    item_ids: np.ndarray
    train: sp.csr_matrix          # 用户 × 菜品，隐式权重
    train_items: list[np.ndarray]  # 每个用户训练集里的菜品索引
    test_pos: list[np.ndarray]     # 每个用户的测试正样本索引
    item_pop: np.ndarray           # 训练集里的菜品热度

    @property
    def n_train(self) -> int:
        return int(self.train.nnz)

    def build_neg_cdf(self, power: float = 0.75):
        """按热度 power 次方建负采样分布（word2vec 式）。
        均匀采样在长尾数据集上会天然放大热度基线：随机负样本几乎总是冷门菜，
        「什么都推热门」就能赢。按热度采样更接近真实推荐场景。"""
        p = np.power(np.maximum(self.item_pop, 0.0), power).astype(np.float64)
        if p.sum() <= 0:
            p = np.ones(self.n_items, dtype=np.float64)
        p /= p.sum()
        self.neg_cdf = np.cumsum(p)


def load(processed_dir: str, sample_users: int = 0, seed: int = 42) -> Dataset:
    inter = pd.read_csv("%s/interactions.csv" % processed_dir)
    uid = np.sort(inter["user_id"].unique())
    iid = np.sort(inter["recipe_id"].unique())
    umap = {v: k for k, v in enumerate(uid)}
    imap = {v: k for k, v in enumerate(iid)}
    inter["u"] = inter["user_id"].map(umap)
    inter["i"] = inter["recipe_id"].map(imap)

    if sample_users and sample_users < len(uid):
        rng = np.random.default_rng(seed)
        keep_u = rng.choice(len(uid), size=sample_users, replace=False)
        inter = inter[inter["u"].isin(set(keep_u.tolist()))]
        # 重建索引，避免空洞
        uid = np.sort(inter["user_id"].unique())
        umap = {v: k for k, v in enumerate(uid)}
        inter["u"] = inter["user_id"].map(umap)
        used_i = np.sort(inter["recipe_id"].unique())
        iid = used_i
        imap = {v: k for k, v in enumerate(iid)}
        inter["i"] = inter["recipe_id"].map(imap)

    n_u, n_i = len(uid), len(iid)
    tr = inter[inter["split"] == "train"]
    te = inter[inter["split"] == "test"]

    w = np.clip(tr["weight"].to_numpy(dtype=np.float32), 0, None)
    train = sp.csr_matrix((w, (tr["u"].to_numpy(), tr["i"].to_numpy())),
                          shape=(n_u, n_i), dtype=np.float32)
    item_pop = np.asarray(train.sum(axis=0)).ravel()

    train_items = [train.indices[train.indptr[u]:train.indptr[u + 1]] for u in range(n_u)]
    test_pos = [np.array([], dtype=np.int64)] * n_u
    for u, g in te.groupby("u"):
        test_pos[int(u)] = g["i"].to_numpy(dtype=np.int64)

    return Dataset(n_users=n_u, n_items=n_i, user_ids=uid, item_ids=iid,
                   train=train, train_items=train_items, test_pos=test_pos,
                   item_pop=item_pop)


def sample_candidates(ds: Dataset, u: int, k_neg: int, rng: np.random.Generator,
                      mode: str = "uniform") -> tuple[np.ndarray, np.ndarray]:
    """返回 (候选菜品索引数组, 正样本掩码)。

    mode='uniform'  : 从用户未交互菜品里均匀抽（标准 NCF 协议）
    mode='pop075'   : 按 热度^0.75 采样（更难，削弱热度红利）
    """
    pos = ds.test_pos[u]
    seen = set(ds.train_items[u].tolist()) | set(pos.tolist())
    neg: list[int] = []
    tries = 0
    max_tries = k_neg * 30
    if mode == "pop075" and getattr(ds, "neg_cdf", None) is None:
        ds.build_neg_cdf()

    while len(neg) < k_neg and tries < max_tries:
        if mode == "pop075":
            batch = np.searchsorted(ds.neg_cdf, rng.random(max(1, (k_neg - len(neg)) * 3)))
            batch = np.clip(batch, 0, ds.n_items - 1)
        else:
            batch = rng.integers(0, ds.n_items, size=max(1, (k_neg - len(neg)) * 3))
        for cand in batch:
            tries += 1
            ci = int(cand)
            if ci not in seen:
                neg.append(ci)
                seen.add(ci)
                if len(neg) >= k_neg:
                    break

    neg_arr = np.array(neg, dtype=np.int64)
    cands = np.concatenate([pos, neg_arr]) if len(neg_arr) else pos.copy()
    mask = np.zeros(len(cands), dtype=bool)
    mask[:len(pos)] = True
    return cands, mask
