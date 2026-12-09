# -*- coding: utf-8 -*-
"""过敏原「已核验 / 未核验」语义验收
核心断言：
  1. 空过敏原清单 + 已核验  → 对过敏老人是安全的（放行）
  2. 空过敏原清单 + 未核验  → 对过敏老人必须排除（无法核验 ≠ 安全）
  3. 没过敏的老人不受「未核验」影响（他本来就没有需要比对的过敏原）
"""
import json
import os
import sys
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from sqlalchemy import text
from backend.db import SessionLocal

BASE = "http://127.0.0.1:8011"
PASS, FAIL = [], []


def call(path, token=None):
    req = urllib.request.Request(BASE + path)
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))


def login(u, p):
    req = urllib.request.Request(BASE + "/auth/login", method="POST",
                                 data=json.dumps({"username": u, "password": p}).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("  [PASS] " if cond else "  [FAIL] ") + name + ("" if cond else "  -> %s" % (detail,)))


nurse = login("nurse01", "nurse123")["access_token"]
cater = login("cater01", "cater123")["access_token"]

print("[0] 迁移结果")
db = SessionLocal()
cols = [r[1] for r in db.execute(text("PRAGMA table_info(dish)"))]
check("dish 表已有 allergen_checked 字段", "allergen_checked" in cols, cols)
n_checked = db.execute(text("SELECT COUNT(*) FROM dish WHERE allergen_checked = 1")).scalar()
n_total = db.execute(text("SELECT COUNT(*) FROM dish")).scalar()
print("    已核验 %d / %d 道" % (n_checked, n_total))
check("已有菜品被回填为已核验", n_checked == n_total, (n_checked, n_total))

st, tm = call("/menus/tomorrow", nurse)
lunch = next(m["menu"] for m in tm["meals"] if m["meal_type"] == "lunch")

# 挑一道「当前对张阿姨可选、且本来不含过敏原」的菜
st, elig = call("/menus/%d/eligible?elder_id=1" % lunch["id"], nurse)
target = None
for d in elig["eligible"]:
    if not d["allergens"]:
        target = d
        break
check("能找到一道无过敏原的菜", target is not None, "")
if target is None:
    print("跳过后续"); sys.exit(1)
print("    目标菜：%s（id=%d），已核验=%s" % (target["name"], target["id"], target["allergen_checked"]))
check("接口返回了 allergen_checked", target["allergen_checked"] is True, target.get("allergen_checked"))

print("\n[1] 改成「未核验」后，过敏老人应当被排除")
db.execute(text("UPDATE dish SET allergen_checked = 0 WHERE id = :i"), {"i": target["id"]})
db.commit()

st, e1 = call("/menus/%d/eligible?elder_id=1" % lunch["id"], nurse)
names = [d["name"] for d in e1["eligible"]]
excl = {x["name"]: x["reasons"] for x in e1["excluded"]}
check("张阿姨（鱼类过敏）可选里不再有它", target["name"] not in names, names)
check("出现在排除列表且原因是过敏原未标注",
      target["name"] in excl and any("过敏原未标注" in r for r in excl.get(target["name"], [])),
      excl.get(target["name"]))

print("\n[2] 没过敏的老人不受影响")
no_allergy = db.execute(text("""
    SELECT e.id FROM elderly_profile e
    WHERE NOT EXISTS (SELECT 1 FROM user_allergen a
                      WHERE a.elder_id = e.id AND a.is_active = 1)
    ORDER BY e.id LIMIT 1
""")).scalar()
check("找到一个没有任何过敏记录的老人", no_allergy is not None, no_allergy)
st, e2 = call("/menus/%d/eligible?elder_id=%d" % (lunch["id"], no_allergy), nurse)
names2 = [d["name"] for d in e2["eligible"]]
print("    对照老人 id=%d，可选 %d 道" % (no_allergy, len(names2)))
check("没有过敏的老人仍可选这道菜", target["name"] in names2, names2[:6])

print("\n[3] 发布校验会拦住未核验的菜")
# 新建一个未来日期菜单并加入这道未核验的菜
import datetime as dt
d2 = (dt.date.today() + dt.timedelta(days=500 + int(__import__("time").time()) % 200)).isoformat()
dl = (dt.datetime.now() + dt.timedelta(days=30)).isoformat()
req = urllib.request.Request(
    BASE + "/menus?menu_date=%s&meal_type=lunch&deadline_at=%s" % (d2, dl),
    method="POST", headers={"Authorization": "Bearer " + cater})
try:
    with urllib.request.urlopen(req, timeout=15) as r:
        mid = json.loads(r.read().decode("utf-8"))["id"]
except urllib.error.HTTPError as e:
    print("    建菜单失败（可能是权限）:", e.code)
    mid = None

if mid:
    req = urllib.request.Request(
        BASE + "/menus/%d/items?dish_id=%d&capacity=10" % (mid, target["id"]),
        method="POST", headers={"Authorization": "Bearer " + cater})
    try:
        urllib.request.urlopen(req, timeout=15).read()
    except urllib.error.HTTPError as e:
        print("    加菜失败:", e.code)
    req = urllib.request.Request(BASE + "/menus/%d/publish" % mid, method="POST",
                                 headers={"Authorization": "Bearer " + cater})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            check("含未核验菜的菜单不该发布成功", False, r.status)
    except urllib.error.HTTPError as e:
        body = json.loads(e.read().decode("utf-8"))
        detail = body.get("detail", {})
        errs = detail.get("errors", []) if isinstance(detail, dict) else []
        check("含未核验菜的菜单被拒绝发布", e.code == 400, e.code)
        check("错误信息点名了过敏原未核验",
              any("过敏原未核验" in x for x in errs), errs)

print("\n[4] 改回已核验后恢复正常")
db.execute(text("UPDATE dish SET allergen_checked = 1 WHERE id = :i"), {"i": target["id"]})
db.commit()
st, e3 = call("/menus/%d/eligible?elder_id=1" % lunch["id"], nurse)
check("恢复后张阿姨又能选它", target["name"] in [d["name"] for d in e3["eligible"]], "")
db.close()

print("\n" + "=" * 60)
print(" 通过 %d 项，失败 %d 项" % (len(PASS), len(FAIL)))
for f in FAIL:
    print("   -", f)
print("=" * 60)
sys.exit(1 if FAIL else 0)

