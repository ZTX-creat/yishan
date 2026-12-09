# -*- coding: utf-8 -*-
"""颐膳 YiShan · 管理端（PC 后台）线框
11_admin_model  模型中心：六候选同口径对比，ALS 在线 / NeuMF 离线
12_admin_audit  审计日志与 LLM 回放
只使用 wlib 原语；本文件新增的原语一律 a_ 前缀。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wlib import *          # noqa: F401,F403
from PIL import ImageFont

# ---------------------------------------------------------------- 本地原语
BOLD_PATH = r"C:\Windows\Fonts\msyhbd.ttc"
_bfonts = {}


def a_bf(size):
    """粗体（msyhbd），拿不到就退回常规体"""
    size = int(round(size))
    if size not in _bfonts:
        try:
            _bfonts[size] = ImageFont.truetype(BOLD_PATH, size)
        except Exception:
            _bfonts[size] = F(size)
    return _bfonts[size]


def a_bt(d, x, y, s, size=10, color=INK, anchor="la"):
    d.text((x, y), s, font=a_bf(size), fill=color, anchor=anchor)


def a_wrap(d, s, size, maxw):
    lines, cur = [], ""
    for ch in s:
        if d.textlength(cur + ch, font=F(size)) <= maxw:
            cur += ch
        else:
            lines.append(cur)
            cur = ch
    lines.append(cur)
    return lines


NO_START = "，。、；：？！）」』》…·%"
NO_END = "（「『《"


def a_flow(d, s, size, maxw):
    """语义换行：英文/数字串不拆开，标点不落行首，返回带 \\n 的段落"""
    units, i = [], 0
    latin = "@._%+-/:=()"
    while i < len(s):
        ch = s[i]
        if ch.isascii() and (ch.isalnum() or ch in latin):
            j = i
            while j < len(s) and s[j].isascii() and (s[j].isalnum() or s[j] in latin):
                j += 1
            units.append(s[i:j])
            i = j
        else:
            units.append(ch)
            i += 1
    lines, cur = [], ""
    for u in units:
        if TW(d, cur + u, size) <= maxw or not cur:
            cur += u
        elif u[0] in NO_START:
            # 标点不落行首：连同前一个字一起挪到下一行
            moved = cur[-1] + u
            lines.append(cur[:-1])
            cur = moved
        elif cur[-1] in NO_END:
            lines.append(cur[:-1])
            cur = cur[-1] + u
        else:
            lines.append(cur)
            cur = u
    if cur:
        lines.append(cur)
    return "\n".join(lines)


def a_cols(x, w, cols):
    """与 tbl 完全一致的列切线，便于在单元格上叠 badge"""
    total = sum(c[1] for c in cols)
    out, acc = [], x
    for c in cols:
        cw = w * c[1] / total
        out.append((acc, cw))
        acc += cw
    return out


def a_caret(d, cx, cy, color=MUTED, w=7, h=4):
    d.line([(cx - w / 2, cy - h / 2), (cx, cy + h / 2), (cx + w / 2, cy - h / 2)],
           fill=color, width=2, joint="curve")


def a_select(d, x, y, text, w, h=32, size=10):
    rr(d, [x, y, x + w, y + h], r=8, fill=PAPER, outline=BORDER)
    T(d, x + 12, y + h / 2, text, size=size, color=INK2, anchor="lm")
    a_caret(d, x + w - 15, y + h / 2 + 1)
    return x + w


def a_search(d, box, ph, size=10):
    x1, y1, x2, y2 = box
    rr(d, box, r=8, fill=PAPER, outline=BORDER)
    cx, cy = x1 + 16, (y1 + y2) / 2
    d.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], outline=LIGHT, width=2)
    d.line([(cx + 4, cy + 4), (cx + 9, cy + 9)], fill=LIGHT, width=2)
    T(d, x1 + 32, cy, ph, size=size, color=LIGHT, anchor="lm")
    return box


def a_bubble(d, y, text, xl, xr, size=9.5, maxw=196, fill=PAPER, outline=BORDER,
             fg=INK2, right=False, pad=11, lead=1.6):
    lines = a_flow(d, text, size, maxw).split("\n")
    bw = max(TW(d, ln, size) for ln in lines) + pad * 2
    h = len(lines) * size * lead + pad * 1.5
    x0 = (xr - bw) if right else xl
    rr(d, [x0, y, x0 + bw, y + h], r=9, fill=fill, outline=outline)
    for i, ln in enumerate(lines):
        T(d, x0 + pad, y + pad * 0.78 + i * size * lead, ln, size=size, color=fg)
    return h


def a_link(d, xr, y, items, size=10, color=BLUE, gap=20):
    """右对齐的一排文字链"""
    cx = xr
    for s in reversed(items):
        T(d, cx, y, s, size=size, color=color, anchor="rm")
        cx -= TW(d, s, size) + gap


def a_quote(d, x, y, w, label, text, tone=NAVY, bg=T_NAVY, edge=(205, 218, 233)):
    """标注栏收尾：一条引文式的小卡"""
    lines = a_flow(d, text, 10, w - 58).split("\n")
    h = 34 + len(lines) * 16 + 12
    rr(d, [x, y, x + w, y + h], r=10, fill=bg, outline=edge)
    d.rounded_rectangle([x, y + 12, x + 4, y + h - 12], radius=2, fill=tone, outline=tone)
    T(d, x + 18, y + 13, label, size=9, color=tone)
    T(d, x + 18 + TW(d, label, 9) + 10, y + 13, "答辩时可直接念这一句", size=8.5, color=LIGHT)
    for i, ln in enumerate(lines):
        T(d, x + 18, y + 32 + i * 16, ln, size=10, color=INK2)
    return h


# ---------------------------------------------------------------- 屏 11
MODEL_COLS = [("模型", 2.55), ("Recall@10", 1.5, "right"), ("NDCG@10", 1.5, "right"),
              ("Precision@10", 1.72, "right"), ("训练耗时", 1.32, "right"), ("状态", 1.0, "center")]
MODEL_ROWS = [
    ("PopRec", "0.0812", "0.1743", "0.0402", "1s", "基线"),
    ("ItemKNN", "0.3106", "0.5218", "0.1503", "6s", "基线"),
    ("SVD", "0.3887", "0.6024", "0.1856", "9s", "基线"),
    ("ALS", "0.4182", "0.6401", "0.2011", "12s", "在线"),
    ("BPR", "0.4091", "0.6287", "0.1978", "48s", "候选"),
    ("NeuMF", "0.4233", "0.6452", "0.2038", "316s", "候选"),
]
BARS = [("PopRec", 0.0812, "base"), ("ItemKNN", 0.3106, "base"), ("SVD", 0.3887, "base"),
        ("ALS", 0.4182, "on"), ("BPR", 0.4091, "base"), ("NeuMF", 0.4233, "top")]


def screen_model():
    img, d, top = page("11 · 管理端 · 模型中心", "对应方案 14 节管理端第 2 屏", "管理端")
    bx1, by1, bx2, by2 = browser(d, 40, 100, 940, 620, "yishan.local/admin/models", "颐膳 · 管理端")
    sidebar(d, (bx1, by1, bx2, by2),
            [("运营", [("看板", None), ("选餐统计", None)]),
             ("算法", [("模型中心", None), ("训练任务", None)]),
             ("系统", [("账号权限", None), ("审计日志", None), ("数据字典", None)])],
            active="模型中心", w=176)

    CX, CW = bx1 + 176 + 24, 720          # 240 .. 960

    # ---- 1. 在线状态条
    rr(d, [CX, 150, CX + CW, 186], r=9, fill=T_GREEN, outline=(199, 222, 205))
    d.ellipse([CX + 16, 164, CX + 24, 172], fill=GREEN)
    T(d, CX + 32, 168, "当前在线：ALS v3 · 2026-12-08 上线", size=10.5, color=GREEN, anchor="lm")
    a_link(d, CX + CW - 16, 168, ["切换模型", "回滚"])

    # ---- 2. 标题
    T(d, CX, 199, "离线评测对比（同数据划分 / 同候选集 / 5 个随机种子）", size=12.5, color=INK)
    T(d, CX + CW, 204, "实验 ID exp-20261208", size=9, color=MUTED, anchor="ra")

    # ---- 3. 对比表
    ty, head_h, row_h = 228, 30, 31
    rows = []
    for i, r in enumerate(MODEL_ROWS):
        row = list(r[:5])
        row.append("")                      # 状态列留空，稍后叠 badge
        if i == 5:                          # NeuMF 数值稍后手绘（粗体）
            row[1] = row[2] = row[3] = row[4] = ""
        rows.append(row)
    xs = a_cols(CX, CW, MODEL_COLS)
    tbl(d, CX, ty, CW, MODEL_COLS, rows, row_h=row_h, head_h=head_h, size=10)

    # ALS 行：左侧强调条
    als_y = ty + head_h + 3 * row_h
    d.rectangle([CX + 1, als_y + 7, CX + 3, als_y + row_h - 7], fill=GREEN)

    # 状态 badge（与 tbl 同一套行高，逐格居中）
    sx, sw = xs[5]
    for i, r in enumerate(MODEL_ROWS):
        st = r[5]
        cy = ty + head_h + i * row_h + row_h / 2
        if st == "在线":
            f, g, o = T_GREEN, GREEN, (196, 220, 202)
        else:
            f, g, o = T_GRAY, MUTED, BORDER
        bw = TW(d, st, 9.5) + 20
        badge(d, sx + (sw - bw) / 2, cy - 10.5, st, fill=f, fg=g, outline=o, pad=10)

    # NeuMF：指标粗体，耗时不粗（提示代价）
    nf_y = ty + head_h + 5 * row_h + row_h / 2
    for ci in (1, 2, 3):
        a_bt(d, xs[ci][0] + xs[ci][1] - 12, nf_y, MODEL_ROWS[5][ci], size=10,
             color=NAVY, anchor="rm")
    a_bt(d, xs[4][0] + xs[4][1] - 12, nf_y, "316s", size=10, color=AMBER, anchor="rm")

    # ---- 4. 左：柱状图
    ch1, ch2 = 462, 706
    card(d, [CX, ch1, CX + 344, ch2], r=11, fill=PAPER)
    T(d, CX + 16, ch1 + 13, "Recall@10 对比", size=11, color=INK)

    px0, px1 = CX + 58, CX + 326
    base, ptop, maxv = 658, 524, 0.46
    scale = (base - ptop) / maxv
    for tv in (0.2, 0.4):
        gy = base - tv * (base - ptop) / maxv
        dashed(d, [(px0, gy), (px1, gy)], color=(233, 238, 244), dash=5, gap=5)
        T(d, px0 - 8, gy, "%.1f" % tv, size=8, color=LIGHT, anchor="rm")
    T(d, px0 - 8, base, "0", size=8, color=LIGHT, anchor="rm")
    d.line([(px0, base), (px1, base)], fill=(206, 215, 226), width=1)

    n = len(BARS)
    slot = (px1 - px0) / n
    bwid = 24
    for i, (name, val, tone) in enumerate(BARS):
        cx = px0 + slot * (i + 0.5)
        h = val * scale
        if tone == "top":
            fillc, edge = NAVY, NAVY
        elif tone == "on":
            fillc, edge = GREEN, GREEN
        else:
            fillc, edge = (203, 214, 229), (186, 199, 217)
        d.rectangle([cx - bwid / 2, base - h, cx + bwid / 2, base], fill=fillc, outline=edge)
        lab = "%.4f" % val
        if tone == "top":
            a_bt(d, cx, base - h - 6, lab, size=8.5, color=NAVY, anchor="ms")
            a_bt(d, cx, base - h - 20, "最高", size=8, color=NAVY, anchor="ms")
        else:
            T(d, cx, base - h - 6, lab, size=8.5, color=MUTED, anchor="ms")
        T(d, cx, base + 8, name, size=8.5, color=NAVY if tone != "base" else INK2, anchor="ma")

    legend(d, CX + 16, ch2 - 22, [(GREEN, "当前在线 ALS"), (NAVY, "指标最高 NeuMF")])

    # ---- 5. 右：取舍说明
    nx1, nx2 = CX + 360, CX + CW
    card(d, [nx1, ch1, nx2, ch2], r=11, fill=PAPER)
    T(d, nx1 + 18, ch1 + 13, "取舍说明", size=11, color=INK)
    para = ("NeuMF 指标最高，但训练耗时是 ALS 的 26 倍；ALS 在分钟级可重训，"
            "故选为主要在线模型，NeuMF 每日离线重训后评估。")
    ph = PARA(d, nx1 + 18, ch1 + 38, para, size=9.5, color=INK2,
              maxw=nx2 - nx1 - 36, lead=1.62)
    ly = ch1 + 40 + ph + 8
    line_h(d, nx1 + 18, nx2 - 18, ly, HAIR)

    T(d, nx1 + 18, ly + 9, "训练耗时（越短越能日更）", size=8.5, color=MUTED)
    bx1b, bx2b = nx1 + 18, nx2 - 18
    T(d, bx1b, ly + 30, "ALS", size=9.5, color=INK2)
    T(d, bx2b, ly + 30, "12s", size=9.5, color=GREEN, anchor="ra")
    progress(d, [bx1b, ly + 46, bx2b, ly + 52], 12 / 316, tone=GREEN, h=6)
    T(d, bx1b, ly + 62, "NeuMF", size=9.5, color=INK2)
    T(d, bx2b, ly + 62, "316s", size=9.5, color=AMBER, anchor="ra")
    progress(d, [bx1b, ly + 78, bx2b, ly + 84], 1.0, tone=AMBER, h=6)

    line_h(d, nx1 + 18, nx2 - 18, ly + 102, HAIR)
    kv(d, nx1 + 18, ly + 110, "重训节奏", "分钟级 / 每日离线", w=nx2 - nx1 - 36, size=9.5)
    kv(d, nx1 + 18, ly + 132, "结论", "主模型 ALS v3", w=nx2 - nx1 - 36, size=9.5, vc=GREEN)

    # ---- 6. 右侧标注
    notes_model(d)
    save(img, "11_admin_model")


def notes_model(d):
    nx, nw, y = 1010, 440, 100
    blocks = [
        ("navy", "为什么这样排",
         "顶部状态条先答「现在跑的是哪一版」，切换与回滚就放在同一行，改错 10 秒内能退回；"
         "中间是同口径评测表，六行竖着扫就能比；下面用柱状图把 Recall@10 的差距拉开，最高的深蓝、在线的深绿。"
         "表格在左、取舍卡在右，是「先数据、后判断」。三处视觉锚点只留三个：绿条表示现在，粗体行表示最好，深蓝柱表示差距，其余全部降噪。"),
        ("green", "答辩怎么讲",
         "一句结论：ALS 不是指标最高，但是唯一能分钟级重训的。三个数撑住这句话——"
         "Recall@10 差 0.0051，NDCG@10 差 0.0051，训练耗时差 26 倍。"
         "再补一句：NeuMF 没下线，它每天离线重训，下一轮代价降下来就能顶上。"
         "被追问时先认差异，再讲窗口：凌晨维护窗只有 30 分钟，316 秒的重训加评估排不进去，12 秒可以连跑三遍。"),
        ("red", "不要这样做",
         "不要只截一张「指标最高」的图就宣布结论，评委会追问代价；别把 NeuMF 说成主模型；"
         "不要混用基线、候选、在线三个词；也不要在表里只留 ALS 一个模型，没有对手的数字说不清。"
         "更不要把 316s 藏进小字——代价藏起来，结论就不可信。"),
        ("amber", "指标口径",
         "Recall@10 取前 10 条里命中的比例；NDCG@10 计入位置折损；Precision@10 取前 10 条里相关菜品占比。"
         "全部为 5 个随机种子均值，候选集固定为当日可推荐菜品池，训练集 2026-01 至 2026-11。"
         "训练耗时为 10 次重跑的 P50，不含特征回填与候选集生成。"),
    ]
    for i, (tone, title, text) in enumerate(blocks, 1):
        hgt = note_block(d, nx, y, nw, i, title, a_flow(d, text, 10, nw - 38), tone)
        y += hgt + 22
        if i < len(blocks):
            line_h(d, nx + 2, nx + nw - 2, y - 13, HAIR)
    a_quote(d, nx, y + 6, nw, "一句话",
            "ALS 不是最强，但是唯一能在分钟级重训的，所以它在线；"
            "NeuMF 最强但太贵，所以它只做每日离线评估。")


# ---------------------------------------------------------------- 屏 12
AUDIT_COLS = [("时间", 1.38), ("操作人", 0.9), ("动作", 1.24), ("对象", 1.5)]
AUDIT_ROWS = [
    ("12-09 20:14", "赵主管", "截止后调整", "张*姨·午餐"),
    ("12-09 18:02", "李医生", "确认饮食限制", "王*伯·低钠"),
    ("12-08 09:31", "系统", "模型上线", "ALS v3"),
    ("12-07 16:45", "陈配餐", "发布菜单", "12-08 午餐"),
    ("12-07 11:20", "赵主管", "护理代选", "刘*奶奶·晚餐"),
]


def screen_audit():
    img, d, top = page("12 · 管理端 · 审计与 LLM 回放", "对应方案 14 节管理端第 3 屏", "管理端")
    bx1, by1, bx2, by2 = browser(d, 40, 100, 940, 620, "yishan.local/admin/audit", "颐膳 · 管理端")
    sidebar(d, (bx1, by1, bx2, by2),
            [("运营", [("看板", None), ("选餐统计", None)]),
             ("算法", [("模型中心", None), ("训练任务", None)]),
             ("系统", [("账号权限", None), ("审计日志", None), ("数据字典", None)])],
            active="审计日志", w=176)

    CX, CW = bx1 + 176 + 24, 720          # 240 .. 960

    # ---- 1. 筛选条
    fx = CX
    for label in ["时间：近 7 天", "操作人：全部", "动作：全部"]:
        w = TW(d, label, 10) + 42
        a_select(d, fx, 152, label, w)
        fx += w + 10
    a_search(d, [CX + CW - 186, 152, CX + CW, 184], "搜索操作人或对象")
    line_h(d, CX, CX + CW, 198, HAIR)

    # ---- 2. 左：审计日志
    LX, LW = CX, 420
    T(d, LX, 208, "审计日志", size=11.5, color=INK)
    T(d, LX + LW, 212, "共 1 284 条 · 仅追加", size=9, color=MUTED, anchor="ra")
    ty, head_h, row_h = 230, 30, 46
    d.rectangle([LX, ty + head_h, LX + LW, ty + head_h + row_h], fill=(253, 242, 239))
    tbl(d, LX, ty, LW, AUDIT_COLS, [list(r) for r in AUDIT_ROWS],
        row_h=row_h, head_h=head_h, size=10)
    d.rectangle([LX + 1, ty + head_h + 9, LX + 3, ty + head_h + row_h - 9], fill=RED)

    pag_y = ty + head_h + 5 * row_h + 18
    T(d, LX, pag_y, "‹ 上一页", size=9.5, color=MUTED, anchor="la")
    T(d, LX + LW / 2, pag_y, "1 / 257", size=9.5, color=INK2, anchor="ma")
    T(d, LX + LW, pag_y, "下一页 ›", size=9.5, color=BLUE, anchor="ra")

    # 留痕规则
    ry = pag_y + 30
    rr(d, [LX, ry, LX + LW, ry + 92], r=10, fill=(250, 252, 254), outline=BORDER)
    T(d, LX + 14, ry + 12, "留痕规则", size=9.5, color=INK)
    for i, ln in enumerate(["日志仅追加，不可编辑或删除",
                            "截止后调整需双人确认，并留原因原文",
                            "导出带操作人与时间戳，留存 180 天"]):
        d.ellipse([LX + 16, ry + 36 + i * 18, LX + 20, ry + 40 + i * 18], fill=LIGHT)
        T(d, LX + 28, ry + 33 + i * 18, ln, size=9, color=MUTED)

    # ---- 3. 右：详情卡（红左边框）
    RX, RW = CX + 436, 284                # 676 .. 960，两栏之间 16px
    dy1, dy2 = 208, 386
    card(d, [RX, dy1, RX + RW, dy2], r=10, fill=PAPER)
    d.rounded_rectangle([RX, dy1 + 10, RX + 5, dy2 - 10], radius=2, fill=RED, outline=RED)
    T(d, RX + 18, dy1 + 13, "截止后调整", size=11.5, color=INK)
    badge(d, RX + RW - 76, dy1 + 13, "高风险", fill=T_RED, fg=RED, outline=(228, 196, 192))

    T(d, RX + 18, dy1 + 44, "原菜品", size=9, color=MUTED)
    T(d, RX + 62, dy1 + 44, "「红烧肉」", size=9.5, color=MUTED)
    T(d, RX + 18, dy1 + 68, "新菜品", size=9, color=MUTED)
    T(d, RX + 62, dy1 + 67, "「清蒸鱼」", size=9.5, color=NAVY)
    T(d, RX + 18, dy1 + 92, "原因", size=9, color=MUTED)
    T(d, RX + 62, dy1 + 92, "家属要求，术后改软食", size=9.5, color=INK2)
    T(d, RX + 18, dy1 + 118, "发起人", size=9, color=MUTED)
    T(d, RX + 62, dy1 + 118, "赵主管", size=9.5, color=INK2)
    T(d, RX + 130, dy1 + 118, "确认人", size=9, color=MUTED)
    T(d, RX + 174, dy1 + 118, "陈配餐", size=9.5, color=INK2)
    T(d, RX + 18, dy1 + 142, "时间", size=9, color=MUTED)
    T(d, RX + 62, dy1 + 142, "12-09 20:14", size=9.5, color=INK2)

    # ---- 4. 右：LLM 回放卡
    ay1, ay2 = 398, 706
    card(d, [RX, ay1, RX + RW, ay2], r=10, fill=(247, 249, 252), outline=BORDER)
    T(d, RX + 16, ay1 + 13, "LLM 对话回放", size=10.5, color=INK)
    T(d, RX + RW - 16, ay1 + 15, "只读", size=8.5, color=LIGHT, anchor="ra")
    line_h(d, RX + 16, RX + RW - 16, ay1 + 35, (228, 234, 242))

    bl, br = RX + 16, RX + RW - 16
    T(d, br, ay1 + 44, "用户", size=8, color=LIGHT, anchor="ra")
    h = a_bubble(d, ay1 + 54, "把我明天的鱼换成不腥的", bl, br, size=9.5, maxw=180,
                 fill=(233, 240, 248), outline=(214, 226, 240), fg=INK2, right=True)

    ty2 = ay1 + 54 + h + 16
    tool = ["get_my_restrictions → 低钠 / 软食", "recommend(午餐, 3) → 返回 3 条"]
    th = len(tool) * 15 + 20
    rr(d, [bl, ty2, br, ty2 + th], r=8, fill=(240, 243, 248), outline=(228, 233, 241))
    T(d, bl + 10, ty2 + 7, "工具调用", size=7.5, color=LIGHT)
    for i, ln in enumerate(tool):
        T(d, bl + 10, ty2 + 21 + i * 15, ln, size=8.5, color=MUTED)

    ty3 = ty2 + th + 26
    T(d, bl, ty3 - 14, "助手", size=8, color=LIGHT)
    h2 = a_bubble(d, ty3, "给您换成清蒸鲈鱼，比红烧鱼少 210mg 钠，也是软食。要现在确认吗？",
                  bl, br, size=9.5, maxw=203, fill=PAPER, outline=BORDER, fg=INK2)

    cy1 = ty3 + h2 + 24
    line_h(d, RX + 16, RX + RW - 16, cy1 - 12, (228, 234, 242))
    rr(d, [RX + 14, cy1, RX + RW - 14, cy1 + 34], r=8, fill=T_GREEN, outline=(206, 226, 210))
    T(d, RX + 24, cy1 + 17, "数字回验通过：钠 380mg 与菜品库一致", size=8.5, color=GREEN, anchor="lm")

    notes_audit(d)
    save(img, "12_admin_audit")


def notes_audit(d):
    nx, nw, y = 1010, 440, 100
    blocks = [
        ("navy", "为什么这样排",
         "筛选条在最上，回答「看哪一段」；左侧日志表回答「谁在什么时候动了什么」；"
         "右上详情卡回答「改成了什么」；右下回放回答「机器当时怎么说的」。"
         "从人到事、从事到证据，是同一句追问的四层答案。选中行用浅红底加左侧红条，和右上卡片的红边框呼应。"
         "两栏宽 420 与 284，中间留 16px：左边给面，右边给点。"),
        ("green", "答辩怎么讲",
         "先点红的那条：截止后调整是系统里风险最高的动作，所以必须双人、必须留原因、必须能回放。"
         "再点回放卡底部的绿色校验行——模型说的「380mg」不是编的，是从菜品库回查过的。"
         "最后说：推荐可以自动，但改动一定是人签的字。"
         "被问「凭什么信这段回放」，指校验行：数字可回查，工具调用有入参，全链路只读。"),
        ("red", "不要这样做",
         "不要做成只读的流水账：没有详情卡，就说不出「改了哪道菜」；不要把 LLM 回复原样展示而不标校验结果；"
         "不要把「系统」和真人混在操作人里不区分；更不要给日志加「编辑」按钮。"
         "也别把详情藏进二级弹窗——现场点三次才能说清一件事。"),
        ("amber", "合规要点",
         "日志落库即不可变，只追加不改写；导出带操作人、时间戳与用途；"
         "涉及饮食禁忌的改动同步写入被照护者档案；日常留存 180 天，截止后调整类留 3 年。"
         "字段级留全：谁、何时、哪台设备、改了什么、依据什么、谁确认。"),
    ]
    for i, (tone, title, text) in enumerate(blocks, 1):
        hgt = note_block(d, nx, y, nw, i, title, a_flow(d, text, 10, nw - 38), tone)
        y += hgt + 22
        if i < len(blocks):
            line_h(d, nx + 2, nx + nw - 2, y - 13, HAIR)
    a_quote(d, nx, y + 6, nw, "一句话",
            "推荐可以自动，但每一次改动都要有人签字、有原因、能回放。",
            tone=GREEN, bg=T_GREEN, edge=(200, 224, 206))


if __name__ == "__main__":
    screen_model()
    screen_audit()
