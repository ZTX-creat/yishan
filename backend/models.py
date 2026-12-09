# -*- coding: utf-8 -*-
"""颐膳数据模型（SQLAlchemy 2.0）
与 db/schema.sql（PostgreSQL 版）逐字段对应；为兼容 SQLite：
  - 枚举用 native_enum=False（存 varchar + CHECK）
  - jsonb → JSON
  - 生成列 bmi 改为 Python 侧计算
"""
import enum
from datetime import date, datetime

from sqlalchemy import (JSON, Boolean, CheckConstraint, Date, DateTime, ForeignKey,
                        Index, Integer, Numeric, SmallInteger, String, Text,
                        UniqueConstraint, func)
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


# ---------------------------------------------------------------- 枚举

class MealType(str, enum.Enum):
    breakfast = "breakfast"
    lunch = "lunch"
    dinner = "dinner"


class MenuStatus(str, enum.Enum):
    draft = "draft"
    published = "published"
    locked = "locked"
    archived = "archived"


class OrderStatus(str, enum.Enum):
    draft = "draft"
    submitted = "submitted"
    locked = "locked"
    adjusted = "adjusted"
    cancelled = "cancelled"


class InteractionType(str, enum.Enum):
    view = "view"
    favorite = "favorite"
    order = "order"
    rate = "rate"
    swap_out = "swap_out"
    swap_in = "swap_in"
    cancel = "cancel"


class SourceType(str, enum.Enum):
    self_ = "self"
    nurse = "nurse"
    llm = "llm"
    system = "system"


class RestrictionSource(str, enum.Enum):
    doctor_order = "doctor_order"
    dietitian = "dietitian"
    nurse_assessed = "nurse_assessed"


class Severity(str, enum.Enum):
    must = "must"
    should = "should"


def E(enum_cls, **kw):
    return SAEnum(enum_cls, native_enum=False, length=24, values_callable=lambda x: [e.value for e in x], **kw)


class Base(DeclarativeBase):
    pass


class TS:
    """created_at / updated_at

    用 Python 侧 datetime.now() 而不是 default=datetime.now：
    SQLite 的 CURRENT_TIMESTAMP 是 UTC，而项目里其他时间戳（申请时间、审核时间）
    都是 Python 的本地时间，混用会导致审计日志差 8 小时。
    """
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)


# ---------------------------------------------------------------- 账号权限

class Role(Base, TS):
    __tablename__ = "app_role"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(64))
    description: Mapped[str | None] = mapped_column(String(255))
    is_builtin: Mapped[bool] = mapped_column(Boolean, default=True)


class User(Base, TS):
    __tablename__ = "app_user"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    real_name: Mapped[str] = mapped_column(String(64))
    phone_enc: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime)

    roles: Mapped[list["Role"]] = relationship(secondary="user_role", lazy="selectin")
    elder: Mapped["ElderlyProfile | None"] = relationship(back_populates="user", uselist=False)


class UserRole(Base):
    __tablename__ = "user_role"
    user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id", ondelete="CASCADE"), primary_key=True)
    role_id: Mapped[int] = mapped_column(ForeignKey("app_role.id"), primary_key=True)


class ElderlyProfile(Base, TS):
    __tablename__ = "elderly_profile"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id", ondelete="CASCADE"), unique=True)
    bed_no: Mapped[str | None] = mapped_column(String(32))
    room_no: Mapped[str | None] = mapped_column(String(32))
    floor_no: Mapped[int | None] = mapped_column(SmallInteger)
    birth_date: Mapped[date | None] = mapped_column(Date)
    gender: Mapped[str | None] = mapped_column(String(1))
    care_level: Mapped[int | None] = mapped_column(SmallInteger)
    check_in_date: Mapped[date | None] = mapped_column(Date)
    remark: Mapped[str | None] = mapped_column(Text)

    user: Mapped[User] = relationship(back_populates="elder")
    health: Mapped["HealthProfile | None"] = relationship(back_populates="elder", uselist=False)
    restrictions: Mapped[list["UserRestriction"]] = relationship(back_populates="elder",
                                                                 lazy="selectin",
                                                                 primaryjoin="ElderlyProfile.id==UserRestriction.elder_id")
    allergens: Mapped[list["UserAllergen"]] = relationship(lazy="selectin")
    diseases: Mapped[list["UserDisease"]] = relationship(lazy="selectin")


