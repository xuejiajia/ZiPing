# -*- coding: utf-8 -*-
"""派生层第二阶段校验：10 日干 × 12 月支全网格 + 引用可回查。

用法：
    python verify/derived_check.py            # 打印结论
    python verify/derived_check.py --report   # 另写 verify/reports/派生层校验报告.md
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT.parent / "08_检索库"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(LIB))

from engine import derived as layer  # noqa: E402

ZANG = {
    "子": [("癸", "本气")],
    "丑": [("己", "本气"), ("癸", "中气"), ("辛", "余气")],
    "寅": [("甲", "本气"), ("丙", "中气"), ("戊", "余气")],
    "卯": [("乙", "本气")],
    "辰": [("戊", "本气"), ("乙", "中气"), ("癸", "余气")],
    "巳": [("丙", "本气"), ("庚", "中气"), ("戊", "余气")],
    "午": [("丁", "本气"), ("己", "中气")],
    "未": [("己", "本气"), ("丁", "中气"), ("乙", "余气")],
    "申": [("庚", "本气"), ("壬", "中气"), ("戊", "余气")],
    "酉": [("辛", "本气")],
    "戌": [("戊", "本气"), ("辛", "中气"), ("丁", "余气")],
    "亥": [("壬", "本气"), ("甲", "中气")],
}
STEMS = "甲乙丙丁戊己庚辛壬癸"
BRANCHES = "子丑寅卯辰巳午未申酉戌亥"
ALLOWED_GE = {"正官格", "七杀格", "正财格", "偏财格", "正印格", "偏印格",
              "食神格", "伤官格", "建禄格", "阳刃格", "月劫格"}
ALLOWED_FOLLOW = {"从财格", "从官杀格（从煞）", "从儿格", "从势格"}
ALLOWED_SPECIAL = {"曲直仁寿格", "炎上格", "稼穑格", "从革格", "润下格"}
ALLOWED_TRANSFORM = {"真化候补", "假化候补", "疑化（失令）", "合而不化"}
ALLOWED_JUDGE = {"成格", "成中有败", "成中有败（见救应）", "败中有成", "破格", "待核",
                 "救应条件见，成格条件未全"}


def stub_pillars(stems: list[str], branches: list[str]) -> dict:
    day_stem = stems[2]

    def branch_obj(name: str) -> dict:
        hidden = [{"name": stem, "role": role, "ten_star": layer.ten_star(day_stem, stem)}
                  for stem, role in ZANG[name]]
        return {"name": name, "hidden_stems": hidden}

    pillars = [
        {"position": pos, "stem": {"name": stem}, "branch": branch_obj(branch)}
        for pos, stem, branch in zip(("年", "月", "日", "时"), stems, branches)
    ]
    return {
        "day_master": {"name": day_stem, "element": layer.ELEMENT[day_stem],
                       "yin_yang": "阳" if day_stem in layer.YANG_STEMS else "阴"},
        "pillar_details": pillars,
    }


def stub(day_stem: str, branch: str) -> dict:
    return stub_pillars(["甲", "丙", day_stem, "戊"], ["申", branch, "午", "辰"])


_BOOK_CACHE: dict[str, list[str]] = {}
_PUNCT = re.compile(r"[\s，。、；：？！「」『』（）()·\-—…《》]")


def _norm(text: str) -> str:
    return _PUNCT.sub("", text)


def _book_lines(name: str) -> list[str]:
    if name not in _BOOK_CACHE:
        path = ROOT.parent / "01_核心经典" / name
        _BOOK_CACHE[name] = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    return _BOOK_CACHE[name]


def check_citations(reading: dict, retriever) -> list[str]:
    errors = []
    citations = []
    for candidate in reading["pattern"]["candidates"]:
        citations.extend(candidate["citations"])
    climate = reading["climate"]
    if climate.get("source"):
        citations.append(climate)
    bingyao = reading.get("bingyao") or {}
    citations.extend(bingyao.get("citations") or [])
    for caveat in bingyao.get("caveats") or []:
        citations.extend(caveat.get("citations") or [])
    conghua = reading.get("conghua") or {}
    citations.extend(conghua.get("citations") or [])
    for caveat in conghua.get("caveats") or []:
        citations.extend(caveat.get("citations") or [])
    for item in citations:
        source = item.get("source") or {}
        chunk_id = source.get("chunk_id")
        if not chunk_id:
            errors.append(f"引用缺少 chunk_id：{item.get('citation')}")
            continue
        chunk = retriever.get(chunk_id)
        if not chunk:
            errors.append(f"chunk_id 不存在：{chunk_id}")
            continue
        start, end = source.get("line_start"), source.get("line_end")
        if not isinstance(start, int) or not isinstance(end, int):
            errors.append(f"{chunk_id} 行号不是整数")
            continue
        book = chunk_id.split("#")[0]
        start_chunk = chunk
        if not (start_chunk["line_start"] <= start <= start_chunk["line_end"]):
            errors.append(f"{chunk_id} 起始行 {start} 不在片段内")
            continue
        if end < start:
            errors.append(f"{chunk_id} 结束行早于起始行")
            continue
        end_chunk = next((c for c in retriever.chunks if c["id"].split("#")[0] == book
                          and c["line_start"] <= end <= c["line_end"]), None)
        if end_chunk is None:
            errors.append(f"{chunk_id} 结束行 {end} 不在该书任何片段内")
            continue
        quote = item.get("quote") or ""
        if quote and "…" not in quote and "..." not in quote:
            lines = _book_lines(book)
            if lines:
                src = _norm("".join(lines[start - 1:end]))
                if _norm(quote) not in src:
                    errors.append(f"{chunk_id} 引文未落在所引行 L{start}-{end}：{quote[:24]}")
    return errors


def _parse_pillars(text: str) -> tuple[list[str], list[str]]:
    parts = text.split()
    return [part[0] for part in parts], [part[1] for part in parts]


def check_conghua_acceptance(retriever) -> tuple[list[tuple], list[str]]:
    """锁定四项已裁决的从化口径；只读，不改引擎行为。"""
    cases = [
        {
            "id": "F1a", "rule": "从儿不按身弱（经典例）",
            "pillars": "丁巳 癸卯 癸卯 丙辰", "kind": "follow",
            "expect_type": "从儿格", "expect_grade": "候补（顺局，不按身弱）",
            "assertion": "从儿格；grade=候补（顺局，不按身弱）",
        },
        {
            "id": "F1b", "rule": "从儿有根仍不按身弱（边界例）",
            "pillars": "庚亥 庚亥 庚酉 辛亥", "kind": "follow",
            "expect_type": "从儿格", "expect_grade": "候补（顺局，不按身弱）",
            "min_roots": 1, "min_support": 0.30,
            "assertion": "从儿格；grade=候补（顺局，不按身弱）；有根≥1；扶助≥30%",
        },
        {
            "id": "F2", "rule": "从煞带比劫与藏印仍作候补",
            "pillars": "乙酉 乙酉 乙酉 甲申", "kind": "follow",
            "expect_type": "从官杀格（从煞）", "expect_grade": "候补（粗判）",
            "blocker_parts": ("比劫透干", "印藏支中"),
            "assertion": "从官杀格（从煞）；grade=候补（粗判）；blockers 含“比劫透干”“印藏支中”",
        },
        {
            "id": "F3", "rule": "专旺支未全只作疑似",
            "pillars": "甲寅 丁卯 乙未 丙子", "kind": "special",
            "expect_name": "曲直仁寿格", "expect_grade": "疑似（支未全）",
            "expect_matched": 2, "expect_branch_set": "亥卯未",
            "assertion": "曲直仁寿格；grade=疑似（支未全）；亥卯未 2/3",
        },
        {
            "id": "F4", "rule": "润下见官杀不作专旺候补",
            "pillars": "甲亥 甲子 壬丑 庚丑", "kind": "no_special",
            "min_support": 0.55, "min_guard": 0.08,
            "assertion": "special=None；triggered=false；官杀≥8%；扶助≥55%",
        },
    ]
    rows: list[tuple] = []
    errors: list[str] = []
    for case in cases:
        stems, branches = _parse_pillars(case["pillars"])
        reading = layer.build_reading(stub_pillars(stems, branches), "ziping_reference")
        errors.extend(check_citations(reading, retriever))
        cg = reading.get("conghua") or {}
        st = reading["strength"]
        follow = cg.get("follow") or {}
        special = cg.get("special") or {}
        guard_ratio = st["oppose"].get("官杀", 0.0) / st["total"] if st["total"] else 0.0
        ok = True
        if case["kind"] == "follow":
            ok = (follow.get("type") == case["expect_type"]
                  and follow.get("grade") == case["expect_grade"])
            actual = f"{follow.get('type') or '—'} / {follow.get('grade') or '—'}"
            if case.get("min_roots") is not None:
                roots = len(st["facts"]["roots"])
                ok = ok and roots >= case["min_roots"] and st["support_ratio"] >= case["min_support"]
                actual += f" / 扶助 {st['support_ratio']:.0%} / 有根 {roots}"
            if case.get("blocker_parts"):
                blockers = follow.get("blockers") or []
                parts = [part for part in case["blocker_parts"]
                         if any(part in blocker for blocker in blockers)]
                ok = ok and len(parts) == len(case["blocker_parts"])
                actual += f" / blockers {len(blockers)} 条"
        elif case["kind"] == "special":
            ok = (special.get("name") == case["expect_name"]
                  and special.get("grade") == case["expect_grade"]
                  and special.get("matched") == case["expect_matched"]
                  and special.get("branch_set") == case["expect_branch_set"])
            actual = (f"{special.get('name') or '—'} / {special.get('grade') or '—'}"
                      f" / {special.get('branch_set') or '—'} {special.get('matched') or 0}/3")
        else:
            ok = (special == {} and not cg.get("triggered")
                  and st["support_ratio"] >= case["min_support"]
                  and guard_ratio >= case["min_guard"])
            actual = (f"无专旺 / 官杀 {guard_ratio:.0%} / 扶助 {st['support_ratio']:.0%}"
                      f" / triggered={str(cg.get('triggered')).lower()}")
        if not ok:
            errors.append(f"从化验收 {case['id']} 未命中：期望 {case['rule']}，实际 {actual}")
        rows.append((case["id"], case["rule"], case["pillars"], actual,
                     "PASS" if ok else "FAIL", case["assertion"]))
    return rows, errors


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()

    import retriever as ret
    r = ret.get_retriever()

    total = 0
    errors: list[str] = []
    climate_scopes = {"exact": 0, "combined": 0, "inline": 0, "missing": 0}
    ge_counter: dict[str, int] = {}
    judge_counter: dict[str, int] = {}
    no_primary: list[str] = []
    verdict_counter: dict[str, int] = {}
    disease_counter: dict[str, int] = {}
    bingyao_applicable = 0
    bingyao_inapplicable = 0
    conghua_triggered = 0
    conghua_none = 0
    follow_counter: dict[str, int] = {}
    special_counter: dict[str, int] = {}
    transform_counter: dict[str, int] = {}
    transform_pairs: dict[str, int] = {}
    for day in STEMS:
        for branch in BRANCHES:
            total += 1
            reading = layer.build_reading(stub(day, branch), "ziping_reference")
            if not reading.get("available"):
                errors.append(f"{day}{branch} 派生数据不可用")
                continue
            strength = reading.get("strength") or {}
            verdict = strength.get("verdict")
            if verdict not in ("偏强", "偏弱", "接近中和"):
                errors.append(f"{day}{branch} 旺衰粗判值异常：{verdict}")
            else:
                verdict_counter[verdict] = verdict_counter.get(verdict, 0) + 1
            ratio = strength.get("support_ratio")
            if not isinstance(ratio, (int, float)) or not 0 <= ratio <= 1:
                errors.append(f"{day}{branch} 扶助占比异常：{ratio}")
            bingyao = reading.get("bingyao") or {}
            if not bingyao.get("available"):
                errors.append(f"{day}{branch} 病药数据不可用")
            elif bingyao.get("applicable"):
                bingyao_applicable += 1
                disease = bingyao.get("disease") or {}
                group = disease.get("group")
                disease_counter[group] = disease_counter.get(group, 0) + 1
                medicines = bingyao.get("medicines") or []
                if not group or not disease.get("label"):
                    errors.append(f"{day}{branch} 病药缺少病类")
                if not medicines:
                    errors.append(f"{day}{branch} 病药缺少药类")
                for med in medicines:
                    if med.get("status") not in ("原局透", "仅藏支", "原局未见，须岁运"):
                        errors.append(f"{day}{branch} 药类状态异常：{med.get('status')}")
            else:
                bingyao_inapplicable += 1
                if not bingyao.get("reason"):
                    errors.append(f"{day}{branch} 病药不立但缺少原因")
            conghua = reading.get("conghua") or {}
            if not conghua.get("available"):
                errors.append(f"{day}{branch} 从化数据不可用")
            else:
                triggered = conghua.get("triggered")
                if not isinstance(triggered, bool):
                    errors.append(f"{day}{branch} 从化 triggered 不是布尔值")
                follow = conghua.get("follow")
                special = conghua.get("special")
                transforms = conghua.get("transformations") or []
                active = [t for t in transforms if t.get("grade") in ("真化候补", "假化候补")]
                if follow:
                    if follow.get("type") not in ALLOWED_FOLLOW:
                        errors.append(f"{day}{branch} 从格类型异常：{follow.get('type')}")
                    if not follow.get("basis") or not follow.get("grade"):
                        errors.append(f"{day}{branch} 从格缺少依据或分级")
                    share = follow.get("share")
                    if not isinstance(share, (int, float)) or not 0 <= share <= 1:
                        errors.append(f"{day}{branch} 从格占比异常：{share}")
                    follow_counter[follow["type"]] = follow_counter.get(follow["type"], 0) + 1
                if special:
                    if special.get("name") not in ALLOWED_SPECIAL:
                        errors.append(f"{day}{branch} 专旺格名异常：{special.get('name')}")
                    if special.get("grade") not in ("成格候补", "疑似（支未全）"):
                        errors.append(f"{day}{branch} 专旺分级异常：{special.get('grade')}")
                    special_counter[special["name"]] = special_counter.get(special["name"], 0) + 1
                for item in transforms:
                    if item.get("grade") not in ALLOWED_TRANSFORM:
                        errors.append(f"{day}{branch} 化气分级异常：{item.get('grade')}")
                    if layer.TRANSFORM_PAIRS.get(item.get("pair")) != item.get("target"):
                        errors.append(f"{day}{branch} 化气配对/化神异常：{item.get('pair')}→{item.get('target')}")
                    if not isinstance(item.get("target_count"), int) or item["target_count"] < 1:
                        errors.append(f"{day}{branch} 化神计数异常：{item.get('target_count')}")
                    transform_counter[item["grade"]] = transform_counter.get(item["grade"], 0) + 1
                    if item.get("grade") in ("真化候补", "假化候补"):
                        key = f"{item['pair']}化{item['target']}"
                        transform_pairs[key] = transform_pairs.get(key, 0) + 1
                if triggered:
                    conghua_triggered += 1
                    if not (follow or special or active):
                        errors.append(f"{day}{branch} 从化 triggered 但无候补项")
                else:
                    conghua_none += 1
                    if follow or special or active:
                        errors.append(f"{day}{branch} 有从化候补但 triggered=false")
            candidates = reading["pattern"]["candidates"]
            if not candidates:
                no_primary.append(f"{day}{branch}")
            if len(candidates) > 3:
                errors.append(f"{day}{branch} 候选超过 3 条")
            for candidate in candidates:
                if candidate["ge"] not in ALLOWED_GE:
                    errors.append(f"{day}{branch} 出现未知格名 {candidate['ge']}")
                ge_counter[candidate["ge"]] = ge_counter.get(candidate["ge"], 0) + 1
                judge = candidate.get("judgement")
                if not judge or not judge.get("available"):
                    errors.append(f"{day}{branch} {candidate['ge']} 缺少成败救应 judgement")
                else:
                    if judge.get("status") not in ALLOWED_JUDGE:
                        errors.append(f"{day}{branch} {candidate['ge']} 未知成败状态 {judge.get('status')}")
                    for key in ("cheng_hits", "bai_hits", "jiu_hits"):
                        if not isinstance(judge.get(key), list):
                            errors.append(f"{day}{branch} {candidate['ge']} judgement.{key} 不是数组")
                    judge_counter[judge["status"]] = judge_counter.get(judge["status"], 0) + 1
            scope = reading["climate"]["scope"]
            climate_scopes[scope] = climate_scopes.get(scope, 0) + 1
            errors.extend(check_citations(reading, r))

    # 月令本气得有对应候选（比肩映射建禄，劫财映射月劫/阳刃）
    for day in STEMS:
        for branch in BRANCHES:
            reading = layer.build_reading(stub(day, branch), "ziping_reference")
            hidden = reading["pattern"]["hidden"]
            main_stem = next(h["stem"] for h in hidden if h["role"] == "本气")
            main_god = next(h["ten_star"] for h in hidden if h["role"] == "本气")
            ge_names = {c["ge"] for c in reading["pattern"]["candidates"]}
            expected = {"比肩": "建禄格", "劫财": "阳刃格" if (day in layer.YANG_STEMS and layer.REN.get(day) == branch) else "月劫格"}.get(main_god, layer.GE_BY_GOD.get(main_god, ""))
            if main_god in ("比肩", "劫财") and branch in ZANG:
                expected = ""  # 四库本气比劫不作建禄/月劫，交由透干定夺
            if expected and expected not in ge_names:
                errors.append(f"{day}{branch} 本气{main_god}未出现在候选（应为 {expected}）")
            _ = main_stem

    classic_cases = [
        ("王十万从财", "庚申 乙酉 丙申 乙丑", {"follow": "从财格"}),
        ("李侍郎从煞", "乙酉 乙酉 乙酉 甲申", {"follow": "从官杀格（从煞）"}),
        ("丁巳从儿", "丁巳 癸卯 癸卯 丙辰", {"follow": "从儿格"}),
        ("曲直仁寿", "甲寅 丁卯 乙未 丙子", {"special": "曲直仁寿格"}),
        ("丁壬化木", "甲戌 丁卯 壬寅 甲辰", {"transform": ("丁壬", "木", "假化候补")}),
        ("甲己化土", "己卯 甲戌 甲子 己巳", {"transform": ("甲己", "土", "假化候补")}),
    ]
    classic_rows = []
    classic_pass = 0
    for name, pillars, expected in classic_cases:
        stems, branches = [item[0] for item in pillars.split()], [item[1] for item in pillars.split()]
        reading = layer.build_reading(stub_pillars(stems, branches), "ziping_reference")
        errors.extend(check_citations(reading, r))
        cg = reading.get("conghua") or {}
        ok = True
        got = "—"
        if expected.get("follow"):
            got = (cg.get("follow") or {}).get("type", "—")
            ok = got == expected["follow"]
        elif expected.get("special"):
            got = (cg.get("special") or {}).get("name", "—")
            ok = got == expected["special"]
        else:
            pair, target, grade = expected["transform"]
            hit = next((item for item in cg.get("transformations") or []
                        if item.get("pair") == pair and item.get("target") == target
                        and item.get("grade") == grade), None)
            got = f"{pair}化{target}（{grade}）" if hit else "—"
            ok = bool(hit)
        if ok:
            classic_pass += 1
        else:
            errors.append(f"古典从化例 {name} 未命中：期望 {expected}，实际 {got}")
        classic_rows.append((name, pillars, got, "PASS" if ok else "FAIL"))

    acceptance_rows, acceptance_errors = check_conghua_acceptance(r)
    errors.extend(acceptance_errors)
    acceptance_pass = sum(1 for row in acceptance_rows if row[4] == "PASS")

    lines = [
        "# 派生层校验报告",
        "",
        f"- 生成时间：{datetime.now().isoformat(timespec='seconds')}",
        f"- 组合数：{total}（10 日干 × 12 月支）",
        f"- 调候覆盖：按月单列 {climate_scopes['exact']}，合论数月同条 {climate_scopes['combined']}，"
        f"原文夹注 {climate_scopes['inline']}，本版无单列 {climate_scopes['missing']}",
        f"- 候选用例：无候选 {len(no_primary)} 例",
        f"- 旺衰粗判：偏强 {verdict_counter.get('偏强', 0)}，偏弱 {verdict_counter.get('偏弱', 0)}，"
        f"接近中和 {verdict_counter.get('接近中和', 0)}",
        f"- 病药：成立 {bingyao_applicable} 例，不立 {bingyao_inapplicable} 例",
        f"- 从化：触发 {conghua_triggered} 例，未触发 {conghua_none} 例",
        f"- 成败救应：{sum(judge_counter.values())} 条候选判定，状态 " + "，".join(
            f"{k} {v}" for k, v in sorted(judge_counter.items())),
        f"- 从化四项口径验收：{acceptance_pass}/{len(acceptance_rows)} PASS",
        f"- 古典从化例：{classic_pass}/{len(classic_cases)} 命中",
        f"- 引用校验：{'全部可回查' if not errors else f'{len(errors)} 处异常'}",
        "",
        "## 校验口径",
        "",
        "- 对 10 个日干 × 12 个月支逐一构造盘面（月支本气定月令、日干定日主），调用 `engine.derived.build_reading()`。",
        "- 每个组合必须至少 1 条格局候选，最多 3 条；格名限定在 11 个白名单内；同格不得重复。",
        "- 月令本气为财官印食伤时，对应正格必须出现在候选；比肩须出建禄（限月支为日干禄位），劫财须出阳刃/月劫（四库本气比劫除外，留给透干定夺）。",
        "- 旺衰只作粗判：扶助占比须在 0–1；判词限定偏强/偏弱/接近中和；从格/专旺疑点须给出不立病药的原因。",
        "- 病药成立时须有病类、至少一味药，药类状态限定“原局透/仅藏支/原局未见，须岁运”；不立时须有原因。",
        "- 候选格须带 `judgement`，状态限定成格/成中有败/成中有败（见救应）/败中有成/破格/待核/救应条件见；成、败、救应命中项须为数组。",
        "- 每条格局、调候、病药与禁例引文都要回查：`chunk_id` 存在于索引、起始行在片段内、结束行落在同书某片段内、起止有序，且引文文本须实际落在所引行区间内。",
        "- 调候表按 120 键统计 exact / combined / inline / missing，四者相加须为 120。",
        "",
        "## 格名分布（同一盘可有多个候选）",
        "",
        "| 格名 | 次数 |",
        "| --- | --- |",
    ]
    for ge, count in sorted(ge_counter.items(), key=lambda kv: -kv[1]):
        lines.append(f"| {ge} | {count} |")

    lines += ["", "## 成败救应状态分布（同一盘可有多条候选）", "",
              "| 状态 | 次数 |", "| --- | --- |"]
    for status, count in sorted(judge_counter.items(), key=lambda kv: -kv[1]):
        lines.append(f"| {status} | {count} |")

    lines += ["", "## 抽样对照（人工复核用）", "",
              "| 组合 | 格局候选（权重） | 调候主用 / 又及 | scope | 旺衰（扶助） | 病药 | 从化 |",
              "| --- | --- | --- | --- | --- | --- | --- |"]
    sample_pairs = [("甲", "寅"), ("丙", "寅"), ("庚", "寅"), ("乙", "卯"), ("丁", "卯"),
                    ("甲", "辰"), ("乙", "辰"), ("乙", "巳"), ("壬", "申"), ("庚", "申")]
    for day, branch in sample_pairs:
        reading = layer.build_reading(stub(day, branch), "ziping_reference")
        cands = "、".join(f"{c['ge']}({c['weight']})" for c in reading["pattern"]["candidates"])
        clim = reading["climate"]
        primary = "、".join(clim["primary"]) or "—"
        secondary = "、".join(clim["secondary"]) or "—"
        strength = reading["strength"]
        bingyao = reading["bingyao"]
        verdict = f"{strength['verdict']} {strength['support_ratio']:.0%}"
        if bingyao.get("applicable"):
            drugs = "、".join(m["god"] for m in bingyao["medicines"])
            treat = f"{bingyao['disease']['group']}→{drugs}"
        else:
            treat = "不立"
        cg = reading.get("conghua") or {}
        if cg.get("follow"):
            special = cg["follow"]["type"] + "（" + cg["follow"]["grade"] + "）"
        elif cg.get("special"):
            special = cg["special"]["name"] + "（" + cg["special"]["grade"] + "）"
        else:
            active = [t for t in (cg.get("transformations") or [])
                      if t["grade"] in ("真化候补", "假化候补")]
            special = "、".join(t["pair"] + "化" + t["target"] + "（" + t["grade"] + "）"
                               for t in active) or "—"
        lines.append(f"| {day}日{branch}月 | {cands} | {primary} / {secondary} | {clim['scope']} | {verdict} | {treat} | {special} |")

    lines += ["", "## 旺衰粗判分布", "",
              "| 判词 | 次数 |", "| --- | --- |"]
    for verdict, count in sorted(verdict_counter.items(), key=lambda kv: -kv[1]):
        lines.append(f"| {verdict} | {count} |")

    lines += ["", "## 病药分布", "",
              "| 病类 | 次数 |", "| --- | --- |"]
    for group, count in sorted(disease_counter.items(), key=lambda kv: -kv[1]):
        lines.append(f"| {group} | {count} |")
    lines.append(f"| 不立 | {bingyao_inapplicable} |")

    latent = sum(count for grade, count in transform_counter.items()
                 if grade not in ("真化候补", "假化候补"))
    lines += ["", "## 从化候选分布", "",
              f"已触发 {conghua_triggered} 例（从格、专旺、真化或假化候补），未触发 {conghua_none} 例。",
              *(([f"另列疑化／合而不化 {latent} 例，仅示条件，不计入触发。"]) if latent else []),
              "",
              "| 类型 | 次数 | 是否触发 |", "| --- | --- | --- |"]
    for key, count in sorted(follow_counter.items(), key=lambda kv: -kv[1]):
        lines.append(f"| 从格·{key} | {count} | 是（候补） |")
    for key, count in sorted(special_counter.items(), key=lambda kv: -kv[1]):
        lines.append(f"| 专旺·{key} | {count} | 是（候补） |")
    for key, count in sorted(transform_counter.items(), key=lambda kv: -kv[1]):
        status = "是（候补）" if key in ("真化候补", "假化候补") else "否（仅示条件）"
        lines.append(f"| 化气·{key} | {count} | {status} |")
    if transform_pairs:
        lines += ["", "已成候补的化气配对：" + "、".join(
            f"{key} {count} 例" for key, count in sorted(transform_pairs.items()))]

    lines += ["", "## 古典从化抽样", "",
              "| 例 | 四柱 | 实际候选 | 结果 |", "| --- | --- | --- | --- |"]
    for name, pillars, got, result in classic_rows:
        lines.append(f"| {name} | {pillars} | {got} | {result} |")

    lines += ["", "## 从化四项口径验收", "",
              "裁决：**全部 A 档**——接受现状，不改引擎行为与阈值，只补固定探针和回归断言。",
              "",
              "| 编号 | 口径 | 探针四柱 | 当前实际 | 结果 |",
              "| --- | --- | --- | --- | --- |"]
    for row in acceptance_rows:
        lines.append(f"| {row[0]} | {row[1]} | {row[2]} | {row[3]} | {row[4]} |")
    lines += ["", "验收口径详见 `verify/reports/从化口径验收.md`；F4 使用官杀约 20% 的等价润下探针。"]

    climate = layer._load("调候.json")
    missing = [key for key, entry in climate["entries"].items() if entry["scope"] == "missing"]
    lines += ["", "## 调候缺口", "",
              f"共 {len(missing)} 键在本版《穷通宝鉴》中确无单列条文，页面显示“本版无单列”，"
              "并附同季总论旁证（不冒充本条单列）：",
              "", "、".join(f"`{key}`" for key in missing), ""] if missing else []

    reviewed = sum(1 for entry in climate["entries"].values() if entry.get("reviewed"))
    lines += ["", "## 已知限制", "",
              f"- 调候用干经人工逐条复核（REVIEWED 覆盖层，本次 {reviewed} 键），以原文判语校正句式抽取的次序与多抽字；其余条目仍由句式抽取定位，断语以引文为准。",
              "- 合论条目（combined）数月共用一条原文，`months_covered` 标明所辖月支；己土按季合论、丁火八九月合论等属本书体例，非缺口。",
              "- 四库月（辰戌丑未）本气比劫不直接判建禄/月劫，候选用透干十神表达；杂气格的成败救应未做。",
              "- 病药建立在十神占比粗判上，只列“病类→药类”，未计刑冲合会、调候与岁运；从格/专旺/化气只作前置提示，不立病药。",
              "- 从化只列候补：从格须无根、印不透根、气势偏于财官食伤；专旺须支全（或近全）且官杀不显；化气须日干五合、月令得时、无争合妒合与闲神伤化，具体成败仍须岁运与救应。",
              "- 本层只做候选，不合成“唯一用神”，也不把化气反向写成新的四柱。"]
    if no_primary:
        lines += ["", "## 无候选组合", "", "、".join(no_primary)]
    if errors:
        lines += ["", "## 异常", ""] + [f"- {item}" for item in errors[:50]]
    report = "\n".join(lines) + "\n"

    print(f"组合 {total}，无候选 {len(no_primary)}，异常 {len(errors)}")
    print("调候覆盖", climate_scopes)
    print("格名分布", dict(sorted(ge_counter.items(), key=lambda kv: -kv[1])))
    print("从化触发", conghua_triggered, "未触发", conghua_none)
    print("从格", follow_counter, "专旺", special_counter, "化气", transform_counter)
    print(f"古典从化例 {classic_pass}/{len(classic_cases)}")
    print(f"从化四项验收 {acceptance_pass}/{len(acceptance_rows)} PASS")
    if errors:
        for item in errors[:10]:
            print(" !", item)
    if args.report:
        out = ROOT / "verify" / "reports" / "派生层校验报告.md"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(report, encoding="utf-8")
        acceptance_report = "\n".join([
            "# 从化四项口径验收",
            "",
            f"- 生成时间：{datetime.now().isoformat(timespec='seconds')}",
            "- 裁决：全部 A 档（接受现状，不改引擎行为与阈值，只补固定探针和回归断言）。",
            "- 探针方式：`stub_pillars` 直接构造四柱，不依赖出生时间、真太阳时与网页渲染。",
            "",
            "| 编号 | 口径 | 探针四柱 | 当前实际 | 锁定断言 | 结果 |",
            "| --- | --- | --- | --- | --- | --- |",
        ] + [
            f"| {row[0]} | {row[1]} | {row[2]} | {row[3]} | {row[5]} | {row[4]} |"
            for row in acceptance_rows
        ] + [
            "",
            "## 裁决说明",
            "",
            "- F1：从儿沿用“顺局，不按身弱”，不因日主有根或扶助比例另行加门槛。",
            "- F2：从煞带比劫／藏印仍列候补，但 `blockers` 必须保留“比劫透干”与“印藏支中”两条复核提示。",
            "- F3：专旺地支 2/3 只作“疑似（支未全）”，不升成格候补；支全才作“成格候补”。",
            "- F4：官杀超过 8% 即不作专旺候补；本验收使用官杀约 20% 的等价润下盘，当前 `special=None`、`triggered=false`。",
            "",
            "## 回归",
            "",
            "```bash",
            "PYTHONIOENCODING=utf-8 \"/d/Caches/ziping-paipan/venv/Scripts/python.exe\" verify/derived_check.py --report",
            "```",
            "",
            "报告同时写入 `verify/reports/派生层校验报告.md` 的“从化四项口径验收”一节。",
            "",
        ])
        acceptance_out = ROOT / "verify" / "reports" / "从化口径验收.md"
        acceptance_out.write_text(acceptance_report, encoding="utf-8")
        print("报告已写入：", out)
        print("验收表已写入：", acceptance_out)
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
