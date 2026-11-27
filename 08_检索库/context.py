# -*- coding: utf-8 -*-
"""把排盘结果翻译成检索式，汇总成带引用的上下文，供 AI 解释层使用。

这里只做“按盘面事实发问”，不做格局判定、不合成用神。每个检索式都标明
它服务于哪一流派、依据是盘面的哪一项，便于回溯。
"""
from __future__ import annotations

import sys
from pathlib import Path

LIB_ROOT = Path(__file__).resolve().parent
ENGINE_ROOT = LIB_ROOT.parent / "07_排盘程序"
if str(LIB_ROOT) not in sys.path:
    sys.path.insert(0, str(LIB_ROOT))
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

import retriever  # noqa: E402
from registry import SCHOOLS  # noqa: E402

try:
    from engine import cast  # noqa: E402
except Exception as exc:  # pragma: no cover
    cast = None
    _ENGINE_IMPORT_ERROR = exc

SEASON_BY_BRANCH = {
    "寅": "春", "卯": "春", "辰": "春",
    "巳": "夏", "午": "夏", "未": "夏",
    "申": "秋", "酉": "秋", "戌": "秋",
    "亥": "冬", "子": "冬", "丑": "冬",
}
MONTH_NAME = {
    "寅": "正月", "卯": "二月", "辰": "三月", "巳": "四月", "午": "五月", "未": "六月",
    "申": "七月", "酉": "八月", "戌": "九月", "亥": "十月", "子": "十一月", "丑": "十二月",
}
COMBOS = {
    ("伤官", "正官"): "伤官见官",
    ("七杀", "羊刃"): "煞刃",
    ("正财", "正官"): "财旺生官",
    ("偏财", "正官"): "财旺生官",
    ("正官", "正印"): "官印相生",
    ("七杀", "偏印"): "杀印相生",
    ("食神", "七杀"): "食神制杀",
    ("偏印", "食神"): "枭神夺食",
    ("比肩", "正财"): "比劫夺财",
    ("劫财", "偏财"): "比劫夺财",
}


def chart_facts(result: dict) -> dict:
    pillars = result["pillars"]
    details = {d["position"]: d for d in result["derived"]["pillar_details"]}
    day = result["derived"]["day_master"]
    month_branch = details["月"]["branch"]["name"]
    month_hidden = details["月"]["branch"]["hidden_stems"]
    ten_gods: dict[str, list[str]] = {}
    for pos, d in details.items():
        tg = d["stem"]["ten_star"]
        ten_gods.setdefault(tg, []).append(f"{pos}干")
        for h in d["branch"]["hidden_stems"]:
            ten_gods.setdefault(h["ten_star"], []).append(f"{pos}支{h['name']}")
    shensha = [s["name"] for s in result["derived"].get("shensha", []) if s.get("present")]
    return {
        "pillars": pillars,
        "day_master": f"{day['name']}{day['element']}",
        "day_stem": day["name"],
        "day_element": day["element"],
        "month_branch": month_branch,
        "month_name": MONTH_NAME.get(month_branch, ""),
        "season": SEASON_BY_BRANCH.get(month_branch, ""),
        "month_main_god": month_hidden[0]["ten_star"] if month_hidden else "",
        "month_hidden": [{"stem": h["name"], "ten_star": h["ten_star"]} for h in month_hidden],
        "ten_gods": ten_gods,
        "year_nayin": details["年"]["nayin"],
        "relations": result["derived"].get("relations", []),
        "shensha": shensha,
        "kong_wang": result["derived"].get("kong_wang"),
    }


REL_CORE = {
    "三合半合": "三合", "三合": "三合", "三会": "三会", "六合": "六合",
    "六冲": "六冲", "六害": "六害", "三刑": "三刑", "相刑": "三刑", "相破": "相破",
}


