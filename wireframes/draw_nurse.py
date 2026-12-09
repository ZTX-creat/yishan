# -*- coding: utf-8 -*-
"""颐膳 YiShan · 护理端（PC 后台）线框图
06 老人档案列表 / 07 档案编辑（硬约束） / 08 未选餐名单 + 代选
共用 wlib.py 的原语，本文件只补充 n_ 前缀的自定义原语。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wlib import *  # noqa: E402,F401

GROUPS = [
    ("我的老人", [("档案管理", None), ("未选餐名单", 12), ("特殊需求", 2)]),
    ("分析", [("营养周报", None), ("选餐统计", None)]),
]
STEPS = ["老人档案", "档案编辑", "未选餐名单", "代选推荐"]
X0, CW = 240, 720          # 主内容区左边界与宽度
BBOX = (40, 100, 940, 620)  # browser 入参


# ---------------- 自定义原语 ----------------
def n_rich(d, x, y, segs, size=10, maxw=300, lead=1.55):
    """分段着色文本，按字换行；segs = [(文字, 颜色)]，支持 \\n"""
    lines, cur, curw = [], [], 0.0
    for text, color in segs:
        for ch in text:
            if ch == "\n":
                lines.append(cur)
                cur, curw = [], 0.0
                continue
            w = d.textlength(ch, font=F(size))
            if curw + w > maxw and cur:
                lines.append(cur)
                cur, curw = [], 0.0
            cur.append((ch, color))
            curw += w
    lines.append(cur)
    lh = size * lead
    for i, ln in enumerate(lines):
        cx = x
        buf, col = "", None
        for ch, c in ln:
            if c != col:
                if buf:
                    d.text((cx, y + i * lh), buf, font=F(size), fill=col)
                    cx += d.textlength(buf, font=F(size))
                buf, col = ch, c
            else:
                buf += ch
        if buf:
            d.text((cx, y + i * lh), buf, font=F(size), fill=col)
    return len(lines) * lh


NO_START = "」』）】》〉，。、；：！？·%’”"
NO_END = "「『（【《〈‘“"
PAIRS = {"「": "」", "『": "』", "（": "）", "【": "】", "《": "》", "〈": "〉"}


def n_wrap(d, s, size, maxw):
    """中文断行 + 禁则处理：引号/括号内的短语不拆开，行首不落标点。
    返回带显式 \\n 的文本，交给 wlib.PARA 时不会再二次换行。"""
    out = []
    for para in s.split("\n"):
        toks, i, n = [], 0, len(para)
        while i < n:
            ch = para[i]
            if ch in PAIRS:
                j = i + 1
                while j < n and para[j] != PAIRS[ch]:
                    j += 1
                if j < n and (j - i) <= 14:
                    toks.append(para[i:j + 1])
                    i = j + 1
                    continue
            toks.append(ch)
            i += 1
        cur = ""
        for t in toks:
            if TW(d, cur + t, size) <= maxw:
                cur += t
                continue
            if len(t) == 1 and t in NO_START and cur:
                carry, cur = cur[-1], cur[:-1]
                out.append(cur)
                cur = carry + t
                continue
            if len(t) == 1 and cur and cur[-1] in NO_END:
                carry, cur = cur[-1], cur[:-1]
                out.append(cur)
                cur = carry + t
                continue
            out.append(cur)
            cur = t
        out.append(cur)
    return "\n".join(out)


def n_note(d, x, y, w, num, title, text, tone="navy"):
    return note_block(d, x, y, w, num, title, n_wrap(d, text, 10, w - 38), tone)


def n_cell(d, x, y, cw, ch, v, align="left", size=10):
    if callable(v):
        v(d, x, y, cw, ch)
        return
    if isinstance(v, str):
        v = ("t", v, INK2, size)
    cy = y + ch / 2
    if v[0] == "t":
        s, col, sz = v[1], v[2], v[3]
        if align == "right":
            T(d, x + cw - 12, cy, s, size=sz, color=col, anchor="rm")
        elif align == "center":
            T(d, x + cw / 2, cy, s, size=sz, color=col, anchor="mm")
        else:
            T(d, x + 12, cy, s, size=sz, color=col, anchor="lm")
    elif v[0] == "b":
        s, fill, fg, ol = v[1], v[2], v[3], v[4]
        sz = v[5] if len(v) > 5 else 9
        bw = TW(d, s, sz) + 16
        bx = x + cw - 12 - bw if align == "right" else x + 12
        badge(d, bx, cy - 10.5, s, fill=fill, fg=fg, outline=ol, size=sz, h=21)


def n_tbl(d, x, y, w, cols, rows, row_h=34, head_h=32, size=10,
          head_fill=(244, 247, 251), zebra=True, zebra_fill=(250, 252, 254),
          line_color=(238, 242, 247)):
    total = sum(c[1] for c in cols)
    xs, acc = [], x
    for c in cols:
        xs.append(acc)
        acc += w * c[1] / total
    if head_fill:
        d.rectangle([x, y, x + w, y + head_h], fill=head_fill)
    for i, c in enumerate(cols):
        align = c[2] if len(c) > 2 else "left"
        cw = w * c[1] / total
        if align == "right":
            T(d, xs[i] + cw - 12, y + head_h / 2, c[0], size=size, color=MUTED, anchor="rm")
        elif align == "center":
            T(d, xs[i] + cw / 2, y + head_h / 2, c[0], size=size, color=MUTED, anchor="mm")
        else:
            T(d, xs[i] + 12, y + head_h / 2, c[0], size=size, color=MUTED, anchor="lm")
    line_h(d, x, x + w, y + head_h, (226, 232, 240))
    cy = y + head_h
    for r, row in enumerate(rows):
        if zebra and r % 2 == 1:
            d.rectangle([x, cy, x + w, cy + row_h], fill=zebra_fill)
        for i, c in enumerate(cols):
            v = row[i] if i < len(row) else ""
            n_cell(d, xs[i], cy, w * c[1] / total, row_h, v,
                   c[2] if len(c) > 2 else "left", size)
        line_h(d, x, x + w, cy + row_h, line_color)
        cy += row_h
    return cy


def n_ghost(d, box, text, size=10.5, r=9):
    """ghost 按钮（wlib.btn 的 ghost 分支用了 float 线宽，当前 Pillow 会报错，这里自绘）"""
    x1, y1, x2, y2 = box
    rr(d, box, r=r, fill=PAPER, outline=(198, 207, 218), width=1)
    T(d, (x1 + x2) / 2, (y1 + y2) / 2 + 1, text, size=size, color=INK2, anchor="mm")


def n_search(d, box, ph, size=10):
    x1, y1, x2, y2 = box
    rr(d, box, r=8, fill=PAPER, outline=(210, 219, 229))
    cy = (y1 + y2) / 2
    d.ellipse([x1 + 13, cy - 5, x1 + 23, cy + 5], outline=MUTED, width=1)
    d.line([x1 + 22, cy + 4, x1 + 27, cy + 9], fill=MUTED, width=1)
    T(d, x1 + 36, cy, ph, size=size, color=LIGHT, anchor="lm")


def n_kpi(d, box, label, value, unit, tone, sub):
    x1, y1, x2, y2 = box
    rr(d, box, r=10, fill=PAPER, outline=(219, 226, 235))
    d.rounded_rectangle([x1, y1 + 12, x1 + 4, y2 - 12], radius=2, fill=tone)
    T(d, x1 + 18, y1 + 12, label, size=9.5, color=MUTED)
    T(d, x1 + 18, y1 + 29, value, size=22, color=tone)
    vw = TW(d, value, 22)
    T(d, x1 + 22 + vw, y1 + 43, unit, size=9, color=MUTED, anchor="lm")
    if sub:
        T(d, x2 - 14, y1 + 16, sub, size=8.5, color=LIGHT, anchor="ra")


def n_group(d, x, y, w, title, count, h=22):
    rr(d, [x, y, x + w, y + h], r=6, fill=(242, 246, 251), outline=(242, 246, 251))
    T(d, x + 12, y + h / 2, title, size=10.5, color=NAVY, anchor="lm")
    T(d, x + 17 + TW(d, title, 10.5), y + h / 2, "· " + count, size=9, color=MUTED, anchor="lm")


def n_person(d, x, y, w, h, name, bed, reason, tone, detail, blocked=False):
    if tone == "red":
        bg, fg, ol = T_RED, RED, (228, 196, 192)
    else:
        bg, fg, ol = T_AMBER, AMBER, (232, 214, 180)
    cy = y + h / 2
    T(d, x + 12, cy, name, size=10.5, color=INK, anchor="lm")
    T(d, x + 70, cy, bed, size=9.5, color=MUTED, anchor="lm")
    bw = badge(d, x + 108, cy - 10, reason, fill=bg, fg=fg, outline=ol, size=9, h=20)
    T(d, x + 108 + bw + 9, cy, detail, size=9, color=MUTED, anchor="lm")
    if blocked:
        T(d, x + w - 12, cy, "转人工处理", size=9.5, color=RED, anchor="rm")
    else:
        T(d, x + w - 12, cy, "代选推荐套餐", size=9.5, color=BLUE, anchor="rm")
    line_h(d, x, x + w, y + h, (240, 244, 249))


def n_flow(d, box, steps, active):
    x1, y1, x2, y2 = box
    rr(d, box, r=10, fill=(250, 252, 254), outline=HAIR)
    cy = (y1 + y2) / 2
    T(d, x1 + 18, cy, "护理端流程", size=9, color=LIGHT, anchor="lm")
    cx = x1 + 104
    for i, s in enumerate(steps):
        cx += chip(d, cx, cy - 13, s, tone="navy", size=10, h=26, active=(i == active))
        if i < len(steps) - 1:
            T(d, cx + 9, cy, "→", size=10, color=LIGHT, anchor="lm")
            cx += 27
    T(d, x2 - 18, cy, "查人 → 确认限制 → 处理未选，护理员一天的主路径", size=9,
      color=(163, 173, 186), anchor="rm")


def n_foot(d, x, y):
    T(d, x, y, "标注只解释取舍，不复述界面文案。", size=8.5, color=(163, 173, 186))


def n_state_card(d, x, y, w):
    rows = [("阻断", T_RED, RED, (228, 196, 192), "硬约束排除，无法推荐"),
            ("注意", T_AMBER, AMBER, (232, 214, 180), "信息缺失，需人工跟进"),
            ("正常", T_GRAY, MUTED, BORDER, "无阻断项，可正常选餐")]
    h = 44 + (len(rows) - 1) * 36 + 32
    card(d, [x, y, x + w, y + h], r=10)
    T(d, x + 18, y + 15, "状态双编码", size=10.5, color=INK)
    T(d, x + w - 18, y + 16, "颜色 + 中文，缺一不可", size=9, color=LIGHT, anchor="ra")
    cy = y + 44
    for name, bg, fg, ol, desc in rows:
        badge(d, x + 18, cy + 2, name, fill=bg, fg=fg, outline=ol, size=9.5)
        T(d, x + 82, cy + 13, desc, size=9, color=MUTED, anchor="lm")
        cy += 36
    return y + h


# ---------------- 06 老人档案列表 ----------------
def screen06():
    img, d, top = page("06 · 护理端 · 老人档案列表", "对应方案 14 节护理端第 1 屏", "护理端")
    b = browser(d, *BBOX, "yishan.local/nurse/elders", "颐膳 · 护理端")
    sidebar(d, b, GROUPS, active="档案管理", w=176)
    X, W = X0, CW

    T(d, X, 147, "老人档案", size=18, color=INK)
    T(d, X, 177, "在册 42 位 · 3 个楼层 · 数据同步 13:00", size=9, color=MUTED)
    btn(d, [X + W - 104, 147, X + W, 181], "新增档案", tone="primary", size=10.5)
    line_h(d, X, X + W, 194, HAIR)

    n_search(d, [X, 206, X + 276, 240], "搜索姓名 / 床号")
    cx = 528
    cx += chip(d, cx, 209, "全部 42", tone="navy", active=True) + 8
    cx += chip(d, cx, 209, "有硬约束 18", tone="amber") + 8
    cx += chip(d, cx, 209, "新入住 3", tone="gray")

    def meal(txt, col, sz=10):
        def f(d, x, y, cw, ch):
            cy = y + ch / 2
            T(d, x + 12, cy, "明天午餐", size=9, color=LIGHT, anchor="lm")
            T(d, x + 54, cy, txt, size=sz, color=col, anchor="lm")
        return f

    def ops(*names):
        def f(d, x, y, cw, ch):
            cy = y + ch / 2
            ox = x + 12
            for i, nm in enumerate(names):
                T(d, ox, cy, nm, size=9.5, color=BLUE, anchor="lm")
                ox += TW(d, nm, 9.5) + 16
        return f

    RED_B = (T_RED, RED, (228, 196, 192))
    AMB_B = (T_AMBER, AMBER, (232, 214, 180))
    GRY_B = (T_GRAY, MUTED, BORDER)
    cols = [("姓名", 1.7), ("床号", 1.0), ("护理等级", 1.35),
            ("硬约束", 1.15), ("最近选餐", 2.45), ("操作", 1.45)]
    data = [
        ("张*姨", "3F-302", "护理 2 级", ("b", "3 项") + RED_B, meal("已选 3", GREEN), ops("查看", "编辑")),
        ("李*伯", "3F-310", "护理 1 级", ("b", "1 项") + AMB_B, meal("已选 2", GREEN), ops("查看", "编辑")),
        ("王*奶奶", "4F-408", "护理 3 级", ("b", "3 项") + RED_B, meal("已选 3", GREEN), ops("查看", "编辑")),
        ("赵*叔", "4F-415", "护理 2 级", ("b", "无") + GRY_B, meal("已选 1", GREEN), ops("查看", "编辑")),
        ("陈*阿姨", "5F-502", "护理 2 级", ("b", "1 项") + AMB_B, meal("未选", RED, 10.5), ops("查看", "编辑")),
    ]
    rows = [[("t", r[0], INK, 11), r[1], ("t", r[2], INK2, 9.5), r[3], r[4], r[5]] for r in data]
    end = n_tbl(d, X, 256, W, cols, rows, row_h=54, head_h=36)

    T(d, X, end + 16, "共 42 条 · 1/9", size=9.5, color=MUTED)
    T(d, X + W, end + 16, "每页 5 条", size=9, color=LIGHT, anchor="ra")

    hb = [X, end + 44, X + W, end + 100]
    rr(d, hb, r=8, fill=(247, 250, 253), outline=(226, 233, 242))
    T(d, X + 16, (hb[1] + hb[3]) / 2, "提示", size=9.5, color=NAVY, anchor="lm")
    T(d, X + 58, (hb[1] + hb[3]) / 2,
      "硬约束来自专业确认（医嘱 / 营养师 / 护士评估），护理端只读；修改请进入档案编辑并重新确认。",
      size=9.5, color=INK2, anchor="lm")

    # 右侧标注
    ny = 100
    ny += n_note(d, 1010, ny, 440, 1, "为什么这样排",
                 "档案列表只承担一件事：把人和约束找到。搜索加三个筛选覆盖日常查询，操作列固定「查看」"
                 "与「编辑」，列表里不改数据，避免误改硬约束。\n"
                 "硬约束单独成列，是因为它决定菜品能不能出现，比护理等级更影响选餐结果；计数写成"
                 "「3 项、1 项、无」，扫表就能分清优先级。\n"
                 "列表页不承担录入，新增走右上角按钮，回到档案编辑统一处理。", "navy") + 30
    ny += n_note(d, 1010, ny, 440, 2, "答辩怎么讲",
                 "先讲使用场景：护理员每天要回答两个问题，这位老人有什么不能吃，明天选餐了没有。"
                 "列表把两件事放进同一行，不用二次跳转。\n"
                 "再讲防护：姓名脱敏只留姓与称谓，硬约束用数量加颜色双编码，未选行用红字顶出来，"
                 "异常一眼可见。\n"
                 "被问数据量时说明：一个楼层四十来位老人，分页加固定筛选比无限滚动更快回到原位置。",
                 "green") + 30
    ny += n_note(d, 1010, ny, 440, 3, "不要这样做",
                 "不要把生日、血型、家属电话都塞进表格，字段一多就没人扫表；也不要只靠颜色区分，"
                 "红色「3 项」必须配文字，色弱护理员同样要能读。\n"
                 "更不要在列表里弹出改硬约束的浮层，确认动作只能落在档案编辑页。", "amber") + 28
    n_foot(d, 1010, n_state_card(d, 1010, ny, 440) + 9)

    n_flow(d, [40, 746, 980, 802], STEPS, 0)
    save(img, "06_nurse_list")


# ---------------- 07 档案编辑 ----------------
def screen07():
    img, d, top = page("07 · 护理端 · 档案编辑", "对应方案 14 节护理端第 2 屏", "护理端")
    b = browser(d, *BBOX, "yishan.local/nurse/elders/302/edit", "颐膳 · 护理端")
    sidebar(d, b, GROUPS, active="档案管理", w=176)
    X, W = X0, CW

    T(d, X, 145, "档案管理 / 张*姨", size=9, color=LIGHT)
    T(d, X, 159, "张*姨 · 3F-302 · 护理 2 级", size=17, color=INK)
    T(d, X + W, 164, "上次更新 2026-12-08 · 赵主管", size=9, color=LIGHT, anchor="ra")

    # 1 疾病情况
    c1 = [X, 194, X + W, 300]
    card(d, c1, r=10)
    T(d, X + 18, 207, "疾病情况", size=11.5, color=INK)
    T(d, X + 26 + TW(d, "疾病情况", 11.5), 209, "2 项", size=9, color=LIGHT)
    T(d, X + W - 18, 207, "+ 添加", size=10, color=BLUE, anchor="ra")
    line_h(d, X + 18, X + W - 18, 233, HAIR)
    T(d, X + 18, 251, "高血压", size=10.5, color=INK2, anchor="lm")
    T(d, X + 118, 251, "2019 确诊", size=9.5, color=MUTED, anchor="lm")
    T(d, X + 330, 251, "由本院 HIS 同步 · 2026-11-18 复核", size=9, color=LIGHT, anchor="lm")
    T(d, X + 18, 279, "2 型糖尿病", size=10.5, color=INK2, anchor="lm")
    T(d, X + 118, 279, "2021 确诊", size=9.5, color=MUTED, anchor="lm")
    T(d, X + 330, 279, "由本院 HIS 同步 · 2026-10-30 复核", size=9, color=LIGHT, anchor="lm")

    # 2 过敏信息
    c2 = [X, 310, X + W, 382]
    card(d, c2, r=10)
    T(d, X + 18, 321, "过敏信息", size=11.5, color=INK)
    T(d, X + 26 + TW(d, "过敏信息", 11.5), 323, "1 项", size=9, color=LIGHT)
    T(d, X + W - 18, 321, "+ 添加", size=10, color=BLUE, anchor="ra")
    line_h(d, X + 18, X + W - 18, 345, HAIR)
    T(d, X + 18, 364, "海鲜（甲壳类）", size=10.5, color=INK2, anchor="lm")
    bx = X + 34 + TW(d, "海鲜（甲壳类）", 10.5)
    bx += badge(d, bx, 353, "严重", fill=T_RED, fg=RED, outline=(228, 196, 192), size=9, h=20) + 8
    bx += badge(d, bx, 353, "已确认", fill=T_GREEN, fg=GREEN, outline=(196, 220, 202), size=9, h=20) + 12
    T(d, bx, 364, "2026-11-20 记录 · 家属口述 + 护理长核实", size=9, color=LIGHT, anchor="lm")

    # 3 专业确认的饮食限制（重点区）
    c3 = [X, 392, X + W, 584]
    shadow(d, c3, r=10)
    rr(d, c3, r=10, fill=(253, 246, 235), outline=(232, 208, 172))
    d.rounded_rectangle([X, 392, X + 5, 584], radius=3, fill=AMBER)
    T(d, X + 20, 401, "专业确认的饮食限制", size=11.5, color=(120, 74, 12))
    badge(d, X + 34 + TW(d, "专业确认的饮食限制", 11.5), 399,
          "阻断级", fill=(242, 220, 184), fg=(118, 66, 6), outline=(226, 196, 152), size=9, h=20)
    T(d, X + W - 18, 402, "仅医生 / 营养师 / 护士长可确认", size=9, color=(158, 112, 44), anchor="ra")
    T(d, X + 20, 422, "生效期间强制排除，不会被偏好或推荐分数抵消", size=9, color=(158, 112, 44))

    cols3 = [("限制类型", 2.05), ("来源", 1.35), ("确认人", 1.4), ("有效期", 1.6)]
    sec = (96, 76, 48)
    rows3 = [
        [("t", "低钠（限盐）", (70, 44, 10), 10.5), ("t", "医嘱", sec, 10),
         ("t", "李医生", sec, 10), ("t", "2027-06-30", sec, 10)],
        [("t", "糖尿病饮食", (70, 44, 10), 10.5), ("t", "营养师", sec, 10),
         ("t", "王营养师", sec, 10), ("t", "2027-03-01", sec, 10)],
        [("t", "软食（IDDSI 6）", (70, 44, 10), 10.5), ("t", "护士评估", sec, 10),
         ("t", "赵主管", sec, 10), ("t", "2027-12-31", sec, 10)],
    ]
    n_tbl(d, X + 20, 444, W - 40, cols3, rows3, row_h=34, head_h=28, size=9.5,
          head_fill=(249, 234, 212), zebra=False, line_color=(240, 224, 198))

    # 确认规则提示（红左边框）
    hb = [X, 596, X + W, 652]
    rr(d, hb, r=8, fill=T_RED, outline=(236, 210, 206))
    d.rounded_rectangle([X, 596, X + 5, 652], radius=2, fill=RED)
    T(d, X + 18, 607, "确认规则", size=9, color=RED)
    n_rich(d, X + 18, 623,
           [("确认后，不符合的菜品会在推荐和选餐时", INK2), ("直接排除", RED),
            ("，不会被偏好抵消。修改需重新确认并留痕。", INK2)],
           size=9.5, maxw=W - 36, lead=1.5)

    # 底部按钮
    T(d, X, 676, "保存会写入操作日志，并通知原确认人复核。", size=9, color=MUTED, anchor="lm")
    n_ghost(d, [X + W - 256, 660, X + W - 120, 696], "取消")
    btn(d, [X + W - 108, 660, X + W, 696], "保存并提交确认", tone="primary", size=10.5)

    ny = 100
    ny += n_note(d, 1010, ny, 440, 1, "为什么这样排",
                 "这一屏的主任务是确认硬约束，所以把它放在最后一区：换底色、加左边条、单独成表。"
                 "来源、确认人、有效期三个字段一个都不能少，因为它直接决定菜品能不能出现。\n"
                 "疾病与过敏只是来源信息，只读展示，避免护理员顺手改掉专业结论。\n"
                 "三个分区按背景、风险、结论排序，从上到下就是从资料读到判决。", "navy") + 30
    ny += n_note(d, 1010, ny, 440, 2, "答辩怎么讲",
                 "按「来源、确认人、有效期」讲：低钠来自医嘱，糖尿病饮食来自营养师，软食来自护士评估，"
                 "三类来源对应三类角色，谁签字谁负责。\n"
                 "有效期最常被忽略：过期约束要自动失效并提示复核，否则老人会因为一条旧记录长期吃不到合适的菜。\n"
                 "被追问误填时回答：保存后不立即生效，要再过一道确认，并留下修改前后的对比。", "green") + 30
    ny += n_note(d, 1010, ny, 440, 3, "不要这样做",
                 "不要把硬约束做成一个开关，也不要在点保存时静默生效。必须走「保存并提交确认」，"
                 "记录确认人和时间，后续争议才有据可查。\n"
                 "更不要用颜色代替文字，每一行都要写清限制类型和依据；软食这类等级要做成固定档位，"
                 "不能写成自由文本。", "amber") + 28
    n_foot(d, 1010, n_state_card(d, 1010, ny, 440) + 9)

    n_flow(d, [40, 746, 980, 802], STEPS, 1)
    save(img, "07_nurse_archive")


# ---------------- 08 未选餐名单 ----------------
def screen08():
    img, d, top = page("08 · 护理端 · 未选餐名单", "对应方案 14 节护理端第 3 屏", "护理端")
    b = browser(d, *BBOX, "yishan.local/nurse/meals/unordered", "颐膳 · 护理端")
    sidebar(d, b, GROUPS, active="未选餐名单", w=176)
    X, W = X0, CW

    n_kpi(d, [X, 148, X + 232, 210], "已选", "188", "人", GREEN, "占 94%")
    n_kpi(d, [X + 244, 148, X + 476, 210], "未选", "12", "人", AMBER, "需跟进")
    n_kpi(d, [X + 488, 148, X + 720, 210], "待处理冲突", "1", "人", RED, "需人工安排")

    T(d, X, 222, "明日午餐 · 未选餐名单", size=15, color=INK)
    T(d, X, 245, "12 人 · 3 个楼层 · 截止 18:00，逾期按默认餐处理", size=9, color=MUTED)
    cx = X + W
    w2 = chip(d, cx - 96, 226, "按护理员", tone="gray")
    chip(d, cx - 96 - w2 - 8, 226, "按楼层", tone="navy", active=True)

    # 左列：分组名单
    lx, lw = X, 416
    y = 272
    groups = [
        ("3F", "4 人未选", [
            ("张*姨", "302", "无合适菜品", "red", "8 道菜均超钠限"),
            ("王*伯", "305", "未登录", "amber", "账号 11-30 后未登录"),
            ("刘*奶奶", "308", "家属未确认", "amber", "已推送 2 次未确认"),
            ("周*叔", "311", "未登录", "amber", "账号 12-02 后未登录"),
        ]),
        ("4F", "5 人未选", [
            ("孙*姨", "402", "未登录", "amber", "账号 12-01 后未登录"),
            ("吴*伯", "405", "家属未确认", "amber", "已推送 1 次未确认"),
            ("郑*奶奶", "408", "外出未归", "amber", "预计 12-10 返院"),
            ("冯*叔", "412", "未登录", "amber", "账号 12-03 后未登录"),
            ("陈*阿姨", "415", "未登录", "amber", "账号 12-04 后未登录"),
        ]),
        ("5F", "3 人未选", [
            ("何*伯", "502", "未登录", "amber", "账号 12-01 后未登录"),
            ("许*姨", "505", "家属未确认", "amber", "已推送 3 次未确认"),
            ("邓*奶奶", "508", "未登录", "amber", "账号 12-05 后未登录"),
        ]),
    ]
    for gi, (floor, cnt, people) in enumerate(groups):
        n_group(d, lx, y, lw, floor, cnt)
        y += 22
        for p in people:
            n_person(d, lx, y, lw, 29, p[0], p[1], p[2], p[3], p[4], blocked=(p[3] == "red"))
            y += 29
        y += 6

    # 右列：告警卡 + 代选规则 + 原因说明
    ax = 672
    aw = 288
    ac = [ax, 272, ax + aw, 372]
    rr(d, ac, r=10, fill=T_RED, outline=(230, 200, 196))
    d.rounded_rectangle([ax, 272, ax + 5, 372], radius=2, fill=RED)
    T(d, ax + 18, 285, "需要人工安排", size=11, color=RED)
    badge(d, ax + aw - 18 - TW(d, "阻断", 9) - 16, 283, "阻断",
          fill=PAPER, fg=RED, outline=(228, 196, 192), size=9, h=20)
    n_rich(d, ax + 18, 309,
           [("张*姨（302）今日全部 8 道菜钠含量超过限制，\n无法自动推荐。\n", INK2),
            ("建议：联系配餐单独制作低钠餐。", (120, 48, 42))],
           size=9.5, maxw=aw - 32, lead=1.62)

    rc = [ax, 384, ax + aw, 480]
    rr(d, rc, r=10, fill=PAPER, outline=(219, 226, 235))
    T(d, ax + 18, 396, "代选规则", size=10.5, color=INK)
    rules = ["只从符合硬约束的候选里挑",
             "代选后计入已选并通知家属",
             "同一老人当日可改 1 次并留痕"]
    yy = 418
    for i, r in enumerate(rules):
        rr(d, [ax + 18, yy + 1, ax + 34, yy + 17], r=4, fill=T_NAVY, outline=T_NAVY)
        T(d, ax + 26, yy + 9, str(i + 1), size=7.5, color=NAVY, anchor="mm")
        T(d, ax + 42, yy + 1, r, size=9, color=INK2)
        yy += 20

    cc = [ax, 492, ax + aw, 650]
    rr(d, cc, r=10, fill=(249, 251, 253), outline=(226, 233, 242))
    T(d, ax + 18, 504, "名单里的原因", size=10.5, color=INK)
    reasons = [("无合适菜品", "red", "候选全部被硬约束排除"),
               ("未登录", "amber", "超过 7 天未登录，无法自选"),
               ("家属未确认", "amber", "已推送提醒，等待确认"),
               ("外出未归", "amber", "返院后由护理员补选")]
    yy = 528
    for name, tone, desc in reasons:
        if tone == "red":
            bg, fg, ol = T_RED, RED, (228, 196, 192)
        else:
            bg, fg, ol = T_AMBER, AMBER, (232, 214, 180)
        badge(d, ax + 18, yy, name, fill=bg, fg=fg, outline=ol, size=9)
        T(d, ax + 104, yy + 10, desc, size=9, color=MUTED, anchor="lm")
        yy += 29

    ny = 100
    ny += n_note(d, 1010, ny, 440, 1, "为什么这样排",
                 "护理员按楼层值班，名单就按楼层分组，组内按床号排，走一趟楼层就能核对完。"
                 "每行只保留一个动作「代选推荐套餐」，点完回到原行确认，不用跳页。\n"
                 "右上角的告警卡只放系统处理不了的那一条，其余 11 人留在名单里批量处理。\n"
                 "顶部三个数字是进入这一屏的第一信息：还剩多少没选，有没有系统解决不了的。", "navy") + 30
    ny += n_note(d, 1010, ny, 440, 2, "答辩怎么讲",
                 "先给三个数字：已选 188、未选 12、冲突 1。前两个是工作量，第三个是边界，"
                 "系统给不出合规菜品时必须交回人工。\n"
                 "再讲代选的约束：只从通过硬约束过滤的候选里挑，代选结果计入已选并通知家属，"
                 "同一位老人当天只允许改一次。\n"
                 "名单里每一行都写清原因，护理员才知道该打电话、该找配餐，还是等家属确认。",
                 "green") + 30
    ny += n_note(d, 1010, ny, 440, 3, "不要这样做",
                 "不要让代选绕过硬约束，也不要用红点代替原因。红点只在旁边有文字时才有意义。\n"
                 "更不要把冲突压成一条静默日志，家属问起时没人说得清为什么没选上。", "amber") + 28
    n_foot(d, 1010, n_state_card(d, 1010, ny, 440) + 9)

    n_flow(d, [40, 746, 980, 802], STEPS, 2)
    save(img, "08_nurse_unordered")


if __name__ == "__main__":
    screen06()
    screen07()
    screen08()

