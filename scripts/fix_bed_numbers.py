# -*- coding: utf-8 -*-
"""床位号去重：同一机构里床号必须唯一，否则护理按床号找人会找错

生成脚本原来给床号随机赋值，出现了「两个 201 床」。
本脚本按「楼层 + 楼层内序号」重新分配，并保留已固定的两张（302 / 305）。

用法：python scripts/fix_bed_numbers.py [--dry-run]
"""
import argparse
import os
import sys

from sqlalchemy import select

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.db import SessionLocal
from backend.models import ElderlyProfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

KEEP_USERS = {"zhang", "wang"}     # 种子里的张阿姨 / 王伯伯，保持原床号
KEEP_BEDS = {"302", "305"}


def renumber(db, dry_run=False) -> int:
    rows = db.scalars(select(ElderlyProfile).order_by(
        ElderlyProfile.floor_no, ElderlyProfile.id)).all()
    used = set(KEEP_BEDS)
    per_floor = {}
    changed = 0
    for e in rows:
        if e.user is not None and e.user.username in KEEP_USERS:
            per_floor[e.floor_no] = per_floor.get(e.floor_no, 0) + 1
            continue
        floor = e.floor_no or (e.user_id % 5 + 1)
        seq = per_floor.get(floor, 0)
        while True:
            seq += 1
            cand = "%d%02d" % (floor, seq)
            if cand not in used:
                break
        per_floor[floor] = seq
        used.add(cand)
        if e.bed_no != cand:
            if not dry_run:
                e.bed_no = cand
                if not e.room_no or e.room_no == e.bed_no:
                    e.room_no = cand
            changed += 1
    if not dry_run:
        db.commit()
    return changed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    before = db.scalars(select(ElderlyProfile)).all()
    dup = {}
    for e in before:
        dup.setdefault(e.bed_no, []).append(e.id)
    bad = {k: v for k, v in dup.items() if len(v) > 1}
    print("修复前：%d 位老人，重复床号 %d 个" % (len(before), len(bad)))
    for k, v in list(bad.items())[:5]:
        print("  %s 床 → elder ids %s" % (k, v))
    n = renumber(db, args.dry_run)
    print("%s：调整 %d 条床号" % ("试运行" if args.dry_run else "已修复", n))
    if not args.dry_run:
        after = db.scalars(select(ElderlyProfile)).all()
        d2 = {}
        for e in after:
            d2.setdefault(e.bed_no, []).append(e.id)
        bad2 = {k: v for k, v in d2.items() if len(v) > 1}
        print("修复后：重复床号 %d 个" % len(bad2))
        for e in after[:6]:
            print("  %s 床  %s" % (e.bed_no, e.user.real_name if e.user else ""))
    db.close()


if __name__ == "__main__":
    main()

