# -*- coding: utf-8 -*-
"""判断层补细：岁运引动、位置轻重、合化成败。

三项都是「规则命中／候补」层，不是吉凶断语：
- 岁运引动：只登记大运、流年与原局的形法关系，标出是否触及月令或格局用神，
  并挂上《子平真诠评注》第 9 章的成败救应引文；不判应期、不判吉凶。
- 位置轻重：给透干位置一个可复核的粗权重与相邻关系说明；位置权重各家不一，
  只作解释层复核素材，不改写格局 status。
- 合化成败：按「月令得时／化神透藏／日干参与／合在月时／争合妒合／闲神伤化」六项条件
  分级真化候补／假化候补／合而不化，化神旺衰量化；不改写四柱，不据此合成用神。

本模块只读 result，不改四柱、不改 derived.reading 已有字段。
"""
from __future__ import annotations

from . import relations as rel

POS_WEIGHT = {"年": 1.0, "月": 3.0, "日": 2.0, "时": 1.5}
SEASON_ELEMENT = {
    "寅": "木", "卯": "木", "巳": "火", "午": "火",
    "申": "金", "酉": "金", "亥": "水", "子": "水",
    "辰": "土", "戌": "土", "丑": "土", "未": "土",
}
ELEMENT_STEMS = {
    "木": "甲乙", "火": "丙丁", "土": "戊己", "金": "庚辛", "水": "壬癸",
}
CONTROL_ELEMENT = {"木": "土", "火": "金", "土": "水", "金": "木", "水": "火"}
GENERATE_ELEMENT = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
MAX_ACTIVATIONS = 40
DISTURB = ("六冲", "三刑", "六害", "六破", "自刑")
RESOLVE = ("地支六合", "三合局", "三合半合", "三会局")

HEHUA_CITATIONS = [
    {"citation": "《子平真诠评注》·5、论十干合而不合（徐注）·L646-650",
     "chunk_id": "ziping_zhenquan_pingzhu#0092", "line_start": 646, "line_end": 650,
     "quote": "化气有真有假。上两造为化气之真者，亦有化气有余，而日带根苗劫印者；"
              "有日主无根，而化神不足者；更有合化虽真，而闲神来伤化气者，皆为假化。"},
    {"citation": "《滴天髓辑要》·從化論－真·L301-307",
     "chunk_id": "ditiansui_jiyao#0019", "line_start": 301, "line_end": 307,
     "quote": "如甲日主，生於四季，單遇一位己土，在月時上作合，（在年幹不是）"
              "不遇壬癸甲乙庚（印，劫，官），乃為化得真……獨相作合，皆為真化。"},
    {"citation": "《命理探源》·卷五·论十干从化·L1122-1128",
     "chunk_id": "mingli_tanyuan#0110", "line_start": 1122, "line_end": 1128,
     "quote": "化气有得时失令之不同……得时者为真化，失令者为假化。然有真化而经破伤者，"
              "不啻真化……真中有假，假中有真。"},
]


def _reading_items(result: dict) -> tuple[list[dict], dict | None]:
    reading = (result.get("derived") or {}).get("reading") or {}
    if not reading.get("available"):
        return [], None
    return (reading.get("pattern") or {}).get("candidates") or [], reading


def _citations(candidates: list[dict], limit: int = 2) -> list[dict]:
    out = []
    for item in candidates[:2]:
        for c in item.get("citations") or []:
            if c.get("citation"):
                out.append({k: c.get(k) for k in
                            ("citation", "chunk_id", "line_start", "line_end", "quote")})
            if len(out) >= limit:
                return out
    return out


def _effect(relation: dict, god_stems: set[str], month_branch: str) -> str | None:
    rtype = relation.get("type", "")
    positions = relation.get("positions") or []
    members = relation.get("members") or ""
    if "月" in positions and rtype in DISTURB:
        return "冲刑月令提纲，须核成败救应"
    if "月" in positions and rtype in RESOLVE:
        return "会合解冲或合去月令，须核是否改格"
    if rtype == "天干五合" and any(s in members for s in god_stems):
        return "合及格局用神，须辨合去／合化／妒合"
    if any(s in members for s in god_stems):
        return "触及格局用神，须核是否得救"
    if month_branch and month_branch in members and rtype in DISTURB + RESOLVE:
        return "关系落在月支，须核提纲是否动摇"
    return None