def query_plan(facts: dict) -> list[dict]:
    """按流派分组的检索式，每条都带“为什么问”。"""
    plan: list[dict] = []

    def add(school: str, query: str, why: str) -> None:
        if query and query.strip():
            plan.append({"school": school, "query": query.strip(), "why": why})

    main_god = facts["month_main_god"]
    add("geju", "月令用神", "格局取用的总纲")
    if main_god:
        add("geju", f"{main_god}格", f"月令本气为{main_god}，查该格成破救应")
    if facts["month_name"] and facts["day_stem"]:
        add("tiaohou", f"{facts['month_name']}{facts['day_master']}", "穷通宝鉴按十干配十二月论寒暖")
    add("tiaohou", "寒暖燥湿", "调候的判据")
    add("wangshuai", "得时得地得势", "旺衰三判据")
    add("wangshuai", "身强身弱", "日元强弱的界说")
    add("bingyao", "病药", "命局之病与药")
    add("bingyao", "通关", "两神相战的调解")
    add("gufa", facts["year_nayin"], "年柱纳音，古法取象的入口")

    for pair, phrase in COMBOS.items():
        if pair[0] in facts["ten_gods"] and pair[1] in facts["ten_gods"]:
            add("bingyao", phrase, f"盘中并见{pair[0]}与{pair[1]}")

    for rel in facts["relations"]:
        members = rel.get("members", "")
        core = REL_CORE.get(rel["type"], rel["type"])
        if members:
            add("geju", f"{members}{core}", f"四柱见{rel['type']}（{members}）")

    for name in facts["shensha"][:3]:
        add("gufa", name, "盘中出现的传统神煞")

    # 同一检索式可能重复，按 school+query 去重
    seen = set()
    out = []
    for p in plan:
        key = (p["school"], p["query"])
        if key in seen:
            continue
        seen.add(key)
        out.append(p)
    return out


def build_context(payload: dict, per_query: int = 3, max_passages: int = 26) -> dict:
    if cast is None:  # pragma: no cover
        raise RuntimeError(f"无法导入排盘引擎：{_ENGINE_IMPORT_ERROR}")
    result = cast(payload)
    facts = chart_facts(result)
    plan = query_plan(facts)
    r = retriever.get_retriever()

    groups: list[dict] = []
    passages: dict[str, dict] = {}
    empty: list[dict] = []
    for item in plan:
        res = r.search(item["query"], top_k=per_query, schools=[item["school"]])
        hits = res["hits"]
        if not hits:
            empty.append(item)
            continue
        groups.append({
            "school": item["school"],
            "school_label": SCHOOLS.get(item["school"], item["school"]),
            "query": item["query"],
            "why": item["why"],
            "hits": hits,
        })
        for h in hits:
            passages.setdefault(h["chunk_id"], h)

    ordered = sorted(passages.values(), key=lambda h: h["score"], reverse=True)[:max_passages]
    return {
        "rules": result.get("rules"),
        "input": result.get("input"),
        "pillars": result.get("pillars"),
        "warnings": result.get("warnings", []),
        "facts": facts,
        "plan": plan,
        "groups": groups,
        "passages": ordered,
        "empty_queries": empty,
        "engine_versions": result.get("engine_versions"),
    }


def _fmt_kong(kw) -> str:
    if not kw:
        return "（未计算）"
    if isinstance(kw, dict):
        label = {"day": "日", "year": "年", "month": "月", "hour": "时"}
        parts = []
        for k, v in kw.items():
            if isinstance(v, (list, tuple)):
                parts.append(f"{label.get(k, k)}空 {''.join(v)}")
            else:
                parts.append(f"{label.get(k, k)}空 {v}")
        return "／".join(parts)
    return str(kw)


