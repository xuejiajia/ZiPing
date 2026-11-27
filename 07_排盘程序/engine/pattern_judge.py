# -*- coding: utf-8 -*-
"""格局成败救应：把《子平真诠评注》第 9 章的成、败、救应条目条件化。

只做“规则命中”粗判：看显性十神、透藏、旺衰与刑冲合会；位置轻重、会合变化、
岁运引动仍留给解释层。返回的 status 不是吉凶断语，也不合成唯一用神。
"""
from __future__ import annotations

from . import relations as rel

STEM_ORDER = "甲乙丙丁戊己庚辛壬癸"
COMBINE = {"甲己", "乙庚", "丙辛", "丁壬", "戊癸"}
GROUP_MAP = {
    "正官格": "正官格", "七杀格": "七杀格",
    "正财格": "财格", "偏财格": "财格",
    "正印格": "印格", "偏印格": "印格",
    "食神格": "食神格", "伤官格": "伤官格",
    "阳刃格": "阳刃格", "建禄格": "建禄月劫", "月劫格": "建禄月劫",
}
POS_INDEX = {"年": 0, "月": 1, "时": 3}


def _pair(a: str, b: str) -> str:
    return "".join(sorted((a, b), key=STEM_ORDER.index))


def _relations(derived: dict) -> list[dict]:
    if isinstance(derived.get("relations"), list):
        return derived["relations"]
    stems = [p["stem"]["name"] for p in derived.get("pillar_details", [])]
    branches = [p["branch"]["name"] for p in derived.get("pillar_details", [])]
    return rel.detect(stems, branches) if len(stems) == 4 == len(branches) else []


