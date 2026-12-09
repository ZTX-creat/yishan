# -*- coding: utf-8 -*-
"""统一的序列化输出（避免各路由各写一份）"""


def f2(v):
    return None if v is None else round(float(v), 2)


def nutrition_dict(n) -> dict | None:
    if n is None:
        return None
    return {
        "serving_size_g": f2(n.serving_size_g),
        "energy_kcal": f2(n.energy_kcal),
        "protein_g": f2(n.protein_g),
        "fat_g": f2(n.fat_g),
        "carb_g": f2(n.carb_g),
        "sugar_g": f2(n.sugar_g),
        "sodium_mg": f2(n.sodium_mg),
        "potassium_mg": f2(n.potassium_mg),
        "calcium_mg": f2(n.calcium_mg),
        "fiber_g": f2(n.fiber_g),
        "purine_mg": f2(n.purine_mg),
        "is_estimated": bool(n.is_estimated),
        "data_source": n.data_source,
    }


def dish_dict(d, with_nutrition: bool = True) -> dict:
    out = {
        "id": d.id,
        "name": d.name,
        "category": d.category,
        "texture_level": d.texture_level,
        "unit_price": f2(d.unit_price),
        "is_vegetarian": d.is_vegetarian,
        "is_halal": d.is_halal,
        "is_spicy": d.is_spicy,
        "status": d.status,
        "allergen_checked": bool(d.allergen_checked),
        "allergens": [{"code": a.allergen_code, "level": a.level} for a in d.allergens],
    }
    if with_nutrition:
        out["nutrition"] = nutrition_dict(d.nutrition)
    return out


def menu_item_dict(mi: dict) -> dict:
    return mi


def elder_brief(e) -> dict:
    u = e.user
    return {
        "id": e.id,
        "user_id": e.user_id,
        "name": u.real_name if u else "",
        "username": u.username if u else "",
        "bed_no": e.bed_no,
        "room_no": e.room_no,
        "floor_no": e.floor_no,
        "care_level": e.care_level,
        "gender": e.gender,
    }


def elder_detail(e) -> dict:
    out = elder_brief(e)
    h = e.health
    out["health"] = None if h is None else {
        "height_cm": f2(h.height_cm),
        "weight_kg": f2(h.weight_kg),
        "bmi": h.bmi,
        "chewing_level": h.chewing_level,
        "swallow_risk": h.swallow_risk,
        "appetite_level": h.appetite_level,
        "target_energy_kcal": f2(h.target_energy_kcal),
        "target_protein_g": f2(h.target_protein_g),
        "target_sodium_mg": f2(h.target_sodium_mg),
        "nutrition_note": h.nutrition_note,
    }
    out["diseases"] = [
        {"id": x.id, "code": x.disease_code, "name": x.disease_name,
         "diagnosed_at": x.diagnosed_at.isoformat() if x.diagnosed_at else None,
         "severity": x.severity, "note": x.note}
        for x in e.diseases if x.is_active
    ] if hasattr(e, "diseases") else []
    out["allergens"] = [
        {"id": a.id, "code": a.allergen_code, "severity": a.severity.value,
         "reaction": a.reaction, "is_active": a.is_active}
        for a in e.allergens if a.is_active
    ]
    out["restrictions"] = [
        {"id": r.id, "code": r.restriction_code, "source": r.source.value,
         "severity": r.severity.value,
         "confirmed_by": r.confirmed_by,
         "confirmed_at": r.confirmed_at.isoformat(timespec="seconds") if r.confirmed_at else None,
         "expire_at": r.expire_at.isoformat(timespec="seconds") if r.expire_at else None,
         "note": r.note}
        for r in e.restrictions if r.is_active
    ]
    return out


def menu_dict(m, include_items: bool = True) -> dict:
    out = {
        "id": m.id,
        "menu_date": m.menu_date.isoformat(),
        "meal_type": m.meal_type.value,
        "status": m.status.value,
        "deadline_at": m.deadline_at.isoformat(timespec="seconds") if m.deadline_at else None,
        "published_at": m.published_at.isoformat(timespec="seconds") if m.published_at else None,
        "locked_at": m.locked_at.isoformat(timespec="seconds") if m.locked_at else None,
        "item_count": len(m.items),
    }
    if include_items:
        out["items"] = [
            {
                "id": mi.id,
                "dish": dish_dict(mi.dish),
                "capacity": mi.capacity,
                "remain": mi.remain,
                "sort_no": mi.sort_no,
                "is_recommended": mi.is_recommended,
            }
            for mi in sorted(m.items, key=lambda x: (x.sort_no, x.id))
            if mi.removed_at is None
        ]
    return out


