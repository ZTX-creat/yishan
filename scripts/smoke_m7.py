# -*- coding: utf-8 -*-
"""M7 验收：配餐端份数 / 食材需求 / 特殊配餐 / 采购单导出
用法：起服务后 python scripts/smoke_m7.py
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


def call(method, path, token=None, raw=False):
    req = urllib.request.Request(BASE + path, method=method)
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            body = r.read().decode("utf-8")
            return r.status, (body if raw else json.loads(body)), dict(r.headers)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        try:
            return e.code, json.loads(body), {}
        except Exception:
            return e.code, body, {}


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("  [PASS] " if cond else "  [FAIL] ") + name + ("" if cond else "  -> %s" % (detail,)))


def login(u, p):
    req = urllib.request.Request(BASE + "/auth/login", method="POST",
                                 data=json.dumps({"username": u, "password": p}).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))["access_token"]


cater = login("cater01", "cater123")
nurse = login("nurse01", "nurse123")
zhang = login("zhang", "123456")

print("[1] 汇总总览")
st, ov, _ = call("GET", "/summary/overview", cater)
check("配餐可访问总览", st == 200, st)
print("    日期 %s  总份数 %d  食材种类 %d  未选 %d 人次  特殊配餐 %d 人"
      % (ov["menu_date"], ov["total_qty"], ov["ingredient_kinds"], ov["unordered_total"], ov["special_count"]))
check("总份数 > 0", ov["total_qty"] > 0, ov["total_qty"])
check("三餐都有数据", len(ov["meals"]) == 3, list(ov["meals"]))

print("\n[2] 按餐次的份数")
st, daily, _ = call("GET", "/summary/daily", cater)
check("份数接口可用", st == 200, st)
sum_by_meal = 0
for meal, v in daily["meals"].items():
    sum_by_meal += v["total_qty"]
    print("    %-9s 份数 %3d  菜品种类 %2d  已选 %3d 人  未选 %3d 人"
          % (meal, v["total_qty"], v["dish_kinds"], v["ordered_elders"], v["unordered_elders"]))
    check("%s 有份数与未选人数" % meal, v["total_qty"] > 0 and v["unordered_elders"] >= 0, v)
check("三餐份数之和 = 总览总份数", sum_by_meal == ov["total_qty"], (sum_by_meal, ov["total_qty"]))

print("\n[3] 食材需求（BOM 展开）")
st, ing, _ = call("GET", "/summary/ingredients", cater)
check("食材接口可用", st == 200, st)
print("    损耗率 %.0f%%，食材 %d 种" % (ing["loss_rate"] * 100, ing["total_items"]))
for it in ing["items"][:6]:
    print("      %-6s 用量 %7.2f  含损耗 %7.2f  采购 %6s %s"
          % (it["name"], it["demand"], it["demand_with_loss"], it["purchase_qty"], it["purchase_unit"]))
check("食材按类别分组", len(ing["by_category"]) >= 3, list(ing["by_category"]))
check("采购量不小于含损耗用量",
      all(it["purchase_qty"] >= it["demand_with_loss"] - 1e-6 for it in ing["items"]), "")
check("采购量是取整过的",
      all(abs(it["purchase_qty"] * 2 - round(it["purchase_qty"] * 2)) < 1e-6
          for it in ing["items"] if it["purchase_unit"] != "个"), "")

# 手算核对：大米 = Σ(份数 × 每份克数) × 1.08 / 1000
db_check = None
try:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from sqlalchemy import func as F
    from sqlalchemy import select as S
    from backend.db import SessionLocal
    from backend.models import DishIngredient, Ingredient, MealOrder, OrderItem, OrderStatus
    db = SessionLocal()
    rice_id = db.scalar(S(Ingredient.id).where(Ingredient.code == "rice"))
    grams = db.scalar(
        S(F.sum(OrderItem.qty * DishIngredient.amount_g))
        .select_from(OrderItem)
        .join(MealOrder, MealOrder.id == OrderItem.order_id)
        .join(DishIngredient, DishIngredient.dish_id == OrderItem.dish_id)
        .where(MealOrder.status != OrderStatus.cancelled,
               MealOrder.menu_date == __import__("datetime").date.today() + __import__("datetime").timedelta(days=1),
               DishIngredient.ingredient_id == rice_id)) or 0
    rice = next((x for x in ing["items"] if x["name"] == "大米"), None)
    if rice:
        expect = round(float(grams) / 1000, 2)
        print("    手算核对：大米 %s kg（库内 %d g）" % (expect, grams))
        check("大米需求与手算一致", abs(rice["demand"] - expect) < 0.02, (rice["demand"], expect))
    db.close()
except Exception as e:
    print("    核对跳过:", e)

print("\n[4] 特殊配餐清单")
st, sp, _ = call("GET", "/summary/special", cater)
check("特殊配餐接口可用", st == 200, st)
print("    需要特殊处理的老人：%d 人" % sp["total"])
check("存在需要特殊处理的老人", sp["total"] > 0, sp["total"])
if sp["items"]:
    one = sp["items"][0]
    print("    示例：%s（%s 床）限制 %s / 过敏 %s"
          % (one["name"], one["bed_no"],
             "、".join(r["name"] for r in one["restrictions"]) or "无",
             "、".join(a["name"] for a in one["allergens"]) or "无"))
    check("特殊配餐条目带限制明细", bool(one["restrictions"] or one["allergens"]), one)
print("    质地分组：%s" % (list(sp["texture_groups"].keys()) or "无"))

print("\n[5] 采购单导出")
st, csv, headers = call("GET", "/summary/purchase.csv", cater, raw=True)
check("CSV 可下载", st == 200, st)
check("Content-Type 是 CSV", "csv" in headers.get("content-type", ""), headers.get("content-type"))
lines = csv.strip().splitlines()
check("CSV 有表头", lines[0].lstrip("\ufeff").startswith("类别,食材"), lines[0][:30] if lines else "")
check("CSV 行数与食材种类匹配", len(lines) >= ing["total_items"], (len(lines), ing["total_items"]))

print("\n[6] 权限")
st, _, _ = call("GET", "/summary/daily", nurse)
check("护理不能看配餐汇总（403）", st == 403, st)
st, _, _ = call("GET", "/summary/overview", zhang)
check("老人不能看配餐汇总（403）", st == 403, st)

print("\n" + "=" * 60)
print(" 通过 %d 项，失败 %d 项" % (len(PASS), len(FAIL)))
for f in FAIL:
    print("   -", f)
print("=" * 60)
sys.exit(1 if FAIL else 0)

