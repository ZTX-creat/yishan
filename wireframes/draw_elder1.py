# -*- coding: utf-8 -*-
"""颐膳 YiShan · 老人端（手机 H5）线框 —— 3 屏
01_menu 明日餐单 / 02_recommend 午餐推荐 / 03_dish 菜品详情
共用原语来自 wlib.py；本文件自定义原语以 e1_ 前缀开头。
"""
import os
import sys
import math

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wlib
from wlib import *
from PIL import Image, ImageDraw

WARN = []


# ---------------- 自检工具 ----------------
def e1_fit(d, s, size, maxw, tag=""):
    w = TW(d, s, size)
    if w > maxw + 0.6:
        WARN.append("[溢出] %s  %r  %.1f > %.1f" % (tag, s, w, maxw))
    return w


def e1_note_h(d, text, w=420):
    n = len(wlib._wrap(d, text, 10, w - 34))
    return 23 + n * 16 + 10


# ---------------- 自定义原语 ----------------
def e1_fix_status(d, cx1, cy1, cx2):
    """状态栏右端：wlib.phone 的电量百分比压在电池框上，这里盖掉重画"""
    d.rectangle([cx2 - 76, cy1 - 33, cx2 - 4, cy1 - 7], fill=PAPER)
    T(d, cx2 - 14, cy1 - 18, "86%", size=9, color=INK2, anchor="rm")
    d.rounded_rectangle([cx2 - 66, cy1 - 24, cx2 - 44, cy1 - 12], radius=3, outline=INK2, width=1)
    d.rectangle([cx2 - 64, cy1 - 22, cx2 - 48, cy1 - 14], fill=INK2)
    d.rectangle([cx2 - 43, cy1 - 21, cx2 - 41, cy1 - 15], fill=INK2)


def e1_star(d, cx, cy, ro=12, ri=5.2, color=NAVY, width=2):
    pts = []
    for i in range(10):
        ang = -math.pi / 2 + i * math.pi / 5
        rad = ro if i % 2 == 0 else ri
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    d.line(pts + [pts[0]], fill=color, width=int(width), joint="curve")


def e1_dash_rr(d, box, r=14, color=(170, 178, 190), width=2, dash=8, gap=6):
    """圆角矩形虚线描边"""
    x1, y1, x2, y2 = box
    r = min(r, (x2 - x1) / 2.0, (y2 - y1) / 2.0)
    pts = [(x1 + r, y1), (x2 - r, y1)]
    for a in range(-90, 1, 5):
        t = math.radians(a)
        pts.append((x2 - r + r * math.cos(t), y1 + r + r * math.sin(t)))
    pts.append((x2, y2 - r))
    for a in range(0, 91, 5):
        t = math.radians(a)
        pts.append((x2 - r + r * math.cos(t), y2 - r + r * math.sin(t)))
    pts.append((x1 + r, y2))
    for a in range(90, 181, 5):
        t = math.radians(a)
        pts.append((x1 + r + r * math.cos(t), y2 - r + r * math.sin(t)))
    pts.append((x1, y1 + r))
    for a in range(180, 271, 5):
        t = math.radians(a)
        pts.append((x1 + r + r * math.cos(t), y1 + r + r * math.sin(t)))
    per = dash + gap
    acc = 0.0
    for i in range(len(pts) - 1):
        ax, ay = pts[i]
        bx, by = pts[i + 1]
        seg = math.hypot(bx - ax, by - ay)
        if seg < 0.05:
            continue
        pos = 0.0
        while pos < seg - 0.05:
            ph = acc % per
            if ph < dash:
                take = min(dash - ph, seg - pos)
                if take > 0.3:
                    t0, t1 = pos / seg, (pos + take) / seg
                    d.line([(ax + (bx - ax) * t0, ay + (by - ay) * t0),
                            (ax + (bx - ax) * t1, ay + (by - ay) * t1)],
                           fill=color, width=width)
                pos += take
                acc += take
            else:
                take = min(per - ph, seg - pos)
                pos += take
                acc += take


