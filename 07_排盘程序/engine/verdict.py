# -*- coding: utf-8 -*-
"""断语层 v0.3：在 Y先生 2026-11-26 明确授权下，产出「按所采口径的古籍规则推论」。

与计算层的边界：
- 默认关闭。只有 payload.verdict.enabled=true 才产出；关闭时既有输出零变化。
- 只读 result（含 derived.reading.review），不改四柱、不改格局 status、不合成唯一用神。
- 每条结论挂可回查引文（citation / chunk_id / 行号 / quote）；命中与不命中的条文都列。
- 明确标记 fact=false、falsifiable=false、decision_basis=false；不是事实、不可证伪、
  不构成现实决策依据。含价值评判的字眼（主贱、欺夫、使唤人等）一律不采信，只取结构义。

v0.2 扩充（2026-11-26 第九轮）：
- 规则按性别过滤：男命（财为妻）／女命（官杀为夫）／通用；性别未指定仍不套用、不猜。
- 主题分组：婚姻、事业、财运、健康、子女、父母、性情、岁运、应期；各主题独立结论。
- 多流派口径并列登记（子平真诠／渊海／月谈赋／神峰／滴天髓阐微／辑要／玉照），不合并。
- 应期候补在开启 fine_time.liuyue 时另列流月复核窗口（神峰「岁君月建日辰猜忌者」）。
- v0.3（2026-11-26 第十轮）：开启 fine_time.liuri 时另列流日复核窗口；流日行不带 relations，
  本层用 relations.detect 自推冲刑，只登记触及日支／月令的六冲三刑自刑，不作日级事件预测。
- 健康／性情话题只登记古法象类关联，不是医学诊断、不是心理评估。
"""
from __future__ import annotations

import json
from pathlib import Path

from . import duanyu, relations
from .derived import GROUP_OF_GOD, ten_star

ROOT = Path(__file__).resolve().parent.parent
RULES_PATH = ROOT / "data" / "断语规则.json"
STORAGE_BRANCHES = set("辰戌丑未")
DEFAULT_VARIANT = "mingqing_tongxing"
STEMS = "甲乙丙丁戊己庚辛壬癸"
ELEMENTS = ("木", "火", "土", "金", "水")
WUCHANG = {"木": "仁", "火": "礼", "土": "信", "金": "义", "水": "智"}
DISTURB = ("六冲", "三刑", "自刑")
TOPIC_GROUP = {
    "六亲·婚姻": "婚姻", "六亲·子女": "子女", "六亲·父母": "父母",
    "事业·官运": "事业", "财运": "财运", "健康·疾厄": "健康",
    "性情": "性情", "岁运·倾向": "岁运", "岁运·波动": "岁运",
    "格局·成中有败": "格局", "应期·自我约束": "应期",
}
TOPIC_ORDER = ("婚姻", "事业", "财运", "健康", "子女", "父母", "性情", "格局", "岁运")


