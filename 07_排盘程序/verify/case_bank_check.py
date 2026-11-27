# -*- coding: utf-8 -*-
"""命例对照样本库验收：结构、校勘覆盖、原文行号回查、分层与可复现性。

    python verify/case_bank_check.py --report

不调用外部模型、不产生费用，纳入 verify_all.py 一键验收。
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROJECT = ROOT.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import build_case_bank as bcb  # noqa: E402

BANK_PATH = ROOT / "data" / "命例对照样本库.json"
REPORT = ROOT / "verify" / "reports" / "命例对照样本库验收报告.md"
RESULTS: list[tuple[str, bool, str]] = []


def check(name: str):
    def deco(fn):
        def wrapper():
            print(f"[运行] {name} …", flush=True)
            try:
                detail = fn()
                RESULTS.append((name, True, str(detail)))
            except AssertionError as exc:
                RESULTS.append((name, False, str(exc)))
            except Exception as exc:  # noqa: BLE001
                RESULTS.append((name, False, f"{type(exc).__name__}: {exc}"))
        return wrapper
    return deco


def _bank() -> dict:
    return json.loads(BANK_PATH.read_text(encoding="utf-8"))


@check("样本库文件与基础结构")
def t_structure():
    assert BANK_PATH.exists(), "缺少 data/命例对照样本库.json，请先跑 tools/build_case_bank.py"
    bank = _bank()
    for key in ("version", "built_at", "sources", "constraints", "strategy",
                "coverage", "rubric", "dimensions", "samples"):
        assert key in bank, f"缺字段 {key}"
    assert len(bank["rubric"]) == 5 and len(set(bank["dimensions"])) == 5
    for rubric in bank["rubric"]:
        assert set(rubric["anchors"]) == {"1", "3", "5"}, "评分锚点须含 1/3/5"
    return (f"version {bank['version']} / {len(bank['samples'])} 样本 / "
            f"{len(bank['rubric'])} 维 rubric / {len(bank['constraints'])} 条约束")


@check("29 处校勘项全覆盖")
def t_errata():
    bank = _bank()
    errata = json.loads((ROOT / "verify" / "errata.json").read_text(encoding="utf-8"))
    bank_nos = {item["no"] for s in bank["samples"] for item in s["errata"]}
    source_nos = {item["no"] for item in errata["items"]}
    assert bank_nos == source_nos, f"编号不一致，缺 {sorted(source_nos - bank_nos)}"
    assert bank["coverage"]["errata_items"] == 29
    assert bank["coverage"]["errata_cases"] == 27
    flagged = [s for s in bank["samples"] if s["status"] == "已知校勘项"]
    assert len(flagged) == 27, f"校勘项样本 {len(flagged)} ≠ 27"
    return "29 条编号、27 个命例全部入样；无重复、无遗漏"


@check("原文行号逐条可回查")
def t_lines():
    bank = _bank()
    bad = []
    for sample in bank["samples"]:
        ref = sample["source_ref"]
        path = PROJECT / ref["path"]
        if not path.exists():
            bad.append(f"{sample['id']} 文件不存在")
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        line = ref["line"]
        if not 0 < line <= len(lines):
            bad.append(f"{sample['id']} L{line} 越界（共 {len(lines)} 行）")
            continue
        actual = lines[line - 1].strip()
        quote = (ref["quote"] or "").strip()
        if not quote or not (quote in actual or actual in quote):
            bad.append(f"{sample['id']} L{line} 引文与原文不符")
    assert not bad, "；".join(bad[:5])
    return f"{len(bank['samples'])} 条样本的行号与原句全部回查通过"


@check("样本事实与命例集一致")
def t_facts():
    bank = _bank()
    cases = {c["id"]: c for c in json.loads((ROOT / "verify" / "命例集.json").read_text(encoding="utf-8"))}
    bad = []
    for s in bank["samples"]:
        c = cases.get(s["id"])
        if not c:
            bad.append(f"{s['id']} 不在命例集")
            continue
        if s["pillars"] != c["pillars"] or s["luck_sequence"] != c["luck_sequence"]:
            bad.append(f"{s['id']} 四柱／大运与命例集不一致")
        if s["line"] != c["line"] or s["source"] != c["source"]:
            bad.append(f"{s['id']} 出处行号不一致")
        if len(s["checklist"]) != 5 or {x["dimension"] for x in s["checklist"]} != set(bank["dimensions"]):
            bad.append(f"{s['id']} 核对点未覆盖 5 维")
    assert not bad, "；".join(bad[:5])
    return "四柱、大运、出处行号与五维核对点逐条一致"


@check("分层覆盖与可复现性")
def t_strata():
    bank = _bank()
    ids = [s["id"] for s in bank["samples"]]
    assert len(ids) == len(set(ids)), "样本 id 重复"
    strata = bank["coverage"]["strata"]
    assert strata and all(v > 0 for v in strata.values()), "分层计数异常"
    assert sum(strata.values()) == bank["coverage"]["clean_cases"], "分层合计与干净样本数不一致"
    rebuilt = bcb.build()
    assert [s["id"] for s in rebuilt["samples"]] == ids, "重建后样本顺序变化，抽样不确定"
    assert not bcb.validate(rebuilt), "重建样本库自检失败"
    return (f"干净样本 {bank['coverage']['clean_cases']} 条，分层 "
            + "、".join(f"{k}={v}" for k, v in strata.items()) + "；重建结果完全一致")


@check("约束声明完整（不编造出生数据）")
def t_constraints():
    bank = _bank()
    text = "\n".join(bank["constraints"])
    for keyword in ("没有出生日期", "不能排盘", "不产出命理结论", "原文照录不改", "行号"):
        assert keyword in text, f"约束缺关键词：{keyword}"
    assert "评分" in text
    return "5 条约束明确「命例无出生日期、不能排盘、不作命理结论」"


def write_report() -> None:
    bank = _bank()
    passed = sum(1 for _, ok, _ in RESULTS if ok)
    c = bank["coverage"]
    lines = [
        "# 命例对照样本库验收报告", "",
        f"生成时间：{datetime.now():%Y-%m-%d %H:%M:%S}　脚本：`verify/case_bank_check.py`", "",
        f"**{passed}/{len(RESULTS)} 通过**", "",
        "| 项 | 结果 | 说明 |", "|---|---|---|",
    ]
    for name, ok, detail in RESULTS:
        lines.append(f"| {name} | {'通过' if ok else '**失败**'} | {detail.replace('|', chr(92) + '|')} |")
    lines += [
        "", "## 样本库规模", "",
        f"- 总命例 {c['total_cases']}（滴天髓阐微 {c['books_total'].get('滴天髓阐微')} / "
        f"子平真诠评注 {c['books_total'].get('子平真诠评注')}）",
        f"- 入样 {c['sample_count']}：含校勘项 {c['errata_cases']}（覆盖 {c['errata_items']} 处差异）"
        f" + 干净 {c['clean_cases']}",
        f"- 原文行号可回查 {c['source_ref_readable']}/{c['sample_count']}",
        f"- 有大运派生行 {c['with_luck_rows']} 条",
        "- 分层：" + "；".join(f"{k}={v}" for k, v in c["strata"].items()),
        "", "## 评分维度", "",
        "| 维度 | 名称 | 判定依据 |", "|---|---|---|",
    ]
    for r in bank["rubric"]:
        lines.append(f"| `{r['dimension']}` | {r['name']} | {r['evidence']} |")
    lines += [
        "", "## 纪律边界", "",
    ] + [f"- {x}" for x in bank["constraints"]] + [
        "", "本验收不调用外部模型、不产生费用；真实模型引用纪律探针另见 `verify/case_probe.py`（需显式开关）。",
    ]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description="命例对照样本库验收")
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args()
    for fn in (t_structure, t_errata, t_lines, t_facts, t_strata, t_constraints):
        fn()
    passed = sum(1 for _, ok, _ in RESULTS if ok)
    for name, ok, detail in RESULTS:
        print(f"{'✓' if ok else '✗'} {name}　{detail}")
    print(f"\n样本库验收：{passed}/{len(RESULTS)} 通过")
    if args.report:
        write_report()
        print(f"报告已写入：{REPORT}")
    if passed != len(RESULTS):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
