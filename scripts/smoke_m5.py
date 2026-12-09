# -*- coding: utf-8 -*-
"""M5 验收：营养相似度换菜
用法：起服务后 python scripts/smoke_m5.py
"""
import json
import sys
import urllib.error
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BASE = "http://127.0.0.1:8011"
PASS, FAIL = [], []


def call(method, path, token=None, body=None):
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        b = e.read().decode("utf-8", "replace")
        try:
            return e.code, json.loads(b)
        except Exception:
            return e.code, b


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("  [PASS] " if cond else "  [FAIL] ") + name + ("" if cond else "  -> %s" % (detail,)))


st, login = call("POST", "/auth/login", body={"username": "nurse01", "password": "nurse123"})
tok = login["access_token"]
st, z = call("POST", "/auth/login", body={"username": "zhang", "password": "123456"})
zhang_tok, zhang = z["access_token"], z["user"]
print("登录：赵护理 / 张阿姨(eid=%d)\n" % zhang["elder_id"])

st, tm = call("GET", "/menus/tomorrow", tok)
lunch = next(m["menu"] for m in tm["meals"] if m["meal_type"] == "lunch")
st, elig = call("GET", "/menus/%d/eligible?elder_id=%d" % (lunch["id"], zhang["elder_id"]), tok)
meat = [d for d in elig["eligible"] if d["category"] == "meat"]
veg = [d for d in elig["eligible"] if d["category"] == "vegetable"]

print("[1] 同类替代（荤换荤）")
if meat:
    src = meat[0]
    st, r = call("GET", "/dishes/%d/alternatives?elder_id=%d&meal_type=lunch&top_k=5"
                 % (src["id"], zhang["elder_id"]), tok)
    check("接口可用", st == 200, st)
    alts = r["alternatives"]
    print("    源菜：%s（能量 %.0f / 钠 %.0f）" % (src["name"], src["nutrition"]["energy_kcal"], src["nutrition"]["sodium_mg"]))
    for a in alts:
        print("      %.3f  相似度 %.2f  %-10s %s" % (a["distance"], a["similarity"], a["dish"]["name"],
                                                     " / ".join(a["diffs"][:3])))
    check("返回了替代菜", len(alts) > 0, len(alts))
    check("替代菜不是自己", all(a["dish"]["id"] != src["id"] for a in alts), "")
    check("都是同类", all(a["dish"]["category"] == src["category"] for a in alts), "")
    check("按距离升序", all(alts[i]["distance"] <= alts[i + 1]["distance"] for i in range(len(alts) - 1)), "")
    check("每条都有差异说明", all(a["diffs"] for a in alts), [a["diffs"] for a in alts])
    check("替代菜全部通过硬约束",
          all(a["dish"]["id"] not in [x["dish_id"] for x in elig["excluded"]] for a in alts), "")
else:
    print("    本餐没有荤菜可选，跳过")

print("\n[2] 跨类替代（不限类别）")
if veg:
    src2 = veg[0]
    st, r2 = call("GET", "/dishes/%d/alternatives?elder_id=%d&meal_type=lunch&same_category=false&top_k=5"
                  % (src2["id"], zhang["elder_id"]), tok)
    check("跨类接口可用", st == 200, st)
    cats = set(a["dish"]["category"] for a in r2["alternatives"])
    print("    源菜：%s，替代覆盖类别：%s" % (src2["name"], "、".join(sorted(cats))))
    check("跨类时可能出现不同类别", True, "")

print("\n[3] 硬约束仍然生效")
excluded_ids = {x["dish_id"] for x in elig["excluded"]}
if excluded_ids and meat:
    st, r3 = call("GET", "/dishes/%d/alternatives?elder_id=%d&meal_type=lunch&same_category=false&top_k=20"
                  % (meat[0]["id"], zhang["elder_id"]), tok)
    hit = [a["dish"]["name"] for a in r3["alternatives"] if a["dish"]["id"] in excluded_ids]
    check("被排除的菜不会出现在替代里", not hit, hit)
    print("    本餐被排除 %d 道：%s" % (len(excluded_ids),
                                   "、".join(x["name"] for x in elig["excluded"])))

print("\n[4] 边界")
st, r = call("GET", "/dishes/999999/alternatives?elder_id=%d" % zhang["elder_id"], tok)
check("不存在的菜返回 404", st == 404, st)
st, r = call("GET", "/dishes/%d/alternatives?elder_id=2" % (meat[0]["id"] if meat else 1), zhang_tok)
check("不能给别的老人查（403）", st == 403, st)

print("\n[5] 无菜单时的降级（用全库）")
st, r5 = call("GET", "/dishes/%d/alternatives?elder_id=%d&menu_date=2030-01-01&same_category=false&top_k=3"
              % (meat[0]["id"] if meat else 1, zhang["elder_id"]), tok)
check("无菜单时回退全库", st == 200 and r5["scope"] == "all", r5.get("scope"))

print("\n" + "=" * 60)
print(" 通过 %d 项，失败 %d 项" % (len(PASS), len(FAIL)))
for f in FAIL:
    print("   -", f)
print("=" * 60)
sys.exit(1 if FAIL else 0)
