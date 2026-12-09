# -*- coding: utf-8 -*-
"""前端 + 订单接口验收
用法：起服务后 python scripts/smoke_web.py
"""
import json
import os
import sys
import urllib.error
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BASE = "http://127.0.0.1:8011"
PASS, FAIL = [], []


def http(method, path, token=None, body=None, raw=False):
    data = None
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None
    opener = urllib.request.build_opener(NoRedirect)
    try:
        with opener.open(req, timeout=15) as r:
            b = r.read()
            return r.status, (b.decode("utf-8", "replace") if raw else json.loads(b.decode("utf-8")))
    except urllib.error.HTTPError as e:
        b = e.read().decode("utf-8", "replace")
        if raw:
            return e.code, b
        try:
            return e.code, json.loads(b)
        except Exception:
            return e.code, b


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("  [PASS] " if cond else "  [FAIL] ") + name + ("" if cond else "  -> %s" % (detail,)))


# 前置：确保明天菜单处于可提交状态（其他测试可能锁过）
try:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from sqlalchemy import text
    from backend.db import SessionLocal
    _db = SessionLocal()
    _db.execute(text("UPDATE menu SET status='published', locked_at=NULL "
                     "WHERE status='locked' AND menu_date >= date('now')"))
    _db.commit()
    _db.close()
except Exception:
    pass

print("=" * 60)
print(" 前端 + 订单验收")
print("=" * 60)

print("\n[1] 静态页与重定向")
st, html = http("GET", "/", raw=True)
check("根路径重定向到 /app/", st in (302, 307, 308), st)
st, html = http("GET", "/app/", raw=True)
check("/app/ 返回 200", st == 200, st)
check("页面含标题「颐膳」", "颐膳" in html, html[:80])
check("引用了 app.js", "app.js" in html, "")
st, js = http("GET", "/app/app.js", raw=True)
check("app.js 可访问", st == 200 and "viewMeal" in js, st)
st, css = http("GET", "/app/style.css", raw=True)
check("style.css 可访问", st == 200 and "--navy" in css, st)

print("\n[2] 老人登录与餐单")
st, login = http("POST", "/auth/login", body={"username": "zhang", "password": "123456"})
check("张阿姨登录", st == 200, st)
tok = login["access_token"]
eid = login["user"]["elder_id"]
st, tm = http("GET", "/menus/tomorrow", tok)
check("次日三餐可读", st == 200 and len(tm.get("meals", [])) == 3, st)
lunch = next(m["menu"] for m in tm["meals"] if m["meal_type"] == "lunch")
print("    午餐菜单 id=%d，共 %d 道" % (lunch["id"], lunch["item_count"]))

st, elig = http("GET", "/menus/%d/eligible?elder_id=%d" % (lunch["id"], eid), tok)
check("可选项接口", st == 200 and elig["eligible_count"] > 0, elig.get("eligible_count"))
print("    可选 %d 道，排除 %d 道" % (elig["eligible_count"], elig["excluded_count"]))

print("\n[3] 提交选餐")
picked = [d["id"] for d in elig["eligible"][:2]]
st, order = http("POST", "/orders/submit", tok,
                 {"menu_date": tm["date"], "meal_type": "lunch", "dish_ids": picked})
check("提交成功", st == 200 and len(order.get("items", [])) == 2, (st, order))
oid = order.get("id")

st, mine = http("GET", "/orders/mine", tok)
ml = next(m for m in mine["meals"] if m["meal_type"] == "lunch")
check("我的选餐能查到", ml["order"] is not None and len(ml["order"]["items"]) == 2, ml)

print("\n[4] 幂等：再次提交是覆盖不是新建")
picked2 = [elig["eligible"][0]["id"]]
st, order2 = http("POST", "/orders/submit", tok,
                  {"menu_date": tm["date"], "meal_type": "lunch", "dish_ids": picked2})
check("同 id 覆盖", st == 200 and order2["id"] == oid and len(order2["items"]) == 1, (st, order2.get("id"), oid))

print("\n[5] 二次校验：绕过前端直接提交违规菜品")
bad_dish = None
if elig["excluded"]:
    bad_dish = elig["excluded"][0]
if bad_dish:
    st, r = http("POST", "/orders/submit", tok,
                 {"menu_date": tm["date"], "meal_type": "lunch", "dish_ids": [bad_dish["dish_id"]]})
    check("违规菜品被后端拒绝", st == 400, (st, r))
    print("    拒绝原因：%s" % (r.get("detail", {}).get("blocked", [{}])[0].get("reasons", ["-"])[0] if isinstance(r.get("detail"), dict) else r))
else:
    print("    （没有可排除的菜，跳过）")

print("\n[6] 边界")
st, r = http("POST", "/orders/submit", tok, {"menu_date": tm["date"], "meal_type": "lunch", "dish_ids": []})
check("空选餐被拒绝", st == 422 or st == 400, st)
st, r = http("POST", "/orders/submit", tok,
             {"menu_date": tm["date"], "meal_type": "lunch", "dish_ids": [999999]})
check("不存在的菜品被拒绝", st == 400, st)
st, r = http("GET", "/orders/mine")
check("无 token 被拒绝", st == 401 or st == 403, st)

print("\n" + "=" * 60)
print(" 通过 %d 项，失败 %d 项" % (len(PASS), len(FAIL)))
for f in FAIL:
    print("   -", f)
print("=" * 60)
sys.exit(1 if FAIL else 0)

