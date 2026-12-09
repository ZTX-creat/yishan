# -*- coding: utf-8 -*-
"""营养相似度：在「当餐可供应 + 符合硬约束」的范围内找营养最接近的替代菜

实现上放弃了「在候选集内做 z-score」的做法，原因：
  候选集只有 8~12 道菜（同类可能只有 2 道），2 个样本标准化必然一正一负，
  任何差异都被放大到 ±0.7，近似的菜也会算成距离 2.0、相似度 0.19。
  改成用**全库营养分布**做标准化基准，小候选集上依然稳定。

三步：
  1. 统一计量单位（每份）
  2. 用全库均值/标准差做 z-score
  3. 加权欧氏距离 → similarity = 1/(1+d)，落在 (0,1]
"""
import math

import numpy as np

from ..models import Dish

# 参与比较的营养维度与权重（和为 1）
FIELDS = [("energy_kcal", "能量", "千卡", 0.20),
          ("protein_g", "蛋白质", "g", 0.20),
          ("fat_g", "脂肪", "g", 0.15),
          ("carb_g", "碳水", "g", 0.10),
          ("sugar_g", "糖", "g", 0.10),
          ("sodium_mg", "钠", "mg", 0.25)]

MIN_COVER = 0.5      # 一道菜至少要有这么多维度的数据才参与比较


def _vector(d: Dish) -> list[float]:
    n = d.nutrition
    if n is None:
        return [float("nan")] * len(FIELDS)
    out = []
    for f, _, _, _ in FIELDS:
        v = getattr(n, f, None)
        out.append(float(v) if v is not None else float("nan"))
    return out


def build_scaler(reference: list[Dish]):
    """用全库菜品估计每列的均值与标准差。样本太少或方差为 0 时回退为 (0, 1)。"""
    vecs = [_vector(d) for d in reference]
    mat = np.array(vecs, dtype=np.float64) if vecs else np.zeros((0, len(FIELDS)))
    mu = np.zeros(len(FIELDS))
    sd = np.ones(len(FIELDS))
    for j in range(len(FIELDS)):
        col = mat[:, j] if len(mat) else np.array([])
        valid = col[np.isfinite(col)]
        if len(valid) >= 5 and valid.std() > 1e-9:
            mu[j] = valid.mean()
            sd[j] = valid.std()
        elif len(valid) >= 2 and valid.max() - valid.min() > 1e-9:
            # 样本少时用极差估尺度，避免退化
            mu[j] = valid.mean()
            sd[j] = (valid.max() - valid.min()) / 2.0
    return mu, sd


def transform(d: Dish, mu: np.ndarray, sd: np.ndarray):
    v = _vector(d)
    z = np.full(len(FIELDS), np.nan)
    for j, x in enumerate(v):
        if math.isfinite(x):
            z[j] = (x - mu[j]) / sd[j]
    return z


def weighted_distance(a: np.ndarray, b: np.ndarray) -> float:
    """只在实际可比（两边都有数据）的维度上算，并按权重和归一"""
    s, wsum = 0.0, 0.0
    for j, (_f, _cn, _u, w) in enumerate(FIELDS):
        if math.isfinite(a[j]) and math.isfinite(b[j]):
            s += w * (a[j] - b[j]) ** 2
            wsum += w
    if wsum <= 0:
        return float("inf")
    return math.sqrt(s / wsum)


def similarity_of(distance: float) -> float:
    return 1.0 / (1.0 + distance)


def diff_text(src: Dish, alt: Dish, tol_ratio: float = 0.06) -> list[str]:
    """生成「钠少 120mg」这种差异说明，只保留有意义的项"""
    a, b = src.nutrition, alt.nutrition
    if a is None or b is None:
        return []
    out = []
    for f, cn, unit, _w in FIELDS:
        va, vb = getattr(a, f, None), getattr(b, f, None)
        if va is None or vb is None:
            continue
        va, vb = float(va), float(vb)
        delta = vb - va
        if abs(delta) < max(1.0, abs(va) * tol_ratio):
            continue
        if f == "energy_kcal":
            out.append("%s%s %d 千卡" % (cn, "多" if delta > 0 else "少", abs(delta)))
        else:
            out.append("%s%s %s%s" % (cn, "多" if delta > 0 else "少",
                                      ("%g" % round(abs(delta), 1)), unit))
    return out


def find_alternatives(src: Dish, candidates: list[Dish], reference: list[Dish],
                      top_k: int = 5, same_category_only: bool = True) -> list[dict]:
    """返回 [{dish, distance, similarity, diffs}]，按距离升序

    reference：用于估计标准化基准的全库菜品（通常是全部 active 菜品）
    """
    pool = [d for d in candidates if d.id != src.id]
    if same_category_only:
        pool = [d for d in pool if d.category == src.category]
    if not pool:
        return []

    mu, sd = build_scaler(reference if len(reference) >= 5 else candidates)
    zs = transform(src, mu, sd)
    if not np.isfinite(zs).any():
        return []

    rows = []
    for d in pool:
        zd = transform(d, mu, sd)
        if not np.isfinite(zd).any():
            continue
        dist = weighted_distance(zs, zd)
        if not math.isfinite(dist):
            continue
        rows.append({
            "dish": d,
            "distance": round(dist, 4),
            "similarity": round(similarity_of(dist), 4),
            "diffs": diff_text(src, d),
        })
    rows.sort(key=lambda r: r["distance"])
    return rows[:top_k]
