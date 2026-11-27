# -*- coding: utf-8 -*-
"""把排盘结果、派生候选与古籍检索上下文组装成 AI 解读输入包。

这一层不生成命理结论，也不合成用神；只负责把“可核对的事实、候选与原文”
按 `templates/AI分析输出模板.md` 的八段结构装好，交给外部解释层。
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_PATH = ROOT / "templates" / "AI分析输出模板.md"
AI_VERSION = "1.0.0"

FALLBACK_SECTIONS = [
    (1, "输入与规则核对"),
    (2, "程序排盘结果"),
    (3, "子平格局 / 月令用神"),
    (4, "旺衰扶抑"),
    (5, "调候 / 寒暖燥湿"),
    (6, "病药 / 通关 / 中和"),
    (7, "流派差异"),
    (8, "综合意见"),
]
SECTION_SUMMARY = {
    1: "出生参数、规则集与边界提示",
    2: "四柱、藏干、十神、关系、神煞与大运",
    3: "月令格局候选与章节依据",
    4: "扶助占比与旺衰粗判",
    5: "调候用干、忌干与季节判语",
    6: "病类、药类与从化候补的取舍",
    7: "各取用体系的冲突与原因",
    8: "有据综合，区分原文、注家与推论",
}
CONSTRAINTS = [
    "只复述排盘引擎输出，不重新计算四柱，不自行改动四柱。",
    "格局、调候、病药、从化只是程序候选或粗判，不能当成唯一结论。",
    "“用神”在各书含义不同：不得把不同书的用神合并成一个唯一答案。",
    "同版本族只列首选本；对校本、节本不得当作独立旁证。",
    "引用必须能回查到书名、章节与行号；无检索依据处应明说无据，不得补写古文。",
    "化气成立会改变日主性质；本输入包不据此改写四柱，也不据此改写大运干支。",
    "流年表只登记干支、十神、藏干、所属大运与合冲刑害；不得把形法关系直接断成吉凶。",
    "大运逐步的十神、藏干、地势与原局关系同样只是结构登记；不得据单步大运断吉凶或应期。",
    "小运／流月／流日只列干支与起止时间，各家起法有异；不得据单月单日干支断吉凶或改算四柱。",
    "岁运引动、位置轻重、合化成败都是规则命中／候补，不是断语；不得据此改写格局状态或合成唯一用神。",
    "附录每条 [chunk_id=...] 是引用主键：evidence 必须原样复制，不得改写、缩写或自造。",
    "复核层只给六亲星结构、喜忌并列、药与原局／岁运的位置关系及引动复核优先级；"
    "不得据此推断六亲吉凶、不得当应期断语、不得合成唯一用神。",
    "六亲星配属三套口径并列，不择一为定论；未指定性别时不得猜配六亲。",
    "断语层是 Y先生授权的解释层推论，非事实、不可证伪、不作现实决策依据；"
    "健康话题只是古法脏腑象类、不是医学诊断，性情话题只是五常象类、不是心理评估；"
    "含价值评判的字眼（主贱、欺夫、使唤人等）不采信，不据以评价具体人。",
]
RULE_SET_NAMES = {
    "ziping_reference": "子平参考规则",
    "alternative_comparison": "对照规则",
}
TIMEZONE_NAMES = {
    "Asia/Shanghai": "北京时间",
    "Asia/Chongqing": "重庆时间",
    "Asia/Harbin": "哈尔滨时间",
    "Asia/Urumqi": "乌鲁木齐时间",
    "Asia/Hong_Kong": "香港时间",
    "Asia/Macau": "澳门时间",
    "Asia/Taipei": "台北时间",
    "UTC": "世界标准时间",
}


def _clip(text: str, limit: int) -> str:
    text = (text or "").strip()
    if limit and len(text) > limit:
        return text[:limit].rstrip() + "……"
    return text


def _template_sections() -> list[dict]:
    try:
        text = TEMPLATE_PATH.read_text(encoding="utf-8")
    except OSError:
        return [{"number": n, "title": title} for n, title in FALLBACK_SECTIONS]
    sections = []
    for line in text.splitlines():
        match = re.match(r"##\s+(\d+)\.\s+(.+)", line.strip())
        if match:
            sections.append({"number": int(match.group(1)), "title": match.group(2).strip()})
    return sections or [{"number": n, "title": title} for n, title in FALLBACK_SECTIONS]


def _pillars(result: dict) -> list[dict]:
    details = result.get("derived", {}).get("pillar_details") or []
    out = []
    for item in details:
        out.append({
            "position": item.get("position"),
            "ganzhi": item.get("ganzhi"),
            "stem": {
                "name": item.get("stem", {}).get("name"),
                "ten_star": item.get("stem", {}).get("ten_star"),
                "element": item.get("stem", {}).get("element"),
                "yin_yang": item.get("stem", {}).get("yin_yang"),
            },
            "branch": {
                "name": item.get("branch", {}).get("name"),
                "element": item.get("branch", {}).get("element"),
                "yin_yang": item.get("branch", {}).get("yin_yang"),
                "terrain": item.get("branch", {}).get("terrain"),
                "hidden_stems": [
                    {"name": h.get("name"), "role": h.get("role"), "ten_star": h.get("ten_star")}
                    for h in item.get("branch", {}).get("hidden_stems", [])
                ],
            },
            "nayin": item.get("nayin"),
        })
    return out


def _chart(result: dict) -> dict:
    derived = result.get("derived", {})
    return {
        "pillars": result.get("pillars"),
        "pillar_details": _pillars(result),
        "day_master": derived.get("day_master"),
        "relations": derived.get("relations", []),
        "shensha": [
            {"name": s.get("name"), "positions": s.get("positions"), "detail": s.get("detail")}
            for s in derived.get("shensha", []) if s.get("present")
        ],
        "kong_wang": derived.get("kong_wang"),
        "xun": derived.get("xun"),
        "fetal_origin": derived.get("fetal_origin"),
        "fetal_breath": derived.get("fetal_breath"),
        "own_sign": derived.get("own_sign"),
        "body_sign": derived.get("body_sign"),
        "element_count": derived.get("element_count"),
    }


def _luck(result: dict, max_steps: int) -> dict | None:
    luck = result.get("luck")
    if not luck:
        return None
    steps = []
    for step in (luck.get("steps") or [])[:max_steps]:
        steps.append({
            "index": step.get("index"),
            "ganzhi": step.get("ganzhi"),
            # 逐步结构必须透传：只留干支与年龄会让第 2 段的大运表退化成
            # “—／无登记”，解释层就看不到十神、藏干与原局关系。
            "ten_star": step.get("ten_star"),
            "hidden_stems": step.get("hidden_stems") or [],
            "nayin": step.get("nayin"),
            "terrain": step.get("terrain"),
            "relations": step.get("relations") or [],
            "shensha": step.get("shensha") or [],
            "start_age": step.get("start_age"),
            "end_age": step.get("end_age"),
            "start_date": step.get("start_date"),
            "end_date": step.get("end_date"),
            "start_time_local": step.get("start_time_local"),
        })
    return {
        "gender": luck.get("gender"),
        "direction": luck.get("direction"),
        "direction_rule": luck.get("direction_rule"),
        "direction_basis": luck.get("direction_basis"),
        "start_age_rule": luck.get("start_age_rule"),
        "start_age_impl": luck.get("start_age_impl"),
        "term_used": luck.get("term_used"),
        "term_used_beijing_time": luck.get("term_used_beijing_time"),
        "interval_readable": luck.get("interval_readable"),
        "start_time_beijing": luck.get("start_time_beijing"),
        "start_time_local": luck.get("start_time_local"),
        "age_convention": luck.get("age_convention"),
        "date_convention": luck.get("date_convention"),
        "steps": steps,
        "total_steps": len(luck.get("steps") or []),
    }


def _hit(hit: dict, text_limit: int = 800) -> dict:
    source = hit.get("source") or {}
    return {
        "citation": hit.get("citation"),
        "chunk_id": hit.get("chunk_id") or source.get("chunk_id"),
        "book": hit.get("book"),
        "chapter": hit.get("chapter"),
        "line_start": hit.get("line_start") or source.get("line_start"),
        "line_end": hit.get("line_end") or source.get("line_end"),
        "role_label": hit.get("role_label"),
        "score": hit.get("score"),
        "phrase_hits": hit.get("phrase_hits"),
        "text": _clip(hit.get("text", ""), text_limit),
    }


def _retrieval(retrieval: dict | None, max_passages: int) -> dict:
    if not retrieval:
        return {
            "available": False,
            "warning": "检索库未连接；本包只含排盘与派生结果，不含原文段落。",
            "groups": [],
            "passages": [],
            "empty_queries": [],
            "schools": {},
            "counts": {"groups": 0, "passages": 0, "empty_queries": 0},
        }
    groups = []
    for group in retrieval.get("groups", []):
        groups.append({
            "school": group.get("school"),
            "school_label": group.get("school_label") or group.get("school"),
            "query": group.get("query"),
            "why": group.get("why"),
            "hits": [_hit(h) for h in group.get("hits", [])],
        })
    passages = [_hit(h, text_limit=1000) for h in retrieval.get("passages", [])[:max_passages]]
    empty = list(retrieval.get("empty_queries", []))
    schools: dict[str, int] = {}
    for group in groups:
        label = group["school_label"] or group["school"] or "未标"
        schools[label] = schools.get(label, 0) + 1
    return {
        "available": True,
        "warning": retrieval.get("warning"),
        "groups": groups,
        "passages": passages,
        "empty_queries": empty,
        "schools": schools,
        "counts": {
            "groups": len(groups),
            "passages": len(passages),
            "empty_queries": len(empty),
        },
        "markdown": retrieval.get("markdown"),
    }


def _rules_lines(result: dict) -> list[str]:
    rules = result.get("rules") or {}
    labels = rules.get("labels") or {}
    def label(key: str) -> str:
        return labels.get(key) or rules.get(key) or "—"
    birth = (result.get("input") or {}).get("birth", {})
    timezone_name = TIMEZONE_NAMES.get(birth.get("timezone"), "自定义时区")
    gender = (result.get("luck") or {}).get("gender") or birth.get("gender")
    gender_text = {"male": "男", "female": "女"}.get(gender, "未指定")
    gender_note = "大运顺逆据此判定" if gender in ("male", "female") else "未指定则不排大运"
    lines = [
        f"- 出生时间：{birth.get('local_datetime')}",
        f"- 历法：{label('input_calendar')}；时区：{timezone_name}",
        f"- 地点：{birth.get('location', {}).get('name')}",
        f"- 性别：{gender_text}（{gender_note}）",
        f"- 规则集：{RULE_SET_NAMES.get(rules.get('rule_set_id'), '程序规则')}，版本 {rules.get('version')}",
        f"- 年界：{label('year_boundary')}；月界：{label('month_boundary')}；日界：{label('day_boundary')}",
        f"- 时辰来源：{label('hour_policy')}；大运顺逆：{label('direction_rule')}；起运换算：{label('start_age_rule')}",
        f"- 真太阳时：{'启用' if rules.get('true_solar_time_enabled') else '未启用'}",
    ]
    warnings = result.get("warnings") or []
    if warnings:
        lines.append("- 边界提示：" + "；".join(str(w.get("message") or "") for w in warnings))
    else:
        lines.append("- 边界提示：无")
    normalized = result.get("normalized_time") or {}
    if normalized:
        lines.append(f"- 计算时间：当地 {normalized.get('calculation_local_time')}；北京时间 {normalized.get('beijing_time')}")
    return lines


def _chart_lines(result: dict) -> list[str]:
    lines = []
    pillars = result.get("pillars") or {}
    lines.append("- 四柱：" + " / ".join(f"{p} {pillars.get(p, '')}" for p in ("年", "月", "日", "时")))
    chart = _chart(result)
    dm = chart.get("day_master") or {}
    lines.append(f"- 日主：{dm.get('name')}（{dm.get('element')}，{dm.get('yin_yang')}）")
    for item in chart["pillar_details"]:
        stem = item["stem"]
        branch = item["branch"]
        hidden = "、".join(
            f"{h['name']}（{h['role']}，{h['ten_star']}）" for h in branch["hidden_stems"])
        lines.append(
            f"- {item['position']}柱 {item['ganzhi']}：{stem['name']}（{stem['ten_star']}，"
            f"{stem['element']}{stem['yin_yang']}）；{branch['name']}（{branch['element']}{branch['yin_yang']}，"
            f"地势{branch['terrain']}；藏 {hidden}）")
    relations = chart.get("relations") or []
    if relations:
        lines.append("- 合冲刑害：" + "；".join(
            f"{r.get('type')} {r.get('members')}（{''.join(r.get('positions', []))}）"
            for r in relations))
    else:
        lines.append("- 合冲刑害：未检出本层登记的合冲刑害破。")
    shensha = chart.get("shensha") or []
    if shensha:
        lines.append("- 出现的神煞：" + "、".join(s.get("name", "") for s in shensha))
    else:
        lines.append("- 出现的神煞：无")
    kw = chart.get("kong_wang") or {}
    day_kong = "／".join(kw.get("day", [])) if isinstance(kw, dict) else kw
    lines.append(f"- 旬空：日空 {day_kong or '—'}；"
                 f"胎元 {chart.get('fetal_origin') or '—'} / 胎息 {chart.get('fetal_breath') or '—'}；"
                 f"命宫 {chart.get('own_sign') or '—'}，身宫 {chart.get('body_sign') or '—'}")
    return lines


def _pattern_lines(reading: dict) -> list[str]:
    pattern = reading.get("pattern") or {}
    lines = [
        f"- 月令：{pattern.get('month_branch')}（{pattern.get('month_name')}），日主 {pattern.get('day_stem')}",
        "- 月令藏干：" + "、".join(
            f"{h.get('stem')}（{h.get('role')}，{h.get('ten_star')}，{'透' if h.get('transparent') else '藏'}）"
            for h in pattern.get("hidden", [])),
    ]
    for item in pattern.get("candidates", []):
        lines.append(
            f"- {item.get('ge')}（{item.get('status')}，权重 {item.get('weight')}）：{item.get('basis')}")
        judge = item.get("judgement")
        if judge and judge.get("available"):
            lines.append(f"  - 成败救应：{judge.get('status')}（{judge.get('confidence')}）；{judge.get('basis')}")
            for key, label in (("cheng_hits", "成"), ("bai_hits", "败"), ("jiu_hits", "救应")):
                hits = judge.get(key) or []
                if hits:
                    lines.append(f"    - {label}：" + "；".join(
                        f"{h.get('label')}（{h.get('check')}）" for h in hits))
        for citation in item.get("citations", []):
            lines.append(f"  - 依据：{citation.get('citation')}｜{_clip(citation.get('quote', ''), 220)}")
    if not pattern.get("candidates"):
        lines.append("- 程序未给出格局候选。")
    lines.append("- 从化候补另见第 6 节；不并入格局结论。")
    lines.append("- 成败救应为规则命中粗判，不是吉凶断语；成中有败、败中有成仍须看救应是否得力。")
    return lines


def _strength_lines(reading: dict) -> list[str]:
    strength = reading.get("strength") or {}
    if not strength:
        return ["- 派生层未提供旺衰粗判。"]
    facts = strength.get("facts") or {}
    roots = facts.get("roots") or []
    return [
        f"- 旺衰粗判：{strength.get('verdict')}（{strength.get('confidence')}）",
        f"- 判据：{strength.get('basis')}（扶助占比 {strength.get('support_ratio', 0):.0%}）",
        f"- 得令：{'是' if facts.get('deling') else '否'}；通根："
        + ("、".join(str(r) for r in roots) if roots else "无"),
        "- 说明：" + (strength.get("note") or "只按十神权重粗判，未计刑冲合会、调候、从化与成败救应。"),
        "- 待核：刑冲合会、调候寒暖、从格/专旺是否成立、岁运引动；不得把粗判当定论。",
    ]


def _climate_lines(reading: dict) -> list[str]:
    climate = reading.get("climate") or {}
    if not climate.get("available"):
        return [f"- 本条调候不可用：{climate.get('note') or '规则数据缺失'}" +
                (f"（参 {climate.get('citation')}）" if climate.get("citation") else "")]
    gods = climate.get("stem_gods") or {}
    def with_god(stem: str) -> str:
        return f"{stem}（{gods.get(stem, '未标')}）"
    primary = "、".join(with_god(s) for s in climate.get("primary", [])) or "—"
    secondary = "、".join(with_god(s) for s in climate.get("secondary", [])) or "—"
    avoid = "、".join(with_god(s) for s in climate.get("avoid", [])) or "—"
    scope_label = {
        "exact": "本版按月单列",
        "combined": "合论·数月同条",
        "inline": "原文夹注",
        "missing": "本版无单列",
    }.get(climate.get("scope"), climate.get("scope"))
    lines = [
        f"- 调候范围：{scope_label}；主用：{primary}；又及：{secondary}；忌：{avoid}",
        f"- 依据：{climate.get('citation')}",
        f"- 判语：{_clip(climate.get('quote', ''), 420)}",
    ]
    if climate.get("months_covered"):
        lines.append("- 合论所辖月支：" + "、".join(str(x) for x in climate["months_covered"]))
    if climate.get("note"):
        lines.append("- 说明：" + str(climate["note"]))
    lines.append("- 待核：调候取用与格局、旺衰、病药是否冲突；分别说明，不合并成唯一用神。")
    return lines


def _bingyao_lines(reading: dict) -> list[str]:
    bingyao = reading.get("bingyao") or {}
    if not bingyao.get("available"):
        return [f"- 病药规则不可用：{bingyao.get('reason') or '数据缺失'}"]
    if not bingyao.get("applicable"):
        return [
            f"- 暂不立病药：{bingyao.get('reason') or '未满足立病条件'}",
            "- 说明：病药不立不等于命局无病，须结合格局、调候、从化与岁运另判。",
        ]
    disease = bingyao.get("disease") or {}
    lines = [
        f"- 病：{disease.get('label')}（{disease.get('group')}，占 {disease.get('share', 0):.0%}）",
        f"- 判据：{bingyao.get('basis')}",
        "- 药：" + "；".join(
            f"{m.get('label')}（{m.get('direction')}，{m.get('status')}）" for m in bingyao.get("medicines", [])),
    ]
    for citation in bingyao.get("citations", []):
        lines.append(f"  - 依据：{citation.get('citation')}｜{_clip(citation.get('quote', ''), 200)}")
    for note in bingyao.get("notes", []):
        lines.append("- 说明：" + str(note))
    return lines


def _conghua_lines(reading: dict) -> list[str]:
    conghua = reading.get("conghua") or {}
    lines = ["### 从化候补（不并入格局结论）"]
    if not conghua.get("available"):
        lines.append("- 从化规则不可用。")
        return lines
    follow = conghua.get("follow")
    special = conghua.get("special")
    transforms = conghua.get("transformations") or []
    if follow:
        lines.append(f"- 从格：{follow.get('type')}（{follow.get('grade')}）；{follow.get('basis')}")
        for reason in follow.get("reasons", []):
            lines.append("  - " + str(reason))
        for blocker in follow.get("blockers", []):
            lines.append("  - 须复核：" + str(blocker))
    if special:
        lines.append(f"- 专旺：{special.get('name')}（{special.get('grade')}）；{special.get('basis')}")
        for reason in special.get("reasons", []):
            lines.append("  - " + str(reason))
    for item in transforms:
        lines.append(
            f"- 化气：{item.get('pair')}化{item.get('target')}（{item.get('grade')}）；"
            + "；".join(str(r) for r in item.get("reasons", [])[:3]))
    if not (follow or special or transforms):
        lines.append("- 未见明确的从格、专旺或化气候选。")
    if follow or special:
        lines.append("- 从格/专旺候补成立时，病药不立；须先辨成败救应。")
    return lines


def _school_table(result: dict, reading: dict) -> list[str]:
    pattern = reading.get("pattern") or {}
    strength = reading.get("strength") or {}
    climate = reading.get("climate") or {}
    bingyao = reading.get("bingyao") or {}
    conghua = reading.get("conghua") or {}
    pat = "、".join(f"{c.get('ge')}（{c.get('status')}）" for c in pattern.get("candidates", [])) or "—"
    cli = "、".join(climate.get("primary", [])) or "—"
    bing = (bingyao.get("disease") or {}).get("label") or (bingyao.get("reason") or "—")
    cong = "—"
    if conghua.get("follow"):
        cong = conghua["follow"].get("type", "—")
    elif conghua.get("special"):
        cong = conghua["special"].get("name", "—")
    elif conghua.get("transformations"):
        cong = "、".join(f"{t.get('pair')}化{t.get('target')}（{t.get('grade')}）"
                          for t in conghua["transformations"])
    return [
        "| 方法 | 程序给出的候选 | 需要核对 / 可能冲突 |",
        "| --- | --- | --- |",
        f"| 格局 | {pat} | 月令透藏、成格破格、救应、用神变化 |",
        f"| 旺衰 | {strength.get('verdict', '—')}（{strength.get('confidence', '—')}） | 刑冲合会、调候、从化、岁运 |",
        f"| 调候 | {cli} | 与格局、旺衰、病药的取用冲突 |",
        f"| 病药 | {bing} | 药是否原局有、是否须岁运、是否被从化推翻 |",
        f"| 从化 | {cong} | 从格/专旺/化气成败、争合妒合、破格 |",
        "- 要求：逐项写冲突及原因；不得用单一流派结论冒充唯一正确答案。",
    ]


def _review_school_lines(reading: dict) -> list[str]:
    """第 7 节：复核层详细素材与自动裁定。"""
    rv = reading.get("review") or {}
    if not rv.get("available"):
        return []
    kin, pref = rv.get("kin") or {}, rv.get("preference") or {}
    med, act = rv.get("medicine") or {}, rv.get("activation_review") or {}
    out = ["", "**复核层（结构登记，非断语）**", ""]
    if kin.get("available"):
        hidden = "、".join(f"{h['stem']}（{h['ten_star']}）"
                          for h in kin.get("day_hidden") or []) or "—"
        out.append(f"- 六亲星结构：性别 {kin['gender']}（取自 {kin['gender_source']}）；"
                   f"日支 {kin.get('day_branch')} 藏 {hidden}；"
                   f"日支形法关系 {len(kin.get('day_relations') or [])} 条。")
        out.append(f"  - 宫位：{kin.get('palace_note')}")
        spouse = "夫" if kin["gender"] == "female" else "妻"
        for v in kin.get("variants") or []:
            rows = [x for x in v.get("roles") or [] if x["role"] == spouse]
            if not rows:
                continue
            x = rows[0]
            out.append(f"  - {v['name']}：{spouse}＝{'、'.join(x['gods'])}"
                       f"（{'、'.join(x['stems'])}），{x['grade']}，占比 {x['share']:.0%}；"
                       f"{v.get('citation')} [chunk_id={v.get('chunk_id')} "
                       f"L{v.get('line_start')}-L{v.get('line_end')}]")
        for d in (kin.get("disputes") or [])[:2]:
            out.append(f"  - 口径冲突：{d.get('topic')}——{_clip(d.get('detail', ''), 130)}")
    else:
        out.append(f"- 六亲星结构：{kin.get('reason')}")
    out.append("- 取用体系并列（不合成唯一用神）：")
    for s in pref.get("systems") or []:
        out.append(f"  - {s['name']}：取 {'、'.join(s.get('take_stems') or []) or '—'}"
                   f"（{'、'.join(s.get('take_gods') or []) or '—'}）；"
                   f"忌 {'、'.join(s.get('avoid_stems') or []) or '—'}；"
                   f"{_clip(s.get('basis', ''), 150)}")
    out.append(f"  - 交叉冲突 {pref.get('conflict_count', 0)} 条：")
    for c in pref.get("conflicts") or []:
        out.append(f"    - {c.get('detail')}")
    out.append(f"  - {pref.get('same_name_note')}")
    if med.get("available"):
        out.append(f"- 药是否得力：{med.get('overall')}；{med.get('convention')}")
        for m in med.get("items") or []:
            out.append(f"  - {m.get('label')}（rank {m.get('rank')}，{m.get('condition')}）："
                       f"{m.get('status')}；药干 {'、'.join(m.get('stems') or [])}；"
                       f"天干合 {len(m.get('combined') or [])} 条、"
                       f"冲刑害破 {len(m.get('disturbed') or [])} 条、"
                       f"岁运出现 {m.get('suiyun_total', 0)} 处（只登记，不判应期）。")
    else:
        out.append(f"- 药是否得力：{med.get('reason')}")
    if act.get("available"):
        out.append(f"- 引动复核优先级：{act.get('total')} 条；"
                   f"{'；'.join(act.get('priority_legend') or [])}；{act.get('convention')}")
        for it in (act.get("items") or [])[:5]:
            ref = it.get("ref") or {}
            out.append(f"    - P{it.get('priority')} {it.get('level')} {it.get('ganzhi')}"
                       f"（{ref.get('year') or ref.get('step') or '—'}）："
                       f"{it.get('relation')} → {it.get('priority_reason')}")
    out.append(f"- 边界：{(rv.get('boundary') or {}).get('note')}")
    final = reading.get("adjudication") or {}
    if final.get("available"):
        pattern = final.get("pattern") or {}
        systems = final.get("system_priority") or {}
        rescue = final.get("rescue") or {}
        medicine = final.get("medicine") or {}
        hehua = final.get("hehua") or {}
        out += [
            "",
            "**自动最终裁定（当前规则集）**",
            f"- 格局：{pattern.get('pattern')} → {pattern.get('status')}（{pattern.get('confidence')}）。",
            f"- 救应：{rescue.get('label')}（{rescue.get('confidence')}）；{rescue.get('reason')}",
            f"- 体系优先：{systems.get('selected_name') or '无可选体系'}；"
            f"取 {'、'.join(systems.get('selected_stems') or []) or '—'}；"
            f"冲突 {systems.get('conflict_count', 0)} 条。",
            f"- 病药：{medicine.get('label') or medicine.get('status') or '—'}（{medicine.get('confidence', '—')}）。",
            f"- 合化：{hehua.get('overall')}（{hehua.get('confidence')}）。",
            f"- 边界：{(final.get('boundary') or {}).get('note')}",
        ]
    return out


def _review_tail_lines(reading: dict) -> list[str]:
    """尾部保留区：截断后解释层仍能看到的复核层精简版。"""
    rv = reading.get("review") or {}
    if not rv.get("available"):
        return []
    kin, pref = rv.get("kin") or {}, rv.get("preference") or {}
    med, act = rv.get("medicine") or {}, rv.get("activation_review") or {}
    lines = [
        "", "## 复核层素材（结构登记，非断语）", "",
        "> 长提示词按预算截断时第 3–7 段可能被切；本块与「使用约束」「可引用书证索引」一并保留。",
        "",
    ]
    if kin.get("available"):
        spouse = "夫" if kin["gender"] == "female" else "妻"
        rows = []
        for v in kin.get("variants") or []:
            hit = [x for x in v.get("roles") or [] if x["role"] == spouse]
            if hit:
                rows.append(f"{v['id']}：{spouse}＝{'、'.join(hit[0]['gods'])}"
                            f"（{'、'.join(hit[0]['stems'])}，{hit[0]['grade']}，{hit[0]['share']:.0%}）")
        lines.append(f"- 六亲：性别 {kin['gender']}；三套口径并列，不择一：{'；'.join(rows) or '—'}。"
                     f"日支 {kin.get('day_branch')} 为解释层所谓配偶宫，本层只登记藏干与关系。")
        lines.append("- 六亲定位只作结构登记，不推断具体六亲吉凶；口径冲突见第 7 节。")
    else:
        lines.append(f"- 六亲：{kin.get('reason')}")
    parts = [f"{s['name']} 取 {'、'.join(s.get('take_stems') or []) or '—'}"
             f"／忌 {'、'.join(s.get('avoid_stems') or []) or '—'}"
             for s in pref.get("systems") or []]
    lines.append(f"- 喜忌并列：{'；'.join(parts)}。交叉冲突 {pref.get('conflict_count', 0)} 条；"
                 "四套「用神」同名异实，程序不合成唯一答案。")
    lines.append(f"- 药：{med.get('overall') if med.get('available') else med.get('reason')}；"
                 "药名对上不等于药已得力，是否须待岁运仍须复核，本层不判吉凶、不判应期。")
    res = rv.get("rescue") or {}
    if res.get("available"):
        ritems = "；".join(f"{it.get('label')}→{it.get('grade')}"
                           for it in (res.get("items") or [])[:4])
        lines.append(f"- 救应得力：{res.get('overall')}（{res.get('pattern')} "
                     f"{res.get('pattern_status')}）；{ritems or '未命中救应条'}。"
                     "救应神被伤亦是破格，但是否真破须结合位置与岁运人工裁定，本层不改格局 status。")
    lines.append(f"- 岁运引动：{act.get('total', 0)} 条，按触及月令／日支／六亲星排复核优先级；"
                 "优先级不是应期，也不是吉凶断语。")
    lines.append(f"- 边界：{(rv.get('boundary') or {}).get('note')}")
    final = reading.get("adjudication") or {}
    if final.get("available"):
        pattern = final.get("pattern") or {}
        systems = final.get("system_priority") or {}
        rescue = final.get("rescue") or {}
        hehua = final.get("hehua") or {}
        lines.append(f"- 自动最终裁定：格局 {pattern.get('status')}；救应 {rescue.get('label')}；"
                     f"取用优先 {systems.get('selected_name') or '—'}（"
                     f"{'、'.join(systems.get('selected_stems') or []) or '—'}）；"
                     f"合化 {hehua.get('overall')}。")
        lines.append("- 自动裁定只代表当前规则集的程序结果，不等于跨流派共识或现实事实。")
    return lines


def _verdict_tail_lines(reading: dict) -> list[str]:
    """断语层（显式开启时才有）：尾部保留区，明确标为非事实推论。"""
    v = reading.get("verdict") or {}
    if not v.get("available"):
        return []
    matched = "、".join(x["id"] for x in v.get("matched") or []) or "无"
    unmatched = "、".join(x["id"] for x in v.get("not_matched") or []) or "无"
    b = v.get("boundary") or {}
    lines = [
        "", "## 断语层（Y先生 2026-11-26 授权；解释层推论，非事实）", "",
        f"> {v.get('scope')}", "",
        f"- 采用口径：`{v.get('adopted_variant')}`；性别规则集：{v.get('gender_ruleset')}"
        "（男命财为妻／女命官杀为夫）；不同口径结论可能不同，不强行合并。",
        f"- 六亲／婚姻：{v.get('kin_conclusion')}",
        f"- 趋势：{v.get('fortune_conclusion')}",
    ]
    topic_bits = []
    for t in v.get("topics") or []:
        if t.get("topic") in ("婚姻", "岁运"):
            continue
        if t.get("count"):
            first = (t.get("conclusion") or "").split("：", 1)[-1]
            topic_bits.append(f"{t['topic']}＝{first[:38]}")
        else:
            topic_bits.append(f"{t['topic']}＝未命中")
    if topic_bits:
        lines.append("- 各主题（古籍推论，非事实、非医学／心理判断）：" + "；".join(topic_bits) + "。")
    timing = v.get("timing") or {}
    lines.append(f"- 应期候补：{timing.get('conclusion')}")
    if timing.get("months"):
        lines.append("  - 流月窗口：" + "、".join(
            f"{m.get('ganzhi')}({m.get('start_date')}~{m.get('end_date')})"
            for m in timing["months"][:6]) + "。")
    if timing.get("days"):
        lines.append("  - 流日窗口（最高粒度，只登记冲刑引动、不作日级事件预测）：" + "、".join(
            f"{d.get('ganzhi')}({d.get('date')},{d.get('relation')})"
            for d in timing["days"][:8]) + "。")
    lines += [
        f"- 命中条文：{matched}；未命中（登记防套公式）：{unmatched}。",
        f"- 标记：fact={str(b.get('fact')).lower()}、"
        f"falsifiable={str(b.get('falsifiable')).lower()}、"
        f"decision_basis={str(b.get('decision_basis')).lower()}；"
        "不得把本层写成事实、预测或现实决策依据。",
    ]
    return lines


def _fine_time_lines(result: dict) -> list[str]:
    """第 2 段：细时间粒度作为结构摘要接入，只列干支与起止时间。"""
    timeline = result.get("timeline") or {}
    enabled = timeline.get("enabled") or {}
    if not any(enabled.values()):
        return ["- 细时间粒度：未开启（本盘无小运／流月／流日数据）。"]
    out = ["- 细时间粒度（只列干支与起止时间，不判吉凶）："]
    xy = timeline.get("xiaoyun") or {}
    if enabled.get("xiaoyun"):
        if xy.get("available"):
            out.append(f"  - 小运：{xy.get('direction')}，{xy.get('count')} 步"
                       f"（起运虚岁 {xy.get('start_age')}）；{xy.get('convention')}")
            out.append("    - " + "、".join(
                f"{r['age']}岁 {r['ganzhi']}" for r in (xy.get("rows") or [])[:6]))
        else:
            out.append(f"  - 小运：未生成（{xy.get('reason')}）")
    ly = timeline.get("liuyue") or {}
    if enabled.get("liuyue") and ly.get("available"):
        out.append(f"  - 流月：{ly.get('count')} 月，年界{ly.get('boundary_label')}；{ly.get('convention')}")
        out.append("    - " + "、".join(
            f"{r['ganzhi']}({r['start_date']}~{r['end_date']})" for r in (ly.get("rows") or [])[:6]))
    lr = timeline.get("liuri") or {}
    if enabled.get("liuri") and lr.get("available"):
        out.append(f"  - 流日：{lr.get('count')} 天，日界{lr.get('day_boundary')}，"
                   f"时区{lr.get('timezone')}；{lr.get('convention')}")
        out.append("    - " + "、".join(
            f"{r['date']} {r['ganzhi']}" for r in (lr.get("rows") or [])[:6]))
    out.append(f"- 细粒度口径提醒：{timeline.get('note')}")
    return out


def _judgement_lines(reading: dict) -> list[str]:
    """第 3 段：判断层原始素材与自动最终裁定。"""
    j = reading.get("judgement") or {}
    if not j.get("available"):
        return []
    activation = j.get("activation") or {}
    position = j.get("position") or {}
    hehua = j.get("hehua") or {}
    out = ["- 判断层补细（规则命中／候补层，不是断语，不改写格局状态）：",
           f"  - 岁运引动：{activation.get('count')} 条，主候选格 {activation.get('pattern')}；"
           f"{activation.get('convention')}"]
    for item in (activation.get("items") or [])[:5]:
        ref = item.get("ref") or {}
        out.append(f"    - {item.get('level')} {item.get('ganzhi')}"
                   f"（{ref.get('year') or ref.get('step') or '—'}）："
                   f"{item.get('relation')} → {item.get('effect')}")
    out.append(f"  - 位置轻重：{position.get('count')} 条；{position.get('convention')}")
    for item in (position.get("items") or [])[:4]:
        out.append(f"    - {item.get('aspect')}（{item.get('weight')}）：{item.get('observation')}")
    out.append(f"  - 合化成败：{hehua.get('count')} 条；{hehua.get('convention')}")
    for item in (hehua.get("items") or [])[:4]:
        out.append(f"    - {item.get('pair')} 化{item.get('element')}："
                   f"{item.get('verdict')}；{item.get('reason')}")
    final = reading.get("adjudication") or {}
    if final.get("available"):
        pattern = final.get("pattern") or {}
        systems = final.get("system_priority") or {}
        rescue = final.get("rescue") or {}
        hh_final = final.get("hehua") or {}
        out += [
            "- 自动最终裁定（当前规则集的确定性程序结果，不等于跨流派共识）：",
            f"  - 格局：{pattern.get('pattern')} → {pattern.get('status')}（置信度 {pattern.get('confidence')}）。",
            f"  - 救应：{rescue.get('label')}（{rescue.get('confidence')}）；{rescue.get('reason')}",
            f"  - 取用优先：{systems.get('selected_name') or '无可选体系'}；"
            f"取 {'、'.join(systems.get('selected_stems') or []) or '—'}；"
            f"体系冲突 {systems.get('conflict_count', 0)} 条。",
            f"  - 合化：{hh_final.get('overall')}（{hh_final.get('confidence')}）。",
        ]
        for item in (final.get("activation") or {}).get("items") or []:
            ref = item.get("ref") or {}
            out.append(f"  - 岁运裁定：{item.get('level')} {item.get('ganzhi')}"
                       f"（{ref.get('year') or ref.get('step') or '—'}）→ {item.get('decision')}。")
    for note in j.get("notes") or []:
        out.append(f"  - {note}")
    return out


def _evidence_entries(result: dict, retrieval: dict) -> list[tuple[str, str, int, int]]:
    """可引用书证索引的条目源：把检索段落与派生引文的 chunk_id / 行号一次性列全。

    附录只列检索 passages，派生引文（格局、调候、病药、从化）虽在正文里
    出现 citation，却没有 chunk_id，模型会拿「章节号」自造 ID，导致回查失败。
    本表放在提示词末尾，避免被长文本预算截断。
    """
    entries: list[tuple[str, str, int, int]] = []
    seen: set[tuple[str, int, int]] = set()

    def add(citation, chunk_id, source: dict | None = None,
            start=None, end=None) -> None:
        source = source or {}
        cid = chunk_id or source.get("chunk_id")
        if not cid or not citation:
            return
        ls = int(start if start is not None else (source.get("line_start") or 0))
        le = int(end if end is not None else (source.get("line_end") or 0))
        key = (str(cid), ls, le)
        if key in seen:
            return
        seen.add(key)
        entries.append((str(cid), str(citation), ls, le))

    for passage in retrieval.get("passages") or []:
        add(passage.get("citation"), passage.get("chunk_id"),
            start=passage.get("line_start"), end=passage.get("line_end"))
    reading = (result.get("derived") or {}).get("reading") or {}
    for candidate in (reading.get("pattern") or {}).get("candidates") or []:
        for item in candidate.get("citations") or []:
            add(item.get("citation"), item.get("chunk_id"), item.get("source"))
    derived_items = ([reading.get("climate") or {}]
                     + list((reading.get("bingyao") or {}).get("citations") or [])
                     + list((reading.get("conghua") or {}).get("citations") or []))
    for item in derived_items:
        if isinstance(item, dict):
            add(item.get("citation"), item.get("chunk_id"), item.get("source"))
    # 断语层命中引文优先于复核层入索引：断语是模型要引用的推论依据，
    # 复核层是结构登记（提示词已禁止据此推断），排在后面被 80 条上限截掉影响较小。
    verdict = reading.get("verdict") or {}
    if verdict.get("available"):
        for rule in verdict.get("matched") or []:
            for item in rule.get("citations") or []:
                add(item.get("citation"), item.get("chunk_id"), item)
    for item in (reading.get("review") or {}).get("citations") or []:
        add(item.get("citation"), item.get("chunk_id"), item)
    return entries


def _evidence_index(result: dict, retrieval: dict) -> list[str]:
    """渲染「可引用书证索引」表；与 _evidence_entries 同源，回查集合据此同步。"""
    entries = _evidence_entries(result, retrieval)
    lines = ["## 可引用书证索引", "",
             "> evidence 的 chunk_id 与行号只能从下表复制；禁止用章节号自造 ID。",
             "", "| chunk_id | 引用 | 行号 |", "|---|---|---|"]
    rendered = entries[:80]
    for cid, citation, ls, le in rendered:
        lines.append(f"| `{cid}` | {str(citation).replace('|', '/')} | L{ls}-L{le} |")
    lines += ["", f"共 {len(rendered)} 条；未列入的书证不得引用。"]
    return lines


def _appendix(retrieval: dict) -> list[str]:
    lines = ["## 附录：检索原文", ""]
    if not retrieval.get("available"):
        lines.append("> " + retrieval.get("warning", "检索库不可用"))
        return lines
    lines.append("> 下列原文按检索式分组，供核对；同版本族只列首选本，不得把对校本、节本当独立旁证。")
    lines.append("> 引用时 evidence.chunk_id 必须原样复制每条方括号内的 chunk_id，"
                 "line_start / line_end 取同一括号内的行号；不得改写、缩写或自造 ID。")
    lines.append("")
    selected = {(p.get("chunk_id") or p.get("citation")) for p in retrieval.get("passages", [])}
    for group in retrieval.get("groups", []):
        hits = [h for h in group.get("hits", [])
                if (h.get("chunk_id") or h.get("citation")) in selected]
        if not hits:
            continue
        lines.append(f"### {group.get('school_label')}｜检索式「{group.get('query')}」")
        lines.append(f"*依据：{group.get('why')}*")
        lines.append("")
        for hit in hits:
            chunk = hit.get("chunk_id") or "—"
            line_start = hit.get("line_start") or 0
            line_end = hit.get("line_end") or 0
            lines.append(f"- **{hit.get('citation')}**（{hit.get('role_label') or '未标角色'}）"
                         f"　`[chunk_id={chunk} L{line_start}-L{line_end}]`")
            lines.append(f"  > {hit.get('text')}")
            lines.append("")
    if retrieval.get("empty_queries"):
        lines.append("### 未检到依据的检索式")
        for item in retrieval["empty_queries"]:
            lines.append(f"- 「{item.get('query')}」（{item.get('school')}）：{item.get('why')}")
    return lines


def _prompt(result: dict, reading: dict, retrieval: dict, sections: list[dict],
            luck: dict | None) -> str:
    lines = [
        "# 子平四柱智能解读输入包",
        "",
        "> 本文件由程序按八段式分析模板组装。它只提供事实、候选与原文，不提供模型结论。",
        "",
    ]
    for section in sections:
        lines.append(f"## {section['number']}. {section['title']}")
        lines.append("")
        if section["number"] == 1:
            lines += _rules_lines(result)
        elif section["number"] == 2:
            lines += _chart_lines(result)
            if luck:
                rule_labels = (result.get("rules") or {}).get("labels") or {}
                lines.append(f"- 大运：{luck.get('direction')}（{rule_labels.get('direction_rule', luck.get('direction_rule'))}）；"
                             f"起运 {luck.get('start_time_beijing')}；{luck.get('interval_readable')}")
                for step in luck.get("steps", [])[:8]:
                    hidden = "、".join(
                        f"{h.get('name')}（{h.get('ten_star')}）"
                        for h in (step.get("hidden_stems") or [])
                    ) or "—"
                    rel_text = "；".join(
                        f"{r.get('type')} {r.get('members')}"
                        f"（{'·'.join(r.get('positions', []))}）"
                        for r in (step.get("relations") or [])
                    ) or "无登记"
                    shensha = "、".join(s.get("name", "") for s in (step.get("shensha") or [])) or "无"
                    lines.append(
                        f"  - 第{step.get('index')}步 {step.get('ganzhi')}："
                        f"{step.get('ten_star') or '—'}；藏 {hidden}；纳音 {step.get('nayin') or '—'}；"
                        f"地势 {step.get('terrain') or '—'}；"
                        f"{step.get('start_age')}–{step.get('end_age')} 岁，{step.get('start_date')} 起；"
                        f"与原局关系 {rel_text}；常用神煞 {shensha}")
            else:
                lines.append("- 大运：未计算（可能未指定性别或未请求大运）。")
            liunian = result.get("liunian") or {}
            rows = liunian.get("rows") or []
            if rows:
                lines.append(f"- 流年：{liunian.get('start_year')}–{liunian.get('end_year')}；"
                             f"按{liunian.get('boundary_label', '立春')}换年；"
                             f"{liunian.get('age_convention', '')}")
                for row in rows[:10]:
                    luck_text = row.get("luck_status", "")
                    if row.get("luck_steps"):
                        luck_text = "、".join(
                            f"第{s.get('index')}步 {s.get('ganzhi')}" for s in row["luck_steps"])
                    rel_text = "；".join(
                        f"{r.get('type')} {r.get('members')}"
                        f"（{'·'.join(r.get('positions', []))}）"
                        for r in (row.get("relations", {}).get("natal") or [])
                    ) or "无登记"
                    lines.append(f"  - {row.get('year')} {row.get('ganzhi')}（{row.get('age')}岁）："
                                 f"大运 {luck_text or '—'}；原局关系 {rel_text}")
            else:
                lines.append("- 流年：未生成。")
            lines += _fine_time_lines(result)
        elif section["number"] == 3:
            lines += _pattern_lines(reading)
            lines += _judgement_lines(reading)
            lines.append("- 复核层（六亲结构／喜忌并列／药得力／引动优先级）见第 7 节与末尾"
                         "「复核层素材」；均为结构登记，不是断语。")
        elif section["number"] == 4:
            lines += _strength_lines(reading)
        elif section["number"] == 5:
            lines += _climate_lines(reading)
        elif section["number"] == 6:
            lines += _bingyao_lines(reading)
            lines.append("")
            lines += _conghua_lines(reading)
        elif section["number"] == 7:
            lines += _school_table(result, reading)
            lines += _review_school_lines(reading)
        elif section["number"] == 8:
            lines += [
                "- 只综合前面有依据的内容；不得用模板外的自造结论补空。",
                "- 明确区分：古籍原文明确说了什么；注家或后世流派怎样解释；模型根据材料作出的推论；哪些地方无法确定。",
                "- 若格局、旺衰、调候、病药、从化互相冲突，逐条写出冲突点与原因，不强行合并。",
                "- 流年只按表列结构；不得据单年合冲直接断吉凶，须结合大运、原局与原文依据。",
                "- 程序留下的边界提示必须回应；边界不确定处不得伪造确定结论。",
                "- 末尾必须列出“无据/不确定”的条目；不得声称程序给出了唯一用神。",
                "- 小运／流月／流日只按表复述干支与起止；不得据单月单日干支断吉凶，也不得据此改算四柱或大运。",
        "- 岁运引动、位置轻重、合化成败先保留原始规则命中；自动裁定只代表当前规则集的程序结果，不得冒充跨流派共识或现实事实。",
                "- 复核层六亲结构、喜忌并列、药得力与引动优先级只作复核素材；不得据此推断六亲吉凶、不得当应期断语、不得合成唯一用神。",
            ]
        lines.append("")
    lines += _appendix(retrieval)
    lines += ["", "## 使用约束", ""]
    for index, item in enumerate(CONSTRAINTS, 1):
        lines.append(f"{index}. {item}")
    lines.append("")
    lines += _review_tail_lines(reading)
    lines += _verdict_tail_lines(reading)
    lines += _evidence_index(result, retrieval)
    return "\n".join(lines)


def build_ai_input(result: dict, retrieval: dict | None = None,
                   max_luck_steps: int = 8, max_passages: int = 18) -> dict:
    """组装 AI 输入包；`retrieval` 为 08_检索库的 build_context 结果，可为 None。"""
    reading = result.get("derived", {}).get("reading") or {}
    chart = _chart(result)
    luck = _luck(result, max_luck_steps)
    evidence = _retrieval(retrieval, max_passages)
    sections = _template_sections()
    prompt = _prompt(result, reading, evidence, sections, luck)
    liunian = result.get("liunian") or {}
    timeline = result.get("timeline") or {}
    judgement = reading.get("judgement") or {}
    review = reading.get("review") or {}
    xy, ly, lr = (timeline.get(k) or {} for k in ("xiaoyun", "liuyue", "liuri"))
    act, pos, hh = (judgement.get(k) or {}
                    for k in ("activation", "position", "hehua"))
    r_kin, r_pref = (review.get("kin") or {}), (review.get("preference") or {})
    r_med, r_act = (review.get("medicine") or {}), (review.get("activation_review") or {})
    r_res = review.get("rescue") or {}
    r_verdict = reading.get("verdict") or {}
    adjudication = reading.get("adjudication") or {}
    coverage = {
        "sections": len(sections),
        "passages": evidence["counts"]["passages"],
        "groups": evidence["counts"]["groups"],
        "empty_queries": evidence["counts"]["empty_queries"],
        "retrieval_available": evidence["available"],
        "derived_available": bool(reading.get("available")),
        "warnings": len(result.get("warnings") or []),
        "prompt_chars": len(prompt),
        "liunian_years": len(liunian.get("rows") or []),
        "xiaoyun_steps": int(xy.get("count") or 0),
        "liuyue_months": int(ly.get("count") or 0),
        "liuri_days": int(lr.get("count") or 0),
        "activation_hits": int(act.get("count") or 0),
        "position_hits": int(pos.get("count") or 0),
        "hehua_hits": int(hh.get("count") or 0),
        "review_kin_roles": sum(len(v.get("roles") or [])
                                for v in r_kin.get("variants") or []),
        "review_conflicts": int(r_pref.get("conflict_count") or 0),
        "review_medicine": len(r_med.get("items") or []),
        "review_activations": int(r_act.get("total") or 0),
        "adjudication_available": bool(adjudication.get("available")),
        "adjudication_confidence": (adjudication.get("pattern") or {}).get("confidence", "low"),
    }
    return {
        "available": True,
        "version": AI_VERSION,
        "template": str(TEMPLATE_PATH.relative_to(ROOT)),
        "input": result.get("input"),
        "rules": result.get("rules"),
        "warnings": result.get("warnings", []),
        "pillars": result.get("pillars"),
        "chart": chart,
        "derived": {
            "pattern": reading.get("pattern"),
            "climate": reading.get("climate"),
            "strength": reading.get("strength"),
            "bingyao": reading.get("bingyao"),
            "conghua": reading.get("conghua"),
            "adjudication": adjudication,
            "notes": reading.get("notes", []),
            "sources": reading.get("sources", []),
            "judgement": {
                "available": bool(judgement.get("available")),
                "activation": int(act.get("count") or 0),
                "position": int(pos.get("count") or 0),
                "hehua": int(hh.get("count") or 0),
                "notes": judgement.get("notes") or [],
            },
            "review": {
                "available": bool(review.get("available")),
                "kin_available": bool(r_kin.get("available")),
                "kin_gender": r_kin.get("gender"),
                "kin_variants": len(r_kin.get("variants") or []),
                "preference_conflicts": int(r_pref.get("conflict_count") or 0),
                "medicine_overall": r_med.get("overall") or r_med.get("reason"),
                "rescue_overall": r_res.get("overall"),
                "rescue_items": len(r_res.get("items") or []),
                "activation_priority_total": int(r_act.get("total") or 0),
                "boundary": review.get("boundary") or {},
                "notes": review.get("notes") or [],
            },
            "verdict": {
                "available": bool(r_verdict.get("available")),
                "enabled": bool(r_verdict.get("enabled")),
                "variant": r_verdict.get("adopted_variant"),
                "gender_ruleset": r_verdict.get("gender_ruleset"),
                "matched": len(r_verdict.get("matched") or []),
                "not_matched": len(r_verdict.get("not_matched") or []),
                "topics": len(r_verdict.get("topics") or []),
                "timing_count": int((r_verdict.get("timing") or {}).get("count") or 0),
                "timing_months": int((r_verdict.get("timing") or {}).get("month_count") or 0),
                "timing_days": int((r_verdict.get("timing") or {}).get("day_count") or 0),
                "boundary": r_verdict.get("boundary") or {},
            },
        },
        "luck": luck,
        "liunian": liunian,
        "timeline": {
            "enabled": timeline.get("enabled") or {},
            "xiaoyun": int(xy.get("count") or 0),
            "liuyue": int(ly.get("count") or 0),
            "liuri": int(lr.get("count") or 0),
            "note": timeline.get("note") or "",
        },
        "retrieval": evidence,
        "evidence_index": [
            {"chunk_id": cid, "citation": cit, "line_start": ls, "line_end": le}
            for cid, cit, ls, le in _evidence_entries(result, evidence)[:80]
        ],
        "coverage": coverage,
        "sections": sections,
        "outline": [
            {"number": s["number"], "title": s["title"],
             "summary": SECTION_SUMMARY.get(s["number"], "")}
            for s in sections
        ],
        "constraints": CONSTRAINTS,
        "prompt": prompt,
        "prompt_chars": len(prompt),
        "source_manifest": {
            "engine": result.get("engine_versions"),
            "rule_set": (result.get("rules") or {}).get("rule_set_id"),
            "derived": ["data/格局.json", "data/调候.json", "data/病药.json", "data/从化.json",
                        "data/六亲.json", "data/断语规则.json",
                        "engine/judgement.py", "engine/review.py", "engine/verdict.py",
                        "engine/timeline.py"],
            "retrieval": "08_检索库/context.py::build_context",
            "template": "templates/AI分析输出模板.md",
        },
    }
