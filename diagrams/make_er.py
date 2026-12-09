# -*- coding: utf-8 -*-
"""颐膳 YiShan · ER 图生成器（Pillow）
输出：er_00_overview.png + 6 张领域 ER 图 + 联系表
运行：python make_er.py
"""
import os
from PIL import Image, ImageDraw, ImageFont

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = BASE

# ---------------- 配色 ----------------
BG = (245, 247, 250)
WHITE = (255, 255, 255)
INK = (24, 33, 45)
MUTED = (110, 122, 138)
LIGHT = (150, 160, 174)
BORDER = (206, 214, 226)
LINE = (166, 178, 194)
PKC = (176, 122, 38)      # 主键底色
FKC = (56, 92, 138)       # 外键底色
DOMAIN = {
    "account":  ((31, 58, 95), (236, 242, 250), "账号与权限"),
    "health":   ((43, 96, 66), (233, 244, 236), "健康档案"),
    "dish":     ((124, 78, 31), (250, 242, 231), "食材与菜品"),
    "order":    ((122, 46, 46), (251, 236, 234), "菜单与订单"),
    "model":    ((74, 59, 122), (239, 236, 249), "模型管理"),
    "platform": ((38, 74, 82), (232, 242, 244), "平台与审计"),
}

FONT_CN = r"C:\Windows\Fonts\msyh.ttc"
FONT_CN2 = r"C:\Windows\Fonts\simhei.ttf"
_f = {}


def F(size, bold=False):
    key = (size, bold)
    if key in _f:
        return _f[key]
    path = FONT_CN if os.path.exists(FONT_CN) else FONT_CN2
    try:
        f = ImageFont.truetype(path, size)
    except Exception:
        f = ImageFont.truetype(FONT_CN2, size)
    _f[key] = f
    return f


def T(d, x, y, s, size=12, color=INK, anchor="la"):
    d.text((x, y), s, font=F(size), fill=color, anchor=anchor)


def fit(d, s, size, maxw):
    """截断过长文本"""
    if d.textlength(s, font=F(size)) <= maxw:
        return s
    while s and d.textlength(s + "…", font=F(size)) > maxw:
        s = s[:-1]
    return s + "…"


def rr(d, box, r=10, fill=WHITE, outline=BORDER, width=1):
    d.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=width)


def arrow(d, pts, color=LINE, width=2, head=7):
    w = int(round(width))
    for i in range(len(pts) - 1):
        d.line([pts[i], pts[i + 1]], fill=color, width=w, joint="curve")
    (x1, y1), (x2, y2) = pts[-2], pts[-1]
    dx, dy = x2 - x1, y2 - y1
    n = max((dx * dx + dy * dy) ** 0.5, 1e-6)
    ux, uy = dx / n, dy / n
    px, py = -uy, ux
    p1 = (x2 - ux * head + px * head * 0.55, y2 - uy * head + py * head * 0.55)
    p2 = (x2 - ux * head - px * head * 0.55, y2 - uy * head - py * head * 0.55)
    d.polygon([(x2, y2), p1, p2], fill=color)


# ---------------- 表卡片 ----------------
CW, HH, RH, PAD = 384, 46, 37, 10


def card_h(n_fields):
    return HH + PAD + RH * max(n_fields, 1) + PAD


def draw_card(d, x, y, name, spec, color, tint):
    fields = spec["fields"]
    h = card_h(len(fields))
    rr(d, [x, y, x + CW, y + h], r=9, fill=WHITE, outline=BORDER)
    # header
    d.rounded_rectangle([x, y, x + CW, y + HH], radius=9, fill=color)
    d.rectangle([x, y + HH - 10, x + CW, y + HH], fill=color)
    T(d, x + 14, y + HH / 2, name, size=13.5, color=WHITE, anchor="lm")
    cn = spec["cn"]
    T(d, x + CW - 14, y + HH / 2, cn, size=10.5, color=(226, 232, 240), anchor="rm")
    # fields
    cy = y + HH + PAD
    for fname, ftype, flag in fields:
        if flag:
            bg = PKC if flag == "PK" else FKC
            rr(d, [x + 10, cy + 5, x + 42, cy + RH - 7], r=4, fill=bg, outline=bg)
            T(d, x + 26, cy + (RH - 2) / 2, flag, size=8, color=WHITE, anchor="mm")
        else:
            T(d, x + 12, cy + RH / 2, "·", size=11, color=LIGHT, anchor="lm")
        T(d, x + 50, cy + RH / 2 + 1, fname, size=10.5, color=INK, anchor="lm")
        T(d, x + CW - 10, cy + RH / 2 + 1, fit(d, ftype, 8.5, 120), size=8.5, color=LIGHT, anchor="rm")
        cy += RH
    return (x, y, x + CW, y + h)


