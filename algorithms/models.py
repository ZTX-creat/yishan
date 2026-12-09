# -*- coding: utf-8 -*-
"""协同过滤模型实现（纯 numpy，无 implicit / torch）

约定：所有模型实现 predict(u, item_idx) -> np.ndarray
训练统一用 Dataset。数据规模：17.8k 用户 × 41.2k 菜品 × 46.3 万条训练交互。
"""
import time

import numpy as np
import scipy.sparse as sp
from sklearn.decomposition import TruncatedSVD


def _sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30, 30)))


class BaseModel:
    name = "base"
    params = ""

    def __init__(self):
        self.train_sec = 0.0

    def _timeit(self, fn):
        t0 = time.perf_counter()
        fn()
        self.train_sec = time.perf_counter() - t0

    def predict(self, u: int, items: np.ndarray) -> np.ndarray:
        raise NotImplementedError


# ---------------------------------------------------------------- 基线

class PopRec(BaseModel):
    """最热推荐：不看用户，只看菜品热度"""
    name = "PopRec"

    def fit(self, ds, seed=42):
        def _f():
            self.pop = ds.item_pop.astype(np.float32)
        self._timeit(_f)
        return self

    def predict(self, u, items):
        return self.pop[items]


class ItemKNN(BaseModel):
    """Item-Based CF：候选菜与用户历史菜的余弦相似度之和"""
    name = "ItemKNN"
    params = "cosine"

    def fit(self, ds, seed=42):
        def _f():
            X = ds.train.T.tocsr().astype(np.float32)     # 菜品 × 用户
            X.data = np.ones_like(X.data)
            norm = np.sqrt(np.asarray(X.multiply(X).sum(axis=1)).ravel())
            norm[norm == 0] = 1.0
            self.X = sp.diags(1.0 / norm) @ X             # 行归一化
            self.train_items = ds.train_items
        self._timeit(_f)
        return self

    def predict(self, u, items):
        hist = self.train_items[u]
        if len(hist) == 0:
            return np.zeros(len(items), dtype=np.float32)
        prof = np.asarray(self.X[hist].sum(axis=0)).ravel().astype(np.float32)
        return np.asarray(self.X[items] @ prof).ravel().astype(np.float32)


class SVD(BaseModel):
    """显式矩阵分解基线（TruncatedSVD on implicit matrix）"""
    name = "SVD"

    def __init__(self, factors=64, seed=42):
        super().__init__()
        self.factors = factors
        self.seed = seed
        self.params = "f=%d" % factors

    def fit(self, ds, seed=None):
        def _f():
            svd = TruncatedSVD(n_components=self.factors, random_state=self.seed)
            self.U = svd.fit_transform(ds.train).astype(np.float32)
            self.V = svd.components_.T.astype(np.float32)
        self._timeit(_f)
        return self

    def predict(self, u, items):
        return self.U[u] @ self.V[items].T


# ---------------------------------------------------------------- 隐式 ALS

class ALS(BaseModel):
    """隐式反馈 ALS（Hu, Koren & Volinsky, 2008）
    min Σ c_ui (p_ui - x_uᵀy_i)² + λ(‖x‖² + ‖y‖²)
    固定 Y 求 x_u 有闭式解：(YᵀC_uY + λI)⁻¹ YᵀC_u p_u
    """
    name = "ALS"

    def __init__(self, factors=32, reg=0.05, alpha=15.0, iters=12, seed=42):
        super().__init__()
        self.factors, self.reg, self.alpha, self.iters, self.seed = factors, reg, alpha, iters, seed
        self.params = "f=%d λ=%.2f α=%.0f it=%d" % (factors, reg, alpha, iters)

    def fit(self, ds, seed=None):
        rng = np.random.default_rng(self.seed)

        def _f():
            n_u, n_i, f = ds.n_users, ds.n_items, self.factors
            X = rng.normal(0, 0.01, (n_u, f)).astype(np.float32)
            Y = rng.normal(0, 0.01, (n_i, f)).astype(np.float32)
            C = ds.train.tocsr().astype(np.float32)          # 用户 × 菜品
            CT = C.T.tocsr()                                  # 菜品 × 用户
            eye = np.eye(f, dtype=np.float32)
            uid, iid = C.indptr, CT.indptr

            for _ in range(self.iters):
                # 更新用户
                YtY = Y.T @ Y
                for u in range(n_u):
                    idx = C.indices[uid[u]:uid[u + 1]]
                    if len(idx) == 0:
                        continue
                    c = 1.0 + self.alpha * C.data[uid[u]:uid[u + 1]]
                    Yi = Y[idx]
                    A = YtY + (Yi * (c - 1.0)[:, None]).T @ Yi + self.reg * eye
                    b = Yi.T @ c
                    X[u] = np.linalg.solve(A, b)
                # 更新菜品
                XtX = X.T @ X
                for i in range(n_i):
                    idx = CT.indices[iid[i]:iid[i + 1]]
                    if len(idx) == 0:
                        continue
                    c = 1.0 + self.alpha * CT.data[iid[i]:iid[i + 1]]
                    Xi = X[idx]
                    A = XtX + (Xi * (c - 1.0)[:, None]).T @ Xi + self.reg * eye
                    b = Xi.T @ c
                    Y[i] = np.linalg.solve(A, b)
            self.X, self.Y = X, Y

        self._timeit(_f)
        return self

    def predict(self, u, items):
        return self.X[u] @ self.Y[items].T


