-- =====================================================================
--  颐膳 YiShan · 智慧康养个性化膳食推荐系统
--  数据库 Schema v1.0（M0 交付物）
--  目标库：PostgreSQL 14+   字符集：UTF8
--  执行：psql -U postgres -d yishan -f schema.sql
--  说明：
--    1) 所有业务表带 created_at / updated_at；需要留痕的表带 deleted_at（软删）
--    2) 金额 numeric(10,2)；营养 numeric(10,2)/numeric(10,3)；时间一律 timestamptz
--    3) 硬约束（过敏/医嘱限制/质地）在应用层过滤，库层用 CHECK/UNIQUE 兜底
-- =====================================================================

-- ---------------------------------------------------------------------
-- 0. 枚举类型
-- ---------------------------------------------------------------------
DROP TYPE IF EXISTS meal_type CASCADE;
CREATE TYPE meal_type AS ENUM ('breakfast', 'lunch', 'dinner');

DROP TYPE IF EXISTS menu_status CASCADE;
CREATE TYPE menu_status AS ENUM ('draft', 'published', 'locked', 'archived');

DROP TYPE IF EXISTS order_status CASCADE;
CREATE TYPE order_status AS ENUM ('draft', 'submitted', 'locked', 'adjusted', 'cancelled');

DROP TYPE IF EXISTS interaction_type CASCADE;
CREATE TYPE interaction_type AS ENUM ('view', 'favorite', 'order', 'rate', 'swap_out', 'swap_in', 'cancel');

DROP TYPE IF EXISTS operator_source CASCADE;
CREATE TYPE operator_source AS ENUM ('self', 'nurse', 'llm', 'system');

DROP TYPE IF EXISTS restriction_source CASCADE;
CREATE TYPE restriction_source AS ENUM ('doctor_order', 'dietitian', 'nurse_assessed');

DROP TYPE IF EXISTS severity_level CASCADE;
CREATE TYPE severity_level AS ENUM ('must', 'should');

DROP TYPE IF EXISTS model_algorithm CASCADE;
CREATE TYPE model_algorithm AS ENUM ('pop', 'itemknn', 'als', 'bpr', 'ncf', 'hybrid');

DROP TYPE IF EXISTS model_status CASCADE;
CREATE TYPE model_status AS ENUM ('candidate', 'active', 'retired', 'failed');

DROP TYPE IF EXISTS job_status CASCADE;
CREATE TYPE job_status AS ENUM ('pending', 'running', 'success', 'failed');

DROP TYPE IF EXISTS allergen_level CASCADE;
CREATE TYPE allergen_level AS ENUM ('contains', 'may_contain');

-- ---------------------------------------------------------------------
-- 1. 账号与权限
-- ---------------------------------------------------------------------

-- 角色：elder 老年用户 / nurse 护理人员 / caterer 配餐人员 / admin 管理员
CREATE TABLE app_role (
    id              bigserial PRIMARY KEY,
    code            varchar(32)  NOT NULL UNIQUE,
    name            varchar(64)  NOT NULL,
    description     varchar(255),
    is_builtin      boolean      NOT NULL DEFAULT true,
    created_at      timestamptz  NOT NULL DEFAULT now(),
    updated_at      timestamptz  NOT NULL DEFAULT now()
);

-- 权限点：menu:publish / order:adjust / model:train / archive:write ...
CREATE TABLE permission (
    id              bigserial PRIMARY KEY,
    code            varchar(64)  NOT NULL UNIQUE,
    name            varchar(64)  NOT NULL,
    module          varchar(32)  NOT NULL,
    description     varchar(255)
);

CREATE TABLE role_permission (
    role_id         bigint NOT NULL REFERENCES app_role(id) ON DELETE CASCADE,
    permission_id   bigint NOT NULL REFERENCES permission(id) ON DELETE CASCADE,
    PRIMARY KEY (role_id, permission_id)
);

CREATE TABLE app_user (
    id              bigserial PRIMARY KEY,
    username        varchar(64)  NOT NULL UNIQUE,
    password_hash   varchar(255) NOT NULL,
    real_name       varchar(64)  NOT NULL,
    phone_enc       varchar(255),                    -- 加密存储
    avatar_url      varchar(512),
    is_active       boolean      NOT NULL DEFAULT true,
    last_login_at   timestamptz,
    created_at      timestamptz  NOT NULL DEFAULT now(),
    updated_at      timestamptz  NOT NULL DEFAULT now(),
    deleted_at      timestamptz
);