def compute_positions(specs, cols, x0, y0, gx, gy):
    """按 (col,row) 网格排布，行高取该行最高卡片"""
    row_h = {}
    for name, s in specs.items():
        r = s["pos"][1]
        row_h[r] = max(row_h.get(r, 0), card_h(len(s["fields"])))
    y_of = {}
    acc = y0
    for r in sorted(row_h):
        y_of[r] = acc
        acc += row_h[r] + gy
    pos = {}
    for name, s in specs.items():
        c, r = s["pos"]
        pos[name] = (x0 + c * (CW + gx), y_of[r])
    return pos


def route(a, b, off=0.0):
    ax, ay, ax2, ay2 = a
    bx, by, bx2, by2 = b
    if bx >= ax2:                                  # b 在右
        sx, sy, tx, ty = ax2, (ay + ay2) / 2, bx, (by + by2) / 2
        mx = (sx + tx) / 2 + off
        return [(sx, sy), (mx, sy), (mx, ty), (tx, ty)]
    if bx2 <= ax:                                  # b 在左
        sx, sy, tx, ty = ax, (ay + ay2) / 2, bx2, (by + by2) / 2
        mx = (sx + tx) / 2 + off
        return [(sx, sy), (mx, sy), (mx, ty), (tx, ty)]
    if by >= ay2:                                  # b 在下
        sx, sy, tx, ty = (ax + ax2) / 2, ay2, (bx + bx2) / 2, by
        my = (sy + ty) / 2 + off
        return [(sx, sy), (sx, my), (tx, my), (tx, ty)]
    sx, sy, tx, ty = (ax + ax2) / 2, ay, (bx + bx2) / 2, by2
    my = (sy + ty) / 2 + off
    return [(sx, sy), (sx, my), (tx, my), (tx, ty)]


def corridor_key(pts):
    """同一走廊、同一方向的边归到一组，用于分配偏移车道"""
    (x1, y1), (x2, y2) = pts[1], pts[2]
    if abs(x1 - x2) < 1:            # 竖走廊
        return ("v", round(x1 / 60), 1 if y2 > y1 else -1)
    return ("h", round(y1 / 60), 1 if x2 > x1 else -1)


def tag(d, x, y, text, fg=(110, 124, 142), size=8.5):
    """带白底的标签，避免压线"""
    w = d.textlength(text, font=F(size))
    d.rounded_rectangle([x - w / 2 - 5, y - 9, x + w / 2 + 5, y + 9], radius=5,
                        fill=(248, 250, 252), outline=(228, 233, 240))
    T(d, x, y, text, size=size, color=fg, anchor="mm")