def _load_rules() -> dict:
    try:
        return json.loads(RULES_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _reading(result: dict) -> dict:
    return ((result.get("derived") or {}).get("reading") or {})


def _current_luck_step(result: dict) -> dict:
    rows = (result.get("liunian") or {}).get("rows") or []
    steps = (result.get("luck") or {}).get("steps") or []
    if not steps:
        return {}
    wanted = None
    for row in rows:
        for s in row.get("luck_steps") or []:
            wanted = s.get("index")
            break
        if wanted:
            break
    for step in steps:
        if step.get("index") == wanted:
            return step
    return steps[0] if steps else {}


def _spouse_role(review: dict, variant: str) -> dict | None:
    kin = review.get("kin") or {}
    if not kin.get("available"):
        return None
    spouse = "夫" if kin.get("gender") == "female" else "妻"
    for v in kin.get("variants") or []:
        if v.get("id") == variant or not variant:
            for r in v.get("roles") or []:
                if r.get("role") == spouse:
                    return r
    for v in kin.get("variants") or []:
        for r in v.get("roles") or []:
            if r.get("role") == spouse:
                return r
    return None


def _group_share(strength: dict, group: str) -> float:
    total = float(strength.get("total") or 0)
    if not total:
        return 0.0
    value = (float((strength.get("support") or {}).get(group, 0)) +
             float((strength.get("oppose") or {}).get(group, 0)))
    return value / total


def _role_info(result: dict, gods: list[str]) -> dict:
    """按十神组登记透干／藏支／占比／ grade／地支集合（只作结构，不判吉凶）。"""
    derived = result.get("derived") or {}
    day = (derived.get("day_master") or {}).get("name", "")
    strength = _reading(result).get("strength") or {}
    stems = [s for s in STEMS if ten_star(day, s) in gods]
    visible, hidden = [], []
    for pillar in derived.get("pillar_details") or []:
        pos = pillar.get("position")
        stem = (pillar.get("stem") or {}).get("name", "")
        if pos != "日" and stem and ten_star(day, stem) in gods:
            visible.append({"position": pos, "stem": stem,
                            "ten_star": ten_star(day, stem)})
        branch = (pillar.get("branch") or {}).get("name", "")
        for h in (pillar.get("branch") or {}).get("hidden_stems") or []:
            if h.get("ten_star") in gods:
                hidden.append({"position": pos, "branch": branch,
                               "stem": h.get("name"), "ten_star": h.get("ten_star")})
    if visible and hidden:
        grade = "透干＋藏支"
    elif visible:
        grade = "仅透干"
    elif hidden:
        grade = "仅藏支"
    else:
        grade = "原局未见"
    groups = {GROUP_OF_GOD[g] for g in gods if g in GROUP_OF_GOD}
    share = round(sum(_group_share(strength, g) for g in groups), 3)
    return {"stems": stems, "visible": visible, "hidden": hidden,
            "grade": grade, "share": share,
            "branches": {h["branch"] for h in hidden if h.get("branch")}}


def _context(result: dict, review: dict, variant: str) -> dict:
    reading = _reading(result)
    strength = reading.get("strength") or {}
    kin = review.get("kin") or {}
    gender = kin.get("gender")
    role = _spouse_role(review, variant) or {}
    stems = set(role.get("stems") or [])
    derived = result.get("derived") or {}
    relations = derived.get("relations") or []
    shensha = derived.get("shensha") or []
    taohua_pos = set()
    for s in shensha:
        if s.get("name") == "桃花" and s.get("present"):
            taohua_pos.update(s.get("positions") or [])
    role_positions = {h.get("position") for h in role.get("hidden") or []}
    role_branches = {h.get("branch") for h in role.get("hidden") or []}
    day = (derived.get("day_master") or {}).get("name", "")
    guan_stems = {s for s in STEMS if ten_star(day, s) in ("正官", "七杀")}
    guan_he = any(r.get("type") == "天干五合" and
                  any(g in (r.get("members") or "") for g in guan_stems)
                  for r in relations)
    visible_gods = {v.get("ten_star") for v in strength.get("visible") or []}
    hidden_gods = set()
    for pillar in derived.get("pillar_details") or []:
        for h in (pillar.get("branch") or {}).get("hidden_stems") or []:
            hidden_gods.add(h.get("ten_star"))
    all_gods = visible_gods | hidden_gods
    step = _current_luck_step(result)
    step_star = step.get("ten_star") or ""
    step_rels = step.get("relations") or []
    luck_chong = any(r.get("type") == "六冲" and
                     any(b in (r.get("members") or "") for b in role_branches if b)
                     for r in step_rels)

    guan = _role_info(result, ["正官", "七杀"])
    cai = _role_info(result, ["正财", "偏财"])
    yin = _role_info(result, ["正印", "偏印"])
    shishang = _role_info(result, ["食神", "伤官"])
    children_gods = ["正官", "七杀"] if gender == "male" else ["食神", "伤官"]
    children = _role_info(result, children_gods)

    elements = {e: 0 for e in ELEMENTS}
    for pillar in derived.get("pillar_details") or []:
        for part in ("stem", "branch"):
            el = (pillar.get(part) or {}).get("element", "")
            if el in elements:
                elements[el] += 1
    element_missing = sum(1 for e in ELEMENTS if elements[e] == 0)
    element_max = max(elements.values()) if elements else 0
    chong_xing = sum(1 for r in relations if r.get("type") in DISTURB)
    day_element = (derived.get("day_master") or {}).get("element", "")

    return {
        "strength_verdict": strength.get("verdict"),
        "spouse_share": float(role.get("share") or 0),
        "spouse_grade": role.get("grade"),
        "spouse_stems": sorted(stems),
        "spouse_role": "夫" if gender == "female" else "妻",
        "gender": gender,
        "guan_he": guan_he,
        "spouse_branch_in_taohua": bool(role_positions & taohua_pos),
        "spouse_branch_is_storage": bool(role_branches & STORAGE_BRANCHES),
        "bijie_visible": bool(visible_gods & {"比肩", "劫财"}),
        "luck_ten_star_group": GROUP_OF_GOD.get(step_star, ""),
        "luck_step": step.get("ganzhi"),
        "luck_step_index": step.get("index"),
        "luck_chong_spouse_branch": luck_chong,
        "guan_present": bool(guan["visible"] or guan["hidden"]),
        "guan_visible": bool(guan["visible"]),
        "guan_share": guan["share"],
        "guansha_mixed": ("正官" in all_gods) and ("七杀" in all_gods),
        "cai_present": bool(cai["visible"] or cai["hidden"]),
        "cai_visible": bool(cai["visible"]),
        "cai_share": cai["share"],
        "yin_present": bool(yin["visible"] or yin["hidden"]),
        "yin_visible": bool(yin["visible"]),
        "yin_share": yin["share"],
        "shang_visible": "伤官" in visible_gods,
        "shishen_visible": "食神" in visible_gods,
        "shishang_share": shishang["share"],
        "children_role": "官杀" if gender == "male" else "食伤",
        "children_share": children["share"],
        "children_grade": children["grade"],
        "children_stems": children["stems"],
        "children_branch_is_storage": bool(children["branches"] & STORAGE_BRANCHES),
        "element_counts": elements,
        "element_missing": element_missing,
        "element_max": element_max,
        "chong_xing_count": chong_xing,
        "day_element": day_element,
        "wuchang": WUCHANG.get(day_element, ""),
        "always": True,
    }


def _match(when: dict, ctx: dict) -> bool:
    for key, want in (when or {}).items():
        if key == "always":
            continue
        if key.endswith("_min"):
            if float(ctx.get(key[:-4], 0)) < float(want):
                return False
            continue
        if key.endswith("_max"):
            if float(ctx.get(key[:-4], 0)) > float(want):
                return False
            continue
        if ctx.get(key) != want:
            return False
    return True


def _timing(result: dict, review: dict, rules: dict, ctx: dict) -> dict:
    act = (review.get("activation_review") or {})
    candidate_rules = [r for r in rules.get("rules") or []
                       if r.get("id") == "sui_jun_bu_bi_wei_zai"]
    cites = (candidate_rules[0].get("citations") if candidate_rules else [])
    ln_rows = (result.get("liunian") or {}).get("rows") or []
    span = sorted({r["year"] for r in ln_rows if isinstance(r.get("year"), int)})
    lo, hi = (span[0], span[-1]) if span else (2026, 2035)
    rows = []
    for it in act.get("items") or []:
        ref = it.get("ref") or {}
        year = ref.get("year")
        if not isinstance(year, int) or not (lo <= year <= hi):
            continue
        if int(it.get("priority") or 9) > 2:
            continue
        rows.append({
            "year": year, "ganzhi": it.get("ganzhi"),
            "luck": _current_luck_step(result).get("ganzhi"),
            "relation": it.get("relation"), "positions": it.get("positions") or [],
            "priority": it.get("priority"),
            "reason": it.get("priority_reason"),
            "effect": it.get("effect"),
            "citations": cites,
            "grade": "应期候补（非事实、非预测）",
        })
    rows.sort(key=lambda x: (x["priority"], x["year"]))
    years = sorted({r["year"] for r in rows})
    conclusion = (
        f"按主口径，{lo}–{hi} 这十年里最值得复核的年份是 "
        f"{'、'.join(str(y) for y in years) or '无'}："
        "它们同时触及月令提纲、日支／配偶宫或格局用神。"
        "但《渊海子平》自己说「太岁乃众杀之主，入命未必为灾」，"
        "所以这是复核窗口，不是事件预测，更不是必然发生。"
    )

    months: list[dict] = []
    ly = (result.get("timeline") or {}).get("liuyue") or {}
    if ly.get("available"):
        pillars = result.get("pillars") or {}
        day_b = (pillars.get("日") or "  ")[1:]
        month_b = (pillars.get("月") or "  ")[1:]
        for r in ly.get("rows") or []:
            for rel in r.get("relations") or []:
                if rel.get("type") not in DISTURB:
                    continue
                members = rel.get("members") or ""
                pos = rel.get("positions") or []
                if not ("日" in pos or (day_b and day_b in members)
                        or "月" in pos or (month_b and month_b in members)):
                    continue
                months.append({
                    "year": int(str(r.get("start_date"))[:4]),
                    "ganzhi": r.get("ganzhi"), "term": r.get("term"),
                    "start_date": r.get("start_date"), "end_date": r.get("end_date"),
                    "relation": rel.get("type"), "members": members,
                    "reason": "流月冲刑触及日支／月令，登记为月份复核窗口",
                    "grade": "应期候补（非事实、非预测）",
                })
                break
        months.sort(key=lambda x: str(x.get("start_date")))
        months = months[:8]
    if months:
        conclusion += (
            f"开启流月后另列 {len(months)} 个月份复核窗口"
            "（《神峰通考》「岁君月建日辰猜忌者，最为刑害」），同样不是事件预测。"
        )

    days: list[dict] = []
    lr = (result.get("timeline") or {}).get("liuri") or {}
    if lr.get("available"):
        pillars = result.get("pillars") or {}
        pos4 = ("年", "月", "日", "时")
        natal_stems = [pillars[p][0] for p in pos4 if p in pillars]
        natal_branches = [pillars[p][1] for p in pos4 if p in pillars]
        day_b = (pillars.get("日") or "  ")[1:]
        month_b = (pillars.get("月") or "  ")[1:]
        day_rule = next((r for r in rules.get("rules") or []
                         if r.get("id") == "ri_chen_ying_qi"), None)
        day_cites = (day_rule or {}).get("citations") or []
        for r in lr.get("rows") or []:
            gz = r.get("ganzhi") or ""
            if len(gz) < 2:
                continue
            rels = relations.detect(natal_stems + [gz[0]],
                                    natal_branches + [gz[1]],
                                    labels=list(pos4) + ["流日"])
            for rel in rels:
                if "流日" not in (rel.get("positions") or []):
                    continue
                if rel.get("type") not in DISTURB:
                    continue
                members = rel.get("members") or ""
                pos = rel.get("positions") or []
                if not ("日" in pos or (day_b and day_b in members)
                        or "月" in pos or (month_b and month_b in members)):
                    continue
                days.append({
                    "date": r.get("date"), "ganzhi": gz,
                    "ten_star": r.get("ten_star"),
                    "year_ganzhi": r.get("year_ganzhi"),
                    "relation": rel.get("type"), "members": members,
                    "positions": pos,
                    "reason": "流日冲刑触及日支／月令，登记为日辰复核窗口",
                    "citations": day_cites,
                    "grade": "应期候补（非事实、非预测）",
                })
                break
        days.sort(key=lambda x: str(x.get("date")))
        days = days[:10]
    if days:
        conclusion += (
            f"开启流日后另列 {len(days)} 个日辰复核窗口"
            "（《神峰通考》「岁君月建日辰猜忌者，最为刑害」、《三命通会》「日辰只取财官为用最亲切」）。"
            "流日是最高粒度，古书「必生灾祸」一类直断不采信，只作引动登记，不是日级事件预测。"
        )
    return {
        "available": True,
        "count": len(rows),
        "candidates": rows[:8],
        "months": months,
        "month_count": len(months),
        "days": days,
        "day_count": len(days),
        "conclusion": conclusion,
        "not_fact": True,
        "falsifiable": False,
        "convention": "只列候补年份／月份／日辰与依据，不写必然事件；不同口径可能给出不同窗口。"
                      "流月窗口须先开启 fine_time.liuyue，流日窗口须先开启 fine_time.liuri；"
                      "流日只登记冲刑引动，不作日级事件预测。",
    }


def _kin_conclusion(ctx: dict, by_id: dict, variant: str) -> str:
    gender_word = {"male": "男", "female": "女"}.get(ctx.get("gender"), "未指定性别")
    role_word = ctx["spouse_role"]
    if ctx.get("gender") == "female":
        base = (
            f"按主口径（{variant}），本盘为女命，{role_word}星＝"
            f"{'、'.join(ctx['spouse_stems'])}（官杀），{ctx['spouse_grade']}，占比 "
            f"{ctx['spouse_share']:.0%}。"
        )
        hits = [i for i in ("nv_shang_guan_fu_bu_zhen", "nv_guan_sha_hun_za",
                            "nv_wu_guan_kan_cai", "nv_shen_ruo_zhong_he") if i in by_id]
        if hits:
            base += "命中条文：" + "；".join(by_id[i].get("reading", "") for i in hits) + "。"
        else:
            base += "未命中明确不利条文，古书无直断，不作推断。"
        return base + "这是按古籍规则的推论，不是对具体人的事实判断。"
    if "cai_duo_shen_ruo" in by_id:
        return (
            f"按主口径（{variant}），本盘为{gender_word}命，{role_word}星＝"
            f"{'、'.join(ctx['spouse_stems'])}，{ctx['spouse_grade']}，占比 "
            f"{ctx['spouse_share']:.0%}。整体读作「偏不利」："
            "妻星明现而日主偏弱，古书归入财多身弱，成家过程偏周折、关系中易失衡；"
            "这是按古籍规则的推论，不是对具体人的事实判断。"
        )
    return (
        f"按主口径，本盘{role_word}星为 {'、'.join(ctx['spouse_stems'])}；"
        "未命中「财多身弱」条，古书无明确不利断语，不作推断。"
    )


def _fortune_conclusion(ctx: dict, by_id: dict) -> str:
    if "cai_duo_shen_ruo_xi_yin_yun" not in by_id:
        return "未命中印运扶身条，古书趋势性断语不足，不判吉凶倾向。"
    wave = (
        f"但第 {ctx.get('luck_step_index')} 步 {ctx.get('luck_step')} 地支冲配偶星所在之支，"
        "趋势有波动，不能写成单纯的吉"
        if ctx.get("luck_chong_spouse_branch") else
        "趋势偏有利，仍须核岁运引动与成败救应"
    )
    return (
        "按主口径，身弱逢印运扶身，古法读作偏有利："
        f"第 {ctx.get('luck_step_index')} 步 {ctx.get('luck_step')} 为印运，"
        "《子平真诠评注》以「财旺用印扶身」解此局，"
        f"《滴天髓阐微》说「运遇生旺扶身之地」；{wave}。"
    )


def _topics(matched: list[dict], kin_conclusion: str, fortune_conclusion: str) -> list[dict]:
    groups: dict[str, list[dict]] = {}
    for r in matched:
        t = r.get("topic", "")
        if "不采信" in t or "不命中" in t:
            continue
        g = TOPIC_GROUP.get(t, t)
        groups.setdefault(g, []).append(r)
    out = []
    for g in TOPIC_ORDER:
        rs = groups.get(g, [])
        if g == "婚姻":
            concl = kin_conclusion
        elif g == "岁运":
            concl = fortune_conclusion
        elif rs:
            readings = "；".join(r.get("reading") or (r.get("claim") or "")[:40]
                                 for r in rs if r.get("tone") != "存疑不采")
            concl = (f"按古籍口径，{g}话题命中 {len(rs)} 条：{readings}。"
                     "以上为规则推论，非事实、不作现实决策依据。")
        else:
            concl = f"{g}话题未命中明确条文，不作推断（不命中条文已登记）。"
        out.append({"topic": g, "conclusion": concl,
                    "matched": [r["id"] for r in rs], "count": len(rs)})
    return out


def build(result: dict, config=None) -> dict:
    """入口；config 为 payload.verdict，可为 dict / bool / None。"""
    if isinstance(config, dict):
        cfg = config
    elif isinstance(config, bool):
        cfg = {"enabled": config}
    else:
        cfg = {}
    if not cfg.get("enabled"):
        return {
            "available": False, "enabled": False,
            "reason": "断语层默认关闭；传 payload.verdict.enabled=true 开启"
                      "（Y先生 2026-11-26 授权）。计算层与事实层输出不受影响。",
        }
    rules = _load_rules()
    if not rules:
        return {"available": False, "enabled": True,
                "reason": "data/断语规则.json 不可用，断语层未运行。"}
    reading = _reading(result)
    review = reading.get("review") or {}
    if not review.get("available"):
        return {"available": False, "enabled": True,
                "reason": "复核层不可用，断语层缺输入。"}
    kin = review.get("kin") or {}
    gender = kin.get("gender")
    if not kin.get("available") or gender not in ("male", "female"):
        return {"available": False, "enabled": True,
                "reason": "性别未指定，六亲定位无据；断语层不套用、不猜"
                          "（与大运顺逆口径一致）。男命走财为妻规则集，女命走官杀为夫规则集。"}
    variant = cfg.get("variant") or DEFAULT_VARIANT
    ctx = _context(result, review, variant)
    matched, not_matched = [], []
    for rule in rules.get("rules") or []:
        rg = rule.get("gender", "any")
        if rg not in ("any", gender):
            continue
        item = {
            "id": rule.get("id"), "topic": rule.get("topic"),
            "gender": rg, "school": rule.get("school"),
            "tone": rule.get("tone"), "confidence": rule.get("confidence"),
            "claim": rule.get("claim"), "reading": rule.get("reading"),
            "citations": rule.get("citations") or [],
            "duanyu": duanyu.surface(rule),
            "fact": False, "falsifiable": False,
        }
        (matched if _match(rule.get("when") or {}, ctx) else not_matched).append(item)

    by_id = {r["id"]: r for r in matched}
    kin_conclusion = _kin_conclusion(ctx, by_id, variant)
    fortune_conclusion = _fortune_conclusion(ctx, by_id)
    citations = [c for r in matched for c in r["citations"]]
    lib = duanyu.load()
    gender_word = {"male": "男", "female": "女"}[gender]
    return {
        "available": True,
        "enabled": True,
        "version": rules.get("version"),
        "authorization": rules.get("authorization"),
        "scope": rules.get("convention"),
        "adopted_variant": variant,
        "gender_ruleset": gender,
        "variants": rules.get("variants") or [],
        "duanyu": {
            "available": bool(lib.get("ok")),
            "version": lib.get("version"),
            "entry_count": lib.get("entry_count"),
            "linked_rules": sum(1 for r in (rules.get("rules") or [])
                                if r.get("duanyu_id")),
            "filter_note": "语料出处来自 09_断语库（只读）；"
                           "disposition=不采信 条目不进入输出，"
                           "verify=待核 条目只输出书名、不输出篇名与行号。",
            "reason": None if lib.get("ok") else
                      "断语库校验未通过，语料出处未输出：" + "；".join(lib.get("errors") or [])[:200],
        },
        "context": {k: v for k, v in ctx.items()
                    if k not in ("always", "spouse_stems", "children_stems")},
        "kin_conclusion": kin_conclusion,
        "fortune_conclusion": fortune_conclusion,
        "topics": _topics(matched, kin_conclusion, fortune_conclusion),
        "timing": _timing(result, review, rules, ctx),
        "matched": matched,
        "not_matched": not_matched,
        "alternative_variants": [
            {"id": "gufa_xianglei",
             "note": "古法象类不分男女，财仍配妻／妾象，但同一十神兼数象，"
                     "不作单一六亲断言；与主口径的差异不强行合并。"},
            {"id": "ditianshui_chanwei",
             "note": "滴天髓以喜神与五行和乱立论（夫妻／女命／性情／疾病各章），"
                     "与主口径直断并列，已随条文登记；辑要是另一套注文系统，不作独立旁证。"},
            {"id": "gender_flip",
             "note": f"本盘按{gender_word}命规则集推论；若性别改判，六亲定位与全部婚姻结论作废，"
                     "须按另一性别规则集重跑。本项目以大运顺逆坐实性别，不猜。"},
        ],
        "caveats": rules.get("caveats") or [],
        "citations": citations,
        "boundary": {
            "fact": False,
            "falsifiable": False,
            "decision_basis": False,
            "no_unique_yongshen": True,
            "no_pillar_change": True,
            "no_pattern_status_change": True,
        },
    }