CREATE TABLE user_role (
    user_id         bigint NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
    role_id         bigint NOT NULL REFERENCES app_role(id) ON DELETE RESTRICT,
    PRIMARY KEY (user_id, role_id)
);

-- 老人档案主体（老人用户一人一条）
CREATE TABLE elderly_profile (
    id              bigserial PRIMARY KEY,
    user_id         bigint       NOT NULL UNIQUE REFERENCES app_user(id) ON DELETE CASCADE,
    bed_no          varchar(32),
    room_no         varchar(32),
    floor_no        smallint,
    birth_date      date,
    gender          char(1)      CHECK (gender IN ('M', 'F', 'U')),
    care_level      smallint     CHECK (care_level BETWEEN 1 AND 5),  -- 护理等级 1~5
    check_in_date   date,
    emergency_name  varchar(64),
    emergency_phone varchar(64),
    remark          text,
    created_at      timestamptz  NOT NULL DEFAULT now(),
    updated_at      timestamptz  NOT NULL DEFAULT now()
);
CREATE INDEX idx_elderly_floor ON elderly_profile(floor_no, room_no);

-- 护理人员-老人绑定：决定护理端可见范围（数据域隔离）
CREATE TABLE staff_elder_binding (
    id              bigserial PRIMARY KEY,
    staff_user_id   bigint      NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
    elder_user_id   bigint      NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
    bind_type       varchar(16) NOT NULL DEFAULT 'primary',   -- primary / backup
    is_active       boolean     NOT NULL DEFAULT true,
    created_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (staff_user_id, elder_user_id)
);
CREATE INDEX idx_binding_elder ON staff_elder_binding(elder_user_id) WHERE is_active;

-- ---------------------------------------------------------------------
-- 2. 饮食健康档案
-- ---------------------------------------------------------------------

-- 健康基础：身高体重、咀嚼吞咽、食欲、营养目标
CREATE TABLE health_profile (
    id                  bigserial PRIMARY KEY,
    elder_id            bigint      NOT NULL UNIQUE REFERENCES elderly_profile(id) ON DELETE CASCADE,
    height_cm           numeric(5,1),
    weight_kg           numeric(5,1),
    bmi                 numeric(5,2) GENERATED ALWAYS AS (
                            CASE WHEN height_cm > 0
                                 THEN round(weight_kg / ((height_cm / 100) ^ 2), 2) END) STORED,
    chewing_level       smallint    CHECK (chewing_level BETWEEN 1 AND 4),  -- 咀嚼能力 1差~4好
    swallow_risk        boolean     NOT NULL DEFAULT false,                 -- 吞咽障碍风险
    appetite_level      smallint    CHECK (appetite_level BETWEEN 1 AND 3),  -- 1差 2一般 3好
    target_energy_kcal  numeric(7,2),                                        -- 每日目标能量
    target_protein_g    numeric(7,2),
    target_sodium_mg    numeric(8,2),
    nutrition_note      text,
    updated_by          bigint REFERENCES app_user(id),
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now()
);

