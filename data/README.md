# data/ 数据目录说明

## 一、怎么下（三种方式，选一个）

目标文件只有两个：`RAW_recipes.csv`、`RAW_interactions.csv`。

### 方式 A：浏览器单独下载（推荐）

1. 打开数据集页：<https://www.kaggle.com/datasets/shuyangli94/food-com-recipes-and-user-interactions>
2. 注册 / 登录 Kaggle（邮箱即可；**下载数据集不强制手机验证**，那是打比赛才要）
3. 页面向下滚到 **Data Explorer** 区域：
   - 左侧是文件内容预览卡片，**卡片右上角有一个向下的箭头 ⬇**，点它下载当前预览的这个文件
   - 右侧是文件清单（8 个文件），点清单里的文件名可切换左侧预览，再点 ⬇ 下载
   - 依次对 `RAW_recipes.csv`、`RAW_interactions.csv` 各下载一次
   - ⚠️ 不要点页面顶部那个大按钮「Download」——整包 **892 MB、8 个文件**，大部分是 `PP_recipes.csv`（205 MB）之类你不需要的
4. 浏览器可能会把文件存成 `RAW_recipes (1).csv`，**改回原名**再放进本目录

### 方式 B：Kaggle 命令行（能装 kaggle 包的环境）

```bash
pip install kaggle
# 账号 → Settings → API → Create New Token，把 kaggle.json 放到 %USERPROFILE%\.kaggle\
kaggle datasets download -d shuyangli94/food-com-recipes-and-user-interactions -f RAW_recipes.csv
kaggle datasets download -d shuyangli94/food-com-recipes-and-user-interactions -f RAW_interactions.csv
```

`-f` 只下一个文件，比整包快得多。

### 方式 C：Kaggle 打不开时的备选

| 渠道 | 注意 |
|---|---|
| 学校 / 实验室网络，或让能访问的同学代下 | 只下两个文件，微信传也就 200 MB 左右 |
| 和鲸社区、阿里天池搜「Food.com」 | 有人搬运过，注意核对列名 |
| Hugging Face datasets 搜 `food-com` | 镜像版可能被重新处理过，列名要对得上 |
| EECS 398 课程镜像（Google Drive）| ⚠️ **是 2008 年之后的子集**，行数比 Kaggle 全量少，能用但论文要写明用的是子集 |

**换来源的唯一硬标准**：列名必须与下面「列结构」一致，否则导入脚本会直接报缺列。

## 二、下完先体检

```bash
python scripts/check_data.py
```

它会检查文件是否存在、行数、列名是否齐、评分分布、日期范围、有没有指向不存在菜谱的孤儿记录。看到 `[OK]` 再导入。

> 别用「数行数」的方式校验：`review` 字段里有换行符，CSV 行数 ≠ 数据行数。用脚本读。

## 三、两个必踩的坑

### 坑 1：`nutrition` 是「百分比日摄入量」，不是绝对克数

格式为 `[calories, fat_pdv, sugar_pdv, sodium_pdv, protein_pdv, saturated_fat_pdv, carbohydrates_pdv]`，除第一个是千卡，其余都是 **%DV**。

导入脚本按 FDA 每日参考值换算成绝对值（`scripts/import_foodcom.py` 里有对照表）：

| 指标 | 参考值 |
|---|---|
| 脂肪 | 78 g |
| 糖 | 50 g |
| 钠 | 2300 mg |
| 蛋白质 | 50 g |
| 饱和脂肪 | 20 g |
| 碳水 | 275 g |

换算后统一存「每份」，与 `dish_nutrition` 口径一致。**这一步就是方案第 9 节说的「统一计量单位」**，论文里可以拿它当例子。

### 坑 2：`rating = 0` 不是差评，是「没打分」

Food.com 有大量只写评论不打分的记录。处理方式：

| rating | 本项目处理 |
|---|---|
| 5 / 4 | 正样本，权重高 |
| 3 | 中性，不参与正样本 |
| 1 / 2 | 负样本（进 BPR/NCF 负样本池） |
| **0** | **弱隐式信号（浏览/评论过），权重 0.3，不做负样本** |

## 四、文件清单与预期规模

| 文件 | 行数 | 列数 | 大约大小 |
|---|---:|---:|---|
| `RAW_recipes.csv` | 231,637 | 12 | **294.52 MB**（Kaggle 实测） |
| `RAW_interactions.csv` | 1,132,367 | 5 | 以 Kaggle 页面 Files 列表显示为准 |

（大小以实际下载为准，行数是对得上的硬指标）

## 五、导入

```bash
python scripts/import_foodcom.py --data-dir data --out-dir data/processed
```

输出：5-core 过滤后的交互表、按时间 leave-one-out 切分的 split、菜谱→12 类菜品映射、`stats.json`。

**数据还没到也能先验证管道**：仓库自带同格式模拟数据生成器——

```bash
python scripts/make_mock_data.py --out-dir data/mock --users 2000 --recipes 600
python scripts/check_data.py --data-dir data/mock
python scripts/import_foodcom.py --data-dir data/mock --out-dir data/processed_mock
```

模拟数据字段与 Food.com 完全一致，用来跑通导入 → 切分 → 训练 → 评测全链路。**演示与论文中必须标注「模拟数据」。**

## 六、隐私与使用边界

- 该数据集是公开学术数据集，用户已匿名化为数字 ID，不含个人身份信息。
- 它是**美食社区网民**数据，不是养老机构老人数据：口味分布、评分动机（"想做这道菜"）、菜品体系（西式家常菜）都与本系统场景有差异。论文「局限性」章节必须写明，见方案 16.1 节。
- 不得声称用该数据训练出的模型可直接用于真实老人。

---

## 附：列结构（导入脚本按此校验）

**RAW_recipes.csv**

| 列 | 类型 | 说明 |
|---|---|---|
| `id` | int | 菜谱 ID |
| `name` | str | 菜名 |
| `minutes` | int | 制作时长 |
| `contributor_id` | int | 贡献者 |
| `submitted` | date | 提交日期 |
| `tags` | list-str | 如 `['60-minutes-or-less', 'desserts']` |
| `nutrition` | list-str | **7 个数的百分比日摄入量**，见坑 1 |
| `n_steps` | int | 步骤数 |
| `steps` | list-str | 步骤文本 |
| `description` | str | 描述 |
| `ingredients` | list-str | 食材列表 |
| `n_ingredients` | int | 食材数 |

**RAW_interactions.csv**

| 列 | 类型 | 说明 |
|---|---|---|
| `user_id` | int | 用户 ID |
| `recipe_id` | int | 菜谱 ID |
| `date` | date | 交互日期 |
| `rating` | int | 0~5，**0 表示只评论未打分** |
| `review` | str | 评论文本 |
