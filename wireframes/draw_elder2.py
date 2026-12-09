# -*- coding: utf-8 -*-
"""颐膳 YiShan · 老人端 H5 线框
04 我的选餐（倒计时 + 修改）
05 语音助手
绘制：Pillow + 共用原语库 wlib.py（不改动 wlib）
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wlib import *

# ================= e2_ 专用原语（不改 wlib） =================
_MEAS = ImageDraw.Draw(Image.new("RGB", (16, 16), PAPER))
_BOLD_PATH = r"C:\Windows\Fonts\msyhbd.ttc"
_BOLD = {}


def e2_bf(size):
    size = int(round(size))
    if size not in _BOLD:
        try:
            _BOLD[size] = ImageFont.truetype(_BOLD_PATH, size)
        except Exception:
            _BOLD[size] = F(size)
    return _BOLD[size]


def e2_bold(d, x, y, s, size=15, color=INK, anchor="la"):
    """粗体文字（老人端数字/餐次名用）"""
    d.text((x, y), s, font=e2_bf(size), fill=color, anchor=anchor)


def e2_para_h(s, w, size=10, lead=1.6):
    """预估 PARA 高度"""
    return PARA(_MEAS, 0, 0, s, size=size, color=INK2, maxw=w, lead=lead)


def e2_notes(d, items, x1=560, x2=1000, w=420, y0=116, row_gap=78):
    """2 列 x 2 行 的 note_block 网格；items=[(序号, 标题, 正文, 色调)]"""
    hs = [23 + e2_para_h(it[2], w - 34) + 10 for it in items]
    row2y = y0 + max(hs[0], hs[1]) + row_gap
    pos = [(x1, y0), (x2, y0), (x1, row2y), (x2, row2y)]
    for it, (px, py) in zip(items, pos):
        note_block(d, px, py, w, it[0], it[1], it[2], it[3])
    return row2y + max(hs[2], hs[3])


def e2_flow(d, x, y, title, steps, total_w=900, gap=26):
    """横向交互流程：编号 + 步骤名 + 一句说明，中间画箭头"""
    d.rounded_rectangle([x, y + 4, x + 4, y + 18], radius=2, fill=NAVY)
    T(d, x + 12, y + 2, title, size=11.5, color=INK)
    n = len(steps)
    bw = (total_w - gap * (n - 1)) / n
    ys, bh = y + 30, 74
    for i, (head, body) in enumerate(steps):
        bx = x + i * (bw + gap)
        rr(d, [bx, ys, bx + bw, ys + bh], r=10, fill=(250, 252, 255), outline=BORDER)
        idx_marker(d, bx + 20, ys + 19, i + 1, r=9, fill=NAVY)
        T(d, bx + 35, ys + 12, head, size=11.5, color=INK)
        PARA(d, bx + 12, ys + 34, body, size=10, color=MUTED, maxw=bw - 24, lead=1.5)
        if i < n - 1:
            ax1, ax2 = bx + bw + 5, bx + bw + gap - 5
            ay = ys + bh / 2
            l(d, [(ax1, ay), (ax2 - 5, ay)], color=(172, 184, 198), width=2)
            d.polygon([(ax2, ay), (ax2 - 6, ay - 4), (ax2 - 6, ay + 4)], fill=(172, 184, 198))
    return ys + bh


def e2_state_panel(d, x, y, title, cards, total_w=900, gap=14):
    """右下补充说明：标题 + 3 张状态小卡（色调条 + 胶囊 + 说明）"""
    d.rounded_rectangle([x, y + 4, x + 4, y + 18], radius=2, fill=NAVY)
    T(d, x + 12, y + 2, title, size=11.5, color=INK)
    n = len(cards)
    cw = (total_w - gap * (n - 1)) / n
    ys = y + 30
    hmax = max(12 + 20 + 6 + e2_para_h(c[3], cw - 28, size=10.5, lead=1.6) + 12 for c in cards)
    tones = {"navy": (NAVY, T_NAVY), "green": (GREEN, T_GREEN), "amber": (AMBER, T_AMBER),
             "blue": (BLUE, T_BLUE), "gray": (MUTED, T_GRAY)}
    for i, (tone, head, tag, body) in enumerate(cards):
        cxp = x + i * (cw + gap)
        rr(d, [cxp, ys, cxp + cw, ys + hmax], r=12, fill=(249, 251, 254), outline=BORDER)
        fg, bg = tones.get(tone, tones["navy"])
        d.rounded_rectangle([cxp + 12, ys + 13, cxp + 16, ys + 29], radius=2, fill=fg)
        T(d, cxp + 23, ys + 12, head, size=12, color=INK)
        if tag:
            tw = TW(d, tag, 9.5) + 16
            badge(d, cxp + cw - 12 - tw, ys + 10, tag, fill=bg, fg=fg, outline=bg,
                  size=9.5, h=20, pad=8)
        PARA(d, cxp + 14, ys + 38, body, size=10.5, color=INK2, maxw=cw - 28, lead=1.6)
    return ys + hmax


def e2_dashbox(d, box, r=12, color=(138, 172, 212), width=2, dash=7, gap=5):
    """虚线圆角框（四边虚线 + 四角弧）"""
    x1, y1, x2, y2 = box
    dashed(d, [(x1 + r, y1), (x2 - r, y1)], color=color, width=width, dash=dash, gap=gap)
    dashed(d, [(x2, y1 + r), (x2, y2 - r)], color=color, width=width, dash=dash, gap=gap)
    dashed(d, [(x2 - r, y2), (x1 + r, y2)], color=color, width=width, dash=dash, gap=gap)
    dashed(d, [(x1, y2 - r), (x1, y1 + r)], color=color, width=width, dash=dash, gap=gap)
    d.arc([x1, y1, x1 + 2 * r, y1 + 2 * r], 180, 270, fill=color, width=width)
    d.arc([x2 - 2 * r, y1, x2, y1 + 2 * r], 270, 360, fill=color, width=width)
    d.arc([x2 - 2 * r, y2 - 2 * r, x2, y2], 0, 90, fill=color, width=width)
    d.arc([x1, y2 - 2 * r, x1 + 2 * r, y2], 90, 180, fill=color, width=width)


def e2_del_chip(d, x, y, text, h=40, size=13.5, fill=(242, 246, 251),
                border=(210, 219, 230), fg=INK, xc=(120, 133, 150)):
    """带删除 x 的菜品 chip，返回宽度"""
    pad_l, x_box = 15, 32
    w = pad_l + TW(d, text, size) + x_box + 10
    rr(d, [x, y, x + w, y + h], r=12, fill=fill, outline=border)
    T(d, x + pad_l, y + h / 2 + 1, text, size=size, color=fg, anchor="lm")
    mx, my, s = x + w - 12 - 6, y + h / 2, 5.2
    d.line([mx - s, my - s, mx + s, my + s], fill=xc, width=2)
    d.line([mx - s, my + s, mx + s, my - s], fill=xc, width=2)
    return w


def e2_wave(d, cx, cy, color=BLUE, bw=3, gap=6, hs=(7, 13, 19, 25, 17, 11, 7)):
    """竖线波形，形状绘制"""
    total = len(hs) * bw + (len(hs) - 1) * gap
    x = cx - total / 2
    for hgt in hs:
        d.rounded_rectangle([x, cy - hgt / 2, x + bw, cy + hgt / 2], radius=bw / 2, fill=color)
        x += bw + gap


def e2_mic(d, cx, cy, color=PAPER):
    """白色话筒：话筒头 + 弧形托架 + 支架 + 底座"""
    rr(d, [cx - 11, cy - 31, cx + 11, cy + 1], r=11, fill=color, outline=color)
    d.arc([cx - 21, cy - 21, cx + 21, cy + 14], 18, 162, fill=color, width=3)
    d.rectangle([cx - 2.5, cy + 8, cx + 2.5, cy + 22], fill=color)
    rr(d, [cx - 12, cy + 21, cx + 12, cy + 25], r=2, fill=color, outline=color)


def e2_rec(d, x, y, w, name, sub, h=74):
    """横向推荐小卡：图 64 + 菜名 + 一句理由 + 选它"""
    rr(d, [x, y, x + w, y + h], r=12, fill=(250, 252, 255), outline=(220, 229, 240))
    imgph(d, [x + 7, y + 7, x + 69, y + h - 7], r=8)
    tx = x + 79
    T(d, tx, y + 13, name, size=14, color=INK)
    T(d, tx, y + 35, sub, size=12, color=MUTED)
    bx2 = x + w - 10
    btn(d, [bx2 - 56, y + 15, bx2, y + 59], "选它", tone="primary", size=12, r=10)
    return h


def e2_meal(d, x, y, w, h, name, status, status_tone, chips, kcal, edit=True):
    """三餐卡：已选 = chip 列表 + 修改；未选 = 虚线空态"""
    card(d, [x, y, x + w, y + h], r=14)
    e2_bold(d, x + 16, y + 12, name, size=15.5, color=INK)
    st_color = {"green": GREEN, "amber": AMBER, "muted": MUTED}[status_tone]
    T(d, x + w - 16, y + 17, status, size=12, color=st_color, anchor="ra")
    if chips:
        cxp = x + 16
        for txt in chips:
            cw = e2_del_chip(d, cxp, y + 44, txt)
            cxp += cw + 10
        line_h(d, x + 16, x + w - 16, y + h - 40, HAIR)
        T(d, x + 16, y + h - 32, kcal, size=12, color=MUTED)
        if edit:
            T(d, x + w - 16, y + h - 33, "修改", size=13.5, color=BLUE, anchor="ra")
    else:
        e2_dashbox(d, [x + 16, y + 46, x + w - 16, y + h - 20], r=12)
        T(d, x + w / 2, y + 46 + (h - 66) / 2 + 1, "还没选，去选 →", size=15, color=BLUE, anchor="mm")


# ================= 04 · 我的选餐 =================
def screen04():
    img, d, top = page("04 · 老人端 · 我的选餐", "对应方案 14 节老人端第 4 屏", "老人端")
    cx1, cy1, cx2, cy2 = phone(d, 60, 100)
    L, R = cx1 + 16, cx2 - 16
    MID = (L + R) / 2

    y = navbar(d, (cx1, cy1, cx2, cy2), "我的选餐", back=True)

    # --- 倒计时卡 ---
    cd = [L, y + 14, R, y + 14 + 112]
    card(d, cd, r=14, fill=T_BLUE, outline=(198, 216, 236))
    T(d, MID, cd[1] + 22, "距离选餐截止", size=12, color=BLUE, anchor="mm")
    e2_bold(d, MID, cd[1] + 57, "05:42:18", size=38, color=NAVY, anchor="mm")
    bw = TW(d, "可选可改", 12) + 36
    badge(d, MID - bw / 2, cd[3] - 34, "可选可改", fill=T_GREEN, fg=GREEN,
          outline=(188, 216, 198), size=12, h=25, pad=18)

    # --- 三餐 ---
    e2_meal(d, L, cd[3] + 14, R - L, 140, "早餐", "已选 3 道", "green",
            ["小米粥", "水煮蛋", "清炒时蔬"], "合计约 420 千卡")
    e2_meal(d, L, cd[3] + 14 + 140 + 12, R - L, 114, "午餐", "未选", "amber",
            [], "", edit=False)
    e2_meal(d, L, cd[3] + 14 + 140 + 12 + 114 + 12, R - L, 140, "晚餐", "已选 2 道", "green",
            ["清蒸鲈鱼", "凉拌菠菜"], "合计约 610 千卡")

    # --- 底部固定按钮条 ---
    bar_top = 784
    d.rectangle([cx1 + 1, bar_top, cx2 - 1, 878], fill=PAPER)
    line_h(d, cx1 + 16, cx2 - 16, bar_top, BORDER)
    rr(d, [L, 792, R, 840], r=12, fill=(228, 234, 241), outline=(205, 213, 224))
    T(d, MID, 817, "确认提交", size=15, color=(124, 137, 154), anchor="mm")
    T(d, MID, 856, "已提交，点击可修改", size=12, color=MUTED, anchor="mm")
    T(d, MID, 874, "截止后如需调整，请联系护理员", size=10, color=(122, 134, 150), anchor="mm")

    # --- 右侧标注 ---
    notes = [
        (1, "为什么这样排",
         "倒计时放在最上方，老人一眼就知道「还能改」，不必先点进详情再确认时间。三餐按早 → 午 → 晚纵向排列，与一天的时间顺序一致，不用左右滑动去猜还有没有别的餐次。已选菜品用带删除标记的 chip 平铺，改与删都在原地完成；未选的餐次用虚线框加一句「去选 →」，状态和动作写在同一行。可点元素不低于 48px，正文 12 到 13px。",
         "navy"),
        (2, "答辩怎么讲",
         "强调「一屏完成查看、删除、修改、提交」。讲三点：倒计时消掉「现在改还来得及吗」的焦虑；已选与未选两种卡片在同一屏可分辨；底部按钮固定，不用滚动寻找提交入口。再补一句边界：截止后页面转为只读，倒计时位置换成「已截止」，并提示联系护理员。",
         "blue"),
        (3, "不要这样做",
         "不要把三餐做成左右滑动的轮播，老人容易漏看且不知道还有几页；不要把删除藏进左滑手势，隐藏操作老人发现不了；不要只用颜色区分「已选 / 未选」，色弱与白内障用户读不出；不要让倒计时最后 30 分钟只变红不写文字；不要在按钮上塞两个动作，老人会犹豫。",
         "amber"),
        (4, "数据从哪来",
         "倒计时来自选餐窗口配置表，按餐次分别设置截止时间；「已选 3 道」由当日订单明细聚合；菜品名来自菜品库，与后厨可做清单同源；「合计约 420 千卡」由菜品营养表汇总；提交与修改记录写入审计日志，护理员端能看到改了什么、几点改的。",
         "green"),
    ]
    nb = e2_notes(d, notes)
    fb = e2_flow(d, 560, nb + 104, "交互流程", [
        ("看倒计时", "还剩 5 小时 42 分\n改完仍可再改"),
        ("改餐次", "删菜、换菜、补选\n都在这一屏完成"),
        ("确认提交", "覆盖当天订单\n提交后仍可修改"),
        ("截止后", "入口变只读\n联系护理员调整"),
    ])
    e2_state_panel(d, 560, fb + 50, "状态与规则", [
        ("green", "可选可改", "当前", "距截止还有时间，显示绿色胶囊；可删除已选、修改菜品、重新提交，提交前反复修改不扣次数。"),
        ("amber", "已截止", "只读", "倒计时归零后换成大字「已截止」，卡片删除与修改置灰，底部提示联系护理员。"),
        ("navy", "已提交", "可改", "按钮转浅灰，下方写「已提交，点击可修改」；再次提交覆盖原订单并记录修改人。"),
    ])
    legend(d, 560, 902, [(NAVY, "主操作 / 主色"), (GREEN, "通过 / 可改"),
                         (AMBER, "提醒 / 未选"), ((210, 218, 228), "禁用 / 次要")])
    T(d, 1460, 946, "老人端 H5 · 440 x 820 · 正文 12~13px · 触控 48px 以上", size=9,
      color=(130, 142, 158), anchor="ra")
    save(img, "04_myorder")


# ================= 05 · 语音助手 =================
def screen05():
    img, d, top = page("05 · 老人端 · 语音助手", "对应方案 14 节老人端第 5 屏", "老人端")
    cx1, cy1, cx2, cy2 = phone(d, 60, 100)
    L, R = cx1 + 16, cx2 - 16
    MID = (L + R) / 2

    y = navbar(d, (cx1, cy1, cx2, cy2), "语音助手", back=True)
    T(d, cx2 - 18, y - 27, "文字输入", size=12, color=BLUE, anchor="rm")

    # 1) 语音条 + 识别置信度 + 用户气泡
    pw, ph = 132, 30
    py = y + 12
    rr(d, [R - pw, py, R, py + ph], r=15, fill=PAPER, outline=(206, 218, 232))
    e2_wave(d, R - pw / 2, py + ph / 2, color=BLUE)
    T(d, R, py + ph + 5, "识别置信度 96%", size=12, color=MUTED, anchor="ra")

    ubw = TW(d, "我想吃点清淡的鱼", 13.5) + 30
    uy = py + ph + 27
    rr(d, [R - ubw, uy, R, uy + 38], r=12, fill=T_BLUE, outline=(198, 214, 232))
    T(d, R - 15, uy + 20, "我想吃点清淡的鱼", size=13.5, color=INK, anchor="rm")

    # 2) 助手气泡（文字 + 两张推荐卡）
    ay = uy + 38 + 12
    bx1, bx2 = L, R
    bh = 14 + 20 + 8 + 74 + 8 + 74 + 10
    card(d, [bx1, ay, bx2, ay + bh], r=14)
    T(d, bx1 + 14, ay + 15, "明天午餐有 3 道适合您，已经排除含海鲜的菜。", size=13, color=INK)
    e2_rec(d, bx1 + 14, ay + 42, bx2 - bx1 - 28, "清蒸鲈鱼", "钠 380mg，比红烧鱼少 45%")
    e2_rec(d, bx1 + 14, ay + 42 + 82, bx2 - bx1 - 28, "鲫鱼豆腐汤", "软食，易咀嚼，汤水不烫口")

    # 3) 系统小字
    sy = ay + bh + 8
    T(d, MID, sy + 7, "已查询 明日午餐 · 8 道 → 过滤 过敏原 2 道 → 推荐 3 道", size=12,
      color=MUTED, anchor="mm")

    # 4) 助手追问 + 快捷 chip
    qy = sy + 20
    qh = 12 + 19 + 8 + 36 + 12
    card(d, [bx1, qy, bx1 + 236, qy + qh], r=14)
    T(d, bx1 + 14, qy + 14, "要换成别的口味吗？", size=13, color=INK)
    cxp = bx1 + 14
    for txt in ["清淡", "软一点", "不要鱼"]:
        cw = chip(d, cxp, qy + 38, txt, tone="navy", size=13, h=36, pad=13)
        cxp += cw + 8

    # 5) 按住说话
    T(d, MID, 677, "按住说话", size=12.5, color=MUTED, anchor="mm")
    d.ellipse([MID - 60, 692, MID + 60, 812], fill=(244, 248, 252), outline=(224, 232, 241), width=1)
    d.ellipse([MID - 56, 696, MID + 56, 808], fill=NAVY, outline=NAVY)
    e2_mic(d, MID, 752)

    tabbar(d, (cx1, cy2 - 70, cx2, cy2), ["餐单", "选餐", "语音", "我的"], active=2)

    # --- 右侧标注 ---
    notes = [
        (1, "为什么这样排",
         "先给「听到了什么」，再给结果：语音条 + 原文气泡 + 置信度，老人确认系统没听错，才愿意继续往下看。推荐卡把菜名、一句营养理由、「选它」放进同一行，一次注视就能做判断。按住说话固定在拇指区，比顶部小话筒好按；三个快捷 chip 是说不清时的备用入口。",
         "navy"),
        (2, "答辩怎么讲",
         "讲「说 → 看到 → 确认」三步闭环。第一步用语音条和识别文字证明听懂了；第二步用系统小字展示检索与过滤过程，说明推荐可追溯；第三步用推荐卡和「选它」把决定权交回老人。强调置信度是给人看的信息，用来提示是否需要重说，而不是内部指标。",
         "blue"),
        (3, "不要这样做",
         "不要把识别结果直接当成最终选择，要留确认；不要在气泡里堆热量、钠、评分四五个数字，老人抓不住重点；不要用小图标承载「重说 / 取消」；不要等待时只转圈，应写「没听清，再说一次」；不要用小于 44px 的按钮，也不要让录音按钮离开拇指区。",
         "amber"),
        (4, "数据从哪来",
         "识别文字与置信度来自 ASR 服务；可推荐菜品来自当餐菜单与后厨可做清单；过敏原、咀嚼等级来自老人健康档案；「钠 380mg，比红烧鱼少 45%」由菜品营养表对比计算；采纳与放弃记录进日志，用于优化话术与排序。",
         "green"),
    ]
    nb = e2_notes(d, notes)
    fb = e2_flow(d, 560, nb + 104, "交互流程", [
        ("说一句", "按住 120px 圆钮\n松手即发送"),
        ("看识别", "原文 + 置信度\n确认听对再推荐"),
        ("点选它", "推荐卡点「选它」\n直接加入当餐"),
        ("不满意", "换口味 chip\n或点气泡重说"),
    ])
    e2_state_panel(d, 560, fb + 50, "兜底与边界", [
        ("amber", "没听清", "再说", "波形旁给出「没听清，再说一次」，保留上一轮输入，不清空对话和已选菜品。"),
        ("blue", "不想说", "文字", "右上「文字输入」切到键盘，文本与语音共用同一套解析、过敏原过滤和排序。"),
        ("green", "说错了", "重录", "点自己的气泡回到编辑重录，推荐结果不自动覆盖老人已经选中的菜。"),
    ])
    legend(d, 560, 902, [(NAVY, "主操作 / 主色"), (GREEN, "通过 / 可改"),
                         (AMBER, "提醒 / 未选"), (LIGHT, "次要 / 禁用")])
    T(d, 1460, 946, "老人端 H5 · 440 x 820 · 正文 12~13px · 触控 48px 以上", size=9,
      color=(130, 142, 158), anchor="ra")
    save(img, "05_voice")


if __name__ == "__main__":
    screen04()
    screen05()