class HealthProfile(Base, TS):
    __tablename__ = "health_profile"
    id: Mapped[int] = mapped_column(primary_key=True)
    elder_id: Mapped[int] = mapped_column(ForeignKey("elderly_profile.id", ondelete="CASCADE"), unique=True)
    height_cm: Mapped[float | None] = mapped_column(Numeric(5, 1))
    weight_kg: Mapped[float | None] = mapped_column(Numeric(5, 1))
    chewing_level: Mapped[int | None] = mapped_column(SmallInteger)
    swallow_risk: Mapped[bool] = mapped_column(Boolean, default=False)
    appetite_level: Mapped[int | None] = mapped_column(SmallInteger)
    target_energy_kcal: Mapped[float | None] = mapped_column(Numeric(7, 2))
    target_protein_g: Mapped[float | None] = mapped_column(Numeric(7, 2))
    target_sodium_mg: Mapped[float | None] = mapped_column(Numeric(8, 2))
    nutrition_note: Mapped[str | None] = mapped_column(Text)
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("app_user.id"))

    elder: Mapped[ElderlyProfile] = relationship(back_populates="health")

    @property
    def bmi(self) -> float | None:
        if self.height_cm and self.weight_kg:
            h = float(self.height_cm) / 100
            return round(float(self.weight_kg) / (h * h), 2)
        return None


