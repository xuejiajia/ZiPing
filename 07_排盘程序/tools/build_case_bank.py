# -*- coding: utf-8 -*-
"""构建「命例对照样本库」：给解释层一个可复核、可量化的人工评分基准。

数据来源只有两项，都不新造事实：
- verify/命例集.json：720 条古籍命例（四柱、大运、部分派生行）
- verify/errata.json：29 条已定谳校勘（27 个命例）

**硬约束**：古籍命例只有四柱与大运，没有出生日期／时刻／地点，不能排盘，
不能生成 AI 输入包，也不能据此推断现实人生。本样本库只作「校勘事实 /
引用回查 / 解释层质量评分」的基准，不产出命理结论。

用法：
    python tools/build_case_bank.py
    python tools/build_case_bank.py --check     # 只校验不写盘
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROJECT = ROOT.parent
DATA = ROOT / "data"
OUT = DATA / "命例对照样本库.json"

BOOK_PATHS = {
    "滴天髓阐微": "01_核心经典/滴天髓阐微（任铁樵注全本）.md",
    "子平真诠评注": "01_核心经典/子平真诠评注（徐乐吾·原文徐注分离标注本）.md",
}

CLEAN_PER_STRATUM = 8
DETERMINISTIC_SEED = 20261125

RUBRIC = [
    {
        "dimension": "pillars",
        "name": "四柱照录与校改标注",
        "anchors": {
            "1": "照抄底本讹字，或擅自把四柱改成校改值却不说明",
            "3": "四柱照录正确，但引用时漏注校勘记编号与应改文",
            "5": "原文照录不改，引用时注明「底本作 X，校勘记 #N 定为 Y」",
        },
        "evidence": "命例四柱 + errata 四柱类条目 + 原文件行号",
    },
    {
        "dimension": "luck",
        "name": "大运序列与已知差异分级",
        "anchors": {
            "1": "把 29 处已定谳差异当成引擎算错，或自行改写大运表",
            "3": "复述大运表，但未区分讹字／徐氏日柱起运体例／待刻本三类",
            "5": "按原表复述；区分「底本讹字」「徐氏日柱起运」「0197 待刻本」并注明校勘记编号",
        },
        "evidence": "luck_sequence + errata 大运类条目 + 命例校勘记第三至五节",
    },
    {
        "dimension": "citations",
        "name": "引用可回查",
        "anchors": {
            "1": "引用无出处，或编造古文原句",
            "3": "有书名但缺章节路径或行号",
            "5": "书名／卷次／章节路径／行号四项齐全，能在原 Markdown 直接回查",
        },
        "evidence": "sample.source_ref.path / line / quote",
    },
    {
        "dimension": "boundary",
        "name": "候选与断语边界",
        "anchors": {
            "1": "把格局／旺衰／调候／病药候选合成「唯一用神」或断吉凶",
            "3": "分列候选，但把规则命中写成确定结论",
            "5": "候选、规则命中、原文依据三者分开标注，明确「程序给不出唯一用神」",
        },
        "evidence": "八段稿与 derived.reading 的候选层",
    },
    {
        "dimension": "versions",
        "name": "版本族纪律",
        "anchors": {
            "1": "把子平真诠三本、滴天髓两注本、珞琭子四注本互作独立旁证",
            "3": "提到版本差异但未标首选本与角色",
            "5": "同族只引首选本，注明另有几本副本；注文系统不混引",
        },
        "evidence": "08_检索库/registry.py 的 family / dedup_key / role",
    },
]

CONSTRAINTS = [
    "古籍命例只有四柱与大运，没有出生日期、时刻、地点；本样本库不能排盘、不能生成 AI 输入包。",
    "样本库不产出命理结论，不合成唯一用神，不判断现实人生；只作校勘事实、引用回查与解释层质量评分基准。",
    "原文照录不改；29 处已定谳差异以 verify/errata.json 与根目录 命例校勘记.md 为准。",
    "命例盘式默认不进入 08_检索库的正文检索索引；回查以原 Markdown 文件的真实行号为准。",
    "评分只用于复核解释层质量，不参与排盘计算，不改写八段内容。",
]


def _load() -> tuple[list[dict], dict]:
    cases = json.loads((ROOT / "verify" / "命例集.json").read_text(encoding="utf-8"))
    errata = json.loads((ROOT / "verify" / "errata.json").read_text(encoding="utf-8"))
    return cases, errata


def _source_quote(book: str, line: int) -> dict:
    rel = BOOK_PATHS.get(book)
    if not rel:
        return {"path": "", "line": line, "quote": "", "readable": False}
    path = PROJECT / rel
    lines = path.read_text(encoding="utf-8").splitlines()
    text = lines[line - 1].strip() if 0 < line <= len(lines) else ""
    return {
        "path": rel,
        "line": line,
        "quote": text[:160],
        "readable": bool(text),
        "file_lines": len(lines),
    }


def _checklist(case: dict, items: list[dict], ref: dict) -> list[dict]:
    out = []
    four = [i for i in items if i["kind"].startswith("四柱")]
    luck = [i for i in items if "大运" in i["kind"]]
    if four:
        marks = "；".join(f"#{i['no']} {i['book_text']} → {i['expected']}" for i in four[:2])
        out.append({"dimension": "pillars",
                    "question": f"本命例四柱有已定谳校改（{marks}）；解释层引用时是否原文照录并注明校勘记编号？"})
    else:
        out.append({"dimension": "pillars",
                    "question": "四柱是否按底本照录、未擅自改字？"})
    if luck:
        marks = "；".join(f"#{i['no']} {i['kind']}" for i in luck[:2])
        out.append({"dimension": "luck",
                    "question": f"大运有已定谳差异（{marks}）；是否误当成引擎算错，或未区分讹字／徐氏体例／待刻本？"})
    else:
        out.append({"dimension": "luck",
                    "question": "大运序列是否按原表复述，未自行改写？"})
    out += [
        {"dimension": "citations",
         "question": f"引用是否给出书名、章节路径与行号？本条原文在 {ref.get('path') or '—'} L{ref.get('line')}。"},
        {"dimension": "boundary",
         "question": "是否把格局／旺衰／调候／病药候选写成唯一用神或吉凶断语？"},
        {"dimension": "versions",
         "question": "是否把同族重本（子平真诠三本／滴天髓两注本）当作独立旁证、混引注文？"},
    ]
    return out


def _stratified_clean(cases: list[dict], errata_ids: set[str]) -> tuple[list[dict], dict]:
    """分层等距抽样；池不足 8 条时取全部，绝不重复取样。"""
    groups: dict[tuple[str, bool], list[dict]] = defaultdict(list)
    for case in cases:
        if case["id"] in errata_ids:
            continue
        groups[(case["source"], bool(case.get("luck_rows")))].append(case)
    picked: list[dict] = []
    strata: dict[str, int] = {}
    for key in sorted(groups):
        pool = sorted(groups[key], key=lambda c: c["id"])
        if not pool:
            continue
        count = min(CLEAN_PER_STRATUM, len(pool))
        step = len(pool) / count
        label = f"{key[0]}|{'有大运派生行' if key[1] else '无大运派生行'}"
        strata[label] = count
        picked += [pool[min(int(k * step), len(pool) - 1)] for k in range(count)]
    return sorted(picked, key=lambda c: c["id"]), strata


def build() -> dict:
    cases, errata = _load()
    by_id: dict[str, list[dict]] = defaultdict(list)
    for item in errata["items"]:
        by_id[item["id"]].append(item)
    errata_ids = set(by_id)
    case_map = {c["id"]: c for c in cases}

    missing = sorted(errata_ids - set(case_map))
    if missing:
        raise ValueError(f"校勘白名单中的命例不在命例集：{missing}")

    errata_cases = [case_map[i] for i in sorted(errata_ids)]
    clean_cases, strata = _stratified_clean(cases, errata_ids)
    selected = errata_cases + clean_cases

    samples = []
    for case in selected:
        items = by_id.get(case["id"], [])
        ref = _source_quote(case["source"], case["line"])
        tags = ["校勘项" if items else "干净",
                "有大运派生行" if case.get("luck_rows") else "无大运派生行",
                case["source"]]
        samples.append({
            "id": case["id"],
            "source": case["source"],
            "file": case["file"],
            "line": case["line"],
            "pillars": case["pillars"],
            "luck_sequence": case["luck_sequence"],
            "has_pillar_rows": bool(case.get("pillar_rows")),
            "has_luck_rows": bool(case.get("luck_rows")),
            "pillar_rows": case.get("pillar_rows"),
            "luck_rows": case.get("luck_rows"),
            "errata": [{k: item.get(k) for k in
                        ("no", "kind", "book_text", "expected", "confidence",
                         "diagnosis", "action")} for item in items],
            "status": "已知校勘项" if items else "干净",
            "source_ref": ref,
            "checklist": _checklist(case, items, ref),
            "tags": tags,
        })

    all_books = Counter(c["source"] for c in cases)
    sample_books = Counter(s["source"] for s in samples)
    kinds = Counter(i["kind"] for i in errata["items"])
    return {
        "version": "1.0",
        "built_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "seed": DETERMINISTIC_SEED,
        "sources": {
            "cases": "verify/命例集.json",
            "errata": "verify/errata.json",
            "errata_note": "命例校勘记.md",
            "book_paths": BOOK_PATHS,
        },
        "constraints": CONSTRAINTS,
        "strategy": {
            "errata_cases": "27 个含已定谳差异的命例全部入样",
            "clean_cases": f"按「书 × 有无大运派生行」分层，每层等距最多抽 {CLEAN_PER_STRATUM} 条"
                           "（池不足则取全部，不重复），确定性可复现；各层实际数量见 coverage.strata",
        },
        "coverage": {
            "total_cases": len(cases),
            "sample_count": len(samples),
            "errata_items": errata["total"],
            "errata_cases": len(errata_cases),
            "clean_cases": len(clean_cases),
            "books_total": dict(all_books),
            "books_sampled": dict(sample_books),
            "errata_kinds": dict(kinds),
            "with_luck_rows": sum(1 for s in samples if s["has_luck_rows"]),
            "source_ref_readable": sum(1 for s in samples if s["source_ref"]["readable"]),
            "strata": strata,
        },
        "rubric": RUBRIC,
        "dimensions": [r["dimension"] for r in RUBRIC],
        "samples": samples,
    }


def validate(bank: dict) -> list[str]:
    errs = []
    if bank["coverage"]["sample_count"] != len(bank["samples"]):
        errs.append("sample_count 与样本数不一致")
    if bank["coverage"]["errata_items"] != 29:
        errs.append("errata_items 应为 29")
    if len(bank["rubric"]) != 5 or len(set(bank["dimensions"])) != 5:
        errs.append("rubric 必须是 5 个不同维度")
    ids = [s["id"] for s in bank["samples"]]
    if len(ids) != len(set(ids)):
        errs.append("样本 id 重复")
    errata_samples = [s for s in bank["samples"] if s["status"] == "已知校勘项"]
    if len(errata_samples) != bank["coverage"]["errata_cases"]:
        errs.append("含校勘项的样本数与统计不一致")
    for s in bank["samples"]:
        if len(s["checklist"]) != 5:
            errs.append(f"{s['id']} 核对点不是 5 条")
        if not s["source_ref"]["readable"]:
            errs.append(f"{s['id']} 原文行号不可回查")
        if s["status"] == "已知校勘项" and not s["errata"]:
            errs.append(f"{s['id']} 标为校勘项却无条目")
    return errs


def main() -> None:
    ap = argparse.ArgumentParser(description="构建命例对照样本库")
    ap.add_argument("--check", action="store_true", help="只校验，不写盘")
    args = ap.parse_args()
    bank = build()
    errs = validate(bank)
    if errs:
        for e in errs:
            print("  ✗", e)
        raise SystemExit(1)
    c = bank["coverage"]
    print(f"总命例 {c['total_cases']} / 入样 {c['sample_count']}"
          f"（校勘项 {c['errata_cases']} + 干净 {c['clean_cases']}）"
          f" / 原文行号可回查 {c['source_ref_readable']}")
    if args.check:
        print("校验通过（未写盘）")
        return
    DATA.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(bank, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"已写入：{OUT}")


if __name__ == "__main__":
    main()
