# -*- coding: utf-8 -*-
"""解释层结构校验：mock 八段、schema、引用回查与无检索库降级。

用法：
    python verify/interpret_check.py --report
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT.parent / "08_检索库"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(LIB))

from engine import cast  # noqa: E402
from engine.ai_input import build_ai_input  # noqa: E402
from engine.interpret import InterpretError, build_interpretation  # noqa: E402

try:
    from jsonschema import Draft202012Validator
except Exception:  # pragma: no cover
    Draft202012Validator = None

try:
    import context as lore
except Exception:
    lore = None

SCHEMA_PATH = ROOT / "schema" / "解释输出.schema.json"
CASES = [
    ("普通盘", {
        "birth": {
            "local_datetime": "1990-02-04T23:30:00", "calendar": "gregorian",
            "timezone": "Asia/Shanghai",
            "location": {"name": "上海", "latitude": 31.2304, "longitude": 121.4737},
            "gender": "male",
        },
        "rules": {"rule_set_id": "ziping_reference", "overrides": {}},
    }),
    ("从势盘", {
        "birth": {
            "local_datetime": "2024-02-06T12:00:00", "calendar": "gregorian",
            "timezone": "Asia/Shanghai",
            "location": {"name": "北京", "latitude": 39.9042, "longitude": 116.4074},
            "gender": "male",
        },
        "rules": {"rule_set_id": "ziping_reference", "overrides": {}},
    }),
    ("专旺疑似盘", {
        "birth": {
            "local_datetime": "2024-01-12T12:00:00", "calendar": "gregorian",
            "timezone": "Asia/Shanghai",
            "location": {"name": "北京", "latitude": 39.9042, "longitude": 116.4074},
            "gender": "male",
        },
        "rules": {"rule_set_id": "ziping_reference", "overrides": {}},
    }),
]


def _retrieval(payload: dict) -> dict | None:
    if lore is None:
        return None
    return lore.build_context(payload, per_query=3, max_passages=18)


def _known(ai: dict) -> set[tuple[str, int, int]]:
    known = set()
    for passage in (ai.get("retrieval") or {}).get("passages") or []:
        if passage.get("chunk_id"):
            known.add((passage["chunk_id"], int(passage.get("line_start") or 0),
                       int(passage.get("line_end") or 0)))
    for group in (ai.get("retrieval") or {}).get("groups") or []:
        for hit in group.get("hits") or []:
            if hit.get("chunk_id"):
                known.add((hit["chunk_id"], int(hit.get("line_start") or 0),
                           int(hit.get("line_end") or 0)))
    reading = ai.get("derived") or {}
    for candidate in (reading.get("pattern") or {}).get("candidates") or []:
        for item in candidate.get("citations") or []:
            source = item.get("source") or {}
            if item.get("chunk_id") or source.get("chunk_id"):
                known.add((item.get("chunk_id") or source["chunk_id"],
                           int(source.get("line_start") or 0),
                           int(source.get("line_end") or 0)))
    for item in ([reading.get("climate") or {}]
                 + (reading.get("bingyao") or {}).get("citations", [])
                 + (reading.get("conghua") or {}).get("citations", [])):
        source = item.get("source") or {}
        if item.get("chunk_id") or source.get("chunk_id"):
            known.add((item.get("chunk_id") or source["chunk_id"],
                       int(source.get("line_start") or 0),
                       int(source.get("line_end") or 0)))
    return known


def check_one(name: str, payload: dict, schema: dict) -> tuple[list[str], dict]:
    errors = []
    result = cast(payload)
    ai = build_ai_input(result, _retrieval(payload), max_passages=18)
    try:
        out = build_interpretation(ai, provider="mock")
    except InterpretError as exc:
        return [f"{name}: {exc}"], {"name": name, "sections": 0, "evidence": 0}

    if out.get("provider") != "mock" or not out.get("is_mock"):
        errors.append(f"{name}: mock provider 标记错误")
    if len(out.get("sections") or []) != 8:
        errors.append(f"{name}: sections 不是八段")
    titles = [s["title"] for s in ai["sections"]]
    got_titles = [s["title"] for s in out.get("sections") or []]
    if got_titles != titles:
        errors.append(f"{name}: 八段标题与输入包不一致")
    if (out.get("coverage") or {}).get("unsupported") != 0:
        errors.append(f"{name}: mock 出现 unsupported")

    known = _known(ai)
    for citation in out.get("citations") or []:
        key = (citation.get("chunk_id"), int(citation.get("line_start") or 0),
               int(citation.get("line_end") or 0))
        if key not in known:
            errors.append(f"{name}: 引用无法回查 {key}")
        if not citation.get("supported"):
            errors.append(f"{name}: 引用未标 supported {key}")

    ai_no_lore = build_ai_input(result, None, max_passages=18)
    out_no_lore = build_interpretation(ai_no_lore, provider="mock")
    if (out_no_lore.get("coverage") or {}).get("retrieval_available"):
        errors.append(f"{name}: 无检索库时 retrieval_available 仍为 true")
    no_lore_retrieval = ai_no_lore.get("retrieval") or {}
    if no_lore_retrieval.get("passages") or no_lore_retrieval.get("groups"):
        errors.append(f"{name}: 无检索库时仍带检索段落或检索组")
    if len(out_no_lore.get("sections") or []) != 8:
        errors.append(f"{name}: 无检索库时 sections 不是八段")

    if Draft202012Validator is not None:
        for label, item in (("有检索", out), ("无检索", out_no_lore)):
            schema_errors = sorted(Draft202012Validator(schema).iter_errors(item),
                                   key=lambda e: list(e.path))
            if schema_errors:
                errors.append(f"{name}/{label}: schema 校验失败：{schema_errors[0].message}")
    else:
        errors.append("{name}: jsonschema 未安装，跳过 schema 校验")

    return errors, {
        "name": name,
        "sections": len(out.get("sections") or []),
        "evidence": len(out.get("citations") or []),
        "unsupported": (out.get("coverage") or {}).get("unsupported", 0),
        "prompt_chars": (out.get("coverage") or {}).get("prompt_chars", 0),
        "no_lore_evidence": len(out_no_lore.get("citations") or []),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="解释层结构校验")
    parser.add_argument("--report", action="store_true", help="写入校验报告")
    args = parser.parse_args()

    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    all_errors = []
    rows = []
    for name, payload in CASES:
        errors, row = check_one(name, payload, schema)
        all_errors.extend(errors)
        rows.append(row)

    print(f"解释层：{len(CASES)} 个样例，异常 {len(all_errors)} 处")
    for row in rows:
        print(f"- {row['name']}：{row['sections']} 段 / {row['evidence']} 条书证 / "
              f"unsupported {row['unsupported']} / 无检索 {row['no_lore_evidence']} 条")
    for error in all_errors[:20]:
        print(" !", error)

    if args.report:
        lines = [
            "# 解释层校验报告",
            "",
            f"- 生成时间：{datetime.now().isoformat(timespec='seconds')}",
            f"- 样例：{len(CASES)} 个",
            f"- 异常：{len(all_errors)} 处",
            f"- schema：`schema/解释输出.schema.json`",
            "",
            "| 样例 | 段数 | 书证 | unsupported | 无检索时派生书证 |",
            "| --- | --- | --- | --- | --- |",
        ]
        for row in rows:
            lines.append(f"| {row['name']} | {row['sections']} | {row['evidence']} | "
                         f"{row['unsupported']} | {row['no_lore_evidence']} |")
        lines += [
            "",
            "## 校验口径",
            "",
            "- 八段标题必须与 `templates/AI分析输出模板.md` 一致。",
            "- mock 输出必须通过 `schema/解释输出.schema.json`。",
            "- 每条 citation 的 `chunk_id`、起止行必须能在输入包的检索段落、检索组命中或派生引文中回查。",
            "- 无检索库时仍返回八段，且 `coverage.retrieval_available=false`；书证只可来自派生数据，不得来自检索段落。",
            "- 本报告只验证结构、引用和降级，不验证真实模型文风或命理正确性。",
            "",
            "已知限制：mock 是结构占位稿，不是命理结论；真实模型需配置 "
            "`ZIPING_MODEL_BASE_URL`、`ZIPING_MODEL_API_KEY`、`ZIPING_MODEL_NAME` 后另行验收。",
            "",
        ]
        out = ROOT / "verify" / "reports" / "解释层校验报告.md"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("\n".join(lines), encoding="utf-8")
        print("报告已写入：", out)
    return 1 if all_errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
