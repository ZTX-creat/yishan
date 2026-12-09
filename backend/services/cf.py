# -*- coding: utf-8 -*-
"""协同过滤模型加载与打分

模型来自 scripts/train_cf_service.py，在**机构自己的菜品目录**上训练
（不是 Food.com 的 recipe_id —— 两套 ID 不能混用）。

产物：var/cf_bpr.npz
"""
import os
from pathlib import Path

import numpy as np

ARTIFACT = Path(__file__).resolve().parent.parent.parent / "var" / "cf_bpr.npz"


class CFModel:
    """BPR 因子模型的只读封装。找不到工件时 is_ready=False，调用方走降级。"""

    def __init__(self, path: Path | str | None = None):
        self.path = Path(path) if path else ARTIFACT
        self.is_ready = False
        self._load()

    def _load(self):
        if not self.path.exists():
            return
        try:
            z = np.load(self.path, allow_pickle=False)
            self.X = z["X"].astype(np.float32)          # 用户因子
            self.Y = z["Y"].astype(np.float32)          # 菜品因子
            self.user_ids = z["user_ids"]               # 原 user_id
            self.dish_ids = z["dish_ids"]               # 原 dish_id
            self.u_index = {int(v): i for i, v in enumerate(self.user_ids)}
            self.d_index = {int(v): i for i, v in enumerate(self.dish_ids)}
            self.trained_at = str(z["trained_at"]) if "trained_at" in z else ""
            self.meta = str(z["meta"]) if "meta" in z else ""
            self.is_ready = True
        except Exception as e:                          # 工件损坏不影响主流程
            self.error = repr(e)
            self.is_ready = False

    def has_user(self, user_id: int) -> bool:
        return self.is_ready and int(user_id) in self.u_index

    def scores(self, user_id: int, dish_ids: list[int]) -> np.ndarray | None:
        """返回与 dish_ids 对齐的原始分数；用户不在模型里返回 None"""
        if not self.has_user(user_id):
            return None
        ui = self.u_index[int(user_id)]
        out = np.full(len(dish_ids), np.nan, dtype=np.float32)
        idx = [self.d_index.get(int(d)) for d in dish_ids]
        hit = [i for i, v in enumerate(idx) if v is not None]
        if hit:
            out[hit] = self.X[ui] @ self.Y[[idx[i] for i in hit]].T
        return out


_model: CFModel | None = None


def get_model() -> CFModel:
    global _model
    if _model is None:
        _model = CFModel()
    return _model


def reload_model() -> CFModel:
    global _model
    _model = CFModel()
    return _model