def _signals(derived: dict, strength: dict) -> dict:
    vis = strength.get("visible") or []
    hid = strength.get("hidden") or []
    total = strength.get("total") or 0
    vg = [v.get("ten_star") for v in vis]
    hg = [h.get("ten_star") for h in hid]
    allg = vg + hg

    def share(group: str) -> float:
        if not total:
            return 0.0
        value = (strength.get("support") or {}).get(group)
        if value is None:
            value = (strength.get("oppose") or {}).get(group, 0.0)
        return float(value) / total

    def has(*names: str) -> bool:
        return any(g in names for g in allg)

    def visible(*names: str) -> bool:
        return any(g in names for g in vg)

    def count_visible(*names: str) -> int:
        return sum(1 for g in vg if g in names)

    def combined(god: str) -> bool:
        targets = [v for v in vis if v.get("ten_star") == god]
        for target in targets:
            for other in vis:
                if other is target:
                    continue
                if _pair(target.get("stem", ""), other.get("stem", "")) in COMBINE:
                    return True
        return False

    cai_items = [v for v in vis if v.get("group") == "财"]
    yin_items = [v for v in vis if v.get("group") == "印"]
    guan_items = [v for v in vis if v.get("ten_star") == "正官"]
    cai_yin_adjacent = any(
        abs(POS_INDEX.get(a.get("position"), -9) - POS_INDEX.get(b.get("position"), -9)) == 1
        for a in cai_items for b in yin_items
    )
    cai_yin_separated = False
    for a in cai_items:
        for b in yin_items:
            lo = min(POS_INDEX.get(a.get("position"), -9), POS_INDEX.get(b.get("position"), -9))
            hi = max(POS_INDEX.get(a.get("position"), -9), POS_INDEX.get(b.get("position"), -9))
            if any(lo < POS_INDEX.get(g.get("position"), -9) < hi for g in guan_items):
                cai_yin_separated = True

    rels = _relations(derived)
    bad_rels = [
        r for r in rels
        if "月" in (r.get("positions") or [])
        and r.get("type") in ("六冲", "三刑", "六害", "六破")
    ]
    resolved_rels = [
        r for r in rels
        if "月" in (r.get("positions") or [])
        and r.get("type") in ("地支六合", "三合局", "三合半合", "三会局")
    ]
    month_bad = bool(bad_rels)
    # 只有解神与所解之冲刑落在同一字上，才算“会合以解”
    month_resolved = any(
        set(bad.get("members") or "") & set(res.get("members") or "")
        for bad in bad_rels for res in resolved_rels
    )

    cai_share, yin_share = share("财"), share("印")
    shishang_share, bijie_share = share("食伤"), share("比劫")
    guan_sha_share = share("官杀")

    pillars = derived.get("pillar_details") or [{}, {}, {}, {}]
    month_branch = (pillars[1].get("branch") or {}).get("name") if len(pillars) > 1 else ""
    day_element = derived.get("day_master", {}).get("element")
    signals = {
        "has_guan": has("正官"), "has_sha": has("七杀"),
        "has_zhengcai": has("正财"), "has_piancai": has("偏财"),
        "has_yin": has("正印", "偏印"), "has_pianyin": has("偏印"),
        "has_shi": has("食神"), "has_shang": has("伤官"),
        "has_bijie": has("比肩", "劫财"),
        "has_shishang": has("食神", "伤官"),
        "has_guan_sha": has("正官", "七杀"), "has_cai": has("正财", "偏财"),
        "no_guan": not has("正官"), "no_sha": not has("七杀"),
        "no_cai": not has("正财", "偏财"), "no_yin": not has("正印", "偏印"),
        "no_shishang": not has("食神", "伤官"),
        "no_bijie": not has("比肩", "劫财"),
        "no_guan_sha": not has("正官", "七杀"),
        "guan_visible": visible("正官"), "sha_visible": visible("七杀"),
        "cai_visible": visible("正财", "偏财"), "yin_visible": visible("正印", "偏印"),
        "shi_visible": visible("食神"), "shang_visible": visible("伤官"),
        "shishang_visible": visible("食神", "伤官"),
        "bijie_visible": visible("比肩", "劫财"),
        "no_shang": not has("伤官"),
        "no_shi": not has("食神"),
        "cai_hidden": any(g in ("正财", "偏财") for g in hg),
        "yin_hidden": any(g in ("正印", "偏印") for g in hg),
        "shi_hidden": any(g == "食神" for g in hg),
        "shang_hidden": any(g == "伤官" for g in hg),
        "sha_hidden": any(g == "七杀" for g in hg),
        "guan_hidden": any(g == "正官" for g in hg),
        "cai_visible_count": count_visible("正财", "偏财"),
        "strength_strong": strength.get("verdict") == "偏强",
        "strength_weak": strength.get("verdict") == "偏弱",
        "strength_mid": strength.get("verdict") == "接近中和",
        "strength_not_weak": strength.get("verdict") != "偏弱",
        "strength_not_strong": strength.get("verdict") != "偏强",
        "month_bad_relation": month_bad,
        "month_relation_resolved": month_resolved,
        "cai_yin_adjacent": cai_yin_adjacent,
        "cai_yin_not_adjacent": not cai_yin_adjacent,
        "cai_yin_separated_by_guan": cai_yin_separated,
        "day_element_metal": day_element == "金",
        "month_branch_winter": month_branch in ("亥", "子"),
        "gold_water": day_element == "金" and month_branch in ("亥", "子"),
        "cai_light": cai_share < 0.18,
        "cai_visible_light": count_visible("正财", "偏财") == 1 and cai_share < 0.25,
        "cai_heavy": cai_share >= 0.30,
        "bijie_heavy": bijie_share >= 0.30,
        "yin_light": yin_share < 0.15,
        "yin_heavy": yin_share >= 0.30,
        "shishang_light": shishang_share < 0.15,
        "shishang_heavy": shishang_share >= 0.28,
        "guan_sha_heavy": guan_sha_share >= 0.30,
        "guan_sha_mixed": has("正官") and has("七杀"),
        "guan_combined": combined("正官"), "sha_combined": combined("七杀"),
        "cai_combined": combined("正财") or combined("偏财"),
        "shi_combined": combined("食神"), "shang_combined": combined("伤官"),
        "yin_combined": combined("正印") or combined("偏印"),
        "cai_yin_both": has("正财", "偏财") and has("正印", "偏印"),
    }

    # 一层组合：只引用上面的原始信号
    signals.update({
        "guan_shang": signals["has_guan"] and signals["has_shang"],
        "cai_guan": signals["has_cai"] and signals["has_guan"],
        "cai_bijie": signals["has_cai"] and signals["has_bijie"],
        "cai_sha": signals["has_cai"] and signals["has_sha"],
        "cai_yin_guan": signals["cai_yin_both"] and signals["cai_yin_separated_by_guan"],
        "yin_cai": signals["has_yin"] and signals["has_cai"],
        "yin_sha": signals["has_yin"] and signals["has_sha"],
        "yin_guan": signals["has_yin"] and signals["has_guan"],
        "yin_shi": signals["has_yin"] and signals["has_shishang"],
        "shi_cai": signals["has_shi"] and signals["has_cai"],
        "shi_sha": signals["has_shi"] and signals["has_sha"],
        "shi_xiao": signals["has_shi"] and signals["has_pianyin"],
        "sha_shi": signals["has_sha"] and signals["has_shi"],
        "sha_yin": signals["has_sha"] and signals["has_yin"],
        "sha_cai": signals["has_sha"] and signals["has_cai"],
        "shang_cai": signals["has_shang"] and signals["has_cai"],
        "shang_yin": signals["has_shang"] and signals["has_yin"],
        "shang_sha_yin": signals["has_shang"] and signals["has_sha"] and signals["yin_visible"],
        "shang_sha_nocai": signals["has_shang"] and signals["has_sha"] and signals["no_cai"],
        "shang_guan": signals["has_shang"] and signals["has_guan"],
        "ren_guan_sha": signals["has_guan_sha"],
        "ren_guan_sha_shishang": signals["has_guan_sha"] and signals["has_shishang"],
        "ren_guan_sha_he": signals["has_guan_sha"] and (signals["guan_combined"] or signals["sha_combined"]),
        "lu_guan_cai_yin": signals["guan_visible"] and (signals["cai_visible"] or signals["yin_visible"]),
        "lu_cai_shishang": signals["cai_visible"] and signals["has_shishang"],
        "lu_sha_zhi": signals["sha_visible"] and signals["has_shishang"],
        "lu_wu_cai_guan_sha_yin": (signals["no_cai"] and signals["no_guan"]
                                   and signals["sha_visible"] and signals["yin_visible"]),
    })

    # 二层组合：引用上一层已写入的信号
    signals.update({
        "guan_shang_yin": signals["guan_shang"] and signals["yin_visible"],
        "cai_bijie_shishang": signals["cai_bijie"] and signals["shishang_visible"],
        "cai_sha_shi": signals["cai_sha"] and signals["shi_visible"],
        "shi_sha_yin": signals["shi_sha"] and signals["yin_visible"],
        "shi_sha_yin_cai": signals["shi_sha"] and signals["has_yin"] and signals["has_cai"],
        "shi_xiao_sha": signals["shi_xiao"] and signals["has_sha"],
        "shi_xiao_cai": signals["shi_xiao"] and signals["has_cai"],
        "shi_cai_sha": signals["shi_cai"] and signals["sha_visible"],
        "sha_shi_yin": signals["sha_shi"] and signals["has_yin"],
        "sha_shi_yin_cai": signals["sha_shi"] and signals["has_yin"] and signals["has_cai"],
        "sha_cai_wuzhi": signals["sha_cai"] and signals["no_shishang"],
        "sha_wuzhi": signals["has_sha"] and signals["no_shishang"] and signals["no_yin"],
        "sha_he_shi": signals["has_sha"] and signals["sha_combined"] and signals["has_shi"],
        "shang_yin_qing": signals["shang_yin"] and signals["shishang_light"] and signals["strength_strong"],
        "shang_guan_non_goldwater": signals["shang_guan"] and not signals["gold_water"],
        "shang_cai_sha": signals["shang_cai"] and signals["sha_visible"],
        "shang_cai_sha_he": signals["shang_cai"] and signals["sha_visible"] and signals["sha_combined"],
        "shang_yin_cai": signals["shang_yin"] and signals["has_cai"],
        "lu_guan_shang": signals["guan_visible"] and signals["shang_visible"],
        "lu_guan_he": signals["guan_visible"] and signals["guan_combined"],
        "lu_cai_sha": signals["cai_visible"] and signals["sha_visible"],
        "lu_guan_shang_he": signals["guan_visible"] and signals["shang_visible"] and signals["shang_combined"],
        "lu_cai_sha_he": signals["cai_visible"] and signals["sha_visible"] and signals["sha_combined"],
        "lu_guan_shang_yin": signals["guan_visible"] and signals["shang_visible"] and signals["yin_visible"],
        "lu_cai_sha_shi": signals["cai_visible"] and signals["sha_visible"] and signals["shi_visible"],
    })
    return signals