-- 疾病情况（一个老人可多种）
CREATE TABLE user_disease (
    id              bigserial PRIMARY KEY,
    elder_id        bigint      NOT NULL REFERENCES elderly_profile(id) ON DELETE CASCADE,
    disease_code    varchar(32) NOT NULL,       -- 对应 dict_item(dict_type='disease')
    disease_name    varchar(64) NOT NULL,
    diagnosed_at    date,
    severity        varchar(16),                -- mild / moderate / severe
    is_active       boolean     NOT NULL DEFAULT true,
    note            text,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_disease_elder ON user_disease(elder_id) WHERE is_active;

-- 过敏信息（硬约束）
CREATE TABLE user_allergen (
    id              bigserial PRIMARY KEY,
    elder_id        bigint          NOT NULL REFERENCES elderly_profile(id) ON DELETE CASCADE,
    allergen_code   varchar(32)     NOT NULL,   -- 对应 dict_item(dict_type='allergen')
    severity        severity_level  NOT NULL DEFAULT 'must',
    reaction        varchar(255),               -- 过敏反应描述
    confirmed_by    bigint REFERENCES app_user(id),
    is_active       boolean         NOT NULL DEFAULT true,
    created_at      timestamptz     NOT NULL DEFAULT now(),
    UNIQUE (elder_id, allergen_code)
);

-- 专业确认的饮食限制（全系统"宪法"：必须带来源、确认人、有效期）
CREATE TABLE user_restriction (
    id                bigserial PRIMARY KEY,
    elder_id          bigint             NOT NULL REFERENCES elderly_profile(id) ON DELETE CASCADE,
    restriction_code  varchar(32)        NOT NULL,   -- low_sodium / low_sugar / low_purine / diabetic / renal ...
    source            restriction_source NOT NULL,
    severity          severity_level     NOT NULL DEFAULT 'must',
    confirmed_by      bigint             NOT NULL REFERENCES app_user(id),
    confirmed_at      timestamptz        NOT NULL DEFAULT now(),
    expire_at         timestamptz,                   -- 到期自动失效并提醒复核
    note              text,                          -- 医嘱原文摘录
    is_active         boolean            NOT NULL DEFAULT true,
    created_at        timestamptz        NOT NULL DEFAULT now(),
    updated_at        timestamptz        NOT NULL DEFAULT now(),
    CHECK (expire_at IS NULL OR expire_at > confirmed_at)
);
CREATE INDEX idx_restriction_elder ON user_restriction(elder_id) WHERE is_active;

-- 口味偏好（软约束，参与打分）
CREATE TABLE taste_preference (
    id              bigserial PRIMARY KEY,
    elder_id        bigint       NOT NULL REFERENCES elderly_profile(id) ON DELETE CASCADE,
    taste_code      varchar(32)  NOT NULL,      -- 清淡/咸鲜/酸甜/软烂/香辣 ...
    weight          numeric(3,2) NOT NULL DEFAULT 1.00 CHECK (weight BETWEEN -1 AND 3),
    source          operator_source NOT NULL DEFAULT 'self',
    updated_at      timestamptz  NOT NULL DEFAULT now(),
    UNIQUE (elder_id, taste_code)
);

-- 不喜欢的食材（软约束，降权不排除）
CREATE TABLE disliked_ingredient (
    id              bigserial PRIMARY KEY,
    elder_id        bigint      NOT NULL REFERENCES elderly_profile(id) ON DELETE CASCADE,
    ingredient_id   bigint      NOT NULL,       -- FK 在 ingredient 建表后补
    reason          varchar(255),
    created_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (elder_id, ingredient_id)
);

-- ---------------------------------------------------------------------
-- 3. 食材 / 菜品 / 营养 / 过敏原
-- ---------------------------------------------------------------------

-- 食材与基础营养（每 100g）
CREATE TABLE ingredient (
    id              bigserial PRIMARY KEY,
    code            varchar(64) UNIQUE,
    name            varchar(64)  NOT NULL,
    category        varchar(32)  NOT NULL,      -- 谷薯/蔬菜/水果/畜肉/禽肉/水产/蛋/奶/豆/油脂/调味
    unit            varchar(16)  NOT NULL DEFAULT 'g',
    energy_kcal_100g    numeric(8,2),
    protein_g_100g      numeric(8,2),
    fat_g_100g          numeric(8,2),
    carb_g_100g         numeric(8,2),
    sugar_g_100g        numeric(8,2),
    sodium_mg_100g      numeric(9,2),
    potassium_mg_100g   numeric(9,2),
    calcium_mg_100g     numeric(9,2),
    fiber_g_100g        numeric(8,2),
    cholesterol_mg_100g numeric(8,2),
    purine_mg_100g      numeric(8,2),
    data_source     varchar(32)  DEFAULT 'food_composition_table',
    is_active       boolean      NOT NULL DEFAULT true,
    created_at      timestamptz  NOT NULL DEFAULT now(),
    updated_at      timestamptz  NOT NULL DEFAULT now()
);

ALTER TABLE disliked_ingredient
    ADD CONSTRAINT fk_dislike_ingredient FOREIGN KEY (ingredient_id)
    REFERENCES ingredient(id) ON DELETE CASCADE;

-- 菜品
CREATE TABLE dish (
    id              bigserial PRIMARY KEY,
    code            varchar(64) UNIQUE,
    name            varchar(64)  NOT NULL,
    category        varchar(32)  NOT NULL,      -- staple/meat/vegetable/soup/porridge/dessert/drink
    cuisine         varchar(32),                -- 菜系
    unit_price      numeric(10,2) NOT NULL DEFAULT 0 CHECK (unit_price >= 0),
    cost_price      numeric(10,2),
    image_url       varchar(512),
    description     text,
    is_vegetarian   boolean      NOT NULL DEFAULT false,
    is_halal        boolean      NOT NULL DEFAULT false,
    is_spicy        boolean      NOT NULL DEFAULT false,
    texture_level   smallint     CHECK (texture_level BETWEEN 3 AND 7),  -- IDDSI 3~7
    status          varchar(16)  NOT NULL DEFAULT 'active',              -- active / off_shelf
    created_at      timestamptz  NOT NULL DEFAULT now(),
    updated_at      timestamptz  NOT NULL DEFAULT now(),
    deleted_at      timestamptz
);
CREATE INDEX idx_dish_category ON dish(category) WHERE deleted_at IS NULL;

-- 菜品 BOM（配方）：用于食材需求汇总与营养反算
CREATE TABLE dish_ingredient (
    id              bigserial PRIMARY KEY,
    dish_id         bigint        NOT NULL REFERENCES dish(id) ON DELETE CASCADE,
    ingredient_id   bigint        NOT NULL REFERENCES ingredient(id) ON DELETE RESTRICT,
    amount_g        numeric(9,2)  NOT NULL CHECK (amount_g > 0),   -- 每份用量
    is_main         boolean       NOT NULL DEFAULT false,          -- 主料（用于"主料重复"判断）
    sort_no         smallint      NOT NULL DEFAULT 0,
    UNIQUE (dish_id, ingredient_id)
);

-- 每份营养（冗余缓存，供推荐与展示快速读取）
CREATE TABLE dish_nutrition (
    dish_id             bigint PRIMARY KEY REFERENCES dish(id) ON DELETE CASCADE,
    serving_size_g      numeric(8,2) NOT NULL DEFAULT 0,
    energy_kcal         numeric(8,2),
    protein_g           numeric(8,2),
    fat_g               numeric(8,2),
    carb_g              numeric(8,2),
    sugar_g             numeric(8,2),
    sodium_mg           numeric(9,2),
    potassium_mg        numeric(9,2),
    calcium_mg          numeric(9,2),
    fiber_g             numeric(8,2),
    cholesterol_mg      numeric(8,2),
    purine_mg           numeric(8,2),
    data_source         varchar(32) NOT NULL DEFAULT 'calc',  -- calc/recipe/db/estimated
    is_estimated        boolean     NOT NULL DEFAULT true,
    updated_at          timestamptz NOT NULL DEFAULT now()
);

-- 菜品过敏原（硬约束依据）
CREATE TABLE dish_allergen (
    dish_id         bigint          NOT NULL REFERENCES dish(id) ON DELETE CASCADE,
    allergen_code   varchar(32)     NOT NULL,
    level           allergen_level  NOT NULL DEFAULT 'contains',
    source          varchar(32)     NOT NULL DEFAULT 'manual',  -- manual/bom_infer
    PRIMARY KEY (dish_id, allergen_code)
);
CREATE INDEX idx_dish_allergen_code ON dish_allergen(allergen_code);

-- 菜品标签（口味/烹饪/适宜人群，内容推荐与规则共用）
CREATE TABLE dish_tag (
    dish_id         bigint       NOT NULL REFERENCES dish(id) ON DELETE CASCADE,
    tag_type        varchar(24)  NOT NULL,      -- taste / cooking / diet / texture
    tag_code        varchar(32)  NOT NULL,
    PRIMARY KEY (dish_id, tag_type, tag_code)
);
CREATE INDEX idx_dish_tag_lookup ON dish_tag(tag_type, tag_code);

-- ---------------------------------------------------------------------
-- 4. 菜单
-- ---------------------------------------------------------------------

CREATE TABLE menu (
    id              bigserial PRIMARY KEY,
    menu_date       date         NOT NULL,
    meal_type       meal_type    NOT NULL,
    status          menu_status  NOT NULL DEFAULT 'draft',
    deadline_at     timestamptz  NOT NULL,                  -- 选餐截止时间
    published_at    timestamptz,
    published_by    bigint REFERENCES app_user(id),
    locked_at       timestamptz,
    total_planned   integer,                                -- 计划份数（备餐参考）
    note            text,
    created_at      timestamptz  NOT NULL DEFAULT now(),
    updated_at      timestamptz  NOT NULL DEFAULT now(),
    UNIQUE (menu_date, meal_type)
);
CREATE INDEX idx_menu_date ON menu(menu_date, meal_type);

CREATE TABLE menu_item (
    id              bigserial PRIMARY KEY,
    menu_id         bigint      NOT NULL REFERENCES menu(id) ON DELETE CASCADE,
    dish_id         bigint      NOT NULL REFERENCES dish(id) ON DELETE RESTRICT,
    capacity        integer,                                -- 供应上限（NULL=不限）
    remain          integer,                                -- 剩余份数（选餐时扣减）
    sort_no         smallint    NOT NULL DEFAULT 0,
    is_recommended  boolean     NOT NULL DEFAULT false,      -- 人工置顶
    removed_at      timestamptz,                            -- 中途下架（已被选的需通知）
    UNIQUE (menu_id, dish_id),
    CHECK (capacity IS NULL OR remain IS NULL OR remain <= capacity)
);
CREATE INDEX idx_menuitem_menu ON menu_item(menu_id) WHERE removed_at IS NULL;

-- ---------------------------------------------------------------------
-- 5. 交互 / 订单 / 反馈
-- ---------------------------------------------------------------------

-- 统一交互表：协同过滤的燃料（type + weight 表达强度）
CREATE TABLE interaction (
    id              bigserial PRIMARY KEY,
    user_id         bigint           NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
    dish_id         bigint           NOT NULL REFERENCES dish(id) ON DELETE CASCADE,
    type            interaction_type NOT NULL,
    weight          numeric(6,3)     NOT NULL DEFAULT 1.000,
    source          operator_source  NOT NULL DEFAULT 'self',
    menu_date       date,                                  -- 上下文：本次交互对应的菜单日
    meal_type       meal_type,
    ts              timestamptz      NOT NULL DEFAULT now(),
    extra           jsonb
);
CREATE INDEX idx_interaction_user_ts ON interaction(user_id, ts DESC);
CREATE INDEX idx_interaction_dish ON interaction(dish_id);
CREATE INDEX idx_interaction_type ON interaction(type, ts DESC);

-- 一餐一单：幂等键 (user_id, menu_date, meal_type)
CREATE TABLE meal_order (
    id              bigserial PRIMARY KEY,
    elder_id        bigint        NOT NULL REFERENCES elderly_profile(id) ON DELETE CASCADE,
    menu_date       date          NOT NULL,
    meal_type       meal_type     NOT NULL,
    status          order_status  NOT NULL DEFAULT 'submitted',
    submitted_at    timestamptz,
    submitted_by    bigint REFERENCES app_user(id),
    source          operator_source NOT NULL DEFAULT 'self',
    locked_at       timestamptz,
    total_energy_kcal numeric(8,2),
    remark          text,
    created_at      timestamptz   NOT NULL DEFAULT now(),
    updated_at      timestamptz   NOT NULL DEFAULT now(),
    UNIQUE (elder_id, menu_date, meal_type)
);
CREATE INDEX idx_order_date_meal ON meal_order(menu_date, meal_type, status);

CREATE TABLE order_item (
    id              bigserial PRIMARY KEY,
    order_id        bigint      NOT NULL REFERENCES meal_order(id) ON DELETE CASCADE,
    dish_id         bigint      NOT NULL REFERENCES dish(id) ON DELETE RESTRICT,
    qty             smallint    NOT NULL DEFAULT 1 CHECK (qty > 0),
    is_replacement  boolean     NOT NULL DEFAULT false,     -- 是否为换菜后的结果
    replaced_dish_id bigint REFERENCES dish(id),
    snapshot_nutrition jsonb,                               -- 下单时营养快照（防菜品改动影响结算）
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_orderitem_order ON order_item(order_id);

-- 餐后反馈
CREATE TABLE dish_review (
    id              bigserial PRIMARY KEY,
    order_item_id   bigint       NOT NULL UNIQUE REFERENCES order_item(id) ON DELETE CASCADE,
    elder_id        bigint       NOT NULL REFERENCES elderly_profile(id) ON DELETE CASCADE,
    dish_id         bigint       NOT NULL REFERENCES dish(id) ON DELETE CASCADE,
    rating          smallint     NOT NULL CHECK (rating BETWEEN 1 AND 5),
    tags            text[],                                 -- 太咸/太硬/好吃/量少 ...
    comment         text,
    created_at      timestamptz  NOT NULL DEFAULT now()
);
CREATE INDEX idx_review_dish ON dish_review(dish_id, created_at DESC);

-- ---------------------------------------------------------------------
-- 6. 汇总（截止后生成）
-- ---------------------------------------------------------------------

CREATE TABLE daily_summary (
    id              bigserial PRIMARY KEY,
    menu_date       date         NOT NULL,
    meal_type       meal_type    NOT NULL,
    dish_id         bigint       NOT NULL REFERENCES dish(id),
    order_count     integer      NOT NULL DEFAULT 0,
    qty_total       integer      NOT NULL DEFAULT 0,
    unordered_cnt   integer      NOT NULL DEFAULT 0,        -- 当时未选餐人数
    is_extra        boolean      NOT NULL DEFAULT false,     -- 截止后调整产生的计划外增量
    generated_at    timestamptz  NOT NULL DEFAULT now(),
    UNIQUE (menu_date, meal_type, dish_id, is_extra)
);

CREATE TABLE ingredient_demand (
    id              bigserial PRIMARY KEY,
    menu_date       date         NOT NULL,
    meal_type       meal_type    NOT NULL,
    ingredient_id   bigint       NOT NULL REFERENCES ingredient(id),
    demand_g        numeric(12,2) NOT NULL DEFAULT 0,        -- 理论需求（BOM 展开）
    demand_with_loss_g numeric(12,2),                        -- 含损耗
    purchase_qty    numeric(12,2),                           -- 按采购单位取整后
    purchase_unit   varchar(16),
    generated_at    timestamptz  NOT NULL DEFAULT now(),
    UNIQUE (menu_date, meal_type, ingredient_id)
);

-- ---------------------------------------------------------------------
-- 7. 模型管理
-- ---------------------------------------------------------------------

CREATE TABLE model_version (
    id              bigserial PRIMARY KEY,
    name            varchar(64)     NOT NULL,
    algorithm       model_algorithm NOT NULL,
    hyper_params    jsonb           NOT NULL DEFAULT '{}'::jsonb,
    dataset         varchar(64)     NOT NULL,               -- foodcom / foodcom_mapped / sim
    split_strategy  varchar(64)     NOT NULL DEFAULT 'leave_one_out_time',
    artifact_path   varchar(512),                           -- npz / pt
    status          model_status    NOT NULL DEFAULT 'candidate',
    trained_at      timestamptz,
    activated_at    timestamptz,
    activated_by    bigint REFERENCES app_user(id),
    remark          text,
    created_at      timestamptz     NOT NULL DEFAULT now()
);
CREATE INDEX idx_model_status ON model_version(algorithm, status);

CREATE TABLE train_job (
    id              bigserial PRIMARY KEY,
    model_version_id bigint REFERENCES model_version(id) ON DELETE SET NULL,
    status          job_status  NOT NULL DEFAULT 'pending',
    started_at      timestamptz,
    finished_at     timestamptz,
    duration_sec    numeric(10,2),
    log_text        text,
    error_text      text,
    created_by      bigint REFERENCES app_user(id),
    created_at      timestamptz NOT NULL DEFAULT now()
);

-- 评测结果：同一实验下三模型各一行，便于横向对比
CREATE TABLE eval_result (
    id              bigserial PRIMARY KEY,
    model_version_id bigint     NOT NULL REFERENCES model_version(id) ON DELETE CASCADE,
    experiment_id   varchar(64) NOT NULL,                   -- 同一批次实验同 ID
    recall_at_10    numeric(6,4),
    ndcg_at_10      numeric(6,4),
    precision_at_10 numeric(6,4),
    coverage        numeric(6,4),
    train_sec       numeric(10,2),
    seed            smallint,
    extra_metrics   jsonb,
    created_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (model_version_id, experiment_id, seed)
);

-- ---------------------------------------------------------------------
-- 8. 平台 / 审计 / LLM
-- ---------------------------------------------------------------------

-- 审计：截止后调整、权限变更、模型上线必须留痕
CREATE TABLE audit_log (
    id              bigserial PRIMARY KEY,
    operator_id     bigint REFERENCES app_user(id),
    action          varchar(64)  NOT NULL,                  -- order.adjust / model.activate ...
    target_type     varchar(32)  NOT NULL,
    target_id       bigint,
    before_data     jsonb,
    after_data      jsonb,
    reason          text,                                   -- 截止后调整必填
    ip              varchar(64),
    created_at      timestamptz  NOT NULL DEFAULT now()
);
CREATE INDEX idx_audit_target ON audit_log(target_type, target_id, created_at DESC);
CREATE INDEX idx_audit_operator ON audit_log(operator_id, created_at DESC);

CREATE TABLE chat_session (
    id              bigserial PRIMARY KEY,
    user_id         bigint      NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
    title           varchar(128),
    context         jsonb,                                  -- 当日菜单日期等
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE chat_message (
    id              bigserial PRIMARY KEY,
    session_id      bigint      NOT NULL REFERENCES chat_session(id) ON DELETE CASCADE,
    role            varchar(16) NOT NULL,                   -- user / assistant / tool
    content         text,
    tool_name       varchar(64),
    tool_args       jsonb,
    tool_result     jsonb,
    latency_ms      integer,
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_chat_session ON chat_message(session_id, created_at);

-- 系统配置：推荐权重、行为权重、损耗率等，全部可调不重启
CREATE TABLE sys_config (
    id              bigserial PRIMARY KEY,
    config_key      varchar(64) NOT NULL UNIQUE,
    config_value    jsonb       NOT NULL,
    description     varchar(255),
    updated_by      bigint REFERENCES app_user(id),
    updated_at      timestamptz NOT NULL DEFAULT now()
);

-- 数据字典：过敏原/疾病/限制类型/口味/质地/菜品类别
CREATE TABLE dict_item (
    id              bigserial PRIMARY KEY,
    dict_type       varchar(32) NOT NULL,                   -- allergen / disease / restriction / taste / texture / dish_category
    code            varchar(32) NOT NULL,
    name            varchar(64) NOT NULL,
    sort_no         smallint    NOT NULL DEFAULT 0,
    extra           jsonb,
    is_active       boolean     NOT NULL DEFAULT true,
    UNIQUE (dict_type, code)
);

-- ---------------------------------------------------------------------
-- 9. 视图
-- ---------------------------------------------------------------------

-- 训练用交互宽表：把行为聚合成 (user, dish, weight)
CREATE OR REPLACE VIEW v_user_dish_signal AS
SELECT user_id,
       dish_id,
       SUM(weight)                                  AS raw_weight,
       COUNT(*)                                     AS times,
       MAX(ts)                                      AS last_ts,
       SUM(CASE WHEN type = 'order'  THEN 1 ELSE 0 END) AS order_times,
       SUM(CASE WHEN type = 'favorite' THEN 1 ELSE 0 END) AS fav_times
FROM interaction
GROUP BY user_id, dish_id;

-- 次日菜单可推荐视图（只含已发布、未下架、未售罄）
CREATE OR REPLACE VIEW v_available_menu_item AS
SELECT m.menu_date, m.meal_type, m.id AS menu_id, mi.dish_id,
       mi.capacity, mi.remain, mi.sort_no
FROM menu m
JOIN menu_item mi ON mi.menu_id = m.id
WHERE m.status IN ('published', 'locked')
  AND mi.removed_at IS NULL
  AND (mi.remain IS NULL OR mi.remain > 0);

-- ---------------------------------------------------------------------
-- 10. 基础字典种子
-- ---------------------------------------------------------------------

INSERT INTO app_role (code, name) VALUES
 ('elder', '老年用户'), ('nurse', '护理人员'), ('caterer', '配餐人员'), ('admin', '管理员')
ON CONFLICT (code) DO NOTHING;

INSERT INTO dict_item (dict_type, code, name, sort_no) VALUES
 -- 过敏原（8 大类 + 常见补充）
 ('allergen', 'gluten',    '含麸质谷物', 1),
 ('allergen', 'crustacean','甲壳类',     2),
 ('allergen', 'fish',      '鱼类',       3),
 ('allergen', 'egg',       '蛋类',       4),
 ('allergen', 'peanut',    '花生',       5),
 ('allergen', 'soybean',   '大豆',       6),
 ('allergen', 'milk',      '乳及乳制品', 7),
 ('allergen', 'nuts',      '坚果',       8),
 ('allergen', 'sesame',    '芝麻',       9),
 ('allergen', 'sulfite',   '亚硫酸盐',  10),
 -- 饮食限制
 ('restriction', 'low_sodium',      '低钠（限盐）',   1),
 ('restriction', 'low_sugar',       '低糖',           2),
 ('restriction', 'low_fat',         '低脂',           3),
 ('restriction', 'low_purine',      '低嘌呤（痛风）', 4),
 ('restriction', 'low_potassium',   '低钾（肾病）',   5),
 ('restriction', 'low_protein',     '低蛋白（肾病）', 6),
 ('restriction', 'high_protein',    '高蛋白',         7),
 ('restriction', 'diabetic',        '糖尿病饮食',     8),
 ('restriction', 'low_cholesterol', '低胆固醇',       9),
 ('restriction', 'soft_texture',    '软食',          10),
 ('restriction', 'liquid',          '流质/半流质',   11),
 -- 常见慢病
 ('disease', 'hypertension', '高血压',   1),
 ('disease', 'diabetes_t2',  '2 型糖尿病', 2),
 ('disease', 'hyperlipidemia','高脂血症', 3),
 ('disease', 'gout',         '痛风',     4),
 ('disease', 'ckd',          '慢性肾病', 5),
 ('disease', 'chd',          '冠心病',   6),
 ('disease', 'stroke',       '脑卒中',   7),
 ('disease', 'osteoporosis', '骨质疏松', 8),
 -- 口味
 ('taste', 'light',   '清淡', 1),
 ('taste', 'salty',   '咸鲜', 2),
 ('taste', 'sweet',   '甜',   3),
 ('taste', 'sour',    '酸',   4),
 ('taste', 'spicy',   '辣',   5),
 ('taste', 'soft',    '软烂', 6),
 -- 食物质地（IDDSI）
 ('texture', '4', '糊状（IDDSI 4）', 4),
 ('texture', '5', '细碎湿润（IDDSI 5）', 5),
 ('texture', '6', '软食（IDDSI 6）', 6),
 ('texture', '7', '常规（IDDSI 7）', 7),
 -- 菜品类别
 ('dish_category', 'staple',   '主食', 1),
 ('dish_category', 'meat',     '荤菜', 2),
 ('dish_category', 'vegetable','素菜', 3),
 ('dish_category', 'soup',     '汤羹', 4),
 ('dish_category', 'porridge', '粥类', 5),
 ('dish_category', 'dessert',  '点心', 6),
 ('dish_category', 'drink',    '饮品', 7)
ON CONFLICT (dict_type, code) DO NOTHING;

INSERT INTO sys_config (config_key, config_value, description) VALUES
 ('recall.n',              '20',   '召回候选数量'),
 ('rank.top_k',            '3',    '每餐展示推荐数'),
 ('weight.cf',             '0.55', '协同过滤权重（满交互后）'),
 ('weight.content',        '0.25', '内容相似权重'),
 ('weight.pop',            '0.10', '热度权重'),
 ('weight.nutrition',      '0.10', '营养达标权重'),
 ('coldstart.n0',          '8',    '冷启动过渡点（交互数）'),
 ('explore.epsilon',       '0.10', '探索流量比例'),
 ('interaction.w_view',    '0.5',  '浏览权重'),
 ('interaction.w_fav',     '2.0',  '收藏权重'),
 ('interaction.w_order',   '3.0',  '选餐权重'),
 ('interaction.w_rate5',   '2.5',  '五星权重'),
 ('interaction.w_neg',     '-3.0', '差评/退餐权重'),
 ('purchase.loss_rate',    '0.08', '食材损耗率'),
 ('decay.half_life_days',  '30',   '行为时间衰减半衰期'),
 ('meal.combo_rules',      '{"staple":1,"meat":1,"vegetable":1,"soup":1}', '一餐组合约束')
ON CONFLICT (config_key) DO NOTHING;