# ---------------------------------------------------------------- BPR

class BPR(BaseModel):
    """BPR pairwise 矩阵分解（Rendle et al., 2009）
    L = -Σ ln σ(x_uᵀy_i - x_uᵀy_j) + λ‖Θ‖²
    """
    name = "BPR"

    def __init__(self, factors=32, lr=0.05, reg=0.01, epochs=15, batch=4096, seed=42):
        super().__init__()
        self.factors, self.lr, self.reg = factors, lr, reg
        self.epochs, self.batch, self.seed = epochs, batch, seed
        self.params = "f=%d lr=%.3f λ=%.3f ep=%d" % (factors, lr, reg, epochs)

    def fit(self, ds, seed=None):
        rng = np.random.default_rng(self.seed)
        n_u, n_i, f = ds.n_users, ds.n_items, self.factors
        X = rng.normal(0, 0.01, (n_u, f)).astype(np.float32)
        Y = rng.normal(0, 0.01, (n_i, f)).astype(np.float32)

        user_items = [set(a.tolist()) for a in ds.train_items]
        coo = ds.train.tocoo()
        pairs = np.stack([coo.row, coo.col], axis=1)

        def _f():
            for ep in range(self.epochs):
                rng.shuffle(pairs)
                for s in range(0, len(pairs), self.batch):
                    b = pairs[s:s + self.batch]
                    u, i = b[:, 0], b[:, 1]
                    j = rng.integers(0, n_i, size=len(b))
                    # 剔除与用户历史重复的负样本（最多补 3 轮）
                    for _ in range(3):
                        bad = np.array([jj in user_items[uu] for uu, jj in zip(u, j)], dtype=bool)
                        if not bad.any():
                            break
                        j[bad] = rng.integers(0, n_i, size=int(bad.sum()))

                    xu, yi, yj = X[u], Y[i], Y[j]
                    diff = yi - yj
                    x = np.sum(xu * diff, axis=1)
                    g = _sigmoid(-x)[:, None]                 # dL/dx
                    gxu = g * diff
                    gyi = g * xu
                    gyj = -g * xu
                    np.add.at(X, u, self.lr * (gxu - self.reg * xu))
                    np.add.at(Y, i, self.lr * (gyi - self.reg * yi))
                    np.add.at(Y, j, self.lr * (gyj - self.reg * yj))
            self.X, self.Y = X, Y

        self._timeit(_f)
        return self

    def predict(self, u, items):
        return self.X[u] @ self.Y[items].T


# ---------------------------------------------------------------- NCF

