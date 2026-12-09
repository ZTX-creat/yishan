# 颐膳 YiShan · 智慧康养个性化膳食推荐系统

面向养老机构的**次日三餐预订式**膳食推荐系统。老人提前一天选餐，机构据此统计份数、采购备菜、安排制作配送。

> 状态：**M0–M12 完成** —— 需求 / 数据库 / 线框 → 数据管道 → 协同过滤实验 → 推荐链路 → 四个端的 Web 应用。130+ 项接口验收全过。

## 它解决什么问题

养老机构的配餐是"次日预订"模式，和外卖、食堂都不一样：

- **候选集极小**：一餐只有 8~12 道菜，"召回 100 排 10"那套直接失效
- **硬约束不能商量**：过敏原、医嘱限制、吞咽质地必须**过滤**，不能被"猜你喜欢"覆盖
- **一天只做一次决定**：截止时间一过就锁死，后面只能走人工调整
- **选什么直接决定买什么**：份数汇总要能一路展开到食材采购量

系统围绕这四点设计，详见 [设计方案](docs/01-方案-v1.1.md)。

## 四个角色

| 角色 | 能做什么 |
|---|---|
| 老人 | 看次日三餐、看带理由的个性化推荐、选 3 餐、截止前改、收藏评分 |
| 护理 | 维护健康档案（疾病/过敏/医嘱限制）、查未选餐名单、截止后发起调整 |
| 配餐 | 编排菜单并发布、份数汇总、BOM 展开到食材需求、导出采购单、审批调整 |
| 管理员 | 模型对比（6 个模型 × 2 种负采样）、系统状态、审计日志、账号权限 |

## 技术栈

| 层 | 选型 | 说明 |
|---|---|---|
| 后端 | FastAPI + SQLAlchemy 2.0 | 43 个业务接口，OpenAPI 自动文档 |
| 数据库 | SQLite（运行）/ PostgreSQL 14 DDL（设计） | 35 表设计版见 `db/schema.sql` |
| 算法 | **numpy 手写** ALS / BPR / NCF + ItemKNN / SVD / PopRec | 环境装不了 torch/implicit，全部自己实现 |
| 前端 | 原生 HTML/CSS/JS，**无 npm、无构建** | 免安装，答辩现场更稳 |
| 图表 | Pillow 手绘 | 7 张 E-R 图 + 12 张线框图 |

## 快速开始

```bash
git clone https://github.com/ZTX-creat/yishan.git && cd yishan
pip install -r requirements.txt

# 1) 造演示数据（24 道菜 / 120 位老人 / 21 天选餐）
python scripts/gen_institution_data.py
python scripts/fill_future_menus.py --days 3
python scripts/gen_tomorrow_orders.py --rate 0.85

# 2) 训练机构侧协同过滤工件（推荐功能需要）
python scripts/train_cf_service.py --epochs 80

# 3) 起服务
python -m uvicorn backend.main:app --port 8010
```

Windows 下直接双击 `start.cmd`（默认 8010，可传端口参数）。

> 真实 Food.com 数据（614 MB）**不在仓库里**，按 [data/README.md](data/README.md) 自行下载。
> 不下载也能跑：上面的模拟数据脚本会生成同格式数据。

晚上 8 点以后演示，明天的菜单会处于「已截止」状态（这是正确行为）。
想让演示随时可做：`python scripts/demo_reset.py --days 3 --hours 12` 把截止时间顺延。

## 入口与演示账号

| 端 | 地址 | 账号 |
|---|---|---|
| 老人端 H5 | `/app/` | `zhang / 123456`（低钠+糖尿病+鱼类过敏）、`wang / 123456`（软食）、`elder003 / 123456` |
| 护理端 | `/app/nurse.html` | `nurse01 / nurse123` |
| 配餐端 | `/app/cater.html` | `cater01 / cater123` |
| 管理端 | `/app/admin.html` | `admin / admin123` |
| 接口文档 | `/docs` | — |

前端是纯静态的（`web/` 下 7 个文件，无 npm、无构建），FastAPI 直接托管在 `/app`。

## 项目结构

```
yishan/
├── backend/           # FastAPI 应用：模型、路由、服务层
│   ├── routers/       # auth / elders / menus / orders / recommend / summary / adjustments / admin / nurse / dicts
│   ├── services/      # 硬约束引擎、CF 推理、融合排序、营养相似度、BOM 汇总
│   └── models.py      # 20 张 ORM 表
├── algorithms/        # numpy 手写的 CF 模型 + 评测
├── web/               # 四个端的静态页面
├── scripts/           # 数据导入、模拟数据、实验、验收脚本
├── db/                # PostgreSQL DDL + 静态校验
├── docs/              # 方案、数据库设计、算法实验
├── diagrams/          # 7 张 E-R 图（Pillow 生成）
└── wireframes/        # 12 张线框图 + PDF
```

## 文档