def _activation(result: dict, candidates: list[dict]) -> dict:
    pillars = result.get("pillars") or {}
    month_branch = pillars.get("月", "")[1:]
    primary = candidates[0] if candidates else {}
    god = primary.get("month_god") or ""
    strength = (result.get("derived") or {}).get("reading", {}).get("strength") or {}
    god_stems = {v.get("stem") for v in (strength.get("visible") or [])
                 if v.get("ten_star") == god and v.get("stem")}
    cites = _citations(candidates)
    items: list[dict] = []

    def collect(level: str, ganzhi: str, ref: dict, relations_: list[dict]) -> None:
        if len(items) >= MAX_ACTIVATIONS:
            return
        for r in relations_:
            effect = _effect(r, god_stems, month_branch)
            if not effect:
                continue
            items.append({
                "level": level,
                "ganzhi": ganzhi,
                "ref": ref,
                "pattern": primary.get("ge") or "—",
                "relation": r.get("type"),
                "positions": r.get("positions") or [],
                "members": r.get("members") or "",
                "effect": effect,
                "citations": cites,
                "grade": "规则命中（非吉凶断语）",
            })
            if len(items) >= MAX_ACTIVATIONS:
                return

    for step in ((result.get("luck") or {}).get("steps") or []):
        collect("大运", step.get("ganzhi", "—"),
                {"step": step.get("index"), "start_date": step.get("start_date")},
                step.get("relations") or [])
    for row in ((result.get("liunian") or {}).get("rows") or []):
        rels = (row.get("relations") or {}).get("natal") or []
        collect("流年", row.get("ganzhi", "—"),
                {"year": row.get("year"), "start_date": row.get("start_date")}, rels)
        for luck_rel in (row.get("relations") or {}).get("luck") or []:
            collect("流年—大运", row.get("ganzhi", "—"),
                    {"year": row.get("year"), "luck": luck_rel.get("ganzhi")},
                    luck_rel.get("items") or [])

    return {
        "available": True,
        "count": len(items),
        "truncated": len(items) >= MAX_ACTIVATIONS,
        "pattern": primary.get("ge") or "—",
        "god_stems": sorted(god_stems),
        "month_branch": month_branch,
        "convention": "只登记形法关系与规则命中；触及月令／格局用神者列为引动，不判应期、不判吉凶、不论成化。",
        "citations": cites,
        "note": "岁运对格局成破的实际作用仍须结合位置轻重、会合变化与救应得力程度人工复核。",
        "items": items,
    }


