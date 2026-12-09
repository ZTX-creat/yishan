# -*- coding: utf-8 -*-
"""一餐内的组合约束

推荐排序里有这个约束（方案 7.6），但**手动选餐也必须校验**，
否则会出现「红烧肉 + 香菇滑鸡」这种两荤一餐的情况。

早餐放宽：粥 + 面点很常见，主食允许 2 道。
"""

BASE_CAP = {"staple": 1, "meat": 1, "soup": 1, "porridge": 1,
            "egg": 1, "bean": 1, "dessert": 1}

CN = {"staple": "主食", "meat": "荤菜", "soup": "汤羹", "porridge": "粥类",
      "egg": "蛋类", "bean": "豆制品", "dessert": "点心", "vegetable": "素菜"}


def caps_for(meal_type: str) -> dict:
    caps = dict(BASE_CAP)
    if meal_type == "breakfast":
        caps["staple"] = 2          # 粥 / 馒头 / 面条 可以组合
    return caps


def check_combo(dishes, meal_type: str) -> list[str]:
    """返回违规说明；空列表表示通过"""
    caps = caps_for(meal_type)
    counts = {}
    for d in dishes:
        counts[d.category] = counts.get(d.category, 0) + 1
    out = []
    for cat, n in counts.items():
        cap = caps.get(cat)
        if cap is not None and n > cap:
            out.append("一餐最多 %d 道%s，当前选了 %d 道" % (cap, CN.get(cat, cat), n))
    return out