def render(title, subtitle, specs, domain_key, links, cols=3, note=""):
    color, tint, _ = DOMAIN[domain_key]
    x0, y0, gx, gy = 54, 128, 108, 96
    pos = compute_positions(specs, cols, x0, y0, gx, gy)

    def box(n):
        x, y = pos[n]
        return (x, y, x + CW, y + card_h(len(specs[n]["fields"])))

    width = x0 * 2 + cols * CW + (cols - 1) * gx
    y_bottom = max(box(n)[3] for n in specs)
    height = int(y_bottom + 104)
    img = Image.new("RGB", (width, height), BG)
    d = ImageDraw.Draw(img)

    # 标题区
    d.rectangle([0, 0, width, 96], fill=WHITE)
    d.rectangle([0, 94, width, 96], fill=BORDER)
    rr(d, [x0, 30, x0 + 8, 66], r=3, fill=color, outline=color)
    T(d, x0 + 22, 34, title, size=21, color=INK)
    T(d, x0 + 22, 64, subtitle, size=10.5, color=MUTED)
    T(d, width - x0, 38, "颐膳 YiShan · 数据库设计 v1.0", size=9.5, color=LIGHT, anchor="ra")
    T(d, width - x0, 58, "PostgreSQL 14 · 2026-12-09", size=9.5, color=LIGHT, anchor="ra")

    # 先算所有边，按走廊分车道，避免重叠
    edges = []
    for a, b, label in links:
        if a not in pos or b not in pos:
            continue
        base = route(box(a), box(b), 0.0)
        edges.append(dict(a=a, b=b, label=label, base=base, key=corridor_key(base)))
    groups = {}
    for e in edges:
        groups.setdefault(e["key"], []).append(e)
    for _, es in groups.items():
        n = len(es)
        for i, e in enumerate(es):
            e["off"] = (i - (n - 1) / 2) * 30
            e["pts"] = route(box(e["a"]), box(e["b"]), e["off"])

    # 画连线（压在卡片之下）
    for e in edges:
        arrow(d, e["pts"], color=(150, 164, 182), width=2)
    # 标签最后画，压在线上方
    for e in edges:
        if not e["label"]:
            continue
        (x1, y1), (x2, y2) = e["pts"][-2], e["pts"][-1]
        tag(d, x1 + (x2 - x1) * 0.55, y1 + (y2 - y1) * 0.55 - 1, e["label"])

    # 卡片
    for name, s in specs.items():
        draw_card(d, pos[name][0], pos[name][1], name, s, color, tint)

    # 图例（底部独立条带）
    ly = height - 62
    d.rectangle([0, ly - 12, width, height], fill=WHITE)
    d.rectangle([0, ly - 12, width, ly - 11], fill=BORDER)
    by = ly + 14
    rr(d, [x0 + 20, by - 8, x0 + 54, by + 8], r=4, fill=PKC, outline=PKC)
    T(d, x0 + 37, by, "PK", size=7.5, color=WHITE, anchor="mm")
    T(d, x0 + 62, by, "主键", size=9.5, color=MUTED, anchor="lm")
    rr(d, [x0 + 118, by - 8, x0 + 152, by + 8], r=4, fill=FKC, outline=FKC)
    T(d, x0 + 135, by, "FK", size=7.5, color=WHITE, anchor="mm")
    T(d, x0 + 160, by, "外键", size=9.5, color=MUTED, anchor="lm")
    d.line([x0 + 216, by, x0 + 262, by], fill=(150, 164, 182), width=2)
    d.polygon([(x0 + 262, by), (x0 + 253, by - 4), (x0 + 253, by + 4)], fill=(150, 164, 182))
    T(d, x0 + 270, by, "外键引用 1 : N", size=9.5, color=MUTED, anchor="lm")
    if note:
        T(d, width - x0, by, note, size=9, color=LIGHT, anchor="rm")
    out = os.path.join(OUT, title.split("·")[0].strip().replace(" ", "_") + ".png")
    img.save(out)
    print("saved", os.path.basename(out), img.size)
    return out