def e1_tag(d, box, text, tone="navy", size=13):
    tones = {"navy": (T_NAVY, NAVY, (205, 218, 233)),
             "gray": (T_GRAY, MUTED, BORDER),
             "amber": (T_AMBER, AMBER, (233, 214, 178))}
    f, c, o = tones.get(tone, tones["navy"])
    rr(d, box, r=10, fill=f, outline=o)
    T(d, (box[0] + box[2]) / 2, (box[1] + box[3]) / 2 + 1, text,
      size=size, color=c, anchor="mm")


def e1_status(d, box, text, fill=T_GREEN, fg=GREEN, outline=(196, 220, 202), size=11.5):
    rr(d, box, r=9, fill=fill, outline=outline)
    T(d, (box[0] + box[2]) / 2, (box[1] + box[3]) / 2 + 1, text,
      size=size, color=fg, anchor="mm")


def e1_nav_pill(d, box, text, fill=T_NAVY, fg=NAVY, outline=(205, 218, 233), size=12.5):
    rr(d, box, r=9, fill=fill, outline=outline)
    T(d, (box[0] + box[2]) / 2, (box[1] + box[3]) / 2 + 1, text,
      size=size, color=fg, anchor="mm")


def e1_btn(d, box, text, tone="primary", size=12.5, r=9):
    """按钮（自绘：wlib.btn 的 ghost 用 float 描边宽度，当前 Pillow 会报错）"""
    x1, y1, x2, y2 = box
    fills = {"primary": NAVY, "green": GREEN, "red": RED, "blue": BLUE, "amber": AMBER}
    if tone == "ghost":
        rr(d, box, r=r, fill=PAPER, outline=BORDER, width=2)
        T(d, (x1 + x2) / 2, (y1 + y2) / 2 + 1, text, size=size, color=INK2, anchor="mm")
    else:
        f = fills.get(tone, NAVY)
        rr(d, box, r=r, fill=f, outline=f)
        T(d, (x1 + x2) / 2, (y1 + y2) / 2 + 1, text, size=size, color=PAPER, anchor="mm")


def e1_notes(d, items):
    """2 列 x 2 行标注；items = [(num, title, text, tone)] * 4"""
    xs, w, top = [560, 1000], 420, 100
    hs = [e1_note_h(d, it[2], w) for it in items]
    row2 = top + max(hs[0], hs[2]) + 110
    note_block(d, xs[0], top, w, items[0][0], items[0][1], items[0][2], items[0][3])
    note_block(d, xs[0], row2, w, items[1][0], items[1][1], items[1][2], items[1][3])
    note_block(d, xs[1], top, w, items[2][0], items[2][1], items[2][2], items[2][3])
    note_block(d, xs[1], row2, w, items[3][0], items[3][1], items[3][2], items[3][3])
    return row2 + max(hs[1], hs[3])


def e1_spec_panel(d, x, y, w):
    rows = [("正文字号", "12 - 13 px"), ("标题字号", "15 - 19 px"), ("主按钮高", "44 - 46 px"),
            ("页边距", "16 px"), ("卡片间距", "14 - 16 px"), ("实心主按钮", "每屏 1 个")]
    h = 160
    card(d, [x, y, x + w, y + h], r=12)
    T(d, x + 20, y + 16, "本屏规格自检", size=12, color=INK)
    line_h(d, x + 20, x + w - 20, y + 42, HAIR)
    cw = (w - 40) / 3.0
    for i, (k, v) in enumerate(rows):
        col, row = i % 3, i // 3
        xk = x + 20 + col * cw
        yk = y + 56 + row * 50
        T(d, xk, yk, k, size=10, color=MUTED)
        T(d, xk, yk + 17, v, size=12.5, color=INK2)
    return y + h


