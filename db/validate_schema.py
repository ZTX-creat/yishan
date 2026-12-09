# -*- coding: utf-8 -*-
"""schema.sql 静态校验：括号配平、引用的表是否已定义、语句计数。
无 PostgreSQL 环境时的最低保障，不能替代真实建库。"""
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

SQL = Path(__file__).with_name("schema.sql")
text = SQL.read_text(encoding="utf-8")

text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
lines = [ln.split("--")[0] if not ln.strip().startswith("--") else "" for ln in text.splitlines()]
clean = "\n".join(lines)

stmts = [s.strip() for s in clean.split(";") if s.strip()]

tables, views, types = [], [], []
for s in stmts:
    m = re.match(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([a-z_][a-z0-9_]*)", s, re.I)
    if m:
        tables.append(m.group(1).lower())
    m = re.match(r"CREATE\s+OR\s+REPLACE\s+VIEW\s+([a-z_][a-z0-9_]*)", s, re.I)
    if m:
        views.append(m.group(1).lower())
    m = re.match(r"CREATE\s+TYPE\s+([a-z_][a-z0-9_]*)", s, re.I)
    if m:
        types.append(m.group(1).lower())

errors = []

# 1) 括号配平
for s in stmts:
    if s.count("(") != s.count(")"):
        errors.append("括号不配平: %s... (%d vs %d)" % (s[:70], s.count("("), s.count(")")))

# 2) 外键目标必须存在
known = set(tables)
for s in stmts:
    for ref in re.findall(r"REFERENCES\s+([a-z_][a-z0-9_]*)", s, re.I):
        if ref.lower() not in known:
            errors.append("引用了未定义的表: %s (在 %s...)" % (ref, s[:60]))

# 3) 建表顺序：CREATE TABLE 语句里引用的表必须已建（ALTER 补外键的除外）
seen = set()
for s in stmts:
    m = re.match(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([a-z_][a-z0-9_]*)", s, re.I)
    if m:
        me = m.group(1).lower()
        for ref in re.findall(r"REFERENCES\s+([a-z_][a-z0-9_]*)", s, re.I):
            if ref.lower() not in seen and ref.lower() != me:
                errors.append("%s 建表时引用了尚未创建的表 %s" % (me, ref))
        seen.add(me)

# 4) 重复定义
dup = sorted({t for t in tables if tables.count(t) > 1})

print("语句数        : %d" % len(stmts))
print("CREATE TYPE   : %2d  %s" % (len(types), ", ".join(types)))
print("CREATE TABLE  : %2d" % len(tables))
print("CREATE VIEW   : %2d  %s" % (len(views), ", ".join(views)))
print("重复表名      : %s" % (dup if dup else "无"))
print("-" * 62)
if errors:
    print("[FAIL] 发现 %d 个问题:" % len(errors))
    for e in errors:
        print("   -", e)
    sys.exit(1)
print("[OK] 结构校验通过（括号 / 外键目标 / 建表顺序 / 重名）")
