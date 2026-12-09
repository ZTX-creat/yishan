# -*- coding: utf-8 -*-
"""在机构自己的交互数据上训练 BPR，产出 var/cf_bpr.npz

数据来源：interaction 表（选餐/收藏/浏览）
注意：这里训练的是「机构用户 × 机构菜品」，与 M3 的 Food.com 实验是两套数据，
      M3 的实验用于算法对比，这里的模型用于系统运行。

用法：python scripts/train_cf_service.py [--epochs 60]
"""
import argparse
import datetime as dt
import os
import sys

import numpy as np
import scipy.sparse as sp
from sqlalchemy import select

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from algorithms.models import BPR
from backend.db import SessionLocal
from backend.models import Dish, Interaction
from backend.services.cf import ARTIFACT

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


class _Shim:
    """把数据库里的交互包装成 BPR.fit 需要的最小数据集接口"""
    pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=60)
    ap.add_argument("--factors", type=int, default=32)
    ap.add_argument("--lr", type=float, default=0.05)
    ap.add_argument("--min-interactions", type=int, default=3)
    args = ap.parse_args()

    db = SessionLocal()
    rows = db.execute(
        select(Interaction.user_id, Interaction.dish_id, Interaction.weight)
    ).all()
    if not rows:
        print("没有交互数据，先跑 scripts/gen_institution_data.py")
        sys.exit(2)

    import collections
    agg = collections.defaultdict(float)
    for u, d, w in rows:
        agg[(int(u), int(d))] += float(w)

    ucnt = collections.Counter(u for u, _ in agg)
    keep_users = {u for u, c in ucnt.items() if c >= args.min_interactions}
    agg = {k: v for k, v in agg.items() if k[0] in keep_users}
    if not agg:
        print("过滤后没有数据（min_interactions=%d）" % args.min_interactions)
        sys.exit(2)

    user_ids = np.array(sorted({u for u, _ in agg}), dtype=np.int64)
    dish_ids = np.array(sorted({d for _, d in agg}), dtype=np.int64)
    umap = {int(v): i for i, v in enumerate(user_ids)}
    dmap = {int(v): i for i, v in enumerate(dish_ids)}

    r = np.array([umap[u] for u, _ in agg], dtype=np.int64)
    c = np.array([dmap[d] for _, d in agg], dtype=np.int64)
    v = np.array([min(val / 3.0, 3.0) for val in agg.values()], dtype=np.float32)
    train = sp.csr_matrix((v, (r, c)), shape=(len(user_ids), len(dish_ids)))

    ds = _Shim()
    ds.n_users, ds.n_items, ds.train = len(user_ids), len(dish_ids), train
    ds.train_items = [train.indices[train.indptr[i]:train.indptr[i + 1]] for i in range(ds.n_users)]

    print("训练数据：%d 用户 / %d 菜品 / %d 条交互（稀疏度 %.2f%%）"
          % (ds.n_users, ds.n_items, train.nnz, 100.0 * train.nnz / (ds.n_users * ds.n_items)))

    m = BPR(factors=args.factors, lr=args.lr, reg=0.001, epochs=args.epochs, batch=1024, seed=42)
    m.fit(ds)
    print("训练完成：%.1f 秒" % m.train_sec)

    ARTIFACT.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        ARTIFACT,
        X=m.X.astype(np.float32), Y=m.Y.astype(np.float32),
        user_ids=user_ids, dish_ids=dish_ids,
        trained_at=np.array(dt.datetime.now().isoformat(timespec="seconds")),
        meta=np.array("BPR f=%d lr=%.3f ep=%d u=%d i=%d nnz=%d"
                      % (args.factors, args.lr, args.epochs, ds.n_users, ds.n_items, train.nnz)),
    )
    print("工件已保存：%s (%.1f KB)" % (ARTIFACT, ARTIFACT.stat().st_size / 1024))

    # 抽样自检：同一个菜在不同用户上的分数应当不同
    demo = user_ids[:3]
    sample_dishes = dish_ids[:6]
    print("\n自检（前 3 个用户 × 前 6 道菜，分数应因用户而异）：")
    for u in demo:
        s = m.X[list(user_ids).index(u)] @ m.Y[:6].T
        print("  user %-6d %s" % (u, " ".join("%6.3f" % x for x in s)))
    db.close()


if __name__ == "__main__":
    main()
