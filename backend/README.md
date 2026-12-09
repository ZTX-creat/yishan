# 后端（FastAPI + SQLAlchemy + SQLite）

## 启动

```powershell
cd D:\dsh大肥鱼\yishan
D:\ppyy\python.exe -m uvicorn backend.main:app --reload --port 8000
```

- 文档：<http://127.0.0.1:8000/docs>
- 健康检查：<http://127.0.0.1:8000/health>
- 数据库文件：`yishan/var/yishan.db`（首次启动自动建表 + 灌种子数据）

> **必须用 `D:\ppyy\python.exe`**，DSH 内置的 3.12 环境没有 FastAPI（见方案 0.2 节）。

## 演示账号

| 账号 | 密码 | 角色 | 说明 |
|---|---|---|---|
| `admin` | `admin123` | 管理员 | |
| `nurse01` | `nurse123` | 护理人员 | 赵护理 |
| `cater01` | `cater123` | 配餐人员 | 陈配餐 |
| `zhang` | `123456` | 老年用户 | 张阿姨，3F-302，低钠 + 糖尿病饮食，鱼类过敏 |
| `wang` | `123456` | 老年用户 | 王伯伯，3F-305，软食，吞咽风险 |

## 接口

| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/health` | 公开 | 服务与库状态、各表行数 |
| POST | `/auth/login` | 公开 | 登录，返回 JWT |
| GET | `/auth/me` | 登录 | 当前用户 |
| GET | `/elders` | 护理/管理员 | 老人列表（含硬约束条数、过敏数） |
| GET | `/elders/{id}` | 本人/护理/管理员 | 档案详情（健康、过敏、饮食限制） |
| GET | `/elders/{id}/constraints` | 本人/护理/管理员 | **编译后的硬约束**（推荐与选餐共用） |
| PUT | `/elders/{id}/health` | 护理/管理员 | 更新身高体重、咀嚼吞咽、营养目标 |
| POST | `/elders/{id}/diseases` | 护理/管理员 | 新增疾病（校验数据字典） |
| POST | `/elders/{id}/diseases/{did}/disable` | 护理/管理员 | 停用疾病记录 |
| GET | `/elders/{id}/diseases/dict` | 登录 | 可选病种 |
| GET | `/dict/{type}` | 登录 | 数据字典（allergen / restriction / disease …） |
| POST | `/elders/{id}/allergens` | 护理/管理员 | 新增过敏 |
| DELETE | `/elders/{id}/allergens/{code}` | 护理/管理员 | 停用过敏 |
| POST | `/elders/{id}/restrictions` | 护理/管理员 | 新增专业确认的饮食限制（带来源、确认人、有效期） |
| POST | `/elders/{id}/restrictions/{rid}/disable` | 护理/管理员 | 停用限制（留痕） |
| GET | `/dishes` | 登录 | 菜品列表（按类别、质地、菜名筛选） |
| GET | `/dishes/{id}` | 登录 | 菜品详情（营养、过敏原） |
| GET | `/dishes/{id}/alternatives` | 本人/护理/管理员 | **营养相近的替代菜**（换菜） |
| GET | `/menus` | 登录 | 按日期区间查菜单 |
| GET | `/menus/tomorrow` | 登录 | 次日三餐（老人端首页） |
| POST | `/menus` | 配餐/管理员 | 新建草稿菜单 |
| POST | `/menus/{id}/items` | 配餐/管理员 | 加菜 |
| DELETE | `/menus/{id}/items/{item}` | 配餐/管理员 | 撤菜（软下架） |
| POST | `/menus/{id}/publish` | 配餐/管理员 | 发布（校验 6 个必需营养字段） |
| POST | `/menus/{id}/lock` | 配餐/管理员 | 截止锁定 |
| GET | `/menus/{id}/eligible` | 本人/护理/管理员 | 该老人能选哪些菜 + 被排除的菜及原因 |
| GET | `/recommend` | 本人/护理/管理员 | 推荐 Top-K + 结构化理由 |
| POST | `/orders/submit` | 老人本人 | 提交/修改选餐（幂等 + 二次校验） |
| GET | `/orders/mine` | 老人本人 | 我的三餐选餐 |
| GET | `/orders/elder/{id}` | 护理/管理员 | 查看某老人选餐 |
| DELETE | `/orders/{id}` | 老人本人 | 截止前取消 |

```bash
curl -X POST http://127.0.0.1:8000/auth/login \
     -H "Content-Type: application/json" \
     -d "{\"username\":\"admin\",\"password\":\"admin123\"}"
