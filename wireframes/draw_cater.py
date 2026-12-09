# -*- coding: utf-8 -*-
"""颐膳 YiShan · 配餐端（PC 后台）两屏线框
09 菜单编排 / 10 份数与食材汇总
运行：python draw_cater.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wlib import *   # noqa: F401,F403  (共用原语库，禁止改)

# ---------------------------------------------------------------- 私有原语
NAV_ITEMS = [
    ("日常", [("菜品库", None), ("菜单编排", None)]),
    ("次日", [("份数汇总", None), ("食材需求", None), ("特殊配餐", None)]),
]


def c_vline(d, x, y1, y2, color=(220, 227, 236)):
    d.line([x, y1, x, y2], fill=color, width=1)


def c_dot(d, cx, cy, r, color):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)


def c_side_foot(d, x1, y2, name="王梅", role="配餐员 · 营养科"):
    """左侧导航底部：当前登录人"""
    line_h(d, x1 + 16, x1 + 160, y2 - 60, HAIR)
    avatar(d, x1 + 34, y2 - 32, 13, "王")
    T(d, x1 + 56, y2 - 40, name, size=10, color=INK)
    T(d, x1 + 56, y2 - 24, role, size=8.5, color=MUTED)


def c_tabs(d, x, y, items, active=0, w=108, h=34, line_to=None):
    """下划线页签（PC 后台用），返回基线 y"""
    for i, it in enumerate(items):
        on = (i == active)
        T(d, x + i * w + 14, y + h / 2 - 1, it, size=11 if on else 10.5,
          color=NAVY if on else MUTED, anchor="lm")
        if on:
            tw = TW(d, it, 11)
            d.rounded_rectangle([x + i * w + 13, y + h - 5, x + i * w + 17 + tw, y + h - 1],
                                radius=2, fill=NAVY)
    line_h(d, x, line_to if line_to else x + len(items) * w, y + h, HAIR)
    return y + h


def c_col_head(d, x, y, w, title, sub=None, right=None):
    T(d, x, y, title, size=11.5, color=INK)
    if right:
        T(d, x + w, y + 2, right, size=9, color=MUTED, anchor="ra")
    if sub:
        T(d, x, y + 20, sub, size=8.5, color=LIGHT)
    return y + 40


def c_h2(d, x, y, w, title, right=None):
    """区块小标题 + 右侧说明"""
    T(d, x, y, title, size=10.5, color=INK)
    if right:
        T(d, x + w, y + 2, right, size=9.5, color=MUTED, anchor="ra")


def c_check(d, x, y, w, label, state, sub=None, h=32):
    """校验项：pass / warn / miss"""
    tone = {"pass": GREEN, "warn": AMBER, "miss": RED}[state]
    word = {"pass": "通过", "warn": "警告", "miss": "缺数据"}[state]
    if state == "warn":
        rr(d, [x, y, x + w, y + h], r=9, fill=T_AMBER, outline=(238, 222, 194))
        c_dot(d, x + 14, y + 15, 4, tone)
        T(d, x + 26, y + 9, label, size=10, color=INK)
        T(d, x + w - 12, y + 15, word, size=9, color=tone, anchor="rm")
        if sub:
            T(d, x + 26, y + 27, sub, size=8.5, color=tone)
        return h
    c_dot(d, x + 14, y + h / 2, 4, tone)
    T(d, x + 26, y + h / 2, label, size=10, color=INK2, anchor="lm")
    T(d, x + w, y + h / 2, word, size=9, color=tone, anchor="rm")
    line_h(d, x + 26, x + w, y + h, (240, 244, 249))
    return h


def c_kpi(d, box, label, value, unit, note, tone=INK, tag=None, tag_tone=MUTED):
    x1, y1, x2, y2 = box
    card(d, box, r=12)
    T(d, x1 + 16, y1 + 12, label, size=9.5, color=MUTED)
    if tag:
        T(d, x2 - 16, y1 + 14, tag, size=8.5, color=tag_tone, anchor="ra")
    T(d, x1 + 16, y1 + 43, value, size=26, color=tone, anchor="lm")
    vw = TW(d, value, 26)
    T(d, x1 + 22 + vw, y1 + 45, unit, size=9.5, color=MUTED, anchor="lm")
    T(d, x1 + 16, y1 + 62, note, size=8.5, color=LIGHT)


def c_ghost_btn(d, box, text, size=9):
    """次级按钮（wlib.btn 的 ghost 在本机 Pillow 下 width 为 float 会报错，这里自绘）"""
    x1, y1, x2, y2 = box
    rr(d, box, r=8, fill=PAPER, outline=BORDER, width=1)
    T(d, (x1 + x2) / 2, (y1 + y2) / 2 + 1, text, size=size, color=INK2, anchor="mm")


def c_add_row(d, box, text):
    x1, y1, x2, y2 = box
    dashed(d, [(x1, y1), (x2, y1), (x2, y2), (x1, y2), (x1, y1)],
           color=(203, 213, 225), dash=6, gap=4)
    T(d, (x1 + x2) / 2, (y1 + y2) / 2, text, size=9.5, color=LIGHT, anchor="mm")


# ---------------------------------------------------------------- 09 菜单编排
def screen_09():
    img, d, top = page("09 · 配餐端 · 菜单编排", "对应方案 14 节配餐端第 2 屏", "配餐端")
    bx1, by1, bx2, by2 = browser(d, 40, 100, 940, 620,
                                 "yishan.local/cater/menu", "颐膳 · 配餐端")
    d.rectangle([bx1, by1, bx2, by2], fill=(250, 252, 255))
    sidebar(d, (bx1, by1, bx2, by2), NAV_ITEMS, active="菜单编排", w=176)
    c_side_foot(d, bx1, by2)

    x0 = bx1 + 196          # 236
    x1 = bx2 - 20           # 960

    # ---- 工具条
    ttl = "明日 · 12月10日 午餐"
    T(d, x0, 166, ttl, size=14, color=INK, anchor="lm")
    badge(d, x0 + TW(d, ttl, 14) + 14, 156, "未发布",
          T_AMBER, AMBER, (232, 214, 180), size=8.5, h=20)
    dl = "选餐截止 今晚 20:00"
    dw = TW(d, dl, 9.5)
    T(d, x1, 166, dl, size=9.5, color=MUTED, anchor="rm")
    wedge = x1 - dw - 18
    cw_dinner = TW(d, "晚餐", 10) + 22
    cw_lunch = TW(d, "午餐", 10) + 22
    chip(d, wedge - cw_dinner, 153, "晚餐", tone="gray")
    chip(d, wedge - cw_dinner - 8 - cw_lunch, 153, "午餐", tone="navy", active=True)
    line_h(d, x0, x1, 192, HAIR)

    # ---- 三栏几何：182 + 16 + 306 + 16 + 204 = 724
    LX, LW = x0, 182
    MX, MW = x0 + 198, 306
    RX, RW = x0 + 520, 204
    assert LX + LW + 16 == MX and MX + MW + 16 == RX and RX + RW == x1

    c_vline(d, x0 + 190, 200, 700)
    c_vline(d, RX - 8, 200, 700)

    # ================= 左栏：候选菜品
    c_col_head(d, LX, 206, LW, "候选菜品", "按匹配度 · 共 42 道", "6 条")
    rr(d, [LX, 242, LX + LW, 270], r=8, fill=(252, 253, 255), outline=BORDER)
    T(d, LX + 11, 256, "搜索菜品", size=9.5, color=LIGHT, anchor="lm")

    cand = [("清蒸鲈鱼", "荤菜 · 高蛋白"), ("红烧肉", "荤菜 · 软食"),
            ("清炒时蔬", "素菜 · 低盐"), ("番茄蛋汤", "汤 · 少油"),
            ("小米粥", "粥 · 易消化"), ("蒸南瓜", "素菜 · 软食")]
    rh, gap = 54, 7
    for i, (nm, meta) in enumerate(cand):
        y = 282 + i * (rh + gap)
        rr(d, [LX, y, LX + LW, y + rh], r=9, fill=PAPER, outline=BORDER)
        imgph(d, [LX + 9, y + 9, LX + 45, y + 45], r=7)
        T(d, LX + 55, y + 15, nm, size=10.5, color=INK)
        T(d, LX + 55, y + 34, meta, size=8.5, color=MUTED)
        rr(d, [LX + LW - 30, y + 17, LX + LW - 11, y + 36], r=6,
           fill=T_NAVY, outline=(205, 218, 233))
        T(d, LX + LW - 20.5, y + 25, "+", size=13, color=NAVY, anchor="mm")
    T(d, LX, 652, "下拉查看全部 42 道候选", size=8.5, color=LIGHT)

    # ================= 中栏：本餐菜单
    c_col_head(d, MX, 206, MW, "本餐菜单 8 道", "按类别分组 · 顺序即上菜顺序", "清空")
    groups = [
        ("主食", BLUE, [("杂粮米饭", "198", False)]),
        ("荤菜", NAVY, [("清蒸鲈鱼", "80", False), ("红烧肉", "60", False)]),
        ("素菜", GREEN, [("清炒时蔬", "90", False), ("蒜蓉西兰花", "70", True),
                         ("蒸南瓜", "60", False)]),
        ("汤", TEAL, [("番茄蛋汤", "100", False)]),
        ("粥", PURPLE, [("小米粥", "60", False)]),
    ]
    gy = 244
    for gname, gcolor, items in groups:
        T(d, MX, gy + 8, "%s %d" % (gname, len(items)), size=9,
          color=MUTED, anchor="lm")
        line_h(d, MX + 44, MX + MW, gy + 8, (238, 242, 247))
        ry = gy + 20
        for nm, lim, warn in items:
            rr(d, [MX, ry, MX + MW, ry + 30], r=7, fill=PAPER, outline=HAIR)
            d.rounded_rectangle([MX + 8, ry + 9, MX + 11, ry + 21], radius=1.5, fill=gcolor)
            T(d, MX + 20, ry + 15, nm, size=10.5, color=INK, anchor="lm")
            if warn:
                badge(d, MX + 26 + TW(d, nm, 10.5) + 6, ry + 7, "缺质地",
                      T_AMBER, AMBER, (232, 214, 180), size=8, h=16, pad=6)
            T(d, MX + MW - 44, ry + 15, "份数上限 " + lim, size=8.5, color=LIGHT, anchor="rm")
            rr(d, [MX + MW - 34, ry + 6, MX + MW - 8, ry + 24], r=6,
               fill=(248, 250, 253), outline=HAIR)
            T(d, MX + MW - 21, ry + 14, "x", size=9, color=MUTED, anchor="mm")
            ry += 35
        gy = ry + 4
    c_add_row(d, [MX, 654, MX + MW, 688], "+ 从左侧候选添加到本餐")

    # ================= 右栏：发布前校验
    c_col_head(d, RX, 206, RW, "发布前校验", None, "4 项")
    T(d, RX, 228, "已通过 3 项", size=9, color=GREEN)
    T(d, RX + TW(d, "已通过 3 项", 9) + 8, 228, "· 警告 1 项", size=9, color=AMBER)
    progress(d, [RX, 246, RX + RW, 253], 0.75, tone=GREEN, h=7)

    checks = [("营养数据齐全", "pass", None), ("过敏原已标注", "pass", None),
              ("无重复主料", "pass", None),
              ("质地等级", "warn", "1 道菜品未填 · 去补录 →")]
    cy = 266
    for label, st, sub in checks:
        hh = 46 if st == "warn" else 32
        if st == "warn":
            cy += 8
        c_check(d, RX, cy, RW, label, st, sub, h=hh)
        cy += hh

    line_h(d, RX, RX + RW, 432, HAIR)
    # 截止时间小卡
    rr(d, [RX, 444, RX + RW, 512], r=10, fill=PAPER, outline=BORDER)
    T(d, RX + 12, 452, "设置截止时间", size=8.5, color=MUTED)
    T(d, RX + 12, 466, "今晚 20:00", size=13.5, color=INK)
    T(d, RX + 12, 490, "剩余 2 小时 12 分", size=8.5, color=LIGHT)
    c_ghost_btn(d, [RX + RW - 76, 460, RX + RW - 10, 490], "修改", size=9)

    PARA(d, RX, 540,
         "警告不阻断发布：可先发，18:00 前补录\n质地等级，补完自动转「通过」。",
         size=9, color=AMBER, maxw=RW, lead=1.6, maxlines=2)

    rr(d, [RX, 586, RX + RW, 634], r=9, fill=(250, 252, 255), outline=HAIR)
    kv(d, RX + 12, 594, "影响份数", "198 份", w=RW - 24, size=8.5)
    kv(d, RX + 12, 614, "同步通知", "后厨 · 营养科", w=RW - 24, size=8.5)

    btn(d, [RX, 646, RX + RW, 682], "发布菜单", tone="primary", size=12)
    T(d, RX + RW / 2, 692, "发布时间：今天 18:00 前", size=8.5, color=MUTED, anchor="ma")

    # ---- 图下说明条
    rr(d, [40, 744, 980, 798], r=10, fill=PAPER, outline=BORDER)
    T(d, 60, 757, "状态约定", size=9, color=LIGHT)
    legend(d, 122, 755, [(GREEN, "通过"), (AMBER, "警告"), (RED, "缺数据 / 阻断")])
    T(d, 60, 777, "右栏只回答一件事：今天 18:00 之前，这份菜单能不能发。", size=9.5, color=MUTED)

    # ---- 标注区
    nx, nw = 1010, 440
    ny = 100
    notes = [
        ("为什么这样排", "navy",
         "三栏对应配餐员的三个动作：左边挑、中间排、右边判。挑菜、改菜、看校验都在一屏内完成，"
         "视线不用跨页面，一次编排只走一条横向动线。右栏把「还差什么」提前摆出来，发布前不必再翻二级页确认。"),
        ("答辩怎么讲", "green",
         "一句话：这不是填表，是一次带门禁的发布。「8 道菜」与「3 通过 1 警告」同时可见，"
         "评委必问的「你怎么保证配出来的菜单不出错」，答案就摆在右栏，不靠口头承诺。"),
        ("不要这样做", "red",
         "别把校验藏进弹窗，别在缺数据时仍给一个深色可点的主按钮，也别让校验项超过五条。"
         "配餐员在 18:00 前要连排三天的菜单，任何多一次点击的确认都会被绕过。"),
        ("数据从哪来", "blue",
         "候选来自菜品库的营养成分表、过敏原表与质地等级字段，四条校验一一对应，都能点进去看原始记录；"
         "份数上限来自后厨产能配置；截止时间写入次日选餐任务，到点自动锁单并触发提醒。"),
    ]
    for i, (t, tone, body) in enumerate(notes, start=1):
        h = note_block(d, nx, ny, nw, i, t, body, tone)
        ny += h + 26
    T(d, nx, ny + 4, "标注只解释取舍，不复述界面文案。", size=8.5, color=LIGHT)

    save(img, "09_cater_menu")


# ---------------------------------------------------------------- 10 份数汇总
def screen_10():
    img, d, top = page("10 · 配餐端 · 份数与食材汇总", "对应方案 14 节配餐端第 3 屏", "配餐端")
    bx1, by1, bx2, by2 = browser(d, 40, 100, 940, 620,
                                 "yishan.local/cater/summary", "颐膳 · 配餐端")
    d.rectangle([bx1, by1, bx2, by2], fill=(250, 252, 255))
    sidebar(d, (bx1, by1, bx2, by2), NAV_ITEMS, active="份数汇总", w=176)
    c_side_foot(d, bx1, by2)

    x0 = bx1 + 196          # 236
    x1 = bx2 - 20           # 960

    c_tabs(d, x0, 148, ["份数汇总", "食材需求", "特殊配餐"], active=0, w=108, h=34, line_to=x1)
    T(d, x1, 165, "数据快照 今天 19:58", size=9, color=MUTED, anchor="rm")

    # ---- KPI 三卡
    kw = 232
    c_kpi(d, [x0, 198, x0 + kw, 278], "总份数", "198", "份",
          "午餐 186 · 特殊餐 12", INK, "已锁定", GREEN)
    c_kpi(d, [x0 + 246, 198, x0 + 246 + kw, 278], "未选", "12", "人",
          "含 2 位新入住长者", AMBER, "已提醒", AMBER)
    c_kpi(d, [x0 + 492, 198, x0 + 492 + kw, 278], "计划外", "+3", "份",
          "未计入总数与采购", RED, "需确认", RED)

    # ---- 左右两栏
    LW_, LX = 420, x0
    RX, RW = x0 + 436, x1 - (x0 + 436)     # 672 / 288
    c_vline(d, x0 + 428, 318, 600)

    c_h2(d, LX, 298, LW_, "菜品份数明细", "合计 198 份")
    c_h2(d, RX, 298, RW, "食材需求（含损耗 8%）", "5 项")

    rows = [["清蒸鲈鱼", "荤菜", "62", "31%"], ["红烧肉", "荤菜", "48", "24%"],
            ["清炒时蔬", "素菜", "71", "36%"], ["番茄蛋汤", "汤", "12", "6%"],
            ["小米粥", "粥", "5", "3%"]]
    ty = tbl(d, LX, 322, LW_,
             [("菜品", 2.2), ("类别", 1.2), ("份数", 1.0, "right"), ("占比", 1.0, "right")],
             rows, row_h=38, head_h=34, size=10)

    # 合计行
    d.rectangle([LX, ty, LX + LW_, ty + 32], fill=(244, 247, 251))
    T(d, LX + 12, ty + 16, "合计", size=10, color=INK, anchor="lm")
    T(d, LX + LW_ - 90, ty + 16, "198", size=10, color=INK, anchor="rm")
    T(d, LX + LW_ - 12, ty + 16, "100%", size=10, color=INK, anchor="rm")
    line_h(d, LX, LX + LW_, ty + 32, (226, 232, 240))
    T(d, LX, ty + 42, "其余 3 道（杂粮米饭 · 蒜蓉西兰花 · 蒸南瓜）按基础量供应，不单独计份",
      size=8.5, color=LIGHT)

    food = [["大米", "32.5kg", "33kg"], ["鲈鱼", "18.6kg", "19kg"],
            ["五花肉", "9.2kg", "10kg"], ["青菜", "21.0kg", "22kg"],
            ["番茄", "4.5kg", "5kg"]]
    tbl(d, RX, 322, RW,
        [("食材", 1.5), ("用量", 1.0, "right"), ("采购量", 1.0, "right")],
        food, row_h=38, head_h=34, size=10)
    T(d, RX, ty + 14, "原料合计 85.8kg · 采购量按最小单位向上取整", size=8.5, color=LIGHT)

    # ---- 底部说明条
    rr(d, [x0, 612, x1, 672], r=10, fill=T_GRAY, outline=HAIR)
    T(d, x0 + 16, 626, "BOM 展开 · 损耗率 8% · 按最小采购单位向上取整", size=10, color=INK2)
    T(d, x0 + 16, 646, "计划外 3 份未计入，确认后自动重算", size=8.5, color=MUTED)
    btn(d, [x1 - 124, 626, x1 - 12, 660], "导出采购单", tone="primary", size=10.5)
    T(d, x0, 686, "快照时间 今天 19:58 · 本页只统计已确认的选餐，不含未选与计划外", size=8.5, color=LIGHT)

    # ---- 图下口径条
    rr(d, [40, 744, 980, 798], r=10, fill=PAPER, outline=BORDER)
    T(d, 60, 757, "口径约定", size=9, color=LIGHT)
    legend(d, 126, 755, [(NAVY, "已确认 198 份"), (AMBER, "未选 12 人"), (RED, "计划外 +3 份")])
    T(d, 60, 777, "三列口径不同，不合并计算：未选与计划外都不进入总量 198 份。", size=9.5, color=MUTED)

    # ---- 标注区
    nx, nw = 1010, 440
    ny = 100
    notes = [
        ("为什么这样排", "navy",
         "份数回答「做多少」，食材回答「买多少」，两栏并排才能让配餐员和采购在同一屏对话。"
         "KPI 把「未选」和「计划外」顶到最上面，因为这两项才是明天开餐前真正会出问题的地方。"),
        ("答辩怎么讲", "green",
         "这屏的价值是闭环：198 份选餐经过 BOM 展开、8% 损耗、按采购单位向上取整，落成 5 行采购量。"
         "一句话——用户点的一道菜，最后变成后厨的一张采购单。"),
        ("不要这样做", "red",
         "不要把损耗率藏成后台参数，也不要只给 32.5kg 让采购自己去凑整。「用量」与「采购量」并列，"
         "取整规则写在页脚，比在备注里补一行小字可信得多。"),
        ("数据从哪来", "blue",
         "份数来自选餐订单快照，截止后冻结、不再变动；BOM 来自菜品配方表；损耗率 8% 是配餐科的配置参数，"
         "可查可改。采购量 = 用量加 8% 损耗，再按最小采购单位向上取整。"),
    ]
    for i, (t, tone, body) in enumerate(notes, start=1):
        h = note_block(d, nx, ny, nw, i, t, body, tone)
        ny += h + 26
    T(d, nx, ny + 4, "口径写在屏上，别写在答辩稿里。", size=8.5, color=LIGHT)

    save(img, "10_cater_summary")


if __name__ == "__main__":
    screen_09()
    screen_10()