# =====================================================================
#  领域 1：账号与权限
# =====================================================================
ACC = {
    "app_user": dict(cn="用户账号", pos=(1, 0), fields=[
        ("id", "bigserial", "PK"), ("username", "varchar(64)", ""),
        ("password_hash", "varchar(255)", ""), ("real_name", "varchar(64)", ""),
        ("phone_enc", "varchar(255)", ""), ("is_active", "boolean", ""),
        ("last_login_at", "timestamptz", ""), ("deleted_at", "timestamptz", "")]),
    "app_role": dict(cn="角色", pos=(0, 0), fields=[
        ("id", "bigserial", "PK"), ("code", "varchar(32)", ""),
        ("name", "varchar(64)", ""), ("description", "varchar(255)", ""),
        ("is_builtin", "boolean", "")]),
    "user_role": dict(cn="用户-角色", pos=(0, 1), fields=[
        ("user_id", "bigint", "PK/FK"), ("role_id", "bigint", "PK/FK")]),
    "role_permission": dict(cn="角色-权限", pos=(0, 2), fields=[
        ("role_id", "bigint", "PK/FK"), ("permission_id", "bigint", "PK/FK")]),
    "permission": dict(cn="权限点", pos=(1, 2), fields=[
        ("id", "bigserial", "PK"), ("code", "varchar(64)", ""),
        ("name", "varchar(64)", ""), ("module", "varchar(32)", "")]),
    "elderly_profile": dict(cn="老人档案主体", pos=(1, 1), fields=[
        ("id", "bigserial", "PK"), ("user_id", "bigint", "FK"),
        ("room_no", "varchar(32)", ""), ("floor_no", "smallint", ""),
        ("care_level", "smallint", ""), ("check_in_date", "date", "")]),
    "staff_elder_binding": dict(cn="护理-老人绑定", pos=(2, 1), fields=[
        ("id", "bigserial", "PK"), ("staff_user_id", "bigint", "FK"),
        ("elder_user_id", "bigint", "FK"), ("bind_type", "varchar(16)", ""),
        ("is_active", "boolean", "")]),
}
ACC_LINKS = [
    ("app_user", "user_role", "1:N"), ("app_role", "user_role", "1:N"),
    ("app_role", "role_permission", "1:N"), ("permission", "role_permission", "1:N"),
    ("app_user", "elderly_profile", "1:1"), ("app_user", "staff_elder_binding", "1:N"),
]

# =====================================================================
#  领域 2：健康档案
# =====================================================================
HEA = {
    "health_profile": dict(cn="健康基础", pos=(0, 0), fields=[
        ("id", "bigserial", "PK"), ("elder_id", "bigint", "FK"),
        ("height_cm", "numeric(5,1)", ""), ("weight_kg", "numeric(5,1)", ""),
        ("bmi", "generated", ""), ("swallow_risk", "boolean", ""),
        ("target_energy_kcal", "numeric(7,2)", "")]),
    "user_disease": dict(cn="疾病情况", pos=(1, 0), fields=[
        ("id", "bigserial", "PK"), ("elder_id", "bigint", "FK"),
        ("disease_code", "varchar(32)", ""), ("severity", "varchar(16)", ""),
        ("is_active", "boolean", "")]),
    "user_allergen": dict(cn="过敏信息（硬）", pos=(2, 0), fields=[
        ("id", "bigserial", "PK"), ("elder_id", "bigint", "FK"),
        ("allergen_code", "varchar(32)", ""), ("severity", "severity_level", ""),
        ("confirmed_by", "bigint", "FK"), ("is_active", "boolean", "")]),
    "elderly_profile": dict(cn="老人档案主体（中心）", pos=(1, 1), fields=[
        ("id", "bigserial", "PK"), ("user_id", "bigint", "FK"),
        ("care_level", "smallint", ""), ("check_in_date", "date", "")]),
    "taste_preference": dict(cn="口味偏好（软）", pos=(0, 1), fields=[
        ("id", "bigserial", "PK"), ("elder_id", "bigint", "FK"),
        ("taste_code", "varchar(32)", ""), ("weight", "numeric(3,2)", ""),
        ("source", "operator_source", "")]),
    "user_restriction": dict(cn="专业确认限制（硬）", pos=(2, 1), fields=[
        ("id", "bigserial", "PK"), ("elder_id", "bigint", "FK"),
        ("restriction_code", "varchar(32)", ""), ("source", "restriction_source", ""),
        ("severity", "severity_level", ""), ("confirmed_by", "bigint", "FK"),
        ("expire_at", "timestamptz", ""), ("is_active", "boolean", "")]),
    "disliked_ingredient": dict(cn="忌口食材（软）", pos=(1, 2), fields=[
        ("id", "bigserial", "PK"), ("elder_id", "bigint", "FK"),
        ("ingredient_id", "bigint", "FK"), ("reason", "varchar(255)", "")]),
    "ingredient": dict(cn="食材库", pos=(0, 2), fields=[
        ("id", "bigserial", "PK"), ("name", "varchar(64)", ""),
        ("category", "varchar(32)", ""), ("energy_kcal_100g", "numeric(8,2)", "")]),
}
HEA_LINKS = [
    ("elderly_profile", "health_profile", "1:1"), ("elderly_profile", "user_disease", "1:N"),
    ("elderly_profile", "taste_preference", "1:N"), ("elderly_profile", "user_allergen", "1:N"),
    ("elderly_profile", "user_restriction", "1:N"), ("elderly_profile", "disliked_ingredient", "1:N"),
    ("ingredient", "disliked_ingredient", "1:N"),
]

