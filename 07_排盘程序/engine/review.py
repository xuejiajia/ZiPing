# -*- coding: utf-8 -*-
"""复核层（判断层第二期）：把「候选 → 结论」之间缺的中间量补成结构化素材。

五块，全部只作结构登记与候补排序，不下断语：
- kin：六亲星结构。三套口径并列、按性别定位、列透藏／占比／形法关系／宫位提示。
- preference：四套取用体系并列（格局、旺衰、调候、病药），标冲突，不合成唯一用神。
- medicine：药是否得力。原局透干或仅藏、是否被合被冲、岁运是否带来药。
- rescue：救应得力程度。对格局救应神（相神）按透藏／得令／受克／被合去分级候补。
- activation_review：复用判断层岁运引动，补「是否触及月令／日支／六亲星」并排复核优先级。

纪律：只读 result；不改四柱、不改格局 status、不合成唯一用神、不判六亲吉凶、
不判应期、不判吉凶、不改写大运干支。性别未指定时六亲块不猜（同大运顺逆口径）。
"""
from __future__ import annotations

import json
from pathlib import Path

from .derived import ten_star

ROOT = Path(__file__).resolve().parent.parent
KIN_PATH = ROOT / "data" / "六亲.json"
STEMS = "甲乙丙丁戊己庚辛壬癸"
TEN_GODS = ("比肩", "劫财", "食神", "伤官", "正财", "偏财",
            "正官", "七杀", "正印", "偏印")
GROUP_OF_GOD = {
    "比肩": "比劫", "劫财": "比劫",
    "食神": "食伤", "伤官": "食伤",
    "正财": "财", "偏财": "财",
    "正官": "官杀", "七杀": "官杀",
    "正印": "印", "偏印": "印",
}
GROUP_GODS = {
    "比劫": ["比肩", "劫财"],
    "食伤": ["食神", "伤官"],
    "财": ["正财", "偏财"],
    "官杀": ["正官", "七杀"],
    "印": ["正印", "偏印"],
}
GOD_ALIAS = {
    "印": ["正印", "偏印"],
    "食伤": ["食神", "伤官"],
    "比劫": ["比肩", "劫财"],
    "财": ["正财", "偏财"],
    "官杀": ["正官", "七杀"],
}
DISTURB = ("六冲", "三刑", "六害", "六破", "自刑")
MAX_SUIYUN = 10
MAX_ACTIVATION = 20

STEM_ELEMENT = {"甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土",
                "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水"}
SEASON_ELEMENT = {"寅": "木", "卯": "木", "巳": "火", "午": "火", "申": "金",
                  "酉": "金", "亥": "水", "子": "水", "辰": "土", "戌": "土",
                  "丑": "土", "未": "土"}
GENERATE = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
CONTROL = {"木": "土", "火": "金", "土": "水", "金": "木", "水": "火"}

# 救应神映射：格局成败救应条 id → 充当救应（相神）的十神。
# 据《子平真诠评注》第 9 章「何谓救应」与第 15 章「救应之神即相神」。
RESCUE_GOD_BY_RULE = {
    "guan_shang_yin": ["正印", "偏印"],
    "ren_guan_sha_shishang_yin": ["正印", "偏印"],
    "lu_guan_shang_yin": ["正印", "偏印"],
    "cai_jie_shi": ["食神", "伤官"],
    "cai_sha_shi": ["食神"], "sha_cai_shi": ["食神"],
    "sha_he_shi": ["食神"], "lu_cai_sha_shi": ["食神"],
    "cai_jie_guan": ["正官"], "yin_cai_guan": ["正官"],
    "yin_cai_jie": ["比肩", "劫财"], "shang_yin_cai_jie": ["比肩", "劫财"],
    "shi_xiao_cai": ["正财", "偏财"], "sha_shi_yin_cai": ["正财", "偏财"],
    "shang_guan_cai": ["正财", "偏财"],
    "shi_xiao_sha": ["七杀"],
}
# 合去型（合煞／合财／合伤为救）与会合解型：救应靠合／会合，非单一十神得力。
RESCUE_HE_RULES = {"guan_sha_he", "cai_sha_he", "yin_cai_he", "shi_cai_sha_he",
                   "shang_cai_sha_he", "lu_guan_shang_he", "lu_cai_sha_he"}