class NCF(BaseModel):
    """神经协同过滤（He et al., 2017）的 MLP 变体，numpy 手写反向传播 + Adam。
    ŷ = σ(MLP([p_u ; q_i]))，训练用负采样 + BCE。

    踩坑记录（写进论文"实现细节"）：
      只用 SGD 时，batch 均值归约 + 小初始化会让梯度落到 1e-8 量级，
      ReLU 在初始点就有一半单元死亡，60 轮后 Recall@10 仍等于随机（0.10）。
      换成 He 初始化 + Adam 后才正常收敛。
    """
    name = "NCF"

    def __init__(self, factors=64, hidden=128, lr=1e-3, reg=1e-6,
                 epochs=12, batch=2048, neg=2, seed=42):
        super().__init__()
        self.factors, self.hidden, self.lr, self.reg = factors, hidden, lr, reg
        self.epochs, self.batch, self.neg, self.seed = epochs, batch, neg, seed
        self.params = "f=%d h=%d lr=%.0e ep=%d neg=%d" % (factors, hidden, lr, epochs, neg)

    def fit(self, ds, seed=None):
        rng = np.random.default_rng(self.seed)
        n_u, n_i, f, h = ds.n_users, ds.n_items, self.factors, self.hidden
        d = 2 * f

        P = rng.normal(0, 0.1, (n_u, f)).astype(np.float32)
        Q = rng.normal(0, 0.1, (n_i, f)).astype(np.float32)
        W1 = rng.normal(0, np.sqrt(2.0 / d), (d, h)).astype(np.float32)   # He 初始化
        b1 = np.zeros(h, dtype=np.float32)
        w2 = rng.normal(0, np.sqrt(2.0 / h), h).astype(np.float32)
        b2 = np.float32(0.0)

        # Adam 状态
        st = {k: (np.zeros_like(v), np.zeros_like(v)) for k, v in
              dict(P=P, Q=Q, W1=W1, b1=b1, w2=w2).items()}
        m_b2 = np.float32(0.0)
        v_b2 = np.float32(0.0)
        beta1, beta2, eps = 0.9, 0.999, 1e-8
        t = 0

        user_items = [set(a.tolist()) for a in ds.train_items]
        coo = ds.train.tocoo()
        pos = np.stack([coo.row, coo.col], axis=1)
        gP = np.zeros_like(P)
        gQ = np.zeros_like(Q)

        def adam(name, param, grad):
            m_, v_ = st[name]
            m_ *= beta1
            m_ += (1 - beta1) * grad
            v_ *= beta2
            v_ += (1 - beta2) * grad * grad
            mhat = m_ / (1 - beta1 ** t)
            vhat = v_ / (1 - beta2 ** t)
            param -= self.lr * mhat / (np.sqrt(vhat) + eps)

        def _f():
            nonlocal b2, m_b2, v_b2, t, gP, gQ
            for ep in range(self.epochs):
                rng.shuffle(pos)
                for s in range(0, len(pos), self.batch):
                    b = pos[s:s + self.batch]
                    u = np.repeat(b[:, 0], self.neg + 1)
                    it = np.empty(len(u), dtype=np.int64)
                    it[::self.neg + 1] = b[:, 1]
                    y = np.zeros(len(u), dtype=np.float32)
                    y[::self.neg + 1] = 1.0
                    for k in range(self.neg):
                        j = rng.integers(0, n_i, size=len(b))
                        for _ in range(3):
                            bad = np.array([jj in user_items[uu] for uu, jj in
                                            zip(b[:, 0], j)], dtype=bool)
                            if not bad.any():
                                break
                            j[bad] = rng.integers(0, n_i, size=int(bad.sum()))
                        it[k + 1::self.neg + 1] = j

                    pu, qi = P[u], Q[it]
                    z = np.concatenate([pu, qi], axis=1)
                    a1 = z @ W1 + b1
                    h1 = np.maximum(a1, 0)
                    p = _sigmoid(h1 @ w2 + b2)

                    dsig = ((p - y) / len(u)).astype(np.float32)
                    gw2 = h1.T @ dsig
                    gb2 = dsig.sum(dtype=np.float32)
                    da1 = dsig[:, None] * w2[None, :] * (a1 > 0)
                    gW1 = z.T @ da1
                    gb1 = da1.sum(axis=0)
                    dz = da1 @ W1.T

                    gP.fill(0)
                    gQ.fill(0)
                    np.add.at(gP, u, dz[:, :f])
                    np.add.at(gQ, it, dz[:, f:])
                    gP += self.reg * P
                    gQ += self.reg * Q

                    t += 1
                    adam("P", P, gP)
                    adam("Q", Q, gQ)
                    adam("W1", W1, gW1)
                    adam("b1", b1, gb1)
                    adam("w2", w2, gw2)
                    m_b2 = beta1 * m_b2 + (1 - beta1) * gb2
                    v_b2 = beta2 * v_b2 + (1 - beta2) * gb2 * gb2
                    b2 -= np.float32(self.lr * (m_b2 / (1 - beta1 ** t)) /
                                     (np.sqrt(v_b2 / (1 - beta2 ** t)) + eps))
            self.P, self.Q = P, Q
            self.W1, self.b1, self.w2, self.b2 = W1, b1, w2, b2

        self._timeit(_f)
        return self

    def predict(self, u, items):
        z = np.concatenate([np.repeat(self.P[u][None, :], len(items), axis=0),
                            self.Q[items]], axis=1)
        h1 = np.maximum(z @ self.W1 + self.b1, 0)
        return _sigmoid(h1 @ self.w2 + self.b2)
