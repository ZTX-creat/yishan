# -*- coding: utf-8 -*-
"""M8 验收：截止后临时调整（护理发起 → 配餐确认 → 留痕 → 汇总增量）
用法：起服务后 python scripts/smoke_m8.py
"""
import json
import os
import sys
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from sqlalchemy import select, text
from backend.db import SessionLocal
from backend.models import AuditLog, MealOrder, MealType

BASE = "http://127.0.0.1:8011"
PASS, FAIL = [], []


def call(method, path, token=None, body=None):
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, raw


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("  [PASS] " if cond else "  [FAIL] ") + name + ("" if cond else "  -> %s" % (detail,)))


def login(u, p):
    req = urllib.request.Request(BASE + "/auth/login", method="POST",
                                 data=json.dumps({"username": u, "password": p}).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


zn = login("zhang", "123456")
z_tok, z_uid = zn["access_token"], zn["user"]["elder_id"]
nurse = login("nurse01", "nurse123")["access_token"]
cater = login("cater01", "cater123")["access_token"]

print("[0] 准备：张阿姨先正常选午餐")
# 用后天（截止时间在明天 20:00，尚未到），避免受当前时刻影响
import datetime as _dt
D2 = (_dt.date.today() + _dt.timedelta(days=2)).isoformat()
st, lst = call("GET", "/menus?start=%s&end=%s&meal_type=lunch" % (D2, D2), z_tok)
cand = [m for m in lst["items"] if m["meal_type"] == "lunch"]
if not cand:
    print("    找不到 %s 的午餐菜单，先跑 fill_future_menus.py --days 3" % D2)
    sys.exit(2)
lunch = cand[0]
st, tm = call("GET", "/menus?start=%s&end=%s" % (D2, D2), z_tok)
date2 = D2
st, elig = call("GET", "/menus/%d/eligible?elder_id=%d" % (lunch["id"], z_uid), z_tok)
ids = [d["id"] for d in elig["eligible"][:2]]
st, order = call("POST", "/orders/submit", z_tok,
                 {"menu_date": date2, "meal_type": "lunch", "dish_ids": ids})
check("截止前正常选餐", st == 200, st)
order_id = order["id"]
print("    订单 %d，选了 %d 道" % (order_id, len(ids)))

print("\n[1] 未截止时不允许提调整申请")
st, r = call("POST", "/adjustments", nurse,
             {"order_id": order_id, "dish_ids": ids[:1], "reason_type": "family_request",
              "reason": "家属临时要求"})
check("未截止提交被拒（409）", st == 409, (st, r))

print("\n[2] 截止后再提交")
st, r = call("POST", "/menus/%d/lock" % lunch["id"], cater)
check("配餐锁定午餐菜单", st == 200, st)

alt = [d["id"] for d in elig["eligible"][2:4]] or [d["id"] for d in elig["eligible"]]
st, adj = call("POST", "/adjustments", nurse,
               {"order_id": order_id, "dish_ids": alt, "reason_type": "condition_change",
                "reason": "血压升高，医嘱改为清淡少盐"})
check("护理可发起调整申请", st == 200 and adj["status"] == "pending", (st, adj))
adj_id = adj.get("id")
print("    申请 %s：%s → %s" % (adj_id,
      "、".join(x["name"] for x in adj["before"]), "、".join(x["name"] for x in adj["after"])))

st, r2 = call("POST", "/adjustments", nurse,
              {"order_id": order_id, "dish_ids": alt, "reason_type": "other", "reason": "再提一次"})
check("同一订单重复提交被拒（409）", st == 409, st)

st, r3 = call("POST", "/adjustments", nurse,
              {"order_id": order_id, "dish_ids": alt, "reason_type": "other", "reason": ""})
check("原因为空被拒（422/400）", st in (400, 422), st)

print("\n[3] 配餐处理")
st, pend = call("GET", "/adjustments?status=pending", cater)
check("配餐能看到待办", st == 200 and any(x["id"] == adj_id for x in pend["items"]), pend.get("total"))

st, ok = call("POST", "/adjustments/%d/approve" % adj_id, cater, {"note": "已安排厨房"})
check("配餐可确认", st == 200 and ok["status"] == "approved", (st, ok))

st, mine = call("GET", "/orders/elder/%d?menu_date=%s" % (z_uid, date2), nurse)
ml = next(m for m in mine["meals"] if m["meal_type"] == "lunch")
now_ids = [i["dish"]["id"] for i in ml["order"]["items"]]
check("订单菜品已按申请更新", now_ids == alt, (now_ids, alt))
check("订单状态变为 adjusted", ml["order"]["status"] == "adjusted", ml["order"]["status"])

print("\n[4] 留痕")
db = SessionLocal()
logs = db.scalars(select(AuditLog).where(AuditLog.action == "adjustment.approve",
                                         AuditLog.target_id == order_id)).all()
check("写了审计日志", len(logs) >= 1, len(logs))
if logs:
    lg = logs[-1]
    print("    操作人=%s 原因=%s" % (lg.operator_id, (lg.reason or "")[:20]))
    check("日志带前后快照", bool(lg.before_data) and bool(lg.after_data), "")

print("\n[5] 汇总里的计划外增量")
st, ov = call("GET", "/summary/overview?menu_date=%s" % date2, cater)
ex = ov.get("extra", {})
check("总览带 extra 字段", "extra" in ov, list(ov))
print("    计划外 %d 种菜品，合计 +%d 份" % (ex.get("count", 0), ex.get("total", 0)))
check("出现了计划外增量", ex.get("total", 0) > 0, ex)
if ex.get("dishes"):
    for x in ex["dishes"]:
        print("      %s %+d 份" % (x["name"], x["delta"]))

st, e2 = call("GET", "/summary/extra?menu_date=%s" % date2, cater)
check("/summary/extra 可用", st == 200 and e2["total_extra"] > 0, st)

print("\n[6] 拒绝流程")
st, adj2 = call("POST", "/adjustments", nurse,
                {"order_id": order_id, "dish_ids": ids[:1], "reason_type": "family_request",
                 "reason": "家属想换回原来的"})
check("已确认的订单可再提新申请", st == 200, (st, adj2))
adj2_id = adj2.get("id")

st, r = call("POST", "/adjustments/%d/reject" % adj2_id, cater, {"note": ""})
check("拒绝必须写说明（400）", st == 400, st)

st, r = call("POST", "/adjustments/%d/reject" % adj2_id, cater, {"note": "备料已出，无法更换"})
check("配餐可拒绝并留说明", st == 200 and r["status"] == "rejected", (st, r))

st, mine2 = call("GET", "/orders/elder/%d?menu_date=%s" % (z_uid, date2), nurse)
ml2 = next(m for m in mine2["meals"] if m["meal_type"] == "lunch")
check("拒绝后订单不变", [i["dish"]["id"] for i in ml2["order"]["items"]] == alt, "")

print("\n[7] 权限")
st, _ = call("GET", "/adjustments", z_tok)
check("老人不能看调整单（403）", st == 403, st)
st, _ = call("POST", "/adjustments/%d/approve" % adj_id, nurse, {"note": "x"})
check("护理不能自己批准（403）", st == 403, st)

# 恢复菜单状态，避免影响后续演示
db.execute(text("UPDATE menu SET status='published', locked_at=NULL WHERE id=:i"), {"i": lunch["id"]})
db.commit()
db.close()
print("\n（已把午餐菜单恢复为 published）")

print("\n" + "=" * 60)
print(" 通过 %d 项，失败 %d 项" % (len(PASS), len(FAIL)))
for f in FAIL:
    print("   -", f)
print("=" * 60)
sys.exit(1 if FAIL else 0)


