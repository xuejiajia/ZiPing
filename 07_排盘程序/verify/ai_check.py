# -*- coding: utf-8 -*-
"""校验 AI 解读输入包：八段结构、检索引用与约束。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIB_ROOT = ROOT.parent / "08_检索库"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(LIB_ROOT) not in sys.path:
    sys.path.insert(0, str(LIB_ROOT))

from engine import cast  # noqa: E402
from engine.ai_input import TEMPLATE_PATH, build_ai_input, _template_sections  # noqa: E402
from engine.interpret import _model_prompt  # noqa: E402
import context as lore_context  # noqa: E402

try:
    from jsonschema import Draft202012Validator
except Exception:  # pragma: no cover
    Draft202012Validator = None

SCHEMA_PATH = ROOT / "schema" / "AI输入包.schema.json"

CASES = [
    ("普通盘", {
        "birth": {
            "local_datetime": "1990-02-04T23:30:00",
            "calendar": "gregorian",
            "timezone": "Asia/Shanghai",
            "location": {"name": "上海", "latitude": 31.2304, "longitude": 121.4737},
            "gender": "male",
        },
        "rules": "ziping_reference",
        "liunian": {"start_year": 2026, "end_year": 2035},
    }),
    ("从势盘", {
        "birth": {
            "local_datetime": "2024-02-06T12:00:00",
            "calendar": "gregorian",
            "timezone": "Asia/Shanghai",
            "location": {"name": "北京", "latitude": 39.9042, "longitude": 116.4074},
            "gender": "male",
        },
        "rules": "ziping_reference",
        "liunian": {"start_year": 2026, "end_year": 2035},
    }),
    ("专旺疑似盘", {
        "birth": {
            "local_datetime": "2024-01-12T12:00:00",
            "calendar": "gregorian",
            "timezone": "Asia/Shanghai",
            "location": {"name": "北京", "latitude": 39.9042, "longitude": 116.4074},
            "gender": "male",
        },
        "rules": "ziping_reference",
        "liunian": {"start_year": 2026, "end_year": 2035},
    }),
]


def check_one(name: str, payload: dict) -> tuple[list[str], dict]:
    errors: list[str] = []
    result = cast(payload)
    ctx = lore_context.build_context(payload, per_query=2, max_passages=12)
    ai = build_ai_input(result, ctx, max_passages=12)
    sections = _template_sections()
    expected_titles = [s["title"] for s in sections]
    got_titles = [s["title"] for s in ai["sections"]]
    if got_titles != expected_titles:
        errors.append(f"{name}: 段标题与模板不一致：{got_titles}")
    if len(ai["sections"]) != 8 or len(ai["outline"]) != 8:
        errors.append(f"{name}: 不是八段结构")
    for section in ai["sections"]:
        if f"## {section['number']}." not in ai["prompt"]:
            errors.append(f"{name}: 提示词缺少第 {section['number']} 段")
    if ai["prompt_chars"] != len(ai["prompt"]):
        errors.append(f"{name}: prompt_chars 不一致")
    if ai["coverage"]["sections"] != 8:
        errors.append(f"{name}: coverage.sections 不是 8")
    if ai["coverage"].get("liunian_years") != 10:
        errors.append(f"{name}: liunian_years 不是 10")
    if "- 流年：" not in ai["prompt"]:
        errors.append(f"{name}: 提示词缺流年摘要")

    # 大运逐步结构必须透传到输入包与提示词，且不能被模型提示词预算切掉。
    engine_steps = (result.get("luck") or {}).get("steps") or []
    pack_steps = (ai.get("luck") or {}).get("steps") or []
    if engine_steps:
        if "- 性别：" not in ai["prompt"]:
            errors.append(f"{name}: 第 1 段缺性别（大运顺逆无法核对）")
        for src, got in zip(engine_steps, pack_steps):
            for key in ("ten_star", "nayin", "terrain"):
                if got.get(key) != src.get(key):
                    errors.append(f"{name}: 大运第{src['index']}步 {key} 未透传")
            for key in ("hidden_stems", "relations", "shensha"):
                if len(got.get(key) or []) != len(src.get(key) or []):
                    errors.append(f"{name}: 大运第{src['index']}步 {key} 条数不一致")
        prompt_lines = ai["prompt"].splitlines()
        placeholder = [l for l in prompt_lines
                       if l.startswith("  - 第") and "：—；藏 —" in l]
        if placeholder:
            errors.append(f"{name}: 提示词大运行退化为占位符（{len(placeholder)} 行）")
        for src in engine_steps[:len(pack_steps)]:
            if not src.get("relations"):
                continue
            first = src["relations"][0]
            token = f"{first.get('type')} {first.get('members')}"
            line = next((l for l in prompt_lines
                         if l.startswith(f"  - 第{src['index']}步 ")), "")
            if token not in line:
                errors.append(f"{name}: 大运第{src['index']}步关系未进提示词")
        model_prompt = _model_prompt(ai)
        last = pack_steps[-1]
        if f"第{last['index']}步 {last['ganzhi']}" not in model_prompt:
            errors.append(f"{name}: 模型提示词截断切掉了大运末步")
        if "- 流年：" not in model_prompt:
            errors.append(f"{name}: 模型提示词截断切掉了流年表")
        if "## 使用约束" not in model_prompt or "可引用书证索引" not in model_prompt:
            errors.append(f"{name}: 模型提示词截断切掉了使用约束或书证索引")

    retrieval = ai.get("retrieval") or {}
    if not retrieval.get("available"):
        errors.append(f"{name}: 检索上下文不可用")
    else:
        if retrieval["counts"]["passages"] > 12:
            errors.append(f"{name}: passages 超过上限")
        if not retrieval["groups"]:
            errors.append(f"{name}: 没有按流派检索分组")
        if not retrieval["passages"]:
            errors.append(f"{name}: 没有书证段落")
        for passage in retrieval["passages"]:
            if not passage.get("citation") or not passage.get("chunk_id"):
                errors.append(f"{name}: 书证缺 citation/chunk_id")
            if not passage.get("text"):
                errors.append(f"{name}: 书证正文为空")
            if not isinstance(passage.get("line_start"), int) or passage["line_start"] <= 0:
                errors.append(f"{name}: 书证行号无效")
            if not isinstance(passage.get("line_end"), int) or passage["line_end"] < passage["line_start"]:
                errors.append(f"{name}: 书证起止行无效")
        if "## 附录：检索原文" not in ai["prompt"]:
            errors.append(f"{name}: 提示词缺少检索原文附录")
        if "《" not in ai["prompt"]:
            errors.append(f"{name}: 提示词无书名引用")

    required_constraints = ("不自行改动四柱", "不同书的用神", "不得补写古文", "同版本族")
    if not all(key in ai["prompt"] for key in required_constraints):
        errors.append(f"{name}: 提示词缺少关键约束")
    if "唯一用神" not in ai["prompt"]:
        errors.append(f"{name}: 提示词未提醒“唯一用神”风险")

    if ai["derived"]["conghua"].get("triggered") and "从化候补" not in ai["prompt"]:
        errors.append(f"{name}: 有从化候补但提示词没有从化段")

    ai_no_lore = build_ai_input(result, None, max_passages=12)
    if ai_no_lore["retrieval"]["available"]:
        errors.append(f"{name}: 无检索库时仍标记 available")
    if "检索库未连接" not in ai_no_lore["prompt"]:
        errors.append(f"{name}: 无检索库时没有提示")

    if Draft202012Validator is not None:
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        for item, label in ((ai, "有检索"), (ai_no_lore, "无检索")):
            schema_errors = sorted(Draft202012Validator(schema).iter_errors(item), key=lambda e: list(e.path))
            if schema_errors:
                errors.append(f"{name}/{label}: schema 校验失败：{schema_errors[0].message}")
    else:
        errors.append("jsonschema 未安装，跳过 schema 校验")

    return errors, {
        "name": name,
        "pillars": result["pillars"],
        "chars": ai["prompt_chars"],
        "passages": retrieval.get("counts", {}).get("passages", 0),
        "groups": retrieval.get("counts", {}).get("groups", 0),
        "empty": retrieval.get("counts", {}).get("empty_queries", 0),
        "liunian": ai["coverage"].get("liunian_years", 0),
        "conghua": (result["derived"]["reading"].get("conghua") or {}).get("triggered"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="AI 输入包结构校验")
    parser.add_argument("--report", action="store_true", help="写入校验报告")
    args = parser.parse_args()

    all_errors: list[str] = []
    rows = []
    for name, payload in CASES:
        errors, row = check_one(name, payload)
        all_errors.extend(errors)
        rows.append(row)

    print(f"AI 输入包：{len(CASES)} 个样例，异常 {len(all_errors)} 处")
    for row in rows:
        print(f"- {row['name']}：{row['pillars']} / {row['chars']} 字 / "
              f"{row['passages']} 条书证 / 从化 {'有' if row['conghua'] else '无'}")
    for error in all_errors[:20]:
        print(f" ! {error}")

    if args.report:
        report = ROOT / "verify" / "reports" / "AI输入包校验报告.md"
        lines = [
            "# AI 输入包校验报告",
            "",
            f"- 样例：{len(CASES)} 个",
            f"- 异常：{len(all_errors)} 处",
            f"- 模板：`{TEMPLATE_PATH.name}`（八段）",
            "",
            "| 样例 | 四柱 | 提示词字数 | 书证段 | 检索组 | 空检索式 | 流年 | 从化候补 |",
            "| --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
        for row in rows:
            lines.append(
                f"| {row['name']} | {' '.join(row['pillars'].values())} | {row['chars']} | "
                f"{row['passages']} | {row['groups']} | {row['empty']} | "
                f"{row['liunian']} | {'有' if row['conghua'] else '无'} |")
        lines += [
            "",
            "## 校验口径",
            "",
            "- 八段标题必须与 `templates/AI分析输出模板.md` 的 `## N.` 标题一致。",
            "- 有检索库时，段落必须带 `citation`、`chunk_id`、有效起止行与非空正文。",
            "- 无检索库时，`retrieval.available` 必须为 false，提示词明说“检索库未连接”。",
            "- 提示词必须含八段、引用附录、关键约束与“唯一用神”风险提醒。",
            "- 大运逐步的十神／藏干／纳音／地势／关系／神煞必须与引擎一致地透传，提示词大运行不得退化为“—／无登记”。",
            "- 第 1 段必须写明性别，供核对大运顺逆。",
            "- 模型提示词按预算截断后，第 1–2 段（含大运末步与流年表）、使用约束与书证索引必须完整保留。",
            "- `schema/AI输入包.schema.json` 用 jsonschema 校验有检索/无检索两种输入包。",
            "",
        ]
        if all_errors:
            lines += ["## 异常", ""] + [f"- {e}" for e in all_errors]
        report.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"报告已写入： {report}")
    return 1 if all_errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
