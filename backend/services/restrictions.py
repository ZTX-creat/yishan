# -*- coding: utf-8 -*-
"""硬约束规则引擎

设计原则（见方案 8 节）：
  硬约束是「集合减法」，不是「扣分」。扣分在数学上总可能被更高的偏好分抵消。
  - must 级：直接排除（过敏原、医嘱限制、食物质地）
  - should 级：只降权，不排除（在推荐层处理）
"""
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import DictItem, Dish, UserAllergen, UserRestriction, Severity

# 每种限制对应的营养阈值（每份）。键 = dict_item(dict_type='restriction').code
NUTRIENT_LIMITS = {
    "low_sodium":    ("sodium_mg", 600.0, "钠"),
    "low_sugar":     ("sugar_g", 8.0, "糖"),
    "diabetic":      ("sugar_g", 12.0, "糖"),
    "low_fat":       ("fat_g", 18.0, "脂肪"),
    "low_purine":    ("purine_mg", 100.0, "嘌呤"),
    "low_potassium": ("potassium_mg", 500.0, "钾"),
    "low_protein":   ("protein_g", 15.0, "蛋白质"),
}

# 质地类限制 → 允许的最大 IDDSI 等级
TEXTURE_CAP = {"soft_texture": 6, "liquid": 5}

# 早餐 30% / 午餐 40% / 晚餐 30%
MEAL_ENERGY_RATIO = {"breakfast": 0.30, "lunch": 0.40, "dinner": 0.30}


@dataclass
class CompiledRestriction:
    elder_id: int
    allergen_codes: set[str] = field(default_factory=set)
    allergen_names: dict[str, str] = field(default_factory=dict)
    texture_cap: int | None = None
    limits: list[tuple[str, str, float, str]] = field(default_factory=list)  # (code, field, max, 中文名)
    must_codes: list[str] = field(default_factory=list)
    should_codes: list[str] = field(default_factory=list)
    names: dict[str, str] = field(default_factory=dict)

    def summary(self) -> dict:
        return {
            "elder_id": self.elder_id,
            "allergens": [{"code": c, "name": self.allergen_names.get(c, c)}
                          for c in sorted(self.allergen_codes)],
            "texture_cap": self.texture_cap,
            "limits": [{"code": c, "field": f, "max": m, "name": n}
                       for c, f, m, n in self.limits],
            "must": [{"code": c, "name": self.names.get(c, c)} for c in self.must_codes],
            "should": [{"code": c, "name": self.names.get(c, c)} for c in self.should_codes],
        }


def _dict_names(db: Session, dict_type: str) -> dict[str, str]:
    rows = db.scalars(select(DictItem).where(DictItem.dict_type == dict_type)).all()
    return {r.code: r.name for r in rows}


def compile_for(db: Session, elder_id: int) -> CompiledRestriction:
    """把档案编译成可复用的约束对象（每个请求编译一次，量很小）"""
    c = CompiledRestriction(elder_id=elder_id)
    c.allergen_names = _dict_names(db, "allergen")
    c.names = _dict_names(db, "restriction")

    for a in db.scalars(select(UserAllergen).where(
            UserAllergen.elder_id == elder_id, UserAllergen.is_active == True)).all():  # noqa: E712
        if a.severity == Severity.must:
            c.allergen_codes.add(a.allergen_code)

    for r in db.scalars(select(UserRestriction).where(
            UserRestriction.elder_id == elder_id, UserRestriction.is_active == True)).all():  # noqa: E712
        code = r.restriction_code
        if r.severity == Severity.must:
            c.must_codes.append(code)
            if code in TEXTURE_CAP:
                cap = TEXTURE_CAP[code]
                c.texture_cap = cap if c.texture_cap is None else min(c.texture_cap, cap)
            if code in NUTRIENT_LIMITS:
                fld, mx, cn = NUTRIENT_LIMITS[code]
                c.limits.append((code, fld, mx, cn))
        else:
            c.should_codes.append(code)
    return c


def check_dish(c: CompiledRestriction, dish: Dish) -> tuple[bool, list[str]]:
    """返回 (是否可选, 排除原因列表)。原因要能直接展示给护理员。"""
    reasons: list[str] = []

    # 1) 过敏原
    for da in dish.allergens:
        if da.allergen_code in c.allergen_codes:
            reasons.append("含%s（过敏禁忌）" % c.allergen_names.get(da.allergen_code, da.allergen_code))
    # 有过敏禁忌的老人，遇到「过敏原未核验」的菜必须排除：
    # 空列表既可能是「确认没有」也可能是「没录」，后者不能当安全。
    if c.allergen_codes and not getattr(dish, "allergen_checked", True):
        reasons.append("过敏原未标注，无法核验")

    # 2) 质地
    if c.texture_cap is not None:
        if dish.texture_level is None:
            reasons.append("未标注食物质地，无法核验")
        elif dish.texture_level > c.texture_cap:
            reasons.append("质地等级 %d 超过上限 %d" % (dish.texture_level, c.texture_cap))

    # 3) 营养阈值
    if c.limits:
        n = dish.nutrition
        if n is None:
            reasons.append("缺营养数据，无法核验饮食限制")
        else:
            for _code, fld, mx, cn in c.limits:
                val = getattr(n, fld, None)
                if val is None:
                    reasons.append("缺少%s数据" % cn)
                elif float(val) > mx:
                    reasons.append("%s %.0f 超过上限 %.0f" % (cn, float(val), mx))

    return (len(reasons) == 0, reasons)


def filter_menu(dish_list: list[Dish], c: CompiledRestriction):
    """返回 (可选列表, 被排除列表[{dish, reasons}])"""
    ok, excluded = [], []
    for d in dish_list:
        passed, reasons = check_dish(c, d)
        if passed:
            ok.append(d)
        else:
            excluded.append({"dish": d, "reasons": reasons})
    return ok, excluded


def meal_energy_target(total_kcal: float | None, meal: str) -> float | None:
    if not total_kcal:
        return None
    return float(total_kcal) * MEAL_ENERGY_RATIO.get(meal, 0.33)


def nutrition_fit(dish: Dish, c: CompiledRestriction, energy_target: float | None) -> float:
    """营养达标度 0~1：越接近当餐目标、越远离各种上限越好"""
    n = dish.nutrition
    if n is None:
        return 0.3
    score, parts = 0.0, 0

    if energy_target and n.energy_kcal:
        dev = abs(float(n.energy_kcal) - energy_target) / max(energy_target, 1.0)
        score += max(0.0, 1.0 - dev)
        parts += 1

    for _code, fld, mx, _cn in c.limits:
        val = getattr(n, fld, None)
        if val is not None:
            score += max(0.0, 1.0 - float(val) / mx)     # 越接近上限分越低
            parts += 1

    return score / parts if parts else 0.5

