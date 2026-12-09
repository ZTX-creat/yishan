# -*- coding: utf-8 -*-
"""颐膳 YiShan · 线框绘图原语库（Pillow）
所有屏幕共用这一套原语，保证 12 张线框风格一致。
直接运行本文件会输出一张 _selftest.png 自检图。
"""
import os
from PIL import Image, ImageDraw, ImageFont

# ---------------- 画布与配色 ----------------
W, H = 1500, 1000                 # 每张线框的统一画布
BG = (238, 242, 247)              # 页面底色
PAPER = (255, 255, 255)
INK = (26, 35, 48)                # 主文字
INK2 = (52, 64, 80)
MUTED = (108, 120, 136)
LIGHT = (152, 163, 178)
BORDER = (214, 221, 230)
HAIR = (232, 237, 243)

NAVY = (28, 54, 88)               # 主色
BLUE = (38, 92, 152)
GREEN = (39, 104, 68)
AMBER = (170, 112, 26)
RED = (168, 52, 46)
PURPLE = (78, 60, 128)
TEAL = (36, 84, 94)

T_NAVY = (233, 240, 248)
T_BLUE = (232, 240, 250)
T_GREEN = (232, 244, 236)
T_AMBER = (252, 243, 228)
T_RED = (251, 236, 233)
T_PURPLE = (238, 235, 249)
T_GRAY = (241, 245, 249)

FONT_PATH = r"C:\Windows\Fonts\msyh.ttc"
FONT_ALT = r"C:\Windows\Fonts\simhei.ttf"
_fonts = {}


def F(size):
    size = int(round(size))
    if size in _fonts:
        return _fonts[size]
    path = FONT_PATH if os.path.exists(FONT_PATH) else FONT_ALT
    try:
        f = ImageFont.truetype(path, size)
    except Exception:
        f = ImageFont.truetype(FONT_ALT, size)
    _fonts[size] = f
    return f


# ---------------- 文本 ----------------
def T(d, x, y, s, size=12, color=INK, anchor="la"):
    d.text((x, y), s, font=F(size), fill=color, anchor=anchor)


def _wrap(d, s, size, maxw):
    lines, cur = [], ""
    for ch in s:
        if ch == "\n":
            lines.append(cur)
            cur = ""
            continue
        if d.textlength(cur + ch, font=F(size)) <= maxw:
            cur += ch
        else:
            lines.append(cur)
            cur = ch
    lines.append(cur)
    return lines


def PARA(d, x, y, s, size=11, color=INK2, maxw=300, lead=1.55, maxlines=None):
    """中文按字换行；返回占用高度"""
    lines = _wrap(d, s, size, maxw)
    if maxlines:
        lines = lines[:maxlines]
    lh = size * lead
    for i, ln in enumerate(lines):
        d.text((x, y + i * lh), ln, font=F(size), fill=color)
    return len(lines) * lh


def TW(d, s, size):
    return d.textlength(s, font=F(size))


# ---------------- 形状 ----------------
def rr(d, box, r=10, fill=PAPER, outline=BORDER, width=1):
    d.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=max(1, int(round(width))))


def l(d, pts, color=BORDER, width=1):
    d.line(pts, fill=color, width=int(width), joint="curve")


def line_h(d, x1, x2, y, color=HAIR, width=1):
    d.line([x1, y, x2, y], fill=color, width=width)


