# -*- coding: utf-8 -*-
"""把 out/ 下 12 张线框拼成：封面 + 联系表 + PDF
运行：python build_kit.py
"""
import os
from PIL import Image, ImageDraw

from wlib import F

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "out")

W, H = 1500, 1000
BG = (238, 242, 247)
PAPER = (255, 255, 255)
INK = (26, 35, 48)
MUTED = (108, 120, 136)
LIGHT = (152, 163, 178)
NAVY = (28, 54, 88)
BORDER = (214, 221, 230)
T_NAVY = (233, 240, 248)

PAGES = [
    ("01_menu",            "老人端 · 明日餐单",     "一屏看清三餐、截止时间、还剩几道没选"),
    ("02_recommend",       "老人端 · 午餐推荐",     "每餐 Top-3，每条理由都来自真实数据"),
    ("03_dish",            "老人端 · 菜品详情",     "食材 / 营养 / 过敏原核对，大字可读"),
    ("04_myorder",         "老人端 · 我的选餐",     "倒计时 + 截止前随时改，截止后转申请"),
    ("05_voice",           "老人端 · 语音助手",     "听懂 → 调工具 → 回读确认，数字不编造"),
    ("06_nurse_list",      "护理端 · 老人档案",     "硬约束条数一眼可见，未选餐直接跳转"),
    ("07_nurse_archive",   "护理端 · 档案编辑",     "过敏 / 医嘱限制 / 质地，带来源与有效期"),
    ("08_nurse_unordered", "护理端 · 未选餐名单",   "按楼层分组、可代选、冲突单独告警"),
    ("09_cater_menu",      "配餐端 · 菜单编排",     "左选右排，发布前逐项校验"),
    ("10_cater_summary",   "配餐端 · 份数汇总",     "份数 → BOM → 采购量，特殊配餐单列"),
    ("11_admin_model",     "管理端 · 模型中心",     "三模型同条件对比，上线/回滚一键"),
    ("12_admin_audit",     "管理端 · 审计与回放",   "截止后调整留痕，LLM 调用可复盘"),
]


def T(d, x, y, s, size=12, color=INK, anchor="la"):
    d.text((x, y), s, font=F(size), fill=color, anchor=anchor)


def cover():
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 8], fill=NAVY)
    d.rounded_rectangle([80, 92, 88, 140], radius=3, fill=NAVY)
    T(d, 104, 86, "颐膳 YiShan", size=15, color=MUTED)
    T(d, 104, 110, "12 张线框图", size=40, color=INK)
    T(d, 104, 172, "智慧康养个性化膳食推荐系统 · 四端界面设计", size=15, color=MUTED)
    d.line([80, 214, W - 80, 214], fill=BORDER, width=1)
    T(d, 80, 240, "每一屏都带 4 条标注：为什么这样排 / 答辩怎么讲 / 不要这样做 / 数据从哪来。", size=11, color=MUTED)
    T(d, 80, 264, "老人端为大字号 H5，护理与配餐端为 PC 后台，管理端侧重模型与审计。", size=11, color=MUTED)

    y = 316
    for i, (f, name, desc) in enumerate(PAGES):
        col = i % 2
        row = i // 2
        x = 80 + col * 690
        yy = y + row * 108
        d.rounded_rectangle([x, yy, x + 640, yy + 92], radius=10, fill=PAPER, outline=BORDER)
        d.ellipse([x + 20, yy + 28, x + 56, yy + 64], fill=NAVY)
        T(d, x + 38, yy + 46, f[:2], size=13, color=PAPER, anchor="mm")
        T(d, x + 74, yy + 22, name, size=15, color=INK)
        T(d, x + 74, yy + 48, desc, size=10, color=MUTED)
        has = os.path.exists(os.path.join(OUT, f + ".png"))
        T(d, x + 624, yy + 46, "已出图" if has else "待出图", size=9,
          color=(39, 104, 68) if has else LIGHT, anchor="rm")

    T(d, 80, 940, "配套：01-方案-v1.1.md / 02-数据库设计.md / schema.sql / 7 张 E-R 图", size=10, color=NAVY)
    T(d, W - 80, 940, "1500 × 1000 · 12 页 · 2026-12", size=9, color=LIGHT, anchor="ra")
    return img


def stamp_footer(img, num, name):
    """统一页脚：细线 + 左标题 + 右页码，收住桌面端底部留白"""
    d = ImageDraw.Draw(img)
    y = 946
    d.line([40, y, W - 40, y], fill=BORDER, width=1)
    T(d, 40, y + 12, "颐膳 YiShan · 智慧康养个性化膳食推荐系统 · 线框图 v1.0", size=8.5, color=LIGHT)
    T(d, 40 + 470, y + 12, name, size=8.5, color=MUTED)
    T(d, W - 40, y + 12, "%02d / 12 · 2026-12-09" % num, size=8.5, color=LIGHT, anchor="ra")


def main():
    imgs, missing = [cover()], []
    for i, (f, name, desc) in enumerate(PAGES):
        p = os.path.join(OUT, f + ".png")
        if os.path.exists(p):
            im = Image.open(p).convert("RGB")
            if im.size != (W, H):
                im = im.resize((W, H), Image.LANCZOS)
            stamp_footer(im, i + 1, name)
            im.save(p)
            imgs.append(im)
        else:
            missing.append(f)

    # 联系表 3 列
    tw, th = 470, 313
    cols = 3
    rows = (len(imgs) - 1 + cols - 1) // cols
    sheet = Image.new("RGB", (40 * 2 + cols * tw + (cols - 1) * 16, 100 + rows * (th + 26)), BG)
    sd = ImageDraw.Draw(sheet)
    T(sd, 40, 30, "颐膳 YiShan · 12 张线框联系表", size=22, color=INK)
    T(sd, 40, 62, "老人端 / 护理端 / 配餐端 / 管理端 · 2026-12-09", size=11, color=MUTED)
    for i, im in enumerate(imgs[1:]):
        r, c = divmod(i, cols)
        x = 40 + c * (tw + 16)
        y = 100 + r * (th + 26)
        sheet.paste(im.resize((tw, th), Image.LANCZOS), (x, y))
        sd.rectangle([x, y, x + tw, y + th], outline=BORDER, width=1)
        T(sd, x + 4, y + th + 4, PAGES[i][1] if i < len(PAGES) else "", size=9, color=MUTED)
    sheet.save(os.path.join(OUT, "00_contact_sheet.png"))
    print("saved 00_contact_sheet.png", sheet.size)

    pdf = os.path.join(BASE, "颐膳-12张线框图.pdf")
    imgs[0].save(pdf, "PDF", resolution=150.0, save_all=True, append_images=imgs[1:])
    print("saved PDF:", os.path.basename(pdf), os.path.getsize(pdf) // 1024, "KB")
    if missing:
        print("缺图:", ", ".join(missing))


if __name__ == "__main__":
    main()
