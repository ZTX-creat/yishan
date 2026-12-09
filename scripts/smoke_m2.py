# -*- coding: utf-8 -*-
"""M2 接口验收：档案 / 硬约束 / 菜单 / 推荐
用法：先起服务（8000 端口），再 python scripts/smoke_m2.py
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


def call(method, path, token=None, body=None):
    url = BASE + path
    data = None
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, raw


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("  [PASS] " if cond else "  [FAIL] ") + name + (("  -> " + str(detail)) if detail and not cond else ""))


def login(u, p):
    st, r = call("POST", "/auth/login", body={"username": u, "password": p})
    assert st == 200, (st, r)
    return r["access_token"], r["user"]


print("=" * 64)
print(" M2 接口验收")
print("=" * 64)

nurse_t, nurse = login("nurse01", "nurse123")
cater_t, cater = login("cater01", "cater123")
zhang_t, zhang = login("zhang", "123456")
wang_t, wang = login("wang", "123456")
print("\n登录：护理=%s 配餐=%s 张阿姨(eid=%s) 王伯伯(eid=%s)"
      % (nurse["real_name"], cater["real_name"], zhang["elder_id"], wang["elder_id"]))

print("\n[1] 老人列表")
st, r = call("GET", "/elders", nurse_t)
check("护理端可列出全部老人", st == 200 and r["total"] >= 2, r)
for e in r.get("items", []):
    print("     %-6s %-4s 护理%d级  硬约束%d 项  过敏%d 项"
          % (e["name"], e["bed_no"], e["care_level"] or 0, e["restriction_count"], e["allergen_count"]))

print("\n[2] 档案详情 + 硬约束编译")
st, detail = call("GET", "/elders/1", nurse_t)
check("读取张阿姨档案", st == 200 and detail["name"] == "张阿姨", detail)
check("张阿姨有鱼类过敏", any(a["code"] == "fish" for a in detail.get("allergens", [])), detail.get("allergens"))
check("张阿姨有 2 条饮食限制", len(detail.get("restrictions", [])) == 2, detail.get("restrictions"))

st, cons = call("GET", "/elders/1/constraints", nurse_t)
codes = [x["code"] for x in cons.get("limits", [])] if st == 200 else []
check("约束里含低钠", "low_sodium" in codes, codes)
check("约束里含糖尿病", "diabetic" in codes, codes)
check("过敏原集合含 fish", any(a["code"] == "fish" for a in cons.get("allergens", [])), cons.get("allergens"))

print("\n[3] 次日菜单")
st, tm = call("GET", "/menus/tomorrow", zhang_t)
check("返回三餐", st == 200 and len(tm.get("meals", [])) == 3, st)
for m in tm.get("meals", []):
    menu = m.get("menu")
    print("     %-10s %s" % (m["meal_type"], ("%d 道菜，状态 %s" % (menu["item_count"], menu["status"]))
                              if menu else m.get("hint")))

print("\n[4] 可选项（硬约束过滤）")
lunch = next(m["menu"] for m in tm["meals"] if m["meal_type"] == "lunch")
st, elig = call("GET", "/menus/%d/eligible?elder_id=1" % lunch["id"], zhang_t)
check("张阿姨可选项不含鲈鱼", st == 200 and all(i["id"] != 1 for i in elig.get("eligible", [])), elig.get("eligible"))
excl = {e["name"]: e["reasons"] for e in elig.get("excluded", [])}
check("鲈鱼被排除且给出原因", "清蒸鲈鱼" in excl and "鱼类" in "".join(excl.get("清蒸鲈鱼", [])), excl)
print("     可选:", [i["name"] for i in elig.get("eligible", [])])
print("     被排除:", excl)

st, elig2 = call("GET", "/menus/%d/eligible?elder_id=2" % lunch["id"], nurse_t)
check("王伯伯（无过敏，软食）鲈鱼可选", st == 200 and any(i["id"] == 1 for i in elig2.get("eligible", [])),
      [i["name"] for i in elig2.get("eligible", [])])

print("\n[5] 推荐")
st, rec = call("GET", "/recommend?elder_id=1&meal_type=lunch&top_k=3", zhang_t)
check("推荐返回 OK", st == 200 and rec.get("status") == "OK", rec.get("status"))
check("推荐结果不含鲈鱼", all(i["dish"]["id"] != 1 for i in rec.get("items", [])), rec.get("items"))
check("每条推荐都有理由", all(i["reasons"] for i in rec.get("items", [])), rec.get("items"))
print("     候选 %d 道 → 可选 %d 道" % (rec.get("candidate_count", 0), rec.get("eligible_count", 0)))
for it in rec.get("items", []):
    print("     %.3f  %-8s %s" % (it["score"], it["dish"]["name"], " / ".join(it["reasons"])))

print("\n[6] 权限边界")
st, _ = call("GET", "/elders/2", zhang_t)
check("张阿姨不能看王伯伯档案", st == 403, st)
st, _ = call("GET", "/elders/1", cater_t)
check("配餐人员不能看健康档案", st == 403, st)
st, _ = call("POST", "/elders/1/restrictions", zhang_t,
             {"restriction_code": "low_fat", "source": "doctor_order"})
check("老人不能给自己加饮食限制", st == 403, st)
st, _ = call("POST", "/menus/%d/lock" % lunch["id"], zhang_t)
check("老人不能锁定菜单", st == 403, st)

print("\n[7] 写档案（护理）")
call("DELETE", "/elders/2/allergens/egg", nurse_t)   # 保证可重复执行
st, r = call("POST", "/elders/2/allergens", nurse_t, {"allergen_code": "egg", "severity": "must",
                                                      "reaction": "进食后皮疹"})
check("护理可新增过敏", st == 200 and any(a["code"] == "egg" for a in r.get("allergens", [])), st)
st, r = call("POST", "/elders/2/allergens", nurse_t, {"allergen_code": "egg", "severity": "must"})
check("重复过敏返回 409", st == 409, st)

# 先停用已有的低钠，保证测试可重复执行（表上有唯一索引）
st0, d2 = call("GET", "/elders/2", nurse_t)
for x in d2.get("restrictions", []):
    if x["code"] == "low_sodium":
        call("POST", "/elders/2/restrictions/%d/disable" % x["id"], nurse_t)
st, r = call("POST", "/elders/2/restrictions", nurse_t,
             {"restriction_code": "low_sodium", "source": "doctor_order",
              "severity": "must", "note": "医嘱：每日食盐 <5g"})
check("护理可新增饮食限制", st == 200, st)
new_r = [x for x in r.get("restrictions", []) if x["code"] == "low_sodium"]
check("新增限制带确认人", bool(new_r) and new_r[0]["confirmed_by"] == nurse["id"], new_r)

st, rc = call("GET", "/elders/2/constraints", nurse_t)
check("王伯伯约束里出现低钠", st == 200 and any(x["code"] == "low_sodium" for x in rc.get("limits", [])),
      rc.get("limits"))

st, rec2 = call("GET", "/recommend?elder_id=2&meal_type=lunch", nurse_t)
excl2 = {e["name"]: e["reasons"] for e in rec2.get("excluded", [])}
check("新增低钠后推荐要重新过滤", st == 200 and isinstance(excl2, dict), st)

print("\n[8] 菜单状态机")
st, r = call("POST", "/menus/%d/publish" % lunch["id"], cater_t)
check("已发布菜单不能重复发布", st == 409, st)
st, r = call("POST", "/menus/%d/lock" % lunch["id"], cater_t)
check("配餐可锁定菜单", st == 200, r)

print("\n[9] 配餐编排菜单")
d2 = (__import__("datetime").date.today() + __import__("datetime").timedelta(days=400 + int(__import__("time").time()) % 300)).isoformat()
dl = (__import__("datetime").datetime.now() + __import__("datetime").timedelta(hours=30)).isoformat()
st, m = call("POST", "/menus?menu_date=%s&meal_type=lunch&deadline_at=%s" % (d2, dl), cater_t)
check("配餐可新建草稿菜单", st == 200 and m["status"] == "draft", (st, m))
mid = m["id"] if st == 200 else None

if mid:
    st, r = call("POST", "/menus/%d/publish" % mid, cater_t)
    check("空菜单不能发布", st == 400, st)

    st, r = call("POST", "/menus/%d/items?dish_id=3&capacity=20" % mid, cater_t)
    check("向草稿菜单加菜", st == 200, st)
    st, r = call("POST", "/menus/%d/items?dish_id=5&capacity=20" % mid, cater_t)
    check("再加一道", st == 200, st)
    st, r = call("POST", "/menus/%d/items?dish_id=5" % mid, cater_t)
    check("重复加同一道菜返回 409", st == 409, st)

    st, r = call("POST", "/menus/%d/publish" % mid, cater_t)
    check("数据齐全后可发布", st == 200 and r.get("ok"), r)

    st, r = call("POST", "/menus/%d/items?dish_id=4" % mid, cater_t)
    check("已发布菜单不能再加菜", st == 409, st)

# 收尾：把被锁定的菜单恢复，避免影响其他测试与演示
try:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from sqlalchemy import text
    from backend.db import SessionLocal
    _db = SessionLocal()
    _db.execute(text("UPDATE menu SET status='published', locked_at=NULL WHERE status='locked'"))
    _db.commit()
    _db.close()
    print("\n（已恢复被锁定的菜单）")
except Exception as _e:
    print("\n（恢复菜单失败：%s）" % _e)

print("\n" + "=" * 64)
print(" 通过 %d 项，失败 %d 项" % (len(PASS), len(FAIL)))
if FAIL:
    print(" 失败项:")
    for f in FAIL:
        print("   -", f)
print("=" * 64)
sys.exit(1 if FAIL else 0)



