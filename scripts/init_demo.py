# -*- coding: utf-8 -*-
"""一条命令把演示环境准备好（新克隆仓库后跑这个）

做四件事：
  1. 建表 + 迁移 + 种子（24 道菜、演示账号、角色、数据字典）
  2. 生成 120 位老人 + 21 天历史选餐（协同过滤的训练素材）
  3. 补齐未来几天的菜单并设置截止时间
  4. 生成明天的选餐（演示用）+ 训练机构侧 CF 工件

用法：
    python scripts/init_demo.py              # 完整流程，约 1~2 分钟
    python scripts/init_demo.py --skip-cf    # 跳过训练（推荐会降级为内容+热度）
    python scripts/init_demo.py --reset      # 清空重建（谨慎）
"""
import argparse
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def run(title, script, *args):
    print("\n" + "=" * 62)
    print("  " + title)
    print("=" * 62)
    cmd = [sys.executable, os.path.join(ROOT, "scripts", script)] + list(args)
    t0 = time.time()
    p = subprocess.run(cmd, cwd=ROOT)
    if p.returncode != 0:
        print("\n[失败] %s 返回 %d，已中止" % (script, p.returncode))
        sys.exit(p.returncode)
    print("  （耗时 %.1f 秒）" % (time.time() - t0))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--elders", type=int, default=120)
    ap.add_argument("--days", type=int, default=21)
    ap.add_argument("--reset", action="store_true")
    ap.add_argument("--skip-cf", action="store_true", help="不训练协同过滤工件")
    args = ap.parse_args()

    # 1) 建表 + 种子：直接调后端，避免另写一份逻辑
    print("=" * 62)
    print("  [1/4] 建表 + 迁移 + 种子数据")
    print("=" * 62)
    from backend.migrate import ensure_schema
    from backend.db import SessionLocal
    from backend.seed import seed_all
    changed = ensure_schema()
    print("  迁移动作：", changed or "无（已是最新）")
    db = SessionLocal()
    try:
        seed_all(db)
    finally:
        db.close()

    # 2~4) 交给已有脚本，参数透传
    gen_args = ["--elders", str(args.elders), "--days", str(args.days)]
    if args.reset:
        gen_args.append("--reset")
    run("[2/4] 生成老人档案与历史选餐", "gen_institution_data.py", *gen_args)
    run("[3/4] 补齐未来菜单", "fill_future_menus.py", "--days", "3")
    run("[4/4] 生成明天选餐", "gen_tomorrow_orders.py", "--rate", "0.85")

    if not args.skip_cf:
        run("附加：训练机构侧协同过滤工件", "train_cf_service.py", "--epochs", "80")

    run("收尾：把未来菜单截止时间顺延（方便随时演示）", "demo_reset.py",
        "--days", "3", "--hours", "12")

    print("\n" + "=" * 62)
    print("  演示环境就绪")
    print("=" * 62)
    print("  启动：python -m uvicorn backend.main:app --port 8010")
    print("  老人端 http://127.0.0.1:8010/app/          账号 zhang / 123456")
    print("  护理端 http://127.0.0.1:8010/app/nurse.html 账号 nurse01 / nurse123")
    print("  配餐端 http://127.0.0.1:8010/app/cater.html 账号 cater01 / cater123")
    print("  管理端 http://127.0.0.1:8010/app/admin.html 账号 admin / admin123")


if __name__ == "__main__":
    main()
