# -*- coding: utf-8 -*-
"""大运扩展字段回归：十神、藏干、纳音、与原局关系、常用神煞。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import jsonschema

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import cast  # noqa: E402
from engine import shensha  # noqa: E402

SCHEMA = json.loads((ROOT / "schema" / "排盘输出.schema.json").read_text(encoding="utf-8"))

PAYLOAD = {
    "birth": {
        "local_datetime": "1990-02-04T23:30:00",
        "calendar": "gregorian",
        "timezone": "Asia/Shanghai",
        "location": {"name": "上海", "latitude": 31.2304, "longitude": 121.4737},
        "gender": "male",
    },
    "rules": "ziping_reference",
}

failures: list[str] = []


def check(ok: bool, label: str) -> None:
    print(("PASS " if ok else "FAIL ") + label)
    if not ok:
        failures.append(label)


def main() -> None:
    result = cast(PAYLOAD)
    jsonschema.validate(result, SCHEMA)
    check(True, "整盘通过 排盘输出.schema.json")

    steps = result["luck"]["steps"]
    check(len(steps) == 10, f"大运步数 {len(steps)}/10")
    required = ("ten_star", "hidden_stems", "nayin", "terrain", "relations", "shensha")
    check(all(all(k in s for k in required) for s in steps), "十步均含六项扩展字段")

    first = steps[0]
    check(first["ganzhi"] == "己卯", f"首步干支 {first['ganzhi']}")
    check(first["ten_star"] == "正印", f"首步十神 {first['ten_star']}")
    check(first["hidden_stems"] == [{"name": "乙", "role": "本气", "element": "木", "ten_star": "正财"}],
          "首步藏干 乙/本气/正财")
    check(first["nayin"] == "城头土", f"首步纳音 {first['nayin']}")
    check(first["terrain"] == "胎", f"首步地势 {first['terrain']}")
    check(all("大运" in r["positions"] for r in first["relations"]), "关系均含大运位")
    check("桃花" in [s["name"] for s in first["shensha"]], "首步神煞含桃花")

    no_gender = dict(PAYLOAD)
    no_gender["birth"] = {k: v for k, v in PAYLOAD["birth"].items() if k != "gender"}
    no_gender_result = cast(no_gender)
    jsonschema.validate(no_gender_result, SCHEMA)
    check(no_gender_result["luck"] is None, "未指定性别时大运为 null")

    cases = [
        ("甲", "丑", "天乙贵人", None),
        ("甲", "巳", "文昌", None),
        ("甲", "辰", "金舆", None),
        ("庚", "辰", "魁罡", "庚辰"),
    ]
    for day_stem, branch, expected, day_ganzhi in cases:
        hit_names = [h["name"] for h in shensha.hits(
            day_stem, "申", "子", branch, day_ganzhi=day_ganzhi)]
        check(expected in hit_names, f"神煞表 {day_stem}/{branch} 命中{expected}")

    print()
    if failures:
        print(f"{len(failures)} 项失败")
        raise SystemExit(1)
    print("大运扩展字段回归通过。")


if __name__ == "__main__":
    main()