def _position(result: dict, candidates: list[dict], reading: dict | None) -> dict:
    pillars = result.get("pillars") or {}
    stems = [(pos, pillars.get(pos, "  ")[0]) for pos in ("年", "月", "日", "时")]
    day_stem = (result.get("derived") or {}).get("day_master", {}).get("name", "")
    from .derived import ten_star
    star = {pos: ("日主" if pos == "日" else ten_star(day_stem, s)) for pos, s in stems}
    primary = candidates[0] if candidates else {}
    god = primary.get("month_god") or ""
    cites = _citations(candidates)
    items = []

    for pos, s in stems:
        if star[pos] == god:
            items.append({
                "aspect": "格局用神透干位置",
                "observation": f"{god}透于{pos}柱（{s}）",
                "weight": "重" if pos == "月" else ("中" if pos in ("日", "时") else "轻"),
                "positions": [pos],
                "score": POS_WEIGHT[pos],
                "reason": f"本层粗权重：月令 3.0、日 2.0、时 1.5、年 1.0；{pos}柱得 {POS_WEIGHT[pos]}。"
                          "位置轻重各家不一，只作复核素材。",
                "citations": cites,
            })

    pos_index = {p: i for i, p in enumerate(("年", "月", "日", "时"))}
    cai = [p for p in ("年", "月", "时") if star[p] in ("正财", "偏财")]
    yin = [p for p in ("年", "月", "时") if star[p] in ("正印", "偏印")]
    for a in cai:
        for b in yin:
            if abs(pos_index[a] - pos_index[b]) == 1:
                items.append({
                    "aspect": "财印相邻",
                    "observation": f"财在{a}柱、印在{b}柱，两干相邻",
                    "weight": "重", "positions": [a, b],
                    "reason": "《子平真诠》以财印不相碍为成格条件之一；相邻须防相碍，"
                              "是否有官星隔开、是否隔位，须逐柱核。",
                    "citations": cites,
                })
    shang = [p for p in ("年", "月", "时") if star[p] == "伤官"]
    guan = [p for p in ("年", "月", "时") if star[p] == "正官"]
    for a in shang:
        for b in guan:
            if abs(pos_index[a] - pos_index[b]) == 1:
                items.append({
                    "aspect": "伤官见官",
                    "observation": f"伤官在{a}柱、正官在{b}柱，两干贴邻",
                    "weight": "重", "positions": [a, b],
                    "reason": "贴邻克力最直，须看有无印星隔开或合去伤官；本层只标位置，不判能否救应。",
                    "citations": cites,
                })
    if not items:
        items.append({
            "aspect": "位置素材",
            "observation": "本盘未命中财印相邻、伤官贴官或用神透干的位置条目",
            "weight": "—", "positions": [], "reason": "无命中项不等于无位置问题，仍须人工逐柱核。",
            "citations": cites,
        })
    return {
        "available": True,
        "count": len(items),
        "weights": POS_WEIGHT,
        "convention": "粗权重仅用于排序提示：月令最重、年柱最远；不改写格局 status，不判吉凶。",
        "note": "「救应得力程度」仍须结合旺衰、透藏与会合变化，本层只给位置素材。",
        "items": items,
    }