```

## 规则引擎（`services/restrictions.py`）

硬约束 = **集合减法**，不是扣分。扣分在数学上总可能被更高的偏好分抵消。

| 类型 | 判定 | 处理 |
|---|---|---|
| 过敏原 | `dish_allergen.allergen_code ∈ 用户过敏集` | 排除 |
| 食物质地 | `dish.texture_level > 用户上限`（软食 6 / 流质 5） | 排除 |
| 低钠 | 每份 `sodium_mg > 600` | 排除 |
| 糖尿病 / 低糖 | `sugar_g > 12 / 8` | 排除 |
| 低脂 / 低嘌呤 / 低钾 / 低蛋白 | 各自阈值 | 排除 |
| **营养数据缺失** | 任何一项必需字段为空 | **排除**（无法核验就不给吃） |

这条「无法核验就排除」看似激进，但它推动了上游的发布校验：菜单发布时强制要求 6 个营养字段齐全（能量/蛋白/脂肪/碳水/糖/钠），否则不许发布。**问题在配餐环节暴露，而不是在老人点餐时才发现"一道都不能吃"。**

## 推荐链路（M4）

```
候选（次日菜单，已发布未售罄）
  → 硬约束过滤（services/restrictions.py）
  → 融合打分（services/ranker.py）
      S = w_cf·CF + w_ct·内容 + w_pop·热度 + w_nut·营养 − 近 3 天重复惩罚
  → 一餐内组合重排（主食≤1、荤≤1、汤≤1、粥≤1、蛋≤1）
  → Top-K + 分量拆解 + 自然语言理由