| 文件 | 内容 | 说明 |
|---|---|---|
| [docs/01-方案-v1.1.md](docs/01-方案-v1.1.md) | 设计与实施方案 v1.1 | 22 节：场景、架构、技术选型、算法、规则、LLM、评价、里程碑 |
| [docs/02-数据库设计.md](docs/02-数据库设计.md) | 数据库设计说明 | 35 表 + 2 视图 + 11 枚举；核心表字段级字典；8 个关键设计决策 |
| [docs/03-算法实验.md](docs/03-算法实验.md) | 算法实验记录 | 评测协议、负采样对比、踩坑与结论 |

## 数据库

| 文件 | 内容 |
|---|---|
| [db/schema.sql](db/schema.sql) | 可执行 DDL（PostgreSQL 14+），含建表、索引、视图、字典种子 |
| [db/validate_schema.py](db/validate_schema.py) | 静态校验：括号配平 / 外键目标 / 建表顺序 / 重名 |

```bash
# 真实建库（需 PostgreSQL 14+）
psql -U postgres -d yishan -f db/schema.sql
# 无数据库环境时的最低校验
python db/validate_schema.py
```

## 图

| 文件 | 内容 |
|---|---|
| [docs/diagrams/er_00_overview.png](docs/diagrams/er_00_overview.png) | E-R 总览（六大领域 + 业务数据流） |
| `er_01` ~ `er_06` | 账号权限 / 健康档案 / 食材菜品 / 菜单订单 / 交互模型 / 平台审计 |
| [wireframes/颐膳-12张线框图.pdf](wireframes/颐膳-12张线框图.pdf) | 12 张线框（封面 + 12 页） |
| [wireframes/out/00_contact_sheet.png](wireframes/out/00_contact_sheet.png) | 联系表，一屏看全 |

重新生成图：

```bash
python diagrams/make_er.py        # 7 张 E-R 图
python wireframes/build_kit.py    # 联系表 + PDF（依赖 out/ 下已生成的 12 张 PNG）
```

## 线框图（12 屏）

| # | 文件 | 端 | 内容 |
|---|---|---|---|
| 01 | `out/01_menu.png` | 老人端 | 明日餐单：三餐卡片 + 截止倒计时 |
| 02 | `out/02_recommend.png` | 老人端 | 午餐推荐 Top-3 + 推荐理由 |
| 03 | `out/03_dish.png` | 老人端 | 菜品详情：食材 / 营养 / 过敏原核对 |
| 04 | `out/04_myorder.png` | 老人端 | 我的选餐：倒计时 + 截止前修改 |
| 05 | `out/05_voice.png` | 老人端 | 语音助手：识别 → 工具调用 → 回读确认 |
| 06 | `out/06_nurse_list.png` | 护理端 | 老人档案列表（硬约束角标） |
| 07 | `out/07_nurse_archive.png` | 护理端 | 档案编辑（过敏 / 医嘱限制 / 质地） |
| 08 | `out/08_nurse_unordered.png` | 护理端 | 未选餐名单 + 代选 + 冲突告警 |
| 09 | `out/09_cater_menu.png` | 配餐端 | 菜单编排（左选右排 + 发布前校验） |
| 10 | `out/10_cater_summary.png` | 配餐端 | 份数汇总 → BOM → 采购量 |
| 11 | `out/11_admin_model.png` | 管理端 | 模型中心：六模型同条件对比 |
| 12 | `out/12_admin_audit.png` | 管理端 | 审计日志 + LLM 调用回放 |

绘制脚本：`wireframes/draw_elder1.py`、`draw_elder2.py`、`draw_nurse.py`、`draw_cater.py`、`draw_admin.py`，共用原语库 `wireframes/wlib.py`。

## 三条设计主线（先看这三条再读文档）

1. **候选集极小**：次日一餐只有 8~12 道菜，"召回 100 排 10"不成立 → 架构定为「CF 打分 → 规则/营养/业务重排」，指标口径随之调整。
2. **硬约束是集合减法**：过敏原 / 医嘱限制 / 质地 / 宗教禁忌一律**过滤**，不进打分 —— 扣分在数学上总可能被更高的偏好分抵消。
3. **LLM 只组织语言**：所有数字来自工具返回值，输出后做数字回验；不做医疗判断；断网降级为模板，系统照常可用。

## 环境（实测，2026-12-09）

| 用途 | 解释器 | 关键依赖 |
|---|---|---|
| 后端 / 算法 | `D:\ppyy\python.exe`（3.13.7） | fastapi 0.115 / sqlalchemy 2.0.48 / pydantic 2.14 / uvicorn 0.32 / scikit-learn / scipy |
| 画图 / 离线脚本 | DSH 内置 python（3.12） | pandas / numpy / Pillow |