# =====================================================================
#  领域 3：食材与菜品
# =====================================================================
DSH = {
    "dish": dict(cn="菜品", pos=(1, 1), fields=[
        ("id", "bigserial", "PK"), ("name", "varchar(64)", ""),
        ("category", "varchar(32)", ""), ("texture_level", "smallint", ""),
        ("unit_price", "numeric(10,2)", ""), ("is_vegetarian", "boolean", ""),
        ("is_halal", "boolean", ""), ("status", "varchar(16)", "")]),
    "ingredient": dict(cn="食材库", pos=(0, 1), fields=[
        ("id", "bigserial", "PK"), ("name", "varchar(64)", ""),
        ("category", "varchar(32)", ""), ("energy_kcal_100g", "numeric(8,2)", ""),
        ("sodium_mg_100g", "numeric(9,2)", ""), ("purine_mg_100g", "numeric(8,2)", "")]),
    "dish_ingredient": dict(cn="配方 BOM", pos=(0, 2), fields=[
        ("id", "bigserial", "PK"), ("dish_id", "bigint", "FK"),
        ("ingredient_id", "bigint", "FK"), ("amount_g", "numeric(9,2)", ""),
        ("is_main", "boolean", "")]),
    "dish_nutrition": dict(cn="每份营养", pos=(1, 0), fields=[
        ("dish_id", "bigint", "PK/FK"), ("serving_size_g", "numeric(8,2)", ""),
        ("energy_kcal", "numeric(8,2)", ""), ("sodium_mg", "numeric(9,2)", ""),
        ("protein_g", "numeric(8,2)", ""), ("fat_g", "numeric(8,2)", ""),
        ("is_estimated", "boolean", "")]),
    "dish_allergen": dict(cn="过敏原（硬）", pos=(2, 0), fields=[
        ("dish_id", "bigint", "PK/FK"), ("allergen_code", "varchar(32)", "PK"),
        ("level", "allergen_level", ""), ("source", "varchar(32)", "")]),
    "dish_tag": dict(cn="菜品标签", pos=(2, 1), fields=[
        ("dish_id", "bigint", "PK/FK"), ("tag_type", "varchar(24)", "PK"),
        ("tag_code", "varchar(32)", "PK")]),
}
DSH_LINKS = [
    ("ingredient", "dish_ingredient", "1:N"), ("dish", "dish_ingredient", "1:N"),
    ("dish", "dish_nutrition", "1:1"), ("dish", "dish_allergen", "1:N"),
    ("dish", "dish_tag", "1:N"),
]