def e1_flow(d, x, y, steps, active):
    """本屏在 3 屏流程中的位置"""
    T(d, x, y + 18, "本屏在流程中的位置", size=10.5, color=MUTED, anchor="lm")
    px = x + 118
    for i, s in enumerate(steps):
        bw = 150
        bx = px + i * (bw + 44)
        if i == active:
            e1_btn(d, [bx, y, bx + bw, y + 36], s, tone="primary", size=12)
        else:
            e1_btn(d, [bx, y, bx + bw, y + 36], s, tone="ghost", size=12)
        if i < len(steps) - 1:
            T(d, bx + bw + 22, y + 18, "→", size=15, color=LIGHT, anchor="mm")
    return y + 36


def e1_bottom(d, yb, active):
    yp = e1_spec_panel(d, 560, yb + 100, 860)
    yf = e1_flow(d, 560, yp + 54, ["明日餐单", "午餐推荐", "菜品详情"], active)
    legend(d, 560, yf + 26, [(NAVY, "主操作"), (GREEN, "已核对"), (AMBER, "待办 / 截止提醒"),
                             (RED, "需停一下再确认")])


# =========================================================
# 01 明日餐单
# =========================================================
def screen1():
    img, d, top = page("01 · 老人端 · 明日餐单", "对应方案 14 节老人端第 1 屏", "老人端")
    cx1, cy1, cx2, cy2 = phone(d, 60, 100)
    e1_fix_status(d, cx1, cy1, cx2)
    PAD = 16
    L, R = cx1 + PAD, cx2 - PAD

    # 导航
    y = navbar(d, (cx1, cy1, cx2, cy2), "明天 · 12月10日", back=False, sub="周三")
    # wlib 的副标题只有 9.5px，老人端抬到 12px
    d.rectangle([cx1 + 210, cy1 + 40, cx1 + 350, cy1 + 60], fill=PAPER)
    T(d, (cx1 + cx2) / 2, cy1 + 49, "周三", size=12, color=MUTED, anchor="mm")
    e1_nav_pill(d, [R - 74, cy1 + 16, R, cy1 + 56], "语音", size=12.5)

    # 截止提示条
    bar = [L, y + 12, R, y + 62]
    rr(d, bar, r=10, fill=T_AMBER, outline=(233, 214, 178))
    bm = (bar[1] + bar[3]) / 2.0
    e1_fit(d, "选餐截止：今晚 20:00", 13, 210, "截止条左")
    T(d, L + 14, bm, "选餐截止：今晚 20:00", size=13, color=AMBER, anchor="lm")
    e1_fit(d, "还剩 6 小时", 12, 110, "截止条右")
    T(d, R - 14, bm, "还剩 6 小时", size=12, color=(148, 96, 22), anchor="rm")

    # 三张餐卡
    CH, GAP = 144, 14
    cy = bar[3] + 14
    cards = [
        ("早餐", "已选 2 道 / 共 4 类", "清蒸鲈鱼 · 小米粥 · 清炒时蔬", "ghost", "去选", "navy", False),
        ("午餐", "已选 3 道 / 共 4 类", "香菇滑鸡 · 冬瓜排骨 · 米饭", "status", "已选 3 道", "navy", False),
        ("晚餐", None, "今晚 20:00 前选好，明早 7 点送到", "primary", "去选", "gray", True),
    ]
    for i, (lab, l1, l2, kind, btxt, tone, dashed) in enumerate(cards):
        box = [L, cy, R, cy + CH]
        if dashed:
            rr(d, box, r=14, fill=(252, 253, 255), outline=(252, 253, 255))
            e1_dash_rr(d, box, r=14)
        else:
            card(d, box, r=14)
        # 类别标签
        e1_tag(d, [L + 14, cy + 53, L + 76, cy + 93], lab, tone)
        # 第一行
        tx = L + 88
        if l1 is None:
            T(d, tx, cy + 54, "还没选", size=13.5, color=AMBER)
            w1 = TW(d, "还没选", 13.5)
            T(d, tx + w1 + 6, cy + 56, "/ 共 4 类", size=12.5, color=MUTED)
        else:
            e1_fit(d, l1, 13, 200, "卡1行%d" % i)
            T(d, tx, cy + 54, l1, size=13, color=INK)
        # 第二行
        e1_fit(d, l2, 12, 210, "卡2行%d" % i)
        PARA(d, tx, cy + 78, l2, size=12, color=MUTED, maxw=210, lead=1.5, maxlines=1)
        # 右侧动作
        rb = [R - 14 - 88, cy + 51, R - 14, cy + 95]
        if kind == "ghost":
            e1_btn(d, rb, btxt, tone="ghost", size=13, r=9)
        elif kind == "status":
            e1_status(d, rb, btxt)
        else:
            e1_btn(d, rb, btxt, tone="primary", size=13, r=9)
        cy += CH + GAP

    # 底部说明
    PARA(d, L, cy - 2, "今晚 20:00 前都能改，改完会电话通知您", size=12, color=MUTED,
         maxw=R - L, lead=1.5, maxlines=1)

    tabbar(d, (cx1, cy2 - 70, cx2, cy2), ["餐单", "选餐", "语音", "我的"], active=0)

    # ---- 标注 ----
    items = [
        (1, "为什么这样排",
         "老人端首页只做一件事：让老人一眼看出明天吃什么、还差哪一餐没选。截止时间压在导航下方，因为过了 20:00 就改不了；三张餐卡按早、中、晚自上而下排，不需要横向滑动；只有晚餐是空的，用虚线边框把「这里还没做」直接画出来，视线扫下来就能发现。",
         "navy"),
        (2, "答辩怎么讲",
         "把这一屏讲成「今天还差一步」的提醒页，而不是信息展示页。三个卡片的完成度是 2/4、3/4、0/4，形成递进对比，评委不用听解释也能看出优先级；全屏只有一个实心主按钮，就在晚餐卡上，其余两处用文字按钮和绿色状态，主次不打架。",
         "blue"),
        (3, "不要这样做",
         "不要把健康报告、活动通知、积分任务塞进首页；不要用红点和小数字催老人；不要三张卡都放同等的实心按钮，老人会不知道先点哪个；不要用低于 12px 的字写菜名，也不要让菜名折成三行以上。",
         "red"),
        (4, "数据从哪来",
         "餐单来自前一日 20:00 锁定的家庭套餐配置；「已选 2 道 / 共 4 类」读取老人端提交记录；「还剩 6 小时」由服务器时间与每日 20:00 截止时间实时相减，跨天自动重置，避免缓存导致倒计时错误。",
         "green"),
    ]
    e1_bottom(d, e1_notes(d, items), 0)
    save(img, "01_menu")