def _eval(cond, signals: dict) -> bool:
    if isinstance(cond, str):
        return bool(signals.get(cond))
    if "all" in cond:
        return all(_eval(c, signals) for c in cond["all"])
    if "any" in cond:
        return any(_eval(c, signals) for c in cond["any"])
    if "not" in cond:
        return not _eval(cond["not"], signals)
    return False


def judge(derived: dict, strength: dict, candidate: dict, rules: dict) -> dict:
    group = GROUP_MAP.get(candidate.get("ge"))
    if not group:
        return {"available": False, "status": "未判", "reason": "该格不在成败救应规则表内。"}
    pattern = next((p for p in rules.get("patterns", []) if p.get("ge") == group), None)
    if not pattern:
        return {"available": False, "status": "未判", "reason": f"规则表缺少「{group}」。"}

    signals = _signals(derived, strength)
    hits = {}
    for layer in ("cheng", "bai", "jiu"):
        hits[layer] = [
            {"id": r.get("id"), "label": r.get("label"), "text": r.get("text"),
             "check": r.get("check")}
            for r in pattern.get(layer, [])
            if _eval(r.get("when"), signals)
        ]

    cheng, bai, jiu = hits["cheng"], hits["bai"], hits["jiu"]
    if cheng and bai:
        status = "成中有败（见救应）" if jiu else "成中有败"
    elif cheng:
        status = "成格"
    elif bai and jiu:
        status = "败中有成"
    elif bai:
        status = "破格"
    elif jiu:
        status = "救应条件见，成格条件未全"
    else:
        status = "待核"

    citations = []
    for layer, items in (("cheng", cheng), ("bai", bai), ("jiu", jiu)):
        if items and pattern.get("citations", {}).get(layer):
            citations.append(pattern["citations"][layer])
    if cheng and bai and pattern.get("citations", {}).get("dai_ji"):
        citations.append(pattern["citations"]["dai_ji"])

    basis_parts = []
    if cheng:
        basis_parts.append("成：" + "、".join(i["label"] for i in cheng))
    if bai:
        basis_parts.append("败：" + "、".join(i["label"] for i in bai))
    if jiu:
        basis_parts.append("救：" + "、".join(i["label"] for i in jiu))
    basis = "；".join(basis_parts) if basis_parts else "成、败、救应条件均未命中。"

    return {
        "available": True,
        "group": group,
        "status": status,
        "basis": basis,
        "cheng_hits": cheng,
        "bai_hits": bai,
        "jiu_hits": jiu,
        "citations": citations,
        "confidence": "规则命中（粗判）",
        "notes": [
            "只按显性十神、透藏、旺衰与四柱刑冲合会命中规则；未计位置轻重、会合变化与岁运。",
            "status 是规则层判断，不是吉凶断语；成中有败、败中有成仍须看救应是否得力。",
        ],
    }