**pip 无法访问 PyPI**，已装什么就用什么：没有 torch / implicit / alembic / psycopg2，替代方案见 [方案 0.2 节](docs/01-方案-v1.1.md#02-运行环境实测与降级策略2026-12-09-补充)。运行时数据库用 SQLite，`db/schema.sql` 作为 PostgreSQL 设计版保留。

## 数据

| 文件 | 用途 |
|---|---|
| [data/README.md](data/README.md) | **怎么下**（三种方式）、列结构、两个必知的坑（营养是 %DV、rating=0 不是差评） |
| [scripts/check_data.py](scripts/check_data.py) | 下载后体检：文件在不在、行数、列名齐不齐、评分分布、孤儿记录 |
| [scripts/import_foodcom.py](scripts/import_foodcom.py) | 导入管道：列校验 → k-core → leave-one-out 切分 → 12 类映射 → 统计 |
| [scripts/make_mock_data.py](scripts/make_mock_data.py) | 生成**同格式**模拟数据，用于在真实数据到位前跑通全链路 |

```bash
# 1) 下载体检（数据放入 data/ 后先跑这个）
python scripts/check_data.py

# 2) 真实数据导入
python scripts/import_foodcom.py --data-dir data --out-dir data/processed

# 3) 数据未到位时：造模拟数据并跑通管道（已验证：2000 用户 / 600 菜品 / 40129 交互 / 0.4 秒）
python scripts/make_mock_data.py --out-dir data/mock --users 2000 --recipes 600
python scripts/check_data.py --data-dir data/mock
python scripts/import_foodcom.py --data-dir data/mock --out-dir data/processed_mock
```

## 进度

| 阶段 | 状态 |
|---|---|
| M0 需求 / 数据库 / 线框 | 完成 |
| M1 数据管道 | **完成**（真实数据已导入：17,813 用户 / 41,240 菜品 / 555,618 交互） |
| M1 后端骨架 | **完成**：18 张表 ORM + JWT 鉴权 + 种子数据 |
| M2 档案与菜单 | **完成**：规则引擎 + 22 个接口，33 项验收全过 |
| M3 协同过滤实验 | **完成**：6 个模型（numpy 手写）× 2 种负采样 × 3 个种子，全量真实数据 |
| M4 推荐链路 | **完成**：BPR 接入 + 四路融合排序 + 组合重排 + 冷启动降级，9 项验收全过 |
| M5 老人端前端 | **完成**：登录 / 餐单 / 推荐 / 选餐 / 菜品详情，16 项验收全过 |
| M6 营养相似度换菜 | **完成**：全库标准化 + 加权欧氏 + 差异说明，13 项验收全过 |
| M7 配餐端汇总 | **完成**：BOM 展开 → 食材需求 → 采购单 + 特殊配餐，22 项验收全过 |
| M8 截止后调整 | **完成**：护理发起 → 配餐确认/拒绝 → 审计留痕 → 汇总「计划外增量」，21 项验收全过 |
| M9 管理端 | **完成**：模型中心（真实实验数据）+ 系统状态 + 审计日志 + 账号管理 |
| M10 护理端档案编辑 | **完成**：疾病 / 过敏 / 饮食限制 / 健康基础的增删改 |
| M11 未选餐名单 | **完成**：按楼层分组 + 原因标注（无合适菜品/久未登录）+ 护理代选 |
| M12 菜单编排 | **完成**：建草稿 → 加减菜 → 发布校验 → 截止锁定 |

算法实验的设计、踩坑与结果见 [docs/03-算法实验.md](docs/03-算法实验.md)。推荐链路见 [backend/README.md](backend/README.md) 的「推荐链路（M4）」一节。
接口清单与规则引擎说明见 [backend/README.md](backend/README.md)，验收脚本 `scripts/smoke_m2.py`。

## 已知限制

- 数据库 DDL **尚未在真实 PostgreSQL 实例上执行**（本机无 psql / docker），只做了静态校验；运行时用 SQLite，两者字段有差异（见方案 0.2 节）。
- **机构侧演示数据是模拟的**：24 道菜 / 120 老人 / 21 天选餐，交互矩阵密度 **87.3%**，远高于真实养老场景。系统里的 CF 只用于演示链路，不能作为算法效果证据；算法效果以 M3 的 Food.com 实验为准。
- Food.com 与养老场景分布差异大：口味、评分动机、菜品体系（西式家常菜）都不同。论文「局限性」必须写明，见方案 16.1 节。
- 菜谱→12 类映射靠关键词，真实数据上 `other` 只占 **0.5%** 但 `drink` 占 17.4%（含 tea/coffee 的菜被吸进去），粒度偏粗。
- `rating=0` 的弱隐式信号权重（0.3）是经验设定，需要用实验校准。
- 训练耗时两次测量有 20~40% 波动，论文中应多次测量取均值。
- 线框中的菜品名、营养值、模型指标均为**演示数据**，不是实测值。
- 桌面端线框底部有留白（画布统一 1500×1000），已用页脚收尾。









