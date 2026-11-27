# -*- coding: utf-8 -*-
"""判断层自动最终裁定。

本模块把已有的规则命中、位置素材、救应分级与合化条件收束为
「当前规则集下的程序裁定」。原始候选不被覆盖，所有裁定都保留依据、
冲突和置信度，避免把单一流派的程序结果伪装成跨流派共识。
"""
from __future__ import annotations

from collections import Counter


SYSTEM_PRIORITY = {
    "ziping_reference": ("pattern", "climate", "bingyao", "strength"),
    "alternative_comparison": ("pattern", "strength", "climate", "bingyao"),
}


def _citation_key(item: dict) -> tuple:
    return (item.get("chunk_id"), item.get("line_start"), item.get("line_end"),
            item.get("citation"))


def _unique_citations(items: list[dict]) -> list[dict]:
    out: list[dict] = []
    seen: set[tuple] = set()
    for item in items:
        if not isinstance(item, dict) or not item.get("citation"):
            continue
        key = _citation_key(item)
        if key in seen:
            continue
        seen.add(key)
        out.append({k: item.get(k) for k in
                    ("citation", "chunk_id", "line_start", "line_end", "quote")})
    return out


def _rescue_state(rescue: dict) -> dict:
    items = rescue.get("items") or []
    grades = [str(item.get("grade") or "") for item in items]
    strong = [item for item in items if item.get("grade", "").startswith("得力候补")]
    medium = [item for item in items if item.get("grade", "").startswith("半得力") or
              item.get("grade") in ("合去忌神候补", "会合解冲候补")]
    damaged = [item for item in items if item.get("grade", "").startswith("救应被伤")]
    missing = [item for item in items if item.get("grade", "").startswith("原局无")]
    if strong and damaged:
        status, label, confidence = "mixed", "救应有得有伤", "medium"
    elif strong:
        status, label, confidence = "effective", "救应得力", "high"
    elif damaged:
        status, label, confidence = "ineffective", "救应无力", "high"
    elif medium:
        status, label, confidence = "partial", "救应半得力", "medium"
    elif missing:
        status, label, confidence = "missing", "原局无救应", "medium"
    else:
        status, label, confidence = "unresolved", "救应未定", "low"
    return {
        "status": status,
        "label": label,
        "confidence": confidence,
        "items": items,
        "strong_count": len(strong),
        "partial_count": len(medium),
        "damaged_count": len(damaged),
        "missing_count": len(missing),
        "grade_counts": dict(Counter(grades)),
        "reason": {
            "effective": "至少一项救应透干且得令，且未发现同项被合去或受克。",
            "ineffective": "所有已命中的救应均被合去或受克。",
            "partial": "救应仅透干失令、仅藏支，或依赖合会解冲，力度不足以直接判为得力。",
            "missing": "规则命中需要救应，但原局未见相应救应神。",
            "mixed": "不同救应条目同时出现得力与受伤，程序保留为混合裁定。",
            "unresolved": "没有足够的救应条件完成确定性裁定。",
        }[status],
    }


def _pattern_state(pattern: dict, rescue: dict) -> dict:
    candidates = pattern.get("candidates") or []
    primary = candidates[0] if candidates else {}
    judgement = primary.get("judgement") or {}
    base = str(judgement.get("status") or "未判")
    rescue_status = rescue.get("status")
    if base == "成中有败（见救应）":
        if rescue_status == "effective":
            final, confidence = "成格（救应得力）", "high"
        elif rescue_status == "ineffective":
            final, confidence = "破格（救应无力）", "high"
        elif rescue_status == "partial":
            final, confidence = "成中有败（救应半得力）", "medium"
        elif rescue_status == "mixed":
            final, confidence = "成中有败（救应有得有伤）", "medium"
        else:
            final, confidence = "成中有败（救应未定）", "low"
    elif base == "败中有成":
        if rescue_status == "effective":
            final, confidence = "成格（败中有成，救应得力）", "high"
        elif rescue_status == "ineffective":
            final, confidence = "破格（救应无力）", "high"
        elif rescue_status == "partial":
            final, confidence = "败中有成（救应半得力）", "medium"
        else:
            final, confidence = "败中有成（救应未定）", "low"
    elif base == "救应条件见，成格条件未全":
        if rescue_status == "effective":
            final, confidence = "成格候补（救应得力）", "medium"
        elif rescue_status == "ineffective":
            final, confidence = "待核（救应无力）", "low"
        else:
            final, confidence = "待核（救应未定）", "low"
    elif base == "待核":
        final, confidence = "待核", "low"
    else:
        final, confidence = base, "high" if base in ("成格", "破格") else "medium"
    return {
        "pattern": primary.get("ge") or "—",
        "base_status": base,
        "status": final,
        "confidence": confidence,
        "basis": judgement.get("basis") or "",
        "candidate_rank": primary.get("rank"),
        "citations": judgement.get("citations") or [],
    }