# =====================================================================
#  领域 4：菜单与订单
# =====================================================================
ORD = {
    "menu": dict(cn="菜单", pos=(0, 0), fields=[
        ("id", "bigserial", "PK"), ("menu_date", "date", ""),
        ("meal_type", "meal_type", ""), ("status", "menu_status", ""),
        ("deadline_at", "timestamptz", ""), ("published_by", "bigint", "FK"),
        ("locked_at", "timestamptz", "")]),
    "menu_item": dict(cn="菜单明细", pos=(1, 0), fields=[
        ("id", "bigserial", "PK"), ("menu_id", "bigint", "FK"),
        ("dish_id", "bigint", "FK"), ("capacity", "integer", ""),
        ("remain", "integer", ""), ("removed_at", "timestamptz", "")]),
    "meal_order": dict(cn="一餐一单（幂等）", pos=(0, 1), fields=[
        ("id", "bigserial", "PK"), ("elder_id", "bigint", "FK"),
        ("menu_date", "date", ""), ("meal_type", "meal_type", ""),
        ("status", "order_status", ""), ("submitted_at", "timestamptz", ""),
        ("source", "operator_source", "")]),
    "order_item": dict(cn="订单明细", pos=(1, 1), fields=[
        ("id", "bigserial", "PK"), ("order_id", "bigint", "FK"),
        ("dish_id", "bigint", "FK"), ("qty", "smallint", ""),
        ("is_replacement", "boolean", ""), ("snapshot_nutrition", "jsonb", "")]),
    "daily_summary": dict(cn="份数汇总", pos=(2, 1), fields=[
        ("id", "bigserial", "PK"), ("menu_date", "date", ""),
        ("meal_type", "meal_type", ""), ("dish_id", "bigint", "FK"),
        ("order_count", "integer", ""), ("qty_total", "integer", ""),
        ("is_extra", "boolean", "")]),
    "ingredient_demand": dict(cn="食材需求", pos=(2, 2), fields=[
        ("id", "bigserial", "PK"), ("menu_date", "date", ""),
        ("ingredient_id", "bigint", "FK"), ("demand_g", "numeric(12,2)", ""),
        ("purchase_qty", "numeric(12,2)", "")]),
}
ORD_LINKS = [
    ("menu", "menu_item", "1:N"), ("menu_item", "meal_order", "需求来源"),
    ("meal_order", "order_item", "1:N"), ("order_item", "daily_summary", "聚合"),
    ("daily_summary", "ingredient_demand", "BOM 展开"),
]

# =====================================================================
#  领域 5：交互与模型
# =====================================================================
MOD = {
    "app_user": dict(cn="用户账号", pos=(0, 0), fields=[
        ("id", "bigserial", "PK"), ("username", "varchar(64)", ""),
        ("real_name", "varchar(64)", "")]),
    "dish": dict(cn="菜品", pos=(1, 0), fields=[
        ("id", "bigserial", "PK"), ("name", "varchar(64)", ""),
        ("category", "varchar(32)", "")]),
    "interaction": dict(cn="统一交互（训练集）", pos=(1, 1), fields=[
        ("id", "bigserial", "PK"), ("user_id", "bigint", "FK"),
        ("dish_id", "bigint", "FK"), ("type", "interaction_type", ""),
        ("weight", "numeric(6,3)", ""), ("source", "operator_source", ""),
        ("ts", "timestamptz", "")]),
    "dish_review": dict(cn="餐后反馈", pos=(2, 1), fields=[
        ("id", "bigserial", "PK"), ("order_item_id", "bigint", "FK"),
        ("dish_id", "bigint", "FK"), ("rating", "smallint", ""),
        ("tags", "text[]", ""), ("comment", "text", "")]),
    "model_version": dict(cn="模型版本", pos=(0, 2), fields=[
        ("id", "bigserial", "PK"), ("algorithm", "model_algorithm", ""),
        ("hyper_params", "jsonb", ""), ("dataset", "varchar(64)", ""),
        ("status", "model_status", ""), ("artifact_path", "varchar(512)", "")]),
    "train_job": dict(cn="训练任务", pos=(0, 3), fields=[
        ("id", "bigserial", "PK"), ("model_version_id", "bigint", "FK"),
        ("status", "job_status", ""), ("duration_sec", "numeric(10,2)", "")]),
    "eval_result": dict(cn="评测结果", pos=(1, 3), fields=[
        ("id", "bigserial", "PK"), ("model_version_id", "bigint", "FK"),
        ("experiment_id", "varchar(64)", ""), ("recall_at_10", "numeric(6,4)", ""),
        ("ndcg_at_10", "numeric(6,4)", ""), ("train_sec", "numeric(10,2)", "")]),
}
MOD_LINKS = [
    ("app_user", "interaction", "1:N"), ("dish", "interaction", "1:N"),
    ("dish", "dish_review", "1:N"), ("model_version", "train_job", "1:N"),
    ("model_version", "eval_result", "1:N"), ("interaction", "model_version", "训练输入"),
]