def _hehua(result: dict, candidates: list[dict], reading: dict | None) -> dict:
    derived = result.get("derived") or {}
    pillars = result.get("pillars") or {}
    stems = [pillars.get(pos, "  ")[0] for pos in ("年", "月", "日", "时")]
    month_branch = pillars.get("月", "  ")[1:]
    day_stem = (derived.get("day_master") or {}).get("name", "")
    day_element = (derived.get("day_master") or {}).get("element", "")
    stem_element = {s: e for e, ss in ELEMENT_STEMS.items() for s in ss}
    from .derived import ten_star
    # 日主通根（四支藏干同五行）与劫印透干：子平真诠「日带根苗劫印者皆为假化」
    day_root = any(stem_element.get(h.get("name")) == day_element
                   for p in derived.get("pillar_details") or []
                   for h in (p.get("branch") or {}).get("hidden_stems") or [])
    jie_yin_visible = [s for s in stems if s != day_stem
                       and ten_star(day_stem, s) in ("比肩", "劫财", "正印", "偏印")]
    conghua = ((reading or {}).get("conghua") or {})
    cites = HEHUA_CITATIONS + (
        [c for c in (conghua.get("citations") or []) if c.get("citation")][:1]
        or _citations(candidates)[:1])
    items = []
    for r in derived.get("relations") or []:
        if r.get("type") != "天干五合":
            continue
        pair = r.get("members") or ""
        element = rel._lookup(rel.STEM_COMBINE, pair[0], pair[1]) if len(pair) == 2 else None
        if not element:
            continue
        month_ok = SEASON_ELEMENT.get(month_branch) == element
        transform_stems = ELEMENT_STEMS[element]
        visible = [s for s in stems if s in transform_stems]
        controller = next((k for k, v in CONTROL_ELEMENT.items() if v == element), "")
        control_stems = ELEMENT_STEMS.get(controller, "")
        harm = [s for s in stems if s in control_stems and s not in pair]
        jealous = []
        for i, s in enumerate(stems):
            if s in pair:
                continue
            if any(rel._lookup(rel.STEM_COMBINE, s, p) for p in pair):
                jealous.append(s)
        positions = r.get("positions") or []
        day_involved = day_stem in pair
        other_pos = [p for p in positions if p != "日"]
        he_in_month_hour = day_involved and any(p in ("月", "时") for p in other_pos)
        month_element = SEASON_ELEMENT.get(month_branch, "")
        if month_element == element:
            transform_strength = "旺（得时）"
        elif GENERATE_ELEMENT.get(month_element) == element:
            transform_strength = "相（得生）"
        else:
            transform_strength = "休囚（失令）"
        conditions = {
            "month_supports": month_ok,
            "transform_stem_visible": bool(visible),
            "visible_stems": visible,
            "jealous_stems": jealous,
            "harm_stems": harm,
            "day_master_involved": day_involved,
            "he_in_month_hour": he_in_month_hour,
            "transform_strength": transform_strength,
        }
        checklist = {
            "月令得时（化神通月令）": month_ok,
            "化神透干": bool(visible),
            "日干参与合": day_involved,
            "合在月时（年干不是）": he_in_month_hour,
            "无争合妒合": not jealous,
            "无闲神伤化": not harm,
            "日主无根苗劫印": not (day_root or jie_yin_visible),
        }
        if jealous:
            if month_ok:
                verdict = "假化候补（争合妒合）"
                reason = "月令得时但另有天干争合妒合，化气有余而带忌，皆为假化"
            else:
                verdict, reason = "合而不化（争合妒合）", "另有天干与合中一字再合，争合妒合"
        elif not month_ok:
            verdict = "合而不化（月令不得时）"
            reason = f"化神{element}{transform_strength}，不旺于{month_branch}月，失令者为假化"
        elif not visible:
            verdict, reason = "合而不化（化神未透）", "月令得时但化神未透干"
        elif not day_involved:
            verdict = "合而不化（日干不参与）"
            reason = "化气格须日干参与合（甲日主遇己之类），本合日干不在内，非化气格"
        elif harm:
            verdict = "假化候补（闲神伤化）"
            reason = f"合化虽真而闲神来伤化气：克化神之干 {'、'.join(harm)} 透出"
        elif not he_in_month_hour:
            verdict = "假化候补（合在年干）"
            reason = "日干虽参与，但合在年干而非月时，「在年幹不是」，亲切不足"
        elif day_root or jie_yin_visible:
            verdict = "假化候补（日带根苗劫印）"
            reason = "化气有余而日主通根或劫印透干，「日带根苗劫印者皆为假化」"
        else:
            verdict = "真化候补（条件全命中，非定论）"
            reason = "月令得时、化神透干、日干参与月时合、无争合无闲神伤化、日主无根苗劫印，合神真实乃谓真化"
        items.append({
            "pair": pair,
            "element": element,
            "positions": positions,
            "verdict": verdict,
            "reason": reason,
            "conditions": conditions,
            "checklist": checklist,
            "transform_strength": transform_strength,
            "note": r.get("note", ""),
            "citations": cites,
            "grade": "候补判断（非定论）",
        })
    return {
        "available": True,
        "count": len(items),
        "convention": "按「月令得时／化神透藏／日干参与／合在月时／争合妒合／闲神伤化」六项条件筛选，"
                      "化神旺衰量化（旺／相／休囚），分真化候补／假化候补／合而不化；"
                      "只标候补，不改写日主，不据此合成用神。",
        "note": "化气是否成立会改变日主性质，本项目计算层一律不改四柱；真化／假化只是条件分级候补，"
                "「真中有假，假中有真」，最终成立与否须人工裁定；引用以所列原文为准。",
        "items": items,
    }


def build(result: dict) -> dict:
    candidates, reading = _reading_items(result)
    if not reading:
        return {"available": False, "reason": "派生规则数据不可用，判断层补细未运行。"}
    return {
        "available": True,
        "version": "0.2.0",
        "activation": _activation(result, candidates),
        "position": _position(result, candidates, reading),
        "hehua": _hehua(result, candidates, reading),
        "notes": [
            "三项都是规则命中／候补层，不是吉凶断语，也不合成唯一用神。",
            "格局 status 保持原值；岁运引动、位置轻重、合化成败只作解释层复核素材。",
            "引用取自《子平真诠评注》第 9 章与从化规则数据，均带 chunk_id 与行号可回查。",
        ],
    }