class UserDisease(Base, TS):
    """疾病情况：一个老人可多种，停用用 is_active 软删"""
    __tablename__ = "user_disease"
    __table_args__ = (Index("ix_disease_elder", "elder_id", "is_active"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    elder_id: Mapped[int] = mapped_column(ForeignKey("elderly_profile.id", ondelete="CASCADE"))
    disease_code: Mapped[str] = mapped_column(String(32))
    disease_name: Mapped[str] = mapped_column(String(64))
    diagnosed_at: Mapped[date | None] = mapped_column(Date)
    severity: Mapped[str | None] = mapped_column(String(16))     # mild / moderate / severe
    note: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class UserAllergen(Base, TS):
    __tablename__ = "user_allergen"
    __table_args__ = (UniqueConstraint("elder_id", "allergen_code", name="uq_elder_allergen"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    elder_id: Mapped[int] = mapped_column(ForeignKey("elderly_profile.id", ondelete="CASCADE"), index=True)
    allergen_code: Mapped[str] = mapped_column(String(32))
    severity: Mapped[Severity] = mapped_column(E(Severity), default=Severity.must)
    reaction: Mapped[str | None] = mapped_column(String(255))
    confirmed_by: Mapped[int | None] = mapped_column(ForeignKey("app_user.id"))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class UserRestriction(Base, TS):
    """专业确认的饮食限制——全系统的硬约束来源"""
    __tablename__ = "user_restriction"
    __table_args__ = (
        Index("ix_restriction_elder", "elder_id", "is_active"),
        CheckConstraint("expire_at IS NULL OR expire_at > confirmed_at", name="ck_restriction_expire"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    elder_id: Mapped[int] = mapped_column(ForeignKey("elderly_profile.id", ondelete="CASCADE"))
    restriction_code: Mapped[str] = mapped_column(String(32))
    source: Mapped[RestrictionSource] = mapped_column(E(RestrictionSource))
    severity: Mapped[Severity] = mapped_column(E(Severity), default=Severity.must)
    confirmed_by: Mapped[int] = mapped_column(ForeignKey("app_user.id"))
    confirmed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    expire_at: Mapped[datetime | None] = mapped_column(DateTime)
    note: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    elder: Mapped[ElderlyProfile] = relationship(back_populates="restrictions")


# ---------------------------------------------------------------- 菜品

class Dish(Base, TS):
    __tablename__ = "dish"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str | None] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(64), index=True)
    category: Mapped[str] = mapped_column(String(32), index=True)
    cuisine: Mapped[str | None] = mapped_column(String(32))
    unit_price: Mapped[float] = mapped_column(Numeric(10, 2), default=0)
    cost_price: Mapped[float | None] = mapped_column(Numeric(10, 2))
    image_url: Mapped[str | None] = mapped_column(String(512))
    description: Mapped[str | None] = mapped_column(Text)
    is_vegetarian: Mapped[bool] = mapped_column(Boolean, default=False)
    is_halal: Mapped[bool] = mapped_column(Boolean, default=False)
    is_spicy: Mapped[bool] = mapped_column(Boolean, default=False)
    texture_level: Mapped[int | None] = mapped_column(SmallInteger)      # IDDSI 3~7
    status: Mapped[str] = mapped_column(String(16), default="active")
    # 过敏原是否已人工核验。False 表示「没录」，不等于「没有」——
    # 对过敏老人必须按「无法核验」排除，不能默认放行。
    allergen_checked: Mapped[bool] = mapped_column(Boolean, default=False)

    nutrition: Mapped["DishNutrition | None"] = relationship(back_populates="dish", uselist=False,
                                                            lazy="selectin")
    allergens: Mapped[list["DishAllergen"]] = relationship(lazy="selectin")


class DishNutrition(Base):
    """每份营养（1:1）"""
    __tablename__ = "dish_nutrition"
    dish_id: Mapped[int] = mapped_column(ForeignKey("dish.id", ondelete="CASCADE"), primary_key=True)
    serving_size_g: Mapped[float] = mapped_column(Numeric(8, 2), default=0)
    energy_kcal: Mapped[float | None] = mapped_column(Numeric(8, 2))
    protein_g: Mapped[float | None] = mapped_column(Numeric(8, 2))
    fat_g: Mapped[float | None] = mapped_column(Numeric(8, 2))
    carb_g: Mapped[float | None] = mapped_column(Numeric(8, 2))
    sugar_g: Mapped[float | None] = mapped_column(Numeric(8, 2))
    sodium_mg: Mapped[float | None] = mapped_column(Numeric(9, 2))
    potassium_mg: Mapped[float | None] = mapped_column(Numeric(9, 2))
    calcium_mg: Mapped[float | None] = mapped_column(Numeric(9, 2))
    fiber_g: Mapped[float | None] = mapped_column(Numeric(8, 2))
    cholesterol_mg: Mapped[float | None] = mapped_column(Numeric(8, 2))
    purine_mg: Mapped[float | None] = mapped_column(Numeric(8, 2))
    data_source: Mapped[str] = mapped_column(String(32), default="calc")
    is_estimated: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)

    dish: Mapped[Dish] = relationship(back_populates="nutrition")


class DishAllergen(Base):
    __tablename__ = "dish_allergen"
    dish_id: Mapped[int] = mapped_column(ForeignKey("dish.id", ondelete="CASCADE"), primary_key=True)
    allergen_code: Mapped[str] = mapped_column(String(32), primary_key=True, index=True)
    level: Mapped[str] = mapped_column(String(16), default="contains")
    source: Mapped[str] = mapped_column(String(32), default="manual")


class Ingredient(Base, TS):
    """食材库（每 100g 营养留空，本项目采购汇总只用到名称与单位）"""
    __tablename__ = "ingredient"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str | None] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(64), index=True)
    category: Mapped[str] = mapped_column(String(32))
    unit: Mapped[str] = mapped_column(String(16), default="kg")
    energy_kcal_100g: Mapped[float | None] = mapped_column(Numeric(8, 2))
    protein_g_100g: Mapped[float | None] = mapped_column(Numeric(8, 2))
    fat_g_100g: Mapped[float | None] = mapped_column(Numeric(8, 2))
    sodium_mg_100g: Mapped[float | None] = mapped_column(Numeric(9, 2))
    data_source: Mapped[str] = mapped_column(String(32), default="manual")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class DishIngredient(Base):
    """菜品 BOM：每份用多少克什么食材 —— 份数汇总就是靠它展开成采购量的"""
    __tablename__ = "dish_ingredient"
    __table_args__ = (UniqueConstraint("dish_id", "ingredient_id", name="uq_dish_ingredient"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    dish_id: Mapped[int] = mapped_column(ForeignKey("dish.id", ondelete="CASCADE"), index=True)
    ingredient_id: Mapped[int] = mapped_column(ForeignKey("ingredient.id"))
    amount_g: Mapped[float] = mapped_column(Numeric(9, 2))
    is_main: Mapped[bool] = mapped_column(Boolean, default=False)
    sort_no: Mapped[int] = mapped_column(SmallInteger, default=0)


# ---------------------------------------------------------------- 菜单与订单

class Menu(Base, TS):
    __tablename__ = "menu"
    __table_args__ = (UniqueConstraint("menu_date", "meal_type", name="uq_menu_date_meal"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    menu_date: Mapped[date] = mapped_column(Date, index=True)
    meal_type: Mapped[MealType] = mapped_column(E(MealType))
    status: Mapped[MenuStatus] = mapped_column(E(MenuStatus), default=MenuStatus.draft)
    deadline_at: Mapped[datetime] = mapped_column(DateTime)          # 选餐截止
    published_at: Mapped[datetime | None] = mapped_column(DateTime)
    published_by: Mapped[int | None] = mapped_column(ForeignKey("app_user.id"))
    locked_at: Mapped[datetime | None] = mapped_column(DateTime)
    note: Mapped[str | None] = mapped_column(Text)

    items: Mapped[list["MenuItem"]] = relationship(back_populates="menu", lazy="selectin")


class MenuItem(Base):
    __tablename__ = "menu_item"
    __table_args__ = (UniqueConstraint("menu_id", "dish_id", name="uq_menu_dish"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    menu_id: Mapped[int] = mapped_column(ForeignKey("menu.id", ondelete="CASCADE"), index=True)
    dish_id: Mapped[int] = mapped_column(ForeignKey("dish.id"))
    capacity: Mapped[int | None] = mapped_column(Integer)
    remain: Mapped[int | None] = mapped_column(Integer)
    sort_no: Mapped[int] = mapped_column(SmallInteger, default=0)
    is_recommended: Mapped[bool] = mapped_column(Boolean, default=False)
    removed_at: Mapped[datetime | None] = mapped_column(DateTime)

    menu: Mapped[Menu] = relationship(back_populates="items")
    dish: Mapped[Dish] = relationship(lazy="selectin")


class MealOrder(Base, TS):
    """一餐一单：幂等键 (elder_id, menu_date, meal_type)"""
    __tablename__ = "meal_order"
    __table_args__ = (UniqueConstraint("elder_id", "menu_date", "meal_type", name="uq_order_idem"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    elder_id: Mapped[int] = mapped_column(ForeignKey("elderly_profile.id", ondelete="CASCADE"), index=True)
    menu_date: Mapped[date] = mapped_column(Date, index=True)
    meal_type: Mapped[MealType] = mapped_column(E(MealType))
    status: Mapped[OrderStatus] = mapped_column(E(OrderStatus), default=OrderStatus.submitted)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime)
    submitted_by: Mapped[int | None] = mapped_column(ForeignKey("app_user.id"))
    source: Mapped[SourceType] = mapped_column(E(SourceType), default=SourceType.self_)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime)
    remark: Mapped[str | None] = mapped_column(Text)

    items: Mapped[list["OrderItem"]] = relationship(back_populates="order", lazy="selectin",
                                                    cascade="all, delete-orphan")


class OrderItem(Base):
    __tablename__ = "order_item"
    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("meal_order.id", ondelete="CASCADE"), index=True)
    dish_id: Mapped[int] = mapped_column(ForeignKey("dish.id"))
    qty: Mapped[int] = mapped_column(SmallInteger, default=1)
    is_replacement: Mapped[bool] = mapped_column(Boolean, default=False)
    replaced_dish_id: Mapped[int | None] = mapped_column(ForeignKey("dish.id"))
    snapshot_nutrition: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    order: Mapped[MealOrder] = relationship(back_populates="items")
    # 本表有两个外键指向 dish（dish_id / replaced_dish_id），必须显式指定
    dish: Mapped[Dish] = relationship(lazy="selectin", foreign_keys="OrderItem.dish_id")


class AdjustmentStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    cancelled = "cancelled"


class Adjustment(Base, TS):
    """截止后临时调整单：护理发起 → 配餐确认 → 留痕

    为什么单独建表而不是直接改 order：
      1. 必须先申请再执行，中间有「待确认」状态，不能一步到位
      2. 拒绝也要留记录，否则说不清「谁提过、为什么没批」
      3. 汇总要把「截止后新增的份数」单独标出来，采购才知道要不要加量
    """
    __tablename__ = "adjustment"
    __table_args__ = (Index("ix_adjust_elder_date", "elder_id", "menu_date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("meal_order.id", ondelete="CASCADE"), index=True)
    elder_id: Mapped[int] = mapped_column(ForeignKey("elderly_profile.id"))
    menu_date: Mapped[date] = mapped_column(Date, index=True)
    meal_type: Mapped[MealType] = mapped_column(E(MealType))
    status: Mapped[AdjustmentStatus] = mapped_column(E(AdjustmentStatus),
                                                     default=AdjustmentStatus.pending)

    reason_type: Mapped[str] = mapped_column(String(32))     # 新入院/病情变化/送医/家属要求/其他
    reason: Mapped[str] = mapped_column(Text)                 # 必填，不能空着改单
    requested_by: Mapped[int] = mapped_column(ForeignKey("app_user.id"))
    requested_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("app_user.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)
    review_note: Mapped[str | None] = mapped_column(Text)

    before_items: Mapped[list | None] = mapped_column(JSON)    # 申请前订单里的菜品
    after_items: Mapped[list | None] = mapped_column(JSON)     # 申请调整到的菜品


class Interaction(Base):
    """协同过滤的唯一燃料"""
    __tablename__ = "interaction"
    __table_args__ = (
        Index("ix_interaction_user_ts", "user_id", "ts"),
        Index("ix_interaction_dish", "dish_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id", ondelete="CASCADE"))
    dish_id: Mapped[int] = mapped_column(ForeignKey("dish.id", ondelete="CASCADE"))
    type: Mapped[InteractionType] = mapped_column(E(InteractionType))
    weight: Mapped[float] = mapped_column(Numeric(6, 3), default=1.0)
    source: Mapped[SourceType] = mapped_column(E(SourceType), default=SourceType.self_)
    menu_date: Mapped[date | None] = mapped_column(Date)
    meal_type: Mapped[MealType | None] = mapped_column(E(MealType))
    ts: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    extra: Mapped[dict | None] = mapped_column(JSON)


# ---------------------------------------------------------------- 平台

class SysConfig(Base):
    __tablename__ = "sys_config"
    id: Mapped[int] = mapped_column(primary_key=True)
    config_key: Mapped[str] = mapped_column(String(64), unique=True)
    config_value: Mapped[dict | list | str | int | float] = mapped_column(JSON)
    description: Mapped[str | None] = mapped_column(String(255))
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("app_user.id"))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)


class DictItem(Base):
    __tablename__ = "dict_item"
    __table_args__ = (UniqueConstraint("dict_type", "code", name="uq_dict_type_code"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    dict_type: Mapped[str] = mapped_column(String(32), index=True)
    code: Mapped[str] = mapped_column(String(32))
    name: Mapped[str] = mapped_column(String(64))
    sort_no: Mapped[int] = mapped_column(SmallInteger, default=0)
    extra: Mapped[dict | None] = mapped_column(JSON)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class AuditLog(Base):
    __tablename__ = "audit_log"
    __table_args__ = (Index("ix_audit_target", "target_type", "target_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    operator_id: Mapped[int | None] = mapped_column(ForeignKey("app_user.id"))
    action: Mapped[str] = mapped_column(String(64))
    target_type: Mapped[str] = mapped_column(String(32))
    target_id: Mapped[int | None] = mapped_column(Integer)
    before_data: Mapped[dict | None] = mapped_column(JSON)
    after_data: Mapped[dict | None] = mapped_column(JSON)
    reason: Mapped[str | None] = mapped_column(Text)
    ip: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)