def dashed(d, pts, color=(196, 205, 217), width=1, dash=6, gap=5):
    for i in range(len(pts) - 1):
        (x1, y1), (x2, y2) = pts[i], pts[i + 1]
        n = int(((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5 // (dash + gap)) + 1
        for k in range(n):
            t0, t1 = k / n, min((k + 0.55) / n, 1)
            d.line([(x1 + (x2 - x1) * t0, y1 + (y2 - y1) * t0),
                    (x1 + (x2 - x1) * t1, y1 + (y2 - y1) * t1)], fill=color, width=width)


def shadow(d, box, r=12, spread=6, alpha=18):
    """极简投影：在下方叠两层浅色圆角矩形"""
    x1, y1, x2, y2 = box
    for i, a in enumerate([spread, spread // 2]):
        c = (238 - i * 4, 241 - i * 3, 246 - i * 2)
        rr(d, [x1 + 2, y1 + 4, x2 + 2 + i, y2 + 5 + i], r=r + 2, fill=c, outline=c)


def card(d, box, r=12, fill=PAPER, outline=BORDER, sh=True):
    if sh:
        shadow(d, box, r=r)
    rr(d, box, r=r, fill=fill, outline=outline)


def imgph(d, box, r=10, label="", fill=(233, 238, 244), line=(206, 214, 224)):
    """图片占位：山形 + 太阳"""
    x1, y1, x2, y2 = box
    rr(d, box, r=r, fill=fill, outline=line)
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    s = min(x2 - x1, y2 - y1) * 0.26
    d.polygon([(cx - s, cy + s * 0.6), (cx - s * 0.2, cy - s * 0.5),
               (cx + s * 0.35, cy + s * 0.15), (cx + s * 0.65, cy - s * 0.25),
               (cx + s, cy + s * 0.6)], fill=(178, 190, 205))
    d.ellipse([cx + s * 0.35, cy - s * 0.95, cx + s * 0.62, cy - s * 0.68], fill=(178, 190, 205))
    if label:
        T(d, cx, y2 - 16, label, size=9, color=(150, 162, 178), anchor="mm")


def badge(d, x, y, text, fill=T_GRAY, fg=MUTED, outline=None, size=9.5, h=21, pad=8):
    w = TW(d, text, size) + pad * 2
    rr(d, [x, y, x + w, y + h], r=h / 2, fill=fill, outline=outline or fill)
    T(d, x + w / 2, y + h / 2 + 0.5, text, size=size, color=fg, anchor="mm")
    return w


def chip(d, x, y, text, tone="gray", size=10, h=26, pad=11, active=False):
    tones = {"gray": (T_GRAY, MUTED, BORDER), "navy": (T_NAVY, NAVY, (198, 212, 230)),
             "green": (T_GREEN, GREEN, (196, 220, 202)), "amber": (T_AMBER, AMBER, (232, 214, 180)),
             "red": (T_RED, RED, (228, 196, 192))}
    f, c, o = tones.get(tone, tones["gray"])
    if active:
        f, c = c, PAPER
    w = TW(d, text, size) + pad * 2
    rr(d, [x, y, x + w, y + h], r=8, fill=f, outline=f if active else o)
    T(d, x + w / 2, y + h / 2 + 0.5, text, size=size, color=c, anchor="mm")
    return w


def btn(d, box, text, tone="primary", size=11.5, r=9, disabled=False):
    x1, y1, x2, y2 = box
    colors = {"primary": NAVY, "green": GREEN, "red": RED, "ghost": PAPER, "amber": AMBER, "blue": BLUE}
    fill = colors.get(tone, NAVY)
    if disabled:
        fill = (206, 214, 224)
    if tone == "ghost":
        rr(d, box, r=r, fill=PAPER, outline=BORDER, width=1.5)
        T(d, (x1 + x2) / 2, (y1 + y2) / 2 + 1, text, size=size, color=INK2, anchor="mm")
    else:
        rr(d, box, r=r, fill=fill, outline=fill)
        T(d, (x1 + x2) / 2, (y1 + y2) / 2 + 1, text, size=size,
          color=PAPER if not disabled else (240, 244, 249), anchor="mm")


def avatar(d, cx, cy, r, text="", fill=(206, 218, 232), fg=NAVY, size=11):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fill, outline=PAPER, width=2)
    if text:
        T(d, cx, cy + 1, text, size=size, color=fg, anchor="mm")


def progress(d, box, pct, tone=NAVY, track=(228, 234, 241), h=7):
    x1, y1, x2, y2 = box
    rr(d, [x1, y1, x2, y1 + h], r=h / 2, fill=track, outline=track)
    w = max(h, (x2 - x1) * max(0.02, min(1, pct)))
    rr(d, [x1, y1, x1 + w, y1 + h], r=h / 2, fill=tone, outline=tone)


def idx_marker(d, x, y, n, r=11, fill=(38, 92, 152)):
    d.ellipse([x - r, y - r, x + r, y + r], fill=fill, outline=PAPER, width=2)
    T(d, x, y + 1, str(n), size=10, color=PAPER, anchor="mm")


def kv(d, x, y, k, v, w=150, size=10.5, kc=MUTED, vc=INK):
    T(d, x, y, k, size=size, color=kc)
    T(d, x + w, y, v, size=size, color=vc, anchor="ra")


# ---------------- 手机壳 ----------------
def phone(d, x, y, w=440, h=820, title=None):
    """画手机外壳，返回内容矩形 (x1,y1,x2,y2)"""
    rr(d, [x - 10, y - 10, x + w + 10, y + h + 10], r=42, fill=(214, 221, 230), outline=(200, 208, 219))
    rr(d, [x, y, x + w, y + h], r=34, fill=PAPER, outline=(206, 214, 224))
    # 刘海
    d.rounded_rectangle([x + w / 2 - 52, y + 10, x + w / 2 + 52, y + 30], radius=11, fill=(232, 237, 243))
    # 状态栏：信号 / 5G / 电量（画形状，不依赖特殊字符）
    T(d, x + 26, y + 44, "9:41", size=10.5, color=INK2, anchor="lm")
    for i in range(4):
        bh = 3 + i * 2
        d.rectangle([x + w - 118 + i * 5, y + 50 - bh, x + w - 115 + i * 5, y + 50], fill=INK2)
    T(d, x + w - 92, y + 44, "5G", size=8.5, color=INK2, anchor="lm")
    d.rounded_rectangle([x + w - 66, y + 38, x + w - 34, y + 50], radius=3, outline=INK2, width=1)
    d.rectangle([x + w - 64, y + 40, x + w - 44, y + 48], fill=INK2)
    T(d, x + w - 26, y + 44, "86%", size=8.5, color=INK2, anchor="rm")
    # home indicator
    d.rounded_rectangle([x + w / 2 - 60, y + h - 18, x + w / 2 + 60, y + h - 12], radius=3, fill=(206, 214, 224))
    return (x, y + 62, x + w, y + h - 30)


def navbar(d, box, title, back=True, right=None, sub=None):
    x1, y1, x2, y2 = box
    hh = 54 if not sub else 68
    T(d, x1 + 18, y1 + hh / 2 - 4, "‹" if back else "", size=24, color=INK2, anchor="lm")
    T(d, (x1 + x2) / 2, y1 + (26 if sub else hh / 2), title, size=15, color=INK, anchor="mm")
    if sub:
        T(d, (x1 + x2) / 2, y1 + 48, sub, size=9.5, color=MUTED, anchor="mm")
    if right:
        T(d, x2 - 18, y1 + hh / 2, right, size=10.5, color=BLUE, anchor="rm")
    line_h(d, x1, x2, y1 + hh, HAIR)
    return y1 + hh


def tabbar(d, box, items, active=0):
    x1, y1, x2, y2 = box
    line_h(d, x1, x2, y1, HAIR)
    n = len(items)
    seg = (x2 - x1) / n
    for i, it in enumerate(items):
        cx = x1 + seg * (i + 0.5)
        col = NAVY if i == active else LIGHT
        d.ellipse([cx - 8, y1 + 14, cx + 8, y1 + 30], outline=col, width=2)
        T(d, cx, y1 + 40, it, size=9.5, color=col, anchor="ma")
    return y1


# ---------------- 桌面壳 ----------------
def browser(d, x, y, w=1000, h=680, url="yishan.local", tabs="颐膳 · 后台"):
    """画浏览器窗口，返回内容矩形"""
    rr(d, [x - 8, y - 8, x + w + 8, y + h + 8], r=14, fill=(214, 221, 230), outline=(202, 210, 221))
    rr(d, [x, y, x + w, y + h], r=10, fill=PAPER, outline=(206, 214, 224))
    # 标题栏
    d.rounded_rectangle([x, y, x + w, y + 38], radius=10, fill=(241, 244, 248))
    d.rectangle([x, y + 26, x + w, y + 38], fill=(241, 244, 248))
    for i, c in enumerate([(232, 120, 110), (226, 186, 106), (128, 190, 132)]):
        d.ellipse([x + 16 + i * 18, y + 14, x + 26 + i * 18, y + 24], fill=c)
    T(d, x + w / 2, y + 19, tabs, size=9.5, color=MUTED, anchor="mm")
    # 地址栏
    d.rounded_rectangle([x + 78, y + 8, x + w - 78, y + 30], radius=11, fill=PAPER, outline=(224, 230, 238))
    T(d, x + 92, y + 19, "https://" + url, size=9, color=MUTED, anchor="lm")
    line_h(d, x, x + w, y + 38, HAIR)
    return (x, y + 38, x + w, y + h)


def sidebar(d, box, groups, active=None, w=176):
    """左侧导航；groups = [(组名, [(项名, 角标)])]"""
    x1, y1, x2, y2 = box
    d.rectangle([x1, y1, x1 + w, y2], fill=(247, 249, 252))
    line_h(d, x1 + w, x1 + w, y1, HAIR)
    d.line([x1 + w, y1, x1 + w, y2], fill=HAIR, width=1)
    cy = y1 + 24
    for gname, items in groups:
        T(d, x1 + 18, cy, gname, size=9, color=LIGHT)
        cy += 22
        for name, dot in items:
            on = (name == active)
            if on:
                rr(d, [x1 + 10, cy - 6, x1 + w - 12, cy + 24], r=8, fill=(231, 238, 247), outline=(231, 238, 247))
            T(d, x1 + 24, cy + 3, name, size=11, color=NAVY if on else INK2)
            if dot:
                d.ellipse([x1 + w - 34, cy + 3, x1 + w - 22, cy + 15], fill=RED)
                T(d, x1 + w - 28, cy + 9, str(dot), size=8, color=PAPER, anchor="mm")
            cy += 32
        cy += 10
    return x1 + w


def tbl(d, x, y, w, cols, rows, row_h=34, head_h=32, zebra=True, size=10):
    """cols = [(标题, 宽度比例, 对齐)]；rows = [[c1,c2,...]]"""
    total = sum(c[1] for c in cols)
    xs, acc = [], x
    for c in cols:
        xs.append(acc)
        acc += w * c[1] / total
    # 表头
    d.rectangle([x, y, x + w, y + head_h], fill=(244, 247, 251))
    for i, c in enumerate(cols):
        align = c[2] if len(c) > 2 else "left"
        if align == "right":
            T(d, xs[i] + w * c[1] / total - 12, y + head_h / 2, c[0], size=size, color=MUTED, anchor="rm")
        elif align == "center":
            T(d, xs[i] + w * c[1] / total / 2, y + head_h / 2, c[0], size=size, color=MUTED, anchor="mm")
        else:
            T(d, xs[i] + 12, y + head_h / 2, c[0], size=size, color=MUTED, anchor="lm")
    line_h(d, x, x + w, y + head_h, (226, 232, 240))
    cy = y + head_h
    for r, row in enumerate(rows):
        if zebra and r % 2 == 1:
            d.rectangle([x, cy, x + w, cy + row_h], fill=(250, 252, 254))
        for i, c in enumerate(cols):
            align = c[2] if len(c) > 2 else "left"
            v = row[i] if i < len(row) else ""
            if align == "right":
                T(d, xs[i] + w * c[1] / total - 12, cy + row_h / 2, v, size=size, color=INK2, anchor="rm")
            elif align == "center":
                T(d, xs[i] + w * c[1] / total / 2, cy + row_h / 2, v, size=size, color=INK2, anchor="mm")
            else:
                T(d, xs[i] + 12, cy + row_h / 2, v, size=size, color=INK2, anchor="lm")
        line_h(d, x, x + w, cy + row_h, (238, 242, 247))
        cy += row_h
    return cy


# ---------------- 页面骨架 ----------------
def page(title, subtitle, tag=""):
    """创建画布并画页眉，返回 (img, d, header_bottom)"""
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 74], fill=PAPER)
    line_h(d, 0, W, 74, BORDER)
    d.rounded_rectangle([40, 22, 46, 54], radius=2, fill=NAVY)
    T(d, 60, 20, title, size=19, color=INK)
    T(d, 60, 47, subtitle, size=9.5, color=MUTED)
    if tag:
        tw = TW(d, tag, 9.5) + 20
        rr(d, [W - 40 - tw, 24, W - 40, 48], r=12, fill=T_NAVY, outline=(205, 218, 233))
        T(d, W - 40 - tw / 2, 36, tag, size=9.5, color=NAVY, anchor="mm")
    T(d, W - 40, 60, "颐膳 YiShan · 线框图 v1.0 · 2026-12", size=8.5, color=LIGHT, anchor="ra")
    return img, d, 74


def note_block(d, x, y, w, num, title, lines, tone="navy"):
    """右侧/底部标注块：序号 + 标题 + 说明"""
    colors = {"navy": (NAVY, T_NAVY), "green": (GREEN, T_GREEN), "amber": (AMBER, T_AMBER),
              "red": (RED, T_RED), "blue": (BLUE, T_BLUE)}
    fg, bgc = colors.get(tone, (NAVY, T_NAVY))
    idx_marker(d, x + 11, y + 11, num, r=11, fill=fg)
    T(d, x + 30, y + 3, title, size=11.5, color=INK)
    h = PARA(d, x + 30, y + 23, lines, size=10, color=INK2, maxw=w - 34, lead=1.6)
    return 23 + h + 10


def legend(d, x, y, items):
    """底部图例：items=[(颜色, 文字)]"""
    cx = x
    for color, text in items:
        d.ellipse([cx, y + 4, cx + 8, y + 12], fill=color)
        T(d, cx + 14, y, text, size=9, color=MUTED)
        cx += 26 + TW(d, text, 9)


def save(img, name):
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", name + ".png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    img.save(out)
    print("saved", name, img.size)
    return out


if __name__ == "__main__":
    img, d, top = page("自检 · 绘图原语", "检查字体、圆角、表格、标注块是否正常")
    cx, cy, cx2, cy2 = phone(d, 60, 100)
    navbar(d, (cx, cy, cx2, cy2), "明日午餐", right="换一换")
    card(d, [cx + 16, cy + 70, cx2 - 16, cy + 200])
    imgph(d, [cx + 28, cy + 82, cx + 148, cy + 188], label="菜品图")
    T(d, cx + 160, cy + 88, "清蒸鲈鱼", size=14, color=INK)
    PARA(d, cx + 160, cy + 112, "少盐 · 软食 · 无海鲜过敏原", size=10, color=MUTED, maxw=200)
    badge(d, cx + 160, cy + 150, "推荐 98%", fill=T_GREEN, fg=GREEN, outline=(196, 220, 202))
    btn(d, [cx + 160, cy + 180, cx + 300, cy + 208], "选这道", tone="primary", size=10.5)
    chip(d, cx + 16, cy + 220, "清淡", tone="navy")
    chip(d, cx + 90, cy + 220, "软食", tone="green")
    tabbar(d, (cx, cy2 - 70, cx2, cy2), ["餐单", "选餐", "语音", "我的"], active=0)

    b = browser(d, 560, 110, 880, 620, "yishan.local/admin/models", "模型中心")
    sidebar(d, b, [("运营", [("看板", None), ("选餐率", 3)]), ("算法", [("模型中心", None), ("训练任务", None)])], active="模型中心")
    tbl(d, b[0] + 200, b[1] + 30, 640, [("模型", 3), ("Recall@10", 2, "right"), ("耗时", 2, "right")],
        [["ALS", "0.4182", "12s"], ["BPR", "0.4091", "48s"], ["NeuMF", "0.4233", "316s"]])
    note_block(d, 560, 770, 420, 1, "标注块示例", "这是三行说明文字，用来验证中文字换行与行距是否正常。", "navy")
    legend(d, 700, 950, [(NAVY, "主操作"), (GREEN, "通过"), (RED, "阻断")])
    save(img, "_selftest")