def _hehua_state(judgement: dict) -> dict:
    source = judgement.get("hehua") or {}
    items: list[dict] = []
    for raw in source.get("items") or []:
        verdict = str(raw.get("verdict") or "")
        if verdict.startswith("真化候补"):
            status, confidence = "true_transform", "high"
            label = "真化"
        elif verdict.startswith("假化候补"):
            status, confidence = "false_transform", "medium"
            label = "假化"
        elif verdict.startswith("合而不化"):
            status, confidence = "no_transform", "high"
            label = "合而不化"
        else:
            status, confidence = "unresolved", "low"
            label = "待核"
        items.append({
            "pair": raw.get("pair"), "element": raw.get("element"),
            "positions": raw.get("positions") or [], "status": status,
            "label": label, "confidence": confidence,
            "source_verdict": verdict, "reason": raw.get("reason") or "",
            "checklist": raw.get("checklist") or {},
            "citations": raw.get("citations") or [],
        })
    labels = {item["label"] for item in items}
    if not items:
        overall, confidence = "原局无天干五合", "high"
    elif len(labels) == 1:
        overall, confidence = next(iter(labels)), max(
            (item["confidence"] for item in items), default="medium")
    else:
        overall, confidence = "多组合并存，按组合分别裁定", "medium"
    return {
        "overall": overall,
        "confidence": confidence,
        "count": len(items),
        "items": items,
        "convention": "按当前六项合化检查表自动裁定；不同合局分别输出，不改写日主和四柱。",
    }


def _system_state(review: dict, result: dict) -> dict:
    preference = review.get("preference") or {}
    systems = {item.get("id"): item for item in preference.get("systems") or []}
    rule_set = ((result.get("rules") or {}).get("rule_set_id") or "ziping_reference")
    order = list(SYSTEM_PRIORITY.get(rule_set, SYSTEM_PRIORITY["ziping_reference"]))
    selected = None
    for system_id in order:
        item = systems.get(system_id) or {}
        if item.get("take_stems") or item.get("take_gods"):
            selected = item
            break
    conflict_count = int(preference.get("conflict_count") or 0)
    if selected is None:
        status, confidence = "无可选取用", "low"
    elif conflict_count == 0:
        status, confidence = "已按规则集优先序裁定", "high"
    else:
        status, confidence = "已裁定但存在体系冲突", "medium"
    return {
        "status": status,
        "confidence": confidence,
        "rule_set": rule_set,
        "priority": order,
        "selected_system": selected.get("id") if selected else None,
        "selected_name": selected.get("name") if selected else None,
        "selected_gods": selected.get("take_gods") or [] if selected else [],
        "selected_stems": selected.get("take_stems") or [] if selected else [],
        "selected_basis": selected.get("basis") if selected else "",
        "conflict_count": conflict_count,
        "conflicts": preference.get("conflicts") or [],
        "note": "这是当前规则集的程序优先序，不声称消除不同流派的真实分歧。",
    }


def _medicine_state(review: dict) -> dict:
    medicine = review.get("medicine") or {}
    items = medicine.get("items") or []
    if not medicine.get("available") or not items:
        return {"status": "不立病药", "confidence": "medium", "items": [],
                "reason": medicine.get("reason") or "未满足病药适用条件。"}
    ordered = sorted(items, key=lambda item: (item.get("rank") or 99, item.get("god") or ""))
    primary = ordered[0]
    disturbed = bool(primary.get("combined") or primary.get("disturbed"))
    if primary.get("status") == "原局透" and not disturbed:
        status, label, confidence = "effective", "药得力", "medium"
    elif primary.get("status") == "原局透":
        status, label, confidence = "disturbed", "药有而受扰", "low"
    elif primary.get("present"):
        status, label, confidence = "partial", "药仅藏支，半得力", "low"
    else:
        status, label, confidence = "timing_needed", "原局无药，须岁运", "medium"
    return {
        "status": status, "label": label, "confidence": confidence,
        "primary": primary, "items": items,
        "reason": "按首选病药的透藏、合冲和岁运登记自动裁定；不把药名直接等同于现实吉凶。",
    }


def _activation_state(review: dict) -> dict:
    source = review.get("activation_review") or {}
    items = []
    for raw in source.get("items") or []:
        relation = raw.get("relation") or ""
        if raw.get("touches_month") and relation in ("六冲", "三刑", "六害", "六破", "自刑"):
            decision = "扰动格局"
        elif raw.get("touches_month") and relation in ("地支六合", "三合局", "三合半合", "三会局"):
            decision = "解冲／改格候补"
        elif raw.get("touches_month") or raw.get("touches_kin"):
            decision = "引动相关星位"
        else:
            decision = "背景关系"
        items.append({**raw, "decision": decision})
    return {
        "count": len(items), "items": items,
        "top": items[0] if items else None,
        "note": "岁运关系按优先级自动归类；这里只裁定结构作用，不裁定现实事件。",
    }


def build(result: dict) -> dict:
    reading = (result.get("derived") or {}).get("reading") or {}
    review = reading.get("review") or {}
    judgement = reading.get("judgement") or {}
    if not reading.get("available") or not review.get("available"):
        return {"available": False, "reason": "判断层素材不可用，自动最终裁定未运行。"}

    rescue = _rescue_state(review.get("rescue") or {})
    pattern = _pattern_state(reading.get("pattern") or {}, rescue)
    hehua = _hehua_state(judgement)
    systems = _system_state(review, result)
    medicine = _medicine_state(review)
    activation = _activation_state(review)
    citations = _unique_citations(
        list(pattern.get("citations") or [])
        + list((review.get("rescue") or {}).get("citations") or [])
        + [c for item in hehua.get("items") or [] for c in item.get("citations") or []]
    )
    return {
        "available": True,
        "version": "0.3.0",
        "mode": "deterministic-rule-adjudication",
        "pattern": pattern,
        "rescue": rescue,
        "hehua": hehua,
        "system_priority": systems,
        "medicine": medicine,
        "activation": activation,
        "citations": citations,
        "boundary": {
            "program_final": True,
            "universal_final": False,
            "not_reality_fact": True,
            "note": "最终裁定指当前规则集和已收录规则下的程序最终结果；不等于所有流派一致，也不构成现实决策依据。",
        },
    }