# =====================================================================
#  领域 6：平台与审计
# =====================================================================
PLT = {
    "app_user": dict(cn="用户账号", pos=(0, 0), fields=[
        ("id", "bigserial", "PK"), ("username", "varchar(64)", ""),
        ("real_name", "varchar(64)", "")]),
    "audit_log": dict(cn="审计日志（截止后调整）", pos=(1, 0), fields=[
        ("id", "bigserial", "PK"), ("operator_id", "bigint", "FK"),
        ("action", "varchar(64)", ""), ("target_type", "varchar(32)", ""),
        ("before_data", "jsonb", ""), ("after_data", "jsonb", ""),
        ("reason", "text", "必填")]),
    "chat_session": dict(cn="对话会话", pos=(0, 1), fields=[
        ("id", "bigserial", "PK"), ("user_id", "bigint", "FK"),
        ("title", "varchar(128)", ""), ("context", "jsonb", "")]),
    "chat_message": dict(cn="对话消息 / 工具调用", pos=(1, 1), fields=[
        ("id", "bigserial", "PK"), ("session_id", "bigint", "FK"),
        ("role", "varchar(16)", ""), ("content", "text", ""),
        ("tool_name", "varchar(64)", ""), ("tool_result", "jsonb", ""),
        ("latency_ms", "integer", "")]),
    "sys_config": dict(cn="系统配置（权重）", pos=(2, 0), fields=[
        ("id", "bigserial", "PK"), ("config_key", "varchar(64)", ""),
        ("config_value", "jsonb", ""), ("description", "varchar(255)", "")]),
    "dict_item": dict(cn="数据字典", pos=(2, 1), fields=[
        ("id", "bigserial", "PK"), ("dict_type", "varchar(32)", ""),
        ("code", "varchar(32)", ""), ("name", "varchar(64)", ""),
        ("sort_no", "smallint", ""), ("is_active", "boolean", "")]),
}
PLT_LINKS = [
    ("app_user", "audit_log", "1:N"), ("app_user", "chat_session", "1:N"),
    ("chat_session", "chat_message", "1:N"),
]