RESCUE_HUI_RULES = {"guan_chong_he"}
RESCUE_CITATIONS = [
    {"citation": "《子平真诠评注》·9、论用神成败救应·L1655",
     "chunk_id": "ziping_zhenquan_pingzhu#0236", "line_start": 1655, "line_end": 1655,
     "quote": "成中有败，必是带忌；败中有成，全凭救应。"},
    {"citation": "《子平真诠评注》·15、论相神紧要（徐注）·L2622",
     "chunk_id": "ziping_zhenquan_pingzhu#0393", "line_start": 2622, "line_end": 2622,
     "quote": "救应之神，即相神也。合去忌神者为相，制化忌神者亦为相。"},
    {"citation": "《子平真诠评注》·15、论相神紧要（徐注）·L2638",
     "chunk_id": "ziping_zhenquan_pingzhu#0397", "line_start": 2638, "line_end": 2638,
     "quote": "有忌而无救应之神，是为破格，或救应之神被伤，亦是破格，所谓相神有伤也。"
              "甲用酉官，透丁逢癸，癸为印，制伤护官，乃救应之神也，又透戊合癸，则救应被伤矣。"},
]

CONVENTION = (
    "本层只补判定所需的中间量与并列冲突，不改四柱、不改格局 status、不合成唯一用神；"
    "六亲块只给结构定位，不推断具体六亲吉凶；引动块只排复核优先级，不判应期、不判吉凶。"
)


