# -*- coding: utf-8 -*-
"""后端连通性与编码验证（用标准库 urllib，不依赖 requests）"""
import json
import sys
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BASE = "http://127.0.0.1:8011"


def get(path, token=None):
    req = urllib.request.Request(BASE + path)
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=10) as r:
        raw = r.read()
        return r.status, raw


def post(path, payload):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(BASE + path, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.status, r.read()


st, raw = get("/health")
print("GET /health ->", st)
print("  原始字节前 120:", raw[:120])
health = json.loads(raw.decode("utf-8"))
print("  UTF-8 解码成功 ✓  database =", health["database"])
print("  中文是否完好：", "✓" if "dsh大肥鱼" in health["database"] else "✗ 有乱码")

st, raw = post("/auth/login", {"username": "zhang", "password": "123456"})
login = json.loads(raw.decode("utf-8"))
print("\nPOST /auth/login ->", st)
print("  中文姓名:", login["user"]["real_name"], "✓" if login["user"]["real_name"] == "张阿姨" else "✗")
print("  elder_id:", login["user"]["elder_id"])

st, raw = get("/auth/me", login["access_token"])
me = json.loads(raw.decode("utf-8"))
print("\nGET /auth/me ->", st, "| roles:", me["roles"], "| name:", me["real_name"])