# =========================================================
# 02 午餐推荐
# =========================================================
def screen2():
    img, d, top = page("02 · 老人端 · 午餐推荐", "对应方案 14 节老人端第 2 屏", "老人端")
    cx1, cy1, cx2, cy2 = phone(d, 60, 100)
    e1_fix_status(d, cx1, cy1, cx2)
    PAD = 16
    L, R = cx1 + PAD, cx2 - PAD

    y = navbar(d, (cx1, cy1, cx2, cy2), "午餐推荐", back=True)
    e1_nav_pill(d, [R - 86, cy1 + 7, R, cy1 + 47], "换一批", fill=PAPER, fg=NAVY,
                outline=BORDER, size=12)

    # 说明条
    nb = [L, y + 10, R, y + 52]
    rr(d, nb, r=10, fill=T_BLUE, outline=(212, 226, 243))
    d.rounded_rectangle([nb[0] + 12, nb[1] + 12, nb[0] + 15, nb[3] - 12], radius=2, fill=NAVY)
    e1_fit(d, "按您常点的菜和口味相近老人的选择推荐", 12, 360, "说明条")
    T(d, nb[0] + 26, (nb[1] + nb[3]) / 2, "按您常点的菜和口味相近老人的选择推荐",
      size=12, color=NAVY, anchor="lm")

    # 三张推荐卡
    CH, GAP = 168, 12
    cy = nb[3] + 12
    data = [
        ("清蒸鲈鱼", "和您口味相近的 3 位老人常点", ["少盐", "软食"]),
        ("香菇滑鸡", "同楼 5 位老人上周点了 4 次", ["少油", "软食"]),
        ("虾仁蒸蛋", "爱吃软食的 6 位老人有 5 位选它", ["高蛋白", "易嚼"]),
    ]
    for i, (name, reason, tags) in enumerate(data):
        box = [L, cy, R, cy + CH]
        card(d, box, r=14)
        badge(d, L + 14, cy + 12, "推荐 %d" % (i + 1), fill=NAVY, fg=PAPER, size=10, h=22, pad=10)
        imgph(d, [L + 14, cy + 42, L + 124, cy + 152], r=10)
        tx = L + 136
        tw = R - 14 - tx
        e1_fit(d, name, 15, tw, "菜名%d" % i)
        T(d, tx, cy + 14, name, size=15, color=INK)
        e1_fit(d, reason, 12, tw, "理由%d" % i)
        PARA(d, tx, cy + 40, reason, size=12, color=INK2, maxw=tw, lead=1.5, maxlines=2)
        cxx = tx
        for t in tags:
            wch = chip(d, cxx, cy + 83, t, tone="navy", size=11, h=25, pad=10)
            cxx += wch + 8
        T(d, tx, cy + 134, "换一个", size=12, color=NAVY, anchor="lm")
        e1_btn(d, [R - 14 - 100, cy + 112, R - 14, cy + 156], "就吃这个",
               tone="primary", size=12.5)
        cy += CH + GAP

    tabbar(d, (cx1, cy2 - 70, cx2, cy2), ["餐单", "选餐", "语音", "我的"], active=1)

    items = [
        (1, "为什么这样排",
         "先给一句「为什么是这几道」的解释，再给菜，老人不容易觉得是被推销。三张卡纵向铺开，不做左右滑动，避免老人不知道还有下一页；每张卡的主动作固定在右下角同一位置，「换一个」放在左侧做次要操作，手指不用重新找按钮。",
         "navy"),
        (2, "答辩怎么讲",
         "推荐理由是协同过滤的结果被翻译成一句人话：和您口味相近的 3 位老人常点。它同时给出社会证据和可替换的权利，所以 Top-3 每一条都配「换一个」。这一屏的转化目标不是点击率，而是让老人敢下决定。",
         "blue"),
        (3, "不要这样做",
         "不要一次给 10 条以上推荐让老人翻；不要把相似度分数、模型名写进卡片；不要在推荐卡里塞整张营养表；不要用「热门」「爆款」这类词，老人更信「和您口味相近的人」而不是销量。",
         "red"),
        (4, "数据从哪来",
         "候选池来自营养师审核过的软食菜库；排序用协同过滤（同口味人群的复选与点赞加权）叠加规则过滤（过敏原、低钠、能量区间）；「换一批」从 Top-20 中轮换展示，不触发模型重训。",
         "green"),
    ]
    e1_bottom(d, e1_notes(d, items), 1)
    save(img, "02_recommend")