def _load_kin() -> dict:
    try:
        return json.loads(KIN_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _gender(result: dict) -> tuple[str | None, str]:
    birth = ((result.get("input") or {}).get("birth") or {})
    luck = result.get("luck") or {}
    for value, source in ((luck.get("gender"), "luck.gender"),
                          (birth.get("gender"), "input.birth.gender")):
        if value in ("male", "female"):
            return value, source
    return None, "未指定"


def _stems_of(day: str, gods: list[str]) -> list[str]:
    return [s for s in STEMS if ten_star(day, s) in gods]


def _gods_of_groups(groups: list[str]) -> list[str]:
    return [g for group in groups for g in GROUP_GODS.get(group, [])]


def _visible_for(derived: dict, gods: list[str]) -> list[dict]:
    out = []
    for index, pillar in enumerate(derived.get("pillar_details") or []):
        if index == 2:
            continue
        stem = (pillar.get("stem") or {}).get("name", "")
        god = ten_star(derived["day_master"]["name"], stem) if stem else ""
        if god in gods:
            out.append({"position": pillar.get("position"), "stem": stem,
                        "ten_star": god})
    return out


def _hidden_for(derived: dict, gods: list[str]) -> list[dict]:
    out = []
    for pillar in derived.get("pillar_details") or []:
        branch = (pillar.get("branch") or {}).get("name", "")
        for item in (pillar.get("branch") or {}).get("hidden_stems") or []:
            if item.get("ten_star") in gods:
                out.append({"position": pillar.get("position"), "branch": branch,
                            "stem": item.get("name"), "role": item.get("role"),
                            "ten_star": item.get("ten_star")})
    return out


def _share(strength: dict, gods: list[str]) -> float:
    total = float(strength.get("total") or 0)
    if not total:
        return 0.0
    groups = {GROUP_OF_GOD[g] for g in gods if g in GROUP_OF_GOD}
    score = sum(float((strength.get("support") or {}).get(g, 0)) +
                float((strength.get("oppose") or {}).get(g, 0)) for g in groups)
    return round(score / total, 3)


def _form_relations(relations: list[dict], tokens: set[str]) -> list[dict]:
    if not tokens:
        return []
    return [{"type": r.get("type"), "positions": r.get("positions") or [],
             "members": r.get("members")}
            for r in relations
            if any(t in (r.get("members") or "") for t in tokens)]


def _kin(result: dict, reading: dict, kin_data: dict) -> dict:
    gender, gender_source = _gender(result)
    palace = kin_data.get("palace") or {}
    base = {
        "gender": gender or "未指定",
        "gender_source": gender_source,
        "palace": palace,
        "disputes": kin_data.get("disputes") or [],
        "convention": "六亲星配属三套口径并列，只给结构定位与占比；不判六亲吉凶，不择一为定论。",
    }
    if gender not in ("male", "female"):
        return {**base, "available": False,
                "reason": "性别未指定，六亲星定位无据，本层不猜（与大运顺逆口径一致）。",
                "variants": []}
    derived = result.get("derived") or {}
    day = (derived.get("day_master") or {}).get("name", "")
    relations = derived.get("relations") or []
    strength = reading.get("strength") or {}
    pillars = result.get("pillars") or {}
    day_branch = (pillars.get("日") or "  ")[1:]
    day_hidden = []
    for pillar in derived.get("pillar_details") or []:
        if pillar.get("position") == "日":
            day_hidden = [{"stem": h.get("name"), "role": h.get("role"),
                           "ten_star": h.get("ten_star")}
                          for h in (pillar.get("branch") or {}).get("hidden_stems") or []]
    day_relations = [{"type": r.get("type"), "positions": r.get("positions") or [],
                      "members": r.get("members")}
                     for r in relations if "日" in (r.get("positions") or [])]

    variants = []
    for variant in kin_data.get("variants") or []:
        roles = (variant.get("roles") or {}).get(gender) \
            or (variant.get("roles") or {}).get("any") or {}
        role_items = []
        for role, gods in roles.items():
            stems = _stems_of(day, list(gods))
            visible = _visible_for(derived, list(gods))
            hidden = _hidden_for(derived, list(gods))
            if visible and hidden:
                grade = "透干＋藏支"
            elif visible:
                grade = "仅透干"
            elif hidden:
                grade = "仅藏支"
            else:
                grade = "原局未见"
            role_items.append({
                "role": role,
                "gods": list(gods),
                "stems": stems,
                "visible": visible,
                "hidden": hidden,
                "share": _share(strength, list(gods)),
                "grade": grade,
                "relations": _form_relations(relations, set(stems)),
                "note": "结构定位，非吉凶判断；占比为十神权重粗判，未计刑冲合会、调候与岁运。",
            })
        variants.append({
            "id": variant.get("id"), "name": variant.get("name"),
            "citation": variant.get("citation"), "chunk_id": variant.get("chunk_id"),
            "line_start": variant.get("line_start"), "line_end": variant.get("line_end"),
            "quote": variant.get("quote"), "note": variant.get("note"),
            "roles": role_items,
        })
    return {**base, "available": True, "count": len(variants),
            "day_branch": day_branch, "day_hidden": day_hidden,
            "day_relations": day_relations,
            "palace_note": "日支为解释层所谓配偶宫；本层只登记藏干与形法关系，不提供古籍直证。",
            "variants": variants}


def _preference(result: dict, reading: dict) -> dict:
    derived = result.get("derived") or {}
    day = (derived.get("day_master") or {}).get("name", "")
    pattern = reading.get("pattern") or {}
    strength = reading.get("strength") or {}
    climate = reading.get("climate") or {}
    bingyao = reading.get("bingyao") or {}
    systems: list[dict] = []

    primary = (pattern.get("candidates") or [{}])[0]
    god = primary.get("month_god") or ""
    take_gods = [god] if god else []
    direction = "顺用" if god in ("正官", "正财", "偏财", "正印", "偏印", "食神") \
        else ("逆用" if god else "—")
    systems.append({
        "id": "pattern", "name": "子平格局·月令用神",
        "take_gods": take_gods, "take_stems": _stems_of(day, take_gods),
        "avoid_stems": [],
        "basis": f"{primary.get('ge') or '—'}（{primary.get('status') or '—'}）；"
                 f"用神＝月令格局用神，{direction}；引《子平真诠评注》论用神。",
    })

    verdict = strength.get("verdict") or "—"
    if verdict == "偏弱":
        take_groups, avoid_groups = ["比劫", "印"], ["官杀", "财", "食伤"]
        why = "身弱宜扶助（印、比劫）"
    elif verdict == "偏强":
        take_groups, avoid_groups = ["官杀", "财", "食伤"], ["比劫", "印"]
        why = "身强宜克泄耗（官杀、财、食伤）"
    else:
        take_groups, avoid_groups = [], []
        why = "粗判接近中和，本层不偏取"
    tg = _gods_of_groups(take_groups)
    ag = _gods_of_groups(avoid_groups)
    systems.append({
        "id": "strength", "name": "旺衰扶抑·日元平衡",
        "take_gods": tg, "take_stems": _stems_of(day, tg),
        "avoid_stems": _stems_of(day, ag),
        "basis": f"{verdict}（扶助占比 {strength.get('support_ratio', 0):.0%}）；{why}；"
                 "此处的「用神」是扶抑平衡用神，与月令格局用神同名异实。",
    })

    cli_take = list(climate.get("primary") or []) + list(climate.get("secondary") or [])
    cli_avoid = list(climate.get("avoid") or [])
    systems.append({
        "id": "climate", "name": "调候·寒暖燥湿",
        "take_gods": [ten_star(day, s) for s in cli_take if s],
        "take_stems": cli_take, "avoid_stems": cli_avoid,
        "basis": f"{climate.get('citation') or '调候条目缺失'}；"
                 "调候用干按寒暖燥湿取，不是日主扶抑用神。",
    })

    med_gods: list[str] = []
    for m in bingyao.get("medicines") or []:
        med_gods += GOD_ALIAS.get(m.get("god"), [])
    med_gods = list(dict.fromkeys(med_gods))
    systems.append({
        "id": "bingyao", "name": "病药·去病之药",
        "take_gods": med_gods, "take_stems": _stems_of(day, med_gods),
        "avoid_stems": [],
        "basis": (bingyao.get("disease") or {}).get("label") or
                 (bingyao.get("reason") or "病药不立"),
    })

    conflicts = []
    for i, a in enumerate(systems):
        for b in systems[i + 1:]:
            for left, right in ((a, b), (b, a)):
                hit = sorted(set(left.get("take_stems") or []) &
                             set(right.get("avoid_stems") or []))
                if hit:
                    conflicts.append({
                        "stems": hit, "take_by": left["name"],
                        "avoid_by": right["name"],
                        "detail": f"{left['name']}取 {'、'.join(hit)}，"
                                  f"{right['name']}把同字列为忌；两说并列，不合并。",
                    })
    return {
        "available": True,
        "no_unified_yongshen": True,
        "systems": systems,
        "conflict_count": len(conflicts),
        "conflicts": conflicts,
        "same_name_note": "沈孝瞻「用神」＝月令格局用神；徐乐吾一系「用神」＝日元扶抑平衡用神；"
                          "《穷通宝鉴》调候用干、张神峰病药之药又各是一套。四者同名异实，"
                          "程序不合成唯一答案，只并列并标冲突。",
        "convention": "各体系取用与忌干并列展示，交叉处标冲突；不得据此合成唯一用神或断吉凶。",
    }


def _medicine(result: dict, reading: dict) -> dict:
    bingyao = reading.get("bingyao") or {}
    if not bingyao.get("applicable"):
        return {"available": False,
                "reason": bingyao.get("reason") or "病药不立，须先辨从格成败再谈取用。",
                "convention": "病药不立不等于命局无病，须结合格局、调候、从化与岁运另判。"}
    derived = result.get("derived") or {}
    day = (derived.get("day_master") or {}).get("name", "")
    relations = derived.get("relations") or []
    luck_steps = (result.get("luck") or {}).get("steps") or []
    liunian_rows = (result.get("liunian") or {}).get("rows") or []
    out = []
    for m in bingyao.get("medicines") or []:
        gods = GOD_ALIAS.get(m.get("god"), [])
        stems = _stems_of(day, gods)
        branches = {h.get("branch") for h in m.get("hidden") or []}
        combined = [{"type": r.get("type"), "members": r.get("members"),
                     "positions": r.get("positions") or []}
                    for r in relations if r.get("type") == "天干五合"
                    and any(s in (r.get("members") or "") for s in stems)]
        disturbed = [{"type": r.get("type"), "members": r.get("members"),
                      "positions": r.get("positions") or []}
                     for r in relations if r.get("type") in DISTURB
                     and any(b in (r.get("members") or "") for b in branches if b)]
        suiyun = []
        for step in luck_steps:
            if any(s in (step.get("ganzhi") or "") for s in stems):
                suiyun.append({"level": "大运", "ganzhi": step.get("ganzhi"),
                               "ref": f"第{step.get('index')}步", "start": step.get("start_date")})
        for row in liunian_rows:
            if any(s in (row.get("ganzhi") or "") for s in stems):
                suiyun.append({"level": "流年", "ganzhi": row.get("ganzhi"),
                               "ref": str(row.get("year")), "start": row.get("start_date")})
        out.append({
            "god": m.get("god"), "label": m.get("label"),
            "direction": m.get("direction"), "rank": m.get("rank"),
            "condition": "首选（杀重喜印，以印化杀生身）" if m.get("rank") == 1
                         else "备选：仅在印星不足时取（取食伤制杀）",
            "stems": stems, "gods": gods,
            "status": m.get("status"), "present": bool(m.get("present")),
            "visible": m.get("visible") or [], "hidden": m.get("hidden") or [],
            "combined": combined, "disturbed": disturbed,
            "suiyun_brings": suiyun[:MAX_SUIYUN],
            "suiyun_total": len(suiyun),
            "basis": m.get("basis"),
            "note": "「药名对上」不等于「药已得力」；是否得力须看成败救应、位置轻重、"
                    "是否被合去、是否须待岁运，本层只登记位置关系，不判吉凶、不判应期。",
        })
    if any(x["status"] == "原局透" for x in out):
        overall = "原局有药（至少一味透干）"
    elif any(x["present"] for x in out):
        overall = "原局有药（仅藏支，未透干）"
    else:
        overall = "原局无药（须岁运）"
    return {
        "available": True, "overall": overall,
        "disease": bingyao.get("disease"), "items": out,
        "source_notes": bingyao.get("notes") or [],
        "convention": "药只列原局天干与藏干，未计岁运；标「须岁运」者原局无药。"
                      "病药成立须看成败救应，不能替代格局与调候；本层不合成唯一用神，"
                      "不判药已得力、不判吉凶、不判应期。",
    }


def _activation_review(result: dict, reading: dict, kin: dict) -> dict:
    activation = ((reading.get("judgement") or {}).get("activation") or {})
    if not activation.get("available", True) and not activation.get("items"):
        return {"available": False, "reason": "判断层岁运引动不可用。", "items": []}
    pillars = result.get("pillars") or {}
    day_branch = (pillars.get("日") or "  ")[1:]
    kin_stems: set[str] = set()
    for variant in kin.get("variants") or []:
        for role in variant.get("roles") or []:
            kin_stems.update(role.get("stems") or [])
    items = []
    for it in activation.get("items") or []:
        positions = it.get("positions") or []
        members = it.get("members") or ""
        touches_month = "月" in positions
        touches_day = "日" in positions or (day_branch and day_branch in members)
        touches_kin = any(s in members for s in kin_stems)
        relation = it.get("relation") or ""
        if touches_month and relation in DISTURB:
            priority, why = 1, "冲刑月令提纲，须先核格局成破"
        elif touches_day:
            priority, why = 2, "触及日支／配偶宫，须核宫位与六亲星结构"
        elif touches_kin:
            priority, why = 3, "触及六亲星天干，须核所采口径"
        elif touches_month:
            priority, why = 4, "会合或合及月令，须核是否改格"
        else:
            priority, why = 5, "一般形法关系，仅作背景登记"
        items.append({
            "level": it.get("level"), "ganzhi": it.get("ganzhi"),
            "ref": it.get("ref"), "relation": relation,
            "positions": positions, "members": members,
            "effect": it.get("effect"), "pattern": it.get("pattern"),
            "touches_month": touches_month, "touches_day": touches_day,
            "touches_kin": touches_kin,
            "priority": priority, "priority_reason": why,
            "grade": "复核优先级（非应期、非吉凶断语）",
        })
    items.sort(key=lambda x: (x["priority"], str(x.get("level") or ""),
                              str((x.get("ref") or {}).get("year") or
                                  (x.get("ref") or {}).get("step") or "")))
    return {
        "available": True, "total": activation.get("count") or len(items),
        "shown": min(len(items), MAX_ACTIVATION),
        "day_branch": day_branch,
        "priority_legend": ["1＝冲刑月令提纲", "2＝触及日支／配偶宫",
                            "3＝触及六亲星天干", "4＝会合或合及月令", "5＝一般形法关系"],
        "items": items[:MAX_ACTIVATION],
        "not_timing": True,
        "convention": "只按是否触及月令、日支、六亲星排复核先后；不判应期、不判吉凶、"
                      "不论成化，也不改写格局 status。",
    }


def _rescue(result: dict, reading: dict) -> dict:
    """救应得力程度：对格局救应神（相神）按透藏／得令／受克／被合去分级。

    据《子平真诠评注》第 9 章成败救应、第 15 章「救应之神即相神」「救应之神被伤亦是破格」。
    只作候补分级，不改格局 status，不判吉凶。
    """
    pattern = reading.get("pattern") or {}
    candidates = pattern.get("candidates") or []
    primary = candidates[0] if candidates else {}
    judge = primary.get("judgement") or {}
    derived = result.get("derived") or {}
    day = (derived.get("day_master") or {}).get("name", "")
    pillars = result.get("pillars") or {}
    month_branch = (pillars.get("月") or "  ")[1:]
    month_element = SEASON_ELEMENT.get(month_branch, "")
    relations = derived.get("relations") or []
    vis_stems = [(p.get("stem") or {}).get("name", "")
                 for i, p in enumerate(derived.get("pillar_details") or []) if i != 2]
    vis_stems = [s for s in vis_stems if s]
    combine_pairs = [r.get("members") or "" for r in relations
                     if r.get("type") == "天干五合"]

    def combined_away(stem: str) -> bool:
        return any(stem in pair for pair in combine_pairs)

    def controller_visible(element: str) -> list[str]:
        ctrl = next((k for k, v in CONTROL.items() if v == element), "")
        return [s for s in vis_stems if STEM_ELEMENT.get(s) == ctrl]

    jiu_hits = judge.get("jiu_hits") or []
    items = []
    for hit in jiu_hits:
        rid = hit.get("id")
        label = hit.get("label")
        if rid in RESCUE_HE_RULES:
            items.append({
                "rule": rid, "label": label, "kind": "合去忌神",
                "gods": [], "grade": "合去忌神候补",
                "reason": "以合去忌神为救应（相神）；须核合神是否有力、被合者是否去尽，"
                          "合而不化则忌神未必尽去。",
                "citations": RESCUE_CITATIONS,
            })
            continue
        if rid in RESCUE_HUI_RULES:
            items.append({
                "rule": rid, "label": label, "kind": "会合解冲",
                "gods": [], "grade": "会合解冲候补",
                "reason": "以会合解月令冲刑为救应；须核解神与所解之冲刑落在同一字，"
                          "解神受冲则救应被伤。",
                "citations": RESCUE_CITATIONS,
            })
            continue
        gods = RESCUE_GOD_BY_RULE.get(rid)
        if not gods:
            continue
        visible = _visible_for(derived, gods)
        hidden = _hidden_for(derived, gods)
        vstems = [v.get("stem") for v in visible if v.get("stem")]
        elements = {STEM_ELEMENT.get(s) for s in vstems} or \
                   {STEM_ELEMENT.get(h.get("stem")) for h in hidden}
        elements.discard(None)
        de_ling = any(e == month_element for e in elements)
        de_sheng = any(GENERATE.get(month_element) == e for e in elements)
        he_away = [s for s in vstems if combined_away(s)]
        ke_visible = []
        for e in elements:
            ke_visible += controller_visible(e)
        ke_visible = sorted(set(ke_visible))
        if not visible and not hidden:
            grade = "原局无此救应（须岁运）"
            reason = "救应神原局透藏皆未见，须待岁运带来；原局无救应则败难解。"
        elif he_away:
            grade = "救应被伤（合去，不得力候补）"
            reason = f"救应神 {'、'.join(he_away)} 透而被天干五合合去；" \
                     "「又透戊合癸，则救应被伤矣」，相神被合则救应无力。"
        elif ke_visible:
            grade = "救应被伤（受克，不得力候补）"
            reason = f"克救应神之干 {'、'.join(ke_visible)} 透出；相神有伤，救应受制。"
        elif visible and de_ling:
            grade = "得力候补（透干得令）"
            reason = "救应神透干且得月令本气，相神有力，救应可得力（仍须核位置与岁运）。"
        elif visible and de_sheng:
            grade = "半得力候补（透干得生）"
            reason = "救应神透干，月令生之（相），有力但不及得令。"
        elif visible:
            grade = "半得力候补（透干失令）"
            reason = "救应神透干但失令，力减；须看是否通根与岁运扶助。"
        else:
            grade = "半得力候补（仅藏支）"
            reason = "救应神仅藏支未透干，力弱；须待岁运引出或透干方得力。"
        items.append({
            "rule": rid, "label": label, "kind": "制化忌神",
            "gods": gods, "visible": visible, "hidden": hidden,
            "share": _share(reading.get("strength") or {}, gods),
            "de_ling": de_ling, "de_sheng": de_sheng,
            "combined_away": he_away, "controlled_by": ke_visible,
            "grade": grade, "reason": reason,
            "citations": RESCUE_CITATIONS,
        })

    grades = [it["grade"] for it in items]
    if any(g.startswith("得力候补") for g in grades):
        overall = "有得力救应候补"
    elif any(g.startswith("半得力") for g in grades) or any(
            g in ("合去忌神候补", "会合解冲候补") for g in grades):
        overall = "救应半得力／合会候补"
    elif any(g.startswith("救应被伤") for g in grades):
        overall = "救应被伤候补（败难解）"
    elif any(g.startswith("原局无") for g in grades):
        overall = "原局无救应（须岁运）"
    elif judge.get("status") in ("成格",):
        overall = "成格无败，无需救应"
    else:
        overall = "未命中救应条（须人工核成败）"
    return {
        "available": True,
        "pattern": primary.get("ge") or "—",
        "pattern_status": judge.get("status") or "—",
        "count": len(items),
        "overall": overall,
        "items": items,
        "citations": RESCUE_CITATIONS,
        "not_final": True,
        "convention": "救应得力程度按透藏／得令／受克／被合去粗判，标候补；"
                      "「救应之神被伤亦是破格」，但是否真破仍须结合位置轻重、会合变化与岁运人工裁定，"
                      "本层不改格局 status、不判吉凶。",
    }


def build(result: dict) -> dict:
    """入口：只读 result，产出复核层四块素材。"""
    reading = (result.get("derived") or {}).get("reading") or {}
    if not reading.get("available"):
        return {"available": False, "reason": "派生规则数据不可用，复核层未运行。",
                "convention": CONVENTION}
    kin_data = _load_kin()
    kin = _kin(result, reading, kin_data)
    return {
        "available": True,
        "version": "0.2.0",
        "kin": kin,
        "preference": _preference(result, reading),
        "medicine": _medicine(result, reading),
        "rescue": _rescue(result, reading),
        "activation_review": _activation_review(result, reading, kin),
        "boundary": {
            "no_unique_yongshen": True,
            "no_kin_fortune_verdict": True,
            "no_timing_verdict": True,
            "no_fortune_verdict": True,
            "no_pattern_status_change": True,
            "note": "本层补的是判定所需的中间量；吉凶、应期与具体六亲结论仍须人工／解释层复核，"
                    "程序不代下断语。",
        },
        "sources": {"kin": kin_data.get("source")},
        "citations": [
            {"citation": v.get("citation"), "chunk_id": v.get("chunk_id"),
             "line_start": v.get("line_start"), "line_end": v.get("line_end"),
             "quote": v.get("quote")}
            for v in kin_data.get("variants") or []
        ] + [
            {"citation": d.get("citation"), "chunk_id": d.get("chunk_id"),
             "line_start": d.get("line_start"), "line_end": d.get("line_end"),
             "quote": d.get("detail")}
            for d in kin_data.get("disputes") or []
        ],
        "notes": [
            "六亲星配属三套口径并列，不择一为定论；只给结构定位，不推断六亲吉凶。",
            "四套取用体系同名异实，程序不合成唯一用神；冲突逐条列出。",
            "药只登记原局透藏、被合被冲与岁运是否带来，不判药已得力、不判应期。",
            "救应得力程度按透藏／得令／受克／被合去粗判候补，不改格局 status；是否真破须人工裁定。",
            "岁运引动只按触及位置排复核优先级，不判应期、不判吉凶、不改写格局 status。",
        ],
        "convention": CONVENTION,
    }
