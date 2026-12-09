# -*- coding: utf-8 -*-
"""轻量迁移：没有 Alembic，用「检查列是否存在」的方式补齐新增字段。

本项目在 M5 之后给 dish 加了 allergen_checked（过敏原是否已核验），
已有库需要补列并回填，否则规则引擎读不到这个字段。
"""
from sqlalchemy import text

from .db import engine
from .models import Base


def ensure_schema() -> list[str]:
    """返回本次实际执行的变更列表，便于启动日志里显示

    先 create_all 再补列：命令行脚本（如 init_demo.py）可能直接调本函数，
    此时库里还没有任何表，ALTER 会报 "no such table: dish"。
    create_all 是幂等的，重复调用无副作用。
    """
    done = []
    Base.metadata.create_all(bind=engine)
    with engine.begin() as conn:
        if engine.dialect.name == "sqlite":
            cols = [r[1] for r in conn.exec_driver_sql("PRAGMA table_info(dish)")]
            if "allergen_checked" not in cols:
                conn.exec_driver_sql(
                    "ALTER TABLE dish ADD COLUMN allergen_checked BOOLEAN NOT NULL DEFAULT 0")
                # 已有菜品是本项目自己录入的（过敏原清单完整），回填为已核验
                conn.exec_driver_sql("UPDATE dish SET allergen_checked = 1")
                done.append("dish.allergen_checked")
        else:
            conn.exec_driver_sql("ALTER TABLE dish ADD COLUMN IF NOT EXISTS allergen_checked BOOLEAN NOT NULL DEFAULT false")
            conn.exec_driver_sql("UPDATE dish SET allergen_checked = true WHERE allergen_checked = false")
            done.append("dish.allergen_checked")
    # 饮食限制去重：同一老人同一种限制只保留最新一条生效记录
    with engine.begin() as conn:
        n = conn.exec_driver_sql("""
            UPDATE user_restriction SET is_active = 0
            WHERE is_active = 1 AND id NOT IN (
                SELECT MAX(id) FROM user_restriction
                WHERE is_active = 1 GROUP BY elder_id, restriction_code
            )
        """).rowcount
        if n:
            done.append("去重 %d 条饮食限制" % n)
        try:
            conn.exec_driver_sql("""
                CREATE UNIQUE INDEX IF NOT EXISTS uq_restriction_active
                ON user_restriction(elder_id, restriction_code)
                WHERE is_active = 1
            """)
        except Exception:
            pass          # 老库可能存在别的唯一性问题，不阻塞启动
        # 床号必须唯一：护理按床号找人，两个 201 床会找错人
        try:
            conn.exec_driver_sql(
                "CREATE UNIQUE INDEX IF NOT EXISTS uq_elder_bed ON elderly_profile(bed_no)")
        except Exception:
            done.append("床号仍有重复，唯一索引未建立")
        # 同一订单同时只允许一张待处理调整单
        try:
            conn.exec_driver_sql("""
                CREATE UNIQUE INDEX IF NOT EXISTS uq_adjust_pending
                ON adjustment(order_id) WHERE status = 'pending'
            """)
        except Exception:
            pass
    return done