def to_markdown(ctx: dict, text_limit: int = 600) -> str:
    lines: list[str] = []
    add = lines.append
    add("# 四柱排盘 · 古籍检索上下文\n")
    add("> 由程序生成：排盘结果来自计算引擎，原文段落来自本地古籍检索库。")
    add("> 检索结果是依据材料，不是结论；不得据此合成唯一用神。\n")

    add("## 一、输入与规则\n")
    inp = ctx.get("input") or {}
    birth = inp.get("birth", {}) if isinstance(inp, dict) else {}
    add(f"- 出生时间：{birth.get('local_datetime')}　历法：{birth.get('calendar')}　时区：{birth.get('timezone')}")
    loc = birth.get("location") or {}
    add(f"- 地点：{loc.get('name', '')}（{loc.get('longitude')}, {loc.get('latitude')}）　性别：{birth.get('gender')}")
    rules = ctx.get("rules") or {}
    if isinstance(rules, dict):
        add(f"- 规则集：{rules.get('rule_set_id')}　版本：{rules.get('version')}")
        rv = rules.get("resolved") or rules.get("options") or {}
        if rv:
            add(f"- 年界 {rv.get('year_boundary')}／月界 {rv.get('month_boundary')}／日界 {rv.get('day_boundary')}"
                f"／时辰 {rv.get('hour_policy')}／起运 {rv.get('start_age_rule')}")
    warns = ctx.get("warnings") or []
    add(f"- 边界 warning：{'无' if not warns else '；'.join(w.get('message', '') for w in warns)}\n")

    add("## 二、程序排盘结果（只复述，不在此重算）\n")
    p = ctx["pillars"]
    add("| 年 | 月 | 日 | 时 |")
    add("|---|---|---|---|")
    add(f"| {p['年']} | {p['月']} | {p['日']} | {p['时']} |\n")
    f = ctx["facts"]
    add(f"- 日主：{f['day_master']}　月令：{f['month_branch']}（{f['month_name']}，{f['season']}）　月令本气十神：{f['month_main_god']}")
    add(f"- 年柱纳音：{f['year_nayin']}　旬空：{_fmt_kong(f.get('kong_wang'))}")
    tg = "、".join(f"{k}（{len(v)}处）" for k, v in f["ten_gods"].items())
    add(f"- 十神分布：{tg}")
    if f["relations"]:
        add("- 合冲刑害：" + "；".join(f"{r['type']} {'/'.join(r['positions'])}（{r['members']}）" for r in f["relations"]))
    if f["shensha"]:
        add(f"- 出现的神煞：{'、'.join(f['shensha'])}")
    add("")

    add("## 三、按流派检索到的原文\n")
    for g in ctx["groups"]:
        add(f"### {g['school_label']}　检索式「{g['query']}」")
        add(f"*依据：{g['why']}*\n")
        for h in g["hits"]:
            add(f"- **{h['citation']}**（{h['role_label']}，短语命中 {h['phrase_hits']} 次）")
            body = h["text"].strip().replace("\n", "\n  ")
            if text_limit and len(body) > text_limit:
                body = body[:text_limit].rstrip() + "……"
            add(f"  > {body}\n")
    if ctx["empty_queries"]:
        add("### 未检到依据的检索式\n")
        for e in ctx["empty_queries"]:
            add(f"- 「{e['query']}」（{SCHOOLS.get(e['school'], e['school'])}）：{e['why']}")
        add("")

    add("## 四、使用约束\n")
    add("1. 上列原文来自不同版本族，同族只列首选本；引用时不得把对校本、节本当独立旁证。")
    add("2. 「用神」在各书含义不同：沈孝瞻指月令格局之用神，徐乐吾注又纳入扶抑、病药、调候、专旺、通关。")
    add("3. 检索式只是提问方向，不等于该流派结论；无检索依据处应明说无据，不得补写古文。\n")
    return "\n".join(lines)


if __name__ == "__main__":
    demo = {
        "birth": {
            "local_datetime": "1979-03-14T10:20:00",
            "calendar": "gregorian",
            "timezone": "Asia/Shanghai",
            "location": {"name": "郑州", "latitude": 34.7466, "longitude": 113.6254},
            "gender": "male",
        },
        "rules": "ziping_reference",
    }
    ctx = build_context(demo)
    print(to_markdown(ctx))
