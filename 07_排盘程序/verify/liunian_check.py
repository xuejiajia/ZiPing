# -*- coding: utf-8 -*-
"""校验流年层：年界、干支、所属大运、关系与 schema。"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine import cast  # noqa: E402
from engine.ai_input import build_ai_input  # noqa: E402

try:
    from jsonschema import Draft202012Validator
except Exception:  # pragma: no cover
    Draft202012Validator = None

OUT_SCHEMA = ROOT / "schema" / "排盘输出.schema.json"
AI_SCHEMA = ROOT / "schema" / "AI输入包.schema.json"
REPORT = ROOT / "verify" / "reports" / "流年层校验报告.md"


def payload(start=2024, end=2035, *, gender="male", overrides=None):
    p = {
        "birth": {
            "local_datetime": "2024-02-06T12:00:00",
            "calendar": "gregorian",
            "timezone": "Asia/Shanghai",
            "location": {"name": "北京", "latitude": 39.9042, "longitude": 116.4074},
            "gender": gender,
        },
        "rules": {"rule_set_id": "ziping_reference", "overrides": overrides or {}},
        "liunian": {"start_year": start, "end_year": end},
    }
    return p


def check_one(name: str, p: dict, errors: list[str], checks: list[str]) -> dict:
    r = cast(p)
    ln = r.get("liunian") or {}
    rows = ln.get("rows") or []
    checks.append(f"{name}: {len(rows)} 年，{ln.get('boundary_label')}，{ln.get('source')}")
    if not rows:
        errors.append(f"{name}: 没有流年行")
        return ln
    if ln.get("count") != len(rows):
        errors.append(f"{name}: count 与 rows 不一致")
    for row in rows:
        if row["ganzhi"][0] != row["stem"]["name"] or row["ganzhi"][1] != row["branch"]["name"]:
            errors.append(f"{name}: {row['year']} 干支与 stem/branch 不一致")
        if not row.get("start_date") or not row.get("end_date") or row["end_date"] <= row["start_date"]:
            errors.append(f"{name}: {row['year']} 起止日期无效")
        if row["age"] != row["year"] - 2024 + 1:
            errors.append(f"{name}: {row['year']} 虚岁错误")
        if not row.get("relations", {}).get("natal") and not row.get("relations", {}).get("luck"):
            errors.append(f"{name}: {row['year']} 关系为空")
    return ln


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    errors: list[str] = []
    checks: list[str] = []

    base = check_one("标准盘 2024–2035", payload(), errors, checks)
    rows = {row["year"]: row for row in base["rows"]}
    if rows[2024]["ganzhi"] != "甲辰" or rows[2024]["start_date"] != "2024-02-04":
        errors.append("2024 年应为甲辰、立春 2024-02-04 起")
    if rows[2024]["start_time_beijing"] != "2024-02-04 16:27:07":
        errors.append(f"2024 立春时刻异常：{rows[2024]['start_time_beijing']}")
    if rows[2026]["ganzhi"] != "丙午" or rows[2026]["age"] != 3:
        errors.append("2026 年应为丙午、虚岁 3")
    if rows[2026]["luck_status"] != "未起运":
        errors.append("2026 年应未起运")
    rel = rows[2026]["relations"]["natal"]
    if not any(x["type"] == "六冲" and "子午" in x["members"] for x in rel):
        errors.append("2026 丙午与日支子应登记六冲")
    if not any("流年" in x["positions"] for x in rel):
        errors.append("2026 原局关系未带流年标签")
    if rows[2033]["luck_status"] != "交运年" or not rows[2033]["luck_steps"]:
        errors.append("2033 年应标交运年并列出第一步大运")
    if rows[2034]["luck_status"] != "在运":
        errors.append("2034 年应标在运")
    if not any(x["type"] == "自刑" and x["members"] == "辰辰" for x in rows[2024]["relations"]["natal"]):
        errors.append("2024 甲辰与年支辰应登记自刑")

    no_gender = check_one("无性别盘", payload(gender="unknown", start=2026, end=2027), errors, checks)
    if any(row["luck_steps"] for row in no_gender["rows"]):
        errors.append("无性别盘不应生成大运归属")
    if no_gender["rows"][0]["luck_status"] != "未计算大运":
        errors.append("无性别盘流年状态应为未计算大运")

    lunar = check_one("农历新年年界", payload(start=2024, end=2026, overrides={"year_boundary": "lunar_new_year"}), errors, checks)
    if lunar["boundary_label"] != "农历正月初一":
        errors.append("农历新年年界的 boundary_label 错误")
    if lunar["rows"][0]["start_date"] != "2024-02-10":
        errors.append(f"2024 农历新年应自 2024-02-10 起，实际 {lunar['rows'][0]['start_date']}")
    if lunar["rows"][1]["start_date"] != "2025-01-29":
        errors.append("2025 农历新年应自 2025-01-29 起")
    checks.append(f"农历年界：2024 {lunar['rows'][0]['ganzhi']} / 2025 {lunar['rows'][1]['ganzhi']}")

    # 默认范围：出生年 2024，测试日期 2026-11-25，应取 2026–2035 十年。
    from engine import liunian
    r = cast(payload(start=2024, end=2024))
    default = liunian.build(r, birth_year=2024, config=None, today=dt.date(2026, 11, 25))
    checks.append(f"默认范围：{default['start_year']}–{default['end_year']}，{default['source']}")
    if (default["start_year"], default["end_year"], default["source"]) != (2026, 2035, "default_current_decade"):
        errors.append("默认范围应为 2026–2035 当前十年")

    for bad in (
        {"start_year": 2023, "end_year": 2025},
        {"start_year": 2026, "end_year": 2025},
        {"start_year": 2024, "end_year": 2074},
    ):
        try:
            liunian.build(r, birth_year=2024, config=bad, today=dt.date(2026, 11, 25))
            errors.append(f"非法范围未报错：{bad}")
        except ValueError:
            pass

    if Draft202012Validator:
        schema = json.loads(OUT_SCHEMA.read_text(encoding="utf-8"))
        errs = list(Draft202012Validator(schema).iter_errors(cast(payload())))
        if errs:
            errors.append(f"排盘输出 schema 错误 {len(errs)} 处：{errs[0].json_path} {errs[0].message}")
        ai = build_ai_input(cast(payload()), None)
        ai_errs = list(Draft202012Validator(json.loads(AI_SCHEMA.read_text(encoding="utf-8"))).iter_errors(ai))
        if ai_errs:
            errors.append(f"AI 输入包 schema 错误 {len(ai_errs)} 处：{ai_errs[0].json_path} {ai_errs[0].message}")
        if ai["coverage"]["liunian_years"] != 12:
            errors.append("AI 输入包 liunian_years 不是 12")

    text = ["# 流年层校验报告", "", f"- 异常：{len(errors)} 处", ""]
    text += ["## 检查项", ""] + [f"- {item}" for item in checks]
    text += ["", "## 异常", ""]
    text += [f"- {item}" for item in errors] if errors else ["- 无。"]
    text += ["", "## 口径", "",
             "- 年界按规则：立春或农历正月初一；start_date 含当日，end_date 不含。",
             "- 流年干支由年界切换时刻的年柱推出；虚岁为流年公历年－出生公历年＋1。",
             "- 大运归属按日期段重叠；交运年列出当年涉及的运步，交运时刻仍以大运表为准。",
             "- 关系只登记合冲刑害、三合三会三刑自刑，不判吉凶；同支重复时逐柱补二元关系。"]
    out = "\n".join(text) + "\n"
    if args.report:
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(out, encoding="utf-8")
        print(f"报告已写入：{REPORT}")
    print("\n".join(text))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