# =====================================================================
#  总览
# =====================================================================
def overview():
    W, H = 1680, 1000
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 96], fill=WHITE)
    d.rectangle([0, 94, W, 96], fill=BORDER)
    d.rounded_rectangle([54, 30, 62, 66], radius=3, fill=(31, 58, 95))
    T(d, 76, 34, "E-R 总览 · 颐膳数据模型六大领域", size=21, color=INK)
    T(d, 76, 64, "35 张表 / 2 个视图 · 箭头表示业务数据流（蛇形方向：上排左→右，下排右→左）", size=10.5, color=MUTED)

    blocks = [
        ("account", 60, 140, "账号与权限", "7 表", ["app_user", "app_role", "user_role", "permission", "role_permission", "elderly_profile", "staff_elder_binding"]),
        ("health", 610, 140, "健康档案", "6 表", ["health_profile", "user_disease", "user_allergen", "user_restriction", "taste_preference", "disliked_ingredient"]),
        ("dish", 1160, 140, "食材与菜品", "6 表", ["dish", "ingredient", "dish_ingredient", "dish_nutrition", "dish_allergen", "dish_tag"]),
        ("order", 1160, 540, "菜单与订单", "6 表", ["menu", "menu_item", "meal_order", "order_item", "daily_summary", "ingredient_demand"]),
        ("model", 610, 540, "交互与模型", "5 表 + 2 视图", ["interaction", "dish_review", "model_version", "train_job", "eval_result"]),
        ("platform", 60, 540, "平台与审计", "5 表", ["audit_log", "chat_session", "chat_message", "sys_config", "dict_item"]),
    ]
    bw, bh = 470, 320
    boxes = {}
    for key, x, y, title, cnt, tables in blocks:
        color, tint, _ = DOMAIN[key]
        rr(d, [x, y, x + bw, y + bh], r=12, fill=WHITE, outline=color, width=2)
        d.rounded_rectangle([x, y, x + bw, y + 54], radius=12, fill=color)
        d.rectangle([x, y + 40, x + bw, y + 54], fill=color)
        T(d, x + 18, y + 20, title, size=14, color=WHITE, anchor="lm")
        T(d, x + bw - 18, y + 20, cnt, size=10, color=(226, 232, 240), anchor="rm")
        ty = y + 72
        for t in tables:
            T(d, x + 20, ty, "·", size=10, color=LIGHT)
            T(d, x + 34, ty + 1, t, size=10.5, color=INK)
            ty += 31
        boxes[key] = (x, y, x + bw, y + bh)

    def flow(a, b, label):
        ax, ay, ax2, ay2 = boxes[a]
        bx, by, bx2, by2 = boxes[b]
        if abs(ay - by) < 10:                                   # 同一行
            if bx > ax:
                pts = [(ax2, (ay + ay2) / 2), (bx, (by + by2) / 2)]
            else:
                pts = [(ax, (ay + ay2) / 2), (bx2, (by + by2) / 2)]
            pts = [pts[0], ((pts[0][0] + pts[1][0]) / 2, pts[0][1]),
                   ((pts[0][0] + pts[1][0]) / 2, pts[1][1]), pts[1]]
        else:                                                   # 跨行（同列）
            sx, sy = (ax + ax2) / 2, ay2
            tx, ty = (bx + bx2) / 2, by
            my = (sy + ty) / 2
            pts = [(sx, sy), (sx, my), (tx, my), (tx, ty)]
        arrow(d, pts, color=(120, 134, 152), width=3, head=10)
        # 标签放在最长段的中点
        seg = max(zip(pts[:-1], pts[1:]), key=lambda p: abs(p[0][0] - p[1][0]) + abs(p[0][1] - p[1][1]))
        mx, my = (seg[0][0] + seg[1][0]) / 2, (seg[0][1] + seg[1][1]) / 2
        tag(d, mx, my - 1, label, fg=(92, 106, 124), size=9.5)

    flow("account", "health", "档案绑定")
    flow("health", "dish", "过敏 / 限制")
    flow("dish", "order", "发布次日菜单（截止前可改）")
    flow("order", "model", "行为回流 → 训练")
    flow("model", "platform", "上线与审计")

    T(d, 60, 900, "四条硬约束链路：① 过敏原 → dish_allergen 过滤   ② 医嘱限制 → dish_nutrition 阈值   ③ 质地 → dish.texture_level   ④ 宗教/素食 → dish 标记", size=10, color=MUTED)
    T(d, 60, 926, "两条汇总链路：截止后 meal_order → daily_summary（份数）→ dish_ingredient → ingredient_demand（食材需求 × 损耗 → 采购量）", size=10, color=MUTED)
    T(d, 60, 952, "一条训练链路：interaction（view/fav/order/rate/swap）→ 三模型离线对比 → model_version 上线 → 推荐服务加载工件", size=10, color=MUTED)
    out = os.path.join(OUT, "er_00_overview.png")
    img.save(out)
    print("saved", os.path.basename(out), img.size)


if __name__ == "__main__":
    overview()
    render("er_01_account · 账号与权限", "用户 / 角色 / 权限 / 老人档案主体 / 护理绑定（护理端数据域隔离的依据）",
           ACC, "account", ACC_LINKS)
    render("er_02_health · 健康档案", "硬约束三件套：过敏原、专业确认限制、食物质地；软约束：口味与忌口",
           HEA, "health", HEA_LINKS)
    render("er_03_dish · 食材与菜品", "BOM 支撑食材需求汇总；每份营养是规则阈值与营养相似度的唯一数据源",
           DSH, "dish", DSH_LINKS)
    render("er_04_order · 菜单与订单", "幂等键 (elder_id, menu_date, meal_type)；截止后调整经 audit_log 留痕",
           ORD, "order", ORD_LINKS)
    render("er_05_model · 交互与模型", "interaction 是协同过滤唯一燃料；三模型在同一 experiment_id 下横向对比",
           MOD, "model", MOD_LINKS)
    render("er_06_platform · 平台与审计", "audit_log 的 reason 在截止后调整时必填；chat_message 保留工具调用入参与返回",
           PLT, "platform", PLT_LINKS)