# =========================================================
# 03 菜品详情
# =========================================================
def screen3():
    img, d, top = page("03 · 老人端 · 菜品详情", "对应方案 14 节老人端第 3 屏", "老人端")
    cx1, cy1, cx2, cy2 = phone(d, 60, 100)
    e1_fix_status(d, cx1, cy1, cx2)
    PAD = 16
    L, R = cx1 + PAD, cx2 - PAD

    navbar(d, (cx1, cy1, cx2, cy2), "清蒸鲈鱼", back=True)
    e1_star(d, R - 18, cy1 + 27, ro=12, ri=5.2, color=NAVY, width=2)

    # 大图
    imgph(d, [L, 224, R, 424], r=12, label="菜品大图 1:1")

    # 菜名 + 副标题
    T(d, L, 434, "清蒸鲈鱼", size=19, color=INK)
    e1_fit(d, "约 320 千卡 · 软食（IDDSI 6）", 12, 360, "副标题")
    T(d, L, 463, "约 320 千卡 · 软食（IDDSI 6）", size=12, color=MUTED)

    # 1 食材
    c1 = [L, 490, R, 566]
    card(d, c1, r=12)
    T(d, L + 16, 500, "食材", size=13, color=INK)
    cxx = L + 16
    for nm in ["鲈鱼", "姜丝", "葱段", "蒸鱼豉油"]:
        wch = chip(d, cxx, 522, nm, tone="navy", size=11.5, h=28, pad=12)
        cxx += wch + 8
    if cxx - 8 > R - 16:
        WARN.append("[溢出] 食材 chip 行 %.1f > %.1f" % (cxx - 8, R - 16))

    # 2 营养
    c2 = [L, 578, R, 688]
    card(d, c2, r=12)
    T(d, L + 16, 588, "营养（每份）", size=13, color=INK)
    l(d, [(L + 206, 610), (L + 206, 676)], HAIR, 1)
    nut = [("能量", "320 千卡"), ("蛋白质", "28g"), ("钠", "380mg"), ("脂肪", "9g")]
    for i, (k, v) in enumerate(nut):
        col, row = i % 2, i // 2
        xk = L + 16 + col * 206
        yk = 608 + row * 40
        T(d, xk, yk, k, size=12, color=MUTED)
        wk = TW(d, k, 12)
        T(d, xk + wk + 8, yk - 2, v, size=14, color=INK)
        T(d, xk, yk + 21, "估算值", size=10.5, color=MUTED)

    # 3 饮食限制
    c3 = [L, 700, R, 806]
    card(d, c3, r=12)
    T(d, L + 16, 710, "饮食限制核对", size=13, color=INK)
    g = [L + 16, 730, R - 16, 760]
    rr(d, g, r=8, fill=T_GREEN, outline=(196, 220, 202))
    T(d, (g[0] + g[2]) / 2, (g[1] + g[3]) / 2 + 1, "无蛋类 · 无花生过敏原",
      size=12, color=GREEN, anchor="mm")
    rbx = [L + 16, 764, R - 16, 794]
    rr(d, rbx, r=8, fill=PAPER, outline=RED, width=2)
    T(d, (rbx[0] + rbx[2]) / 2, (rbx[1] + rbx[3]) / 2 + 1, "钠 380mg 符合低钠（≤600mg）",
      size=12, color=RED, anchor="mm")
    e1_fit(d, "钠 380mg 符合低钠（≤600mg）", 12, 376 - 24, "禁忌红块")

    # 底部操作条（替代 tabbar）
    line_h(d, cx1, cx2, 820, HAIR)
    e1_btn(d, [L, 832, L + 120, 878], "语音问一句", tone="ghost", size=12.5, r=10)
    e1_btn(d, [L + 132, 832, R, 878], "选这道菜", tone="primary", size=13.5, r=10)

    items = [
        (1, "为什么这样排",
         "详情页只回答三个问题：这是什么、吃了有多少、我能不能吃。顺序是图、名、食材、营养、禁忌核对，把禁忌放在主按钮正上方，核对完顺手就能下单；两个禁忌结论都写成人话，不给老人看公式。",
         "navy"),
        (2, "答辩怎么讲",
         "这一屏是「敢不敢吃」的证明页。营养值逐项标注估算，避免被当成医疗数据；钠 380mg 对照 600mg 的低钠线，直接给「符合」的结论；红色边框只留给需要停一下再确认的信息，绿色留给已经核对通过的项。",
         "blue"),
        (3, "不要这样做",
         "不要写「可能含有」这种模糊话；不要把过敏原提示做成灰色小字；不要让「语音问一句」和「选这道菜」一样重，语音只是兜底通道；不要在详情页再放推荐位，老人会被带跑。",
         "red"),
        (4, "数据从哪来",
         "菜品、食材和 IDDSI 分级由营养师在后台录入；营养值按食材克数乘食物成分表估算，四舍五入到整数；过敏原与钠阈值来自老人档案里的饮食限制和医嘱，档案改动后次日生效。",
         "green"),
    ]
    e1_bottom(d, e1_notes(d, items), 2)
    save(img, "03_dish")


if __name__ == "__main__":
    screen1()
    screen2()
    screen3()
    print("WARN:", len(WARN))
    for w in WARN:
        print("  ", w)