```

**冷启动权重自适应**：`w_cf = 0.55 × n/(n+8)`，n 是该用户的历史交互数；让出的权重转移给内容相似。0 条历史 → CF 权重 0、内容权重 0.80。

### 协同过滤工件

| 项 | 说明 |
|---|---|
| 训练数据 | **机构自己的** interaction 表（用户 × 菜品），不是 Food.com |
| 训练脚本 | `python scripts/train_cf_service.py --epochs 80` |
| 产物 | `var/cf_bpr.npz`（17.8 KB：用户因子、菜品因子、ID 映射） |
| 加载 | 启动时 `services/cf.py` 读入；缺失或损坏自动降级为「内容+热度」，接口不报错 |
| 更新 | 重新训练后调 `reload_model()` 或重启服务 |

> ⚠️ **两套 ID 不能混用**：M3 的 Food.com 实验用的是 `recipe_id`，系统运行用的是 `dish.id`。
> Food.com 上训出的模型**不能**直接给老人推荐 —— 只能用来证明算法能力。
> 系统里的 CF 必须在机构数据上单独训练，这一点论文里必须写清楚。

### 演示数据

```bash
python scripts/gen_institution_data.py --elders 120 --days 21 --reset   # 24 道菜 / 120 老人 / 21 天选餐
python scripts/train_cf_service.py --epochs 80                          # 训练 CF 工件
python scripts/fill_future_menus.py --days 2                            # 补齐未来两天菜单
```

> `zhang` / `wang` 两个种子账号**故意不生成历史**，用于演示冷启动。


## 营养相似度换菜（M5）

`GET /dishes/{id}/alternatives?elder_id=&meal_type=&top_k=`

在「当餐可供应 + 通过硬约束」的范围内，找营养结构最接近的替代菜，并给出差异说明。

**实现与方案的一处偏离**：方案 9 节写的是「在当餐候选集内做 z-score」。实测发现问题——
候选集只有 8~12 道菜（同类常常只有 2 道），**2 个样本标准化必然一正一负**，
任何差异都被放大到 ±0.7，近似的菜也会算成距离 2.0、相似度 0.19。

改成用**全库营养分布**做标准化基准：

| 步骤 | 做法 |
|---|---|
| 单位 | 每份（全库 `serving_size_g` 一致，等价于按百克比较） |
| 标准化 | 全库均值/标准差；样本 <5 时用极差估尺度 |
| 距离 | 加权欧氏，权重 钠 .25 / 能量 .20 / 蛋白 .20 / 脂肪 .15 / 碳水 .10 / 糖 .10；缺数据的维度不计入并按权重和归一 |
| 相似度 | `1/(1+d)`，落在 (0,1] |
| 差异说明 | 「钠少 120mg」「蛋白质多 3.6g」，只保留超过 6% 且绝对值有意义的项 |

效果对比（白切鸡 → 香菇滑鸡）：

| 版本 | 距离 | 相似度 |
|---|---:|---:|
| 候选集内 z-score | 2.00 | 0.19 |
| **全库基准** | **0.41** | **0.71** |

前端：菜品详情页底部「营养相近的替代」列表，点「选它」直接带回选餐页并勾选。

## 过敏原的三种状态（M5 补）

空过敏原清单有两种完全不同的含义，早期版本分不清，这是个真实的安全漏洞：

| 状态 | `dish_allergen` | `allergen_checked` | 对「有过敏禁忌的老人」 |
|---|---|---|---|
| 已确认含某些过敏原 | 有记录 | true | 命中则排除 |
| **已确认不含**（清蒸南瓜） | 空 | **true** | **放行** |
| **没录过**（新菜未标注） | 空 | **false** | **排除**，理由「过敏原未标注，无法核验」 |

规则：**无法核验 ≠ 安全**。这与营养阈值缺失时排除的逻辑一致（见 `services/restrictions.py`）。

配套的两处约束：

- **菜单发布**：任何一道菜 `allergen_checked = false` 都会被拒绝发布，错误信息点名菜品。
- **前端**：菜品详情页分三态显示——「已核验：不含常见过敏原」绿色、「已确认含：xx」红色、「过敏原尚未核验，不能推荐给有过敏禁忌的老人」红色。

迁移：`backend/migrate.py` 在启动时检查列是否存在，缺则 `ALTER TABLE` 并回填（已录入的菜品视为已核验）。
验收脚本 `scripts/smoke_allergen.py`（11 项）。

## 管理端（M9）

| 接口 | 说明 |
|---|---|
| `GET /admin/metrics` | 两种负采样协议的模型对比（读 `results/*.json`，真实实验数据） |
| `GET /admin/status` | 系统规模 + 在线 CF 工件信息 |
| `GET /admin/audit` | 最近操作日志 |
| `GET /admin/users` | 账号列表（支持按姓名/角色筛选） |
| `GET /admin/roles` | 可选角色 |
| `PUT /admin/users/{id}/roles` | 调整角色 |
| `PUT /admin/users/{id}/active` | 启用 / 停用 |
| `POST /admin/users/{id}/password` | 重置密码 |

两条自我保护（否则会把自己锁在系统外）：

- 不能移除自己的 `admin` 角色
- 不能停用自己

全部写审计日志；密码只记「已重置」，不记明文。
## 代码结构

| 文件 | 作用 |
|---|---|
| `config.py` | 配置：库路径、JWT 密钥、token 有效期、截止时间 |
| `db.py` | 引擎与会话（SQLite 需 `check_same_thread=False`） |
| `models.py` | 18 张核心表的 ORM（与 `db/schema.sql` 逐字段对应） |
| `security.py` | 口令散列（PBKDF2）+ 手写 HS256 JWT（无 passlib/jose） |
| `deps.py` | `get_current_user`、`require_roles('nurse','admin')` |
| `services/restrictions.py` | **硬约束编译与菜品校验** |
| `services/access.py` | 数据域隔离（老人只看自己，配餐不看健康档案） |
| `services/serialize.py` | 统一输出格式 |
| `routers/auth.py` | 登录与当前用户 |
| `routers/elders.py` | 档案与硬约束维护 |
| `routers/dishes.py` | 菜品查询 |
| `routers/menus.py` | 菜单编排、发布校验、截止锁定、可选项 |
| `routers/recommend.py` | 规则过滤 + 热度/营养打分 + 理由 |
| `seed.py` | 角色、字典、配置、演示账号、示例菜品、明日三餐 |

## 与 PostgreSQL 版的关系

`db/schema.sql` 是 PostgreSQL 设计版（含原生枚举、jsonb、生成列），
`models.py` 是兼容 SQLite 的实现版（`native_enum=False`、`JSON`、BMI 在 Python 侧算）。
换库只改 `YISHAN_DATABASE_URL` 环境变量，ORM 不用动。

## 踩过的坑

1. **`OrderItem` 有两个外键指向 `dish`**（`dish_id` / `replaced_dish_id`），关系必须写 `foreign_keys="OrderItem.dish_id"`，否则启动时报 `AmbiguousForeignKeysError`。
2. **DSH 工具调用结束时子进程会被回收**：起服务、发请求、关服务必须写在同一条命令里，否则下一个命令连不上。
3. **PowerShell 控制台显示中文可能是乱码，但服务端字节是正确 UTF-8**（已验证 `\xe5\xa4\xa7` = 大）。要验证编码用 `scripts/smoke_api.py`（标准库 urllib）。




