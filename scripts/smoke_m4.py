# -*- coding: utf-8 -*-
"""M4 验收：协同过滤接入 + 融合排序 + 组合约束"""
import json
import sys
import urllib.error
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BASE = "http://127.0.0.1:8011"
PASS, FAIL = [], []


def call(method, path, token=None, body=None):
    req = urllib.request.Request(BASE + path, method=method)
    data = None
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        req.data = data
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


st, login = call("POST", "/auth/login", body={"username": "nurse01", "password": "nurse123"})
tok = login["access_token"]
print("登录：赵护理\n")

st, elders = call("GET", "/elders", tok)
with_hist = [e for e in elders["items"] if e["username"].startswith("elder")]
cold = [e for e in elders["items"] if e["username"] in ("zhang", "wang")]
print("老人总数 %d，其中有历史行为 %d 人" % (elders["total"], len(with_hist)))

print("\n[1] 有历史行为的老人：CF 应当生效")
e1 = with_hist[0]
st, r1 = call("GET", "/recommend?elder_id=%d&meal_type=lunch&top_k=3" % e1["id"], tok)
check("推荐返回 OK", st == 200 and r1.get("status") == "OK", r1)
w = r1["model"]["weights"]
print("    %s（%d 条历史）权重: cf=%.2f content=%.2f pop=%.2f nut=%.2f  cf_ready=%s"
      % (e1["name"], r1["model"]["n_history"], w["cf"], w["content"], w["pop"], w["nutrition"],
         r1["model"]["cf_ready"]))
check("CF 工件已加载", r1["model"]["cf_ready"] is True, r1["model"])
check("CF 权重 > 0", w["cf"] > 0, w)
for it in r1["items"]:
    print("      %.3f  %-8s [cf %.2f 内容 %.2f 热度 %.2f 营养 %.2f] %s"
          % (it["score"], it["dish"]["name"], it["components"]["cf"], it["components"]["content"],
             it["components"]["pop"], it["components"]["nutrition"], " / ".join(it["reasons"])))
check("每条都有分量拆解", all(it.get("components") for it in r1["items"]), r1["items"])

print("\n[2] 冷启动老人（无行为）：CF 权重应降到 0")
e2 = cold[0]
st, r2 = call("GET", "/recommend?elder_id=%d&meal_type=lunch&top_k=3" % e2["id"], tok)
w2 = r2["model"]["weights"]
print("    %s（%d 条历史）权重: cf=%.2f content=%.2f"
      % (e2["name"], r2["model"]["n_history"], w2["cf"], w2["content"]))
check("冷启动 CF 权重为 0", w2["cf"] == 0, w2)
check("冷启动权重转移给内容", abs(w2["content"] - 0.80) < 0.01, w2)

print("\n[3] 组合约束：同一餐不重复类别")
cats = [it["dish"]["category"] for it in r1["items"]]
cap = {"staple": 1, "meat": 1, "soup": 1, "porridge": 1, "egg": 1, "bean": 1}
viol = {c: cats.count(c) for c in set(cats) if cap.get(c) and cats.count(c) > cap[c]}
check("没有违反类别上限", not viol, viol)

print("\n[4] 不同老人拿到不同推荐")
names1 = [it["dish"]["name"] for it in r1["items"]]
names2 = [it["dish"]["name"] for it in r2["items"]]
print("    %s -> %s" % (e1["name"], names1))
print("    %s -> %s" % (e2["name"], names2))
check("两位老人的首选菜不同", names1[0] != names2[0] if names1 and names2 else False,
      (names1, names2))

print("\n[5] 硬约束仍然优先")
st, cons = call("GET", "/elders/%d/constraints" % e1["id"], tok)
excluded_names = {x["name"] for x in r1["excluded"]}
print("    %s 被排除 %d 道：%s" % (e1["name"], len(r1["excluded"]),
                                ", ".join("%s(%s)" % (x["name"], x["reasons"][0]) for x in r1["excluded"])))
check("被排除的菜不在推荐里", not (set(names1) & excluded_names), (names1, excluded_names))

print("\n" + "=" * 62)
print(" 通过 %d 项，失败 %d 项" % (len(PASS), len(FAIL)))
if FAIL:
    for f in FAIL:
        print("   -", f)
print("=" * 62)
sys.exit(1 if FAIL else 0)
