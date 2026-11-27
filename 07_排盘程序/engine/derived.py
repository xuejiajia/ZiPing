# -*- coding: utf-8 -*-
"""派生层：格局、调候、病药、从化候选。

只输出"候选 + 依据"，不合成唯一用神。规则数据由
tools/build_derived_data.py、build_bingyao_data.py、build_conghua_data.py
从 08_检索库 抽取，每条候选都带书名、章节与行号，可回查原文。
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from . import pattern_judge

DATA = Path(__file__).resolve().parent.parent / "data"

LU = {"甲": "寅", "乙": "卯", "丙": "巳", "丁": "午", "戊": "巳",
      "己": "午", "庚": "申", "辛": "酉", "壬": "亥", "癸": "子"}
REN = {"甲": "卯", "丙": "午", "戊": "午", "庚": "酉", "壬": "子"}
ZANGQI = ("辰", "戌", "丑", "未")
MONTH_NAMES = {"寅": "正月", "卯": "二月", "辰": "三月", "巳": "四月", "午": "五月", "未": "六月",
               "申": "七月", "酉": "八月", "戌": "九月", "亥": "十月", "子": "十一月", "丑": "十二月"}
GE_BY_GOD = {"正官": "正官格", "七杀": "七杀格", "正财": "正财格", "偏财": "偏财格",
             "正印": "正印格", "偏印": "偏印格", "食神": "食神格", "伤官": "伤官格"}
YANG_STEMS = set("甲丙戊庚壬")
ELEMENT = {"甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土",
           "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水"}
GENERATES = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
CONTROLS = {"木": "土", "火": "金", "土": "水", "金": "木", "水": "火"}


@lru_cache(maxsize=None)
def _load(name: str) -> dict:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def ten_star(day_stem: str, other_stem: str) -> str:
    me, other = ELEMENT[day_stem], ELEMENT[other_stem]
    same_polarity = (day_stem in YANG_STEMS) == (other_stem in YANG_STEMS)
    if me == other:
        return "比肩" if same_polarity else "劫财"
    if GENERATES[me] == other:
        return "食神" if same_polarity else "伤官"
    if GENERATES[other] == me:
        return "偏印" if same_polarity else "正印"
    if CONTROLS[me] == other:
        return "偏财" if same_polarity else "正财"
    return "七杀" if same_polarity else "正官"


def _citation(rule: dict | None) -> list[dict]:
    if not rule:
        return []
    return [c for c in rule.get("citations", []) if c]


def _pattern_rule(patterns: dict, god: str) -> dict | None:
    for rule in patterns.get("rules", []):
        if rule["month_god"] == god:
            return rule
    return None


def _special(patterns: dict, name: str) -> dict | None:
    for item in patterns.get("specials", []):
        if item["name"] == name:
            return item
    return None


def build_pattern(derived: dict, patterns: dict, strength: dict | None = None,
                  judge_rules: dict | None = None) -> dict:
    strength = strength or build_strength(derived)
    day = derived["day_master"]
    day_stem = day["name"]
    month = derived["pillar_details"][1]
    branch = month["branch"]["name"]
    hidden = month["branch"]["hidden_stems"]
    positions = ["年", "月", "时"]  # 日干是日主，不算透
    transparent = {
        derived["pillar_details"][i]["stem"]["name"]: pos
        for i, pos in zip((0, 1, 3), positions)
    }
    zangqi = branch in ZANGQI
    lu_branch, ren_branch = LU[day_stem], REN.get(day_stem)

    raw: list[dict] = []
    for item in hidden:
        god, stem, role = item["ten_star"], item["name"], item["role"]
        if god == "比肩":
            if role != "本气" or branch != lu_branch or zangqi:
                continue  # 比肩藏于中余气、或四库本气比肩，都不作建禄
            ge = "建禄格"
        elif god == "劫财":
            if role != "本气" or zangqi:
                continue  # 四库本气劫财不作月劫
            ge = "阳刃格" if (day["yin_yang"] == "阳" and ren_branch == branch) else "月劫格"
        else:
            ge = GE_BY_GOD.get(god)
        if not ge:
            continue
        weight = {"本气": 3, "中气": 2, "余气": 1}.get(role, 1)
        if stem in transparent:
            weight += 2
        if zangqi and stem not in transparent:
            weight = max(0.2, weight - 2)
        basis = f"月令{branch}藏{stem}（{role}，{god}）" + (
            f"，透{transparent[stem]}干" if stem in transparent else "，藏而不透")
        raw.append({
            "ge": ge,
            "god": god,
            "stem": stem,
            "role": role,
            "transparent": stem in transparent,
            "transparent_position": transparent.get(stem),
            "weight": weight,
            "basis": basis,
        })

    # 同一格名只保留权重最高的一条
    best: dict[str, dict] = {}
    for item in raw:
        if item["ge"] not in best or item["weight"] > best[item["ge"]]["weight"]:
            best[item["ge"]] = item
    role_order = {"本气": 3, "中气": 2, "余气": 1}
    ordered = sorted(best.values(), key=lambda x: (-x["weight"], -role_order.get(x["role"], 0), x["ge"]))
    ordered = ordered[:3]

    general = _special(patterns, "用神总纲")
    change = _special(patterns, "用神变化")
    zzaqi_rule = _special(patterns, "杂气")
    jianlu = _special(patterns, "建禄月劫")
    yangren = _special(patterns, "阳刃")

    candidates = []
    for index, item in enumerate(ordered, start=1):
        rule = _pattern_rule(patterns, item["god"])
        citations = _citation(rule) + _citation(general)
        if item["ge"] in ("建禄格", "月劫格"):
            citations += _citation(jianlu)
        if item["ge"] == "阳刃格":
            citations += _citation(yangren)
        if zangqi:
            citations += _citation(zzaqi_rule)
        judgement = None
        if judge_rules:
            judgement = pattern_judge.judge(derived, strength, item, judge_rules)
            citations += judgement.get("citations", [])
        candidates.append({
            "ge": item["ge"],
            "month_god": item["god"],
            "hidden_stem": item["stem"],
            "hidden_role": item["role"],
            "transparent": item["transparent"],
            "transparent_position": item["transparent_position"],
            "weight": item["weight"],
            "rank": index,
            "status": "主候选" if index == 1 else "次候选",
            "basis": item["basis"],
            "judgement": judgement,
            "citations": _dedupe_citations(citations),
        })

    notes = []
    if zangqi:
        notes.append("月令为四库（辰戌丑未），杂气取用须透干或会支；未透者只作参考，"
                     "参《子平真诠》·16、论杂气如何取用。")
    primary_stem = next((h["name"] for h in hidden if h["role"] == "本气"), "")
    if primary_stem and primary_stem not in transparent:
        changed = [h for h in hidden if h["role"] != "本气" and h["name"] in transparent]
        if changed:
            notes.append(
                "本气" + primary_stem + "不透，"
                + "、".join(h["name"] for h in changed)
                + "透干，格可能随透神变化，参《子平真诠》·10、论用神变化。")
    notes.append("本层按月令藏干与透干列候选；成、败、救应按《子平真诠评注》第 9 章规则表命中，"
                 "但位置轻重、会合变化与岁运仍未计入，不能当定论。")

    return {
        "month_branch": branch,
        "month_name": MONTH_NAMES.get(branch, ""),
        "day_stem": day_stem,
        "hidden": [{"stem": h["name"], "role": h["role"], "ten_star": h["ten_star"],
                    "transparent": h["name"] in transparent} for h in hidden],
        "candidates": candidates,
        "judgement_rule_set": "data/格局成败.json" if judge_rules else None,
        "notes": notes,
    }


def build_climate(derived: dict, climate: dict) -> dict:
    day_stem = derived["day_master"]["name"]
    branch = derived["pillar_details"][1]["branch"]["name"]
    entry = climate.get("entries", {}).get(f"{branch}|{day_stem}")
    if not entry:
        return {"available": False, "month_branch": branch, "day_stem": day_stem,
                "note": "调候数据未覆盖本组合。"}
    stems = list(entry["primary"])
    secondary = [s for s in entry["secondary"] if s not in stems]
    out = {
        "available": bool(stems or secondary),
        "month_branch": branch,
        "month_name": entry["month_name"],
        "day_stem": day_stem,
        "scope": entry["scope"],
        "primary": stems,
        "secondary": secondary,
        "stems": stems + secondary,
        "stem_gods": {s: ten_star(day_stem, s) for s in stems + secondary},
        "avoid": entry["avoid"],
        "avoid_gods": {s: ten_star(day_stem, s) for s in entry["avoid"]},
        "confidence": entry["confidence"],
        "quote": entry["quote"],
        "citation": entry["citation"],
        "source": entry["source"],
        "note": entry.get("note", "候选由原文句式抽取，仅供定位；断语以引文为准。"),
    }
    if entry.get("months_covered"):
        out["months_covered"] = entry["months_covered"]
    if entry.get("reviewed"):
        out["reviewed"] = True
    return out


GROUP_OF_GOD = {
    "比肩": "比劫", "劫财": "比劫",
    "正印": "印", "偏印": "印",
    "正财": "财", "偏财": "财",
    "正官": "官杀", "七杀": "官杀",
    "食神": "食伤", "伤官": "食伤",
}
GROUP_LABEL = {"比劫": "比劫", "印": "印星", "财": "财星", "官杀": "官杀", "食伤": "食伤"}
SUPPORT_GROUPS = ("比劫", "印")
OPPOSE_GROUPS = ("财", "官杀", "食伤")
ROLE_WEIGHT = {"本气": 1.0, "中气": 0.5, "余气": 0.25}


def build_strength(derived: dict) -> dict:
    """按十神权重与得令/得地/得势做旺衰粗判，只作病药与检索提示。

    月令藏干权重加倍；这不是完整旺衰，刑冲合会、调候、从化均未计入。
    """
    day = derived["day_master"]["name"]
    scores = {group: 0.0 for group in GROUP_LABEL}
    visible: list[dict] = []
    hidden_rows: list[dict] = []
    roots: list[dict] = []
    month_main: dict | None = None
    total = 0.0
    for index, pillar in enumerate(derived["pillar_details"]):
        branch = pillar["branch"]["name"]
        if index != 2:  # 日干是日主，不计入十神
            stem = pillar["stem"]["name"]
            god = ten_star(day, stem)
            group = GROUP_OF_GOD[god]
            scores[group] += 1.0
            total += 1.0
            visible.append({"position": pillar["position"], "stem": stem,
                            "ten_star": god, "group": group})
        for item in pillar["branch"]["hidden_stems"]:
            weight = ROLE_WEIGHT.get(item["role"], 0.25) * (2.0 if index == 1 else 1.0)
            group = GROUP_OF_GOD[item["ten_star"]]
            scores[group] += weight
            total += weight
            row = {"branch": branch, "stem": item["name"], "role": item["role"],
                   "ten_star": item["ten_star"], "group": group}
            hidden_rows.append(row)
            if index == 1 and item["role"] == "本气":
                month_main = row
            if ELEMENT[item["name"]] == ELEMENT[day]:
                roots.append({"branch": branch, "stem": item["name"], "role": item["role"]})

    support = scores["比劫"] + scores["印"]
    ratio = support / total if total else 0.0
    deling = bool(month_main and month_main["group"] in SUPPORT_GROUPS)
    helpers = [v for v in visible if v["group"] in SUPPORT_GROUPS]
    opposers = [v for v in visible if v["group"] in OPPOSE_GROUPS]

    if ratio >= 0.62:
        verdict = "偏强"
    elif ratio <= 0.38:
        verdict = "偏弱"
    elif deling and ratio >= 0.48:
        verdict = "偏强"
    elif not deling and ratio <= 0.42:
        verdict = "偏弱"
    else:
        verdict = "接近中和"

    doubt = ""
    if not roots and not helpers and ratio <= 0.08:
        doubt = "从格"
    elif ratio >= 0.85 and not opposers:
        doubt = "专旺"

    facts = {
        "month_main": month_main,
        "deling": deling,
        "roots": roots,
        "helpers": helpers,
        "opposers": opposers,
    }
    basis = (
        f"扶助（比劫+印）占 {ratio:.0%}；"
        + ("得令" if deling else "失令")
        + ("，有根" if roots else "，无根")
        + f"，透干帮身 {len(helpers)} 位"
    )
    return {
        "verdict": verdict,
        "support_ratio": round(ratio, 3),
        "support": {key: round(scores[key], 2) for key in SUPPORT_GROUPS},
        "oppose": {key: round(scores[key], 2) for key in OPPOSE_GROUPS},
        "total": round(total, 2),
        "visible": visible,
        "hidden": hidden_rows,
        "facts": facts,
        "doubt": doubt,
        "basis": basis,
        "confidence": "粗判",
        "note": "只按十神权重（月令藏干加倍）粗判，未计刑冲合会、调候、从化与成败救应。",
    }


FOLLOW_LABEL = {"财": "从财格", "官杀": "从官杀格（从煞）", "食伤": "从儿格",
                "从势": "从势格"}
SPECIAL_GUARD = {"木": "金", "火": "水", "土": "木", "金": "火", "水": "土"}
STEM_ORDER = "甲乙丙丁戊己庚辛壬癸"
TRANSFORM_PAIRS = {
    "甲己": "土", "乙庚": "金", "丙辛": "水", "丁壬": "木", "戊癸": "火",
}


def _pair_key(a: str, b: str) -> str:
    return "".join(sorted((a, b), key=STEM_ORDER.index))


def _group_share(strength: dict, group: str) -> float:
    value = strength["support"].get(group, strength["oppose"].get(group, 0.0))
    return value / strength["total"] if strength["total"] else 0.0


def _follow_candidate(strength: dict, data: dict) -> dict | None:
    """从财/从煞/从儿/从势的粗判候补。

    从格以“日主无根、印不透根、气势一边倒”为前提；从儿是顺局，原文明确
    “不论身强弱”，所以单列，不套用日主偏弱门槛。
    """
    total = strength["total"]
    if not total:
        return None
    support_ratio = strength["support_ratio"]
    roots = strength["facts"]["roots"]
    visible = strength["visible"]
    hidden = strength["hidden"]
    yin_visible = [v for v in visible if v["group"] == "印"]
    yin_rooted = any(h["group"] == "印" for h in hidden)
    scores = {group: strength["support"].get(group, strength["oppose"].get(group, 0.0))
              for group in ("财", "官杀", "食伤")}
    top = max(scores, key=scores.get)
    top_share = scores[top] / total

    # 从儿：食伤生财成顺局，原文“从儿不论身强弱”，不以日主偏弱为前提。
    food_wealth = (scores["食伤"] + scores["财"]) / total
    guan_visible = any(v["group"] == "官杀" for v in visible)
    if (scores["食伤"] / total >= 0.30 and food_wealth >= 0.60
            and (scores["官杀"] / total <= 0.10
                 or (not guan_visible and scores["官杀"] / total <= 0.15))
            and strength["support"].get("印", 0) / total <= 0.12):
        rule = data["follow"]["食伤"]
        return {
            "candidate": True,
            "type": rule["name"],
            "group": "食伤",
            "share": round(scores["食伤"] / total, 3),
            "grade": "候补（顺局，不按身弱）",
            "basis": (
                f"食伤 {scores['食伤'] / total:.0%}、财星 {scores['财'] / total:.0%}，"
                f"食伤生财成势；官杀仅 {scores['官杀'] / total:.0%}，印星 "
                f"{strength['support'].get('印', 0) / total:.0%}；原文“从儿不论身强弱”。"
            ),
            "reasons": [
                f"食伤为 {scores['食伤'] / total:.0%}，财星 {scores['财'] / total:.0%} 有继",
                f"官杀仅 {scores['官杀'] / total:.0%}，印星 {strength['support'].get('印', 0) / total:.0%}",
            ],
            "blockers": [],
            "citations": _dedupe_citations(rule["citations"] + data["general"]),
        }

    # 从财/从煞/从势：日主无根，印不透根，气势偏于财官食伤。
    # 比劫透干但无根时，按“虚透”处理，不直接一票否决；这类盘仍标须复核。
    if roots or (yin_visible and yin_rooted) or support_ratio > 0.45:
        return None
    if top_share >= 0.50:
        key = top
    elif (support_ratio <= 0.20
          and sum(1 for score in scores.values() if score / total >= 0.18) >= 2):
        key = "从势"
    else:
        return None

    blockers = []
    if yin_rooted and not yin_visible:
        blockers.append("印藏支中，虽不透干，仍须复核能否生身")
    if support_ratio > 0.25:
        blockers.append(f"比劫透干 {sum(1 for v in visible if v['group'] == '比劫')} 位，"
                        "虽无根，仍须复核争势")

    rule = data["follow"][key]
    share = top_share if key != "从势" else sum(scores.values()) / total
    if key == "从势":
        basis = (
            f"日主无根，扶助仅 {support_ratio:.0%}；财官食伤并旺（"
            + "、".join(f"{GROUP_LABEL[g]} {scores[g] / total:.0%}" for g in ("财", "官杀", "食伤"))
            + "），不能从一神。"
        )
    else:
        basis = (
            f"日主无根，扶助仅 {support_ratio:.0%}；{GROUP_LABEL[key]}占比最高（{share:.0%}），"
            f"气势偏于{GROUP_LABEL[key]}。"
        )
    if yin_visible and not yin_rooted:
        basis += "印透无根，不碍相从。"
    return {
        "candidate": True,
        "type": rule["name"],
        "group": key,
        "share": round(share, 3),
        "grade": "候补（印透无根，不碍相从）" if yin_visible and not yin_rooted else "候补（粗判）",
        "basis": basis,
        "reasons": [
            "日主无根，四支无同元素通根" if not roots else f"日主有根（{len(roots)} 处）",
            f"扶助（比劫+印）仅 {support_ratio:.0%}",
            f"{GROUP_LABEL[key]}占比 {share:.0%}" if key != "从势" else "财官食伤多神并旺",
        ],
        "blockers": blockers,
        "citations": _dedupe_citations(rule["citations"] + data["general"]),
    }


def _special_candidate(derived: dict, strength: dict, data: dict) -> dict | None:
    """专旺五格的支全候补；支未全者只作疑似，官煞为破格之首。"""
    day_element = ELEMENT[derived["day_master"]["name"]]
    branches = [p["branch"]["name"] for p in derived["pillar_details"]]
    total = strength["total"]
    if not total:
        return None
    support_ratio = strength["support_ratio"]
    guard_score = strength["oppose"].get("官杀", 0.0)
    if support_ratio < 0.55 or guard_score / total > 0.08:
        return None
    # 食伤可作专旺吐秀，财与官杀才是主要破格项；土/金/水另按财+食伤粗看。
    if ELEMENT[derived["day_master"]["name"]] in ("木", "火"):
        other_groups = ("财",)
    else:
        other_groups = ("财", "食伤")
    other_oppose = sum(strength["oppose"].get(g, 0.0) for g in other_groups)
    if other_oppose / total > 0.25:
        return None

    for element, spec in data["special"].items():
        if element != day_element:
            continue
        for branch_text in spec["branches"]:
            required = set(branch_text)
            matched = len(required & set(branches))
            full = required.issubset(set(branches))
            if not full and matched < len(required) - 1:
                continue
            if not full and support_ratio < 0.55:
                continue
            grade = "成格候补" if full else "疑似（支未全）"
            return {
                "candidate": True,
                "name": spec["name"],
                "element": element,
                "branches": branches,
                "branch_set": branch_text,
                "matched": matched,
                "grade": grade,
                "basis": (
                    f"日主{element}，地支{'、'.join(branches)}；"
                    f"{'支全' if full else '接近'} {branch_text}，"
                    f"扶助 {support_ratio:.0%}，官杀 {guard_score / total:.0%}。"
                ),
                "reasons": [
                    f"日主{element}，地支{'全' if full else '接近'}{branch_text}",
                    f"扶助占比 {support_ratio:.0%}，官杀仅 {guard_score / total:.0%}",
                    "官煞不显，气势偏于一方" if guard_score / total <= 0.06 else "官煞透出，破格风险",
                ],
                "citations": _dedupe_citations(spec["citations"]),
            }
    return None


def _transformations(derived: dict, strength: dict, data: dict) -> list[dict]:
    """日干与年/月/时干五合的化气候补；只列条件，不改日主五行。"""
    day = derived["day_master"]["name"]
    visible = strength["visible"]
    partners = []
    for item in visible:
        pair = _pair_key(day, item["stem"])
        if pair in data["transformation"]:
            partners.append({**item, "pair": pair})
    if not partners:
        return []

    pair = partners[0]["pair"]
    rule = data["transformation"][pair]
    target = rule["target"]
    month_branch = derived["pillar_details"][1]["branch"]["name"]
    month_support = month_branch in set(rule["branches"])
    roots = strength["facts"]["roots"]
    visible_target = [v for v in visible if ELEMENT[v["stem"]] == target]
    hidden_target = [h for h in strength["hidden"] if ELEMENT[h["stem"]] == target]
    controller = next(el for el, out in CONTROLS.items() if out == target)
    drain = GENERATES[target]
    breakages = [v for v in visible
                 if v["stem"] not in {p["stem"] for p in partners}
                 and ELEMENT[v["stem"]] in (controller, drain)]
    same_day = [v for v in visible if v["stem"] == day]
    competing = bool(len(partners) > 1 or same_day)
    target_count = len(visible_target) + len(hidden_target)
    support_ratio = strength["support_ratio"]

    reasons = [
        f"日干{day}与{'、'.join(p['position'] + '干' + p['stem'] for p in partners)}相合，化{target}",
        f"月支{month_branch}{'得时' if month_support else '失令'}（化{target}月令：{rule['branches']}）",
        "日主无根" if not roots else f"日主有根（{len(roots)} 处）",
        f"原局化神 {target_count} 位（透 {len(visible_target)}、藏 {len(hidden_target)}）",
    ]
    if len(partners) > 1:
        reasons.append("多干争合，须看位置与轻重")
    if same_day:
        reasons.append("另有同日干比肩，争合/妒合须辨")
    if breakages:
        reasons.append("闲神伤化：" + "、".join(v["stem"] for v in breakages))
    if strength["support"].get("印", 0) / strength["total"] > 0.12:
        reasons.append("印星生扶日主，化气不纯")

    if month_support and not roots and support_ratio <= 0.18 and not competing and not breakages and target_count >= 2:
        grade = "真化候补"
    elif month_support:
        grade = "假化候补"
    elif target_count >= 2:
        grade = "疑化（失令）"
    else:
        grade = "合而不化"

    return [{
        "pair": pair,
        "target": target,
        "partners": [{"position": p["position"], "stem": p["stem"]} for p in partners],
        "month_branch": month_branch,
        "month_support": month_support,
        "day_rooted": bool(roots),
        "support_ratio": round(support_ratio, 3),
        "target_count": target_count,
        "competing": competing,
        "breakages": breakages,
        "grade": grade,
        "reasons": reasons,
        "citations": _dedupe_citations(rule["citations"]),
    }]


def build_conghua(derived: dict, strength: dict, data: dict | None) -> dict:
    """输出从格/专旺/化气候补；成立与否仍是粗判，不直接改用神。"""
    if not data:
        return {"available": False, "triggered": False, "follow": None,
                "special": None, "transformations": [],
                "reason": "从化规则数据不可用。"}
    follow = _follow_candidate(strength, data)
    special = _special_candidate(derived, strength, data)
    transformations = _transformations(derived, strength, data)
    triggered = bool(follow or special or any(
        item["grade"] in ("真化候补", "假化候补") for item in transformations))
    if follow:
        basis = follow["basis"]
    elif special:
        basis = special["basis"]
    elif transformations:
        basis = "；".join(item["reasons"][0] + "（" + item["grade"] + "）" for item in transformations)
    else:
        basis = "未见明确的从格、专旺或化气候选。"
    citations = []
    for item in ([follow] if follow else []) + ([special] if special else []):
        citations += item.get("citations", [])
    for item in transformations:
        citations += item.get("citations", [])
    return {
        "available": True,
        "triggered": triggered,
        "follow": follow,
        "special": special,
        "transformations": transformations,
        "basis": basis,
        "citations": _dedupe_citations(citations),
        "caveats": data.get("caveats", []),
        "notes": [
            "从格、专旺、化气均只列候补；成立须再核印透有根、官煞破格、争合妒合与成败救应。",
            "化气成立会改变日主性质，本层不据此改写四柱，也不合成唯一用神。",
        ],
    }


def _dedupe_citations(items: list[dict]) -> list[dict]:
    seen, out = set(), []
    for item in items:
        key = item.get("citation")
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(item)
    return out


def build_bingyao(derived: dict, strength: dict, data: dict | None,
                  conghua: dict | None = None) -> dict:
    """按旺衰粗判与十神偏重列病药候选；从格/专旺与中和不立。"""
    if not data:
        return {"available": False, "applicable": False,
                "reason": "病药规则数据不可用。"}
    base = {
        "available": True,
        "applicable": False,
        "verdict": strength["verdict"],
        "confidence": "粗判",
        "caveats": data.get("caveats", []),
    }
    if conghua and conghua.get("follow"):
        base["reason"] = (
            f"疑似{conghua['follow']['type']}，病药不立；须先辨从格成败，再谈取用。"
        )
        return base
    if conghua and conghua.get("special"):
        base["reason"] = (
            f"疑似{conghua['special']['name']}，病药不立；须先辨专旺成败，再谈取用。"
        )
        return base
    if strength.get("doubt"):
        base["reason"] = (
            f"疑似{strength['doubt']}格局，病药不立；须先辨从化/专旺，再谈取用。"
        )
        return base
    if strength["verdict"] == "接近中和":
        base["reason"] = "扶助与克泄耗接近均衡，未见单一病神，暂不立病药。"
        return base

    pool = SUPPORT_GROUPS if strength["verdict"] == "偏强" else OPPOSE_GROUPS
    top = max(pool, key=lambda key: strength["support"].get(key, 0) if key in strength["support"] else strength["oppose"].get(key, 0))
    score = strength["support"].get(top, strength["oppose"].get(top, 0))
    share = score / strength["total"] if strength["total"] else 0.0
    if share < 0.18:
        base["reason"] = "最高十神占比不足 18%，病神不显，暂不立病药。"
        return base

    rule = data.get("principles", {}).get(top)
    if not rule:
        base["reason"] = f"病药数据缺少「{top}」规则。"
        return base

    visible, hidden = strength["visible"], strength["hidden"]
    medicines = []
    for item in rule["medicines"]:
        group = item["god"]
        shown = [v for v in visible if v["group"] == group]
        stored = [h for h in hidden if h["group"] == group]
        medicines.append({
            "god": group,
            "label": GROUP_LABEL[group],
            "direction": item["direction"],
            "rank": item["rank"],
            "basis": item["basis"],
            "visible": shown,
            "hidden": stored,
            "present": bool(shown or stored),
            "status": "原局透" if shown else ("仅藏支" if stored else "原局未见，须岁运"),
        })

    general = data.get("general", [])
    citations = _dedupe_citations(rule.get("citations", []) + general)
    basis = (
        f"{strength['basis']}；{GROUP_LABEL[top]}占比最高（{share:.0%}）。"
        f"病在{rule['disease']}，按病药法列药如下。"
    )
    return {
        **base,
        "applicable": True,
        "disease": {"group": top, "label": rule["disease"], "share": round(share, 3)},
        "medicines": medicines,
        "citations": citations,
        "basis": basis,
        "notes": [
            "药只列原局天干与藏干，未计岁运；标“须岁运”者原局无药。",
            "病药成立须看成败救应，不能替代格局与调候；本层不合成唯一用神。",
        ],
    }


def build_reading(derived: dict, rule_set_id: str) -> dict:
    """入口：输出 pattern / climate / strength / bingyao / conghua 候选。"""
    try:
        patterns = _load("格局.json")
        climate = _load("调候.json")
    except (OSError, json.JSONDecodeError) as exc:
        return {"available": False, "note": f"派生规则数据不可用：{exc}"}
    try:
        judge_rules = _load("格局成败.json")
    except (OSError, json.JSONDecodeError):
        judge_rules = None
    try:
        bingyao_data = _load("病药.json")
    except (OSError, json.JSONDecodeError):
        bingyao_data = None
    try:
        conghua_data = _load("从化.json")
    except (OSError, json.JSONDecodeError):
        conghua_data = None
    strength = build_strength(derived)
    conghua = build_conghua(derived, strength, conghua_data)
    return {
        "available": True,
        "rule_set": rule_set_id,
        "pattern": build_pattern(derived, patterns, strength, judge_rules),
        "climate": build_climate(derived, climate),
        "strength": strength,
        "bingyao": build_bingyao(derived, strength, bingyao_data, conghua),
        "conghua": conghua,
        "notes": [
            "格局、调候、病药、从化分属不同取用体系，本层不合并为一个“唯一用神”。",
            "格局候选附成、败、救应规则命中；候选不是定论，规则命中也不等于吉凶。",
            "旺衰为十神占比粗判，从化与专旺只列候补，未计刑冲合会与岁运。",
        ],
        "sources": {
            "pattern": patterns.get("source", {}),
            "pattern_judgement": (judge_rules or {}).get("source", {}),
            "climate": climate.get("source", {}),
            "bingyao": (bingyao_data or {}).get("source", {}),
            "conghua": (conghua_data or {}).get("source", {}),
        },
    }
