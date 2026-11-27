# -*- coding: utf-8 -*-
"""格局成败救应规则回归：构造命盘，检查成/败/救应是否按表命中。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "verify"))

from engine import derived as layer  # noqa: E402
from derived_check import stub_pillars  # noqa: E402

PATTERNS = json.loads((ROOT / "data" / "格局.json").read_text(encoding="utf-8"))
JUDGE = json.loads((ROOT / "data" / "格局成败.json").read_text(encoding="utf-8"))

failures: list[str] = []


def check(ok: bool, label: str) -> None:
    print(("PASS " if ok else "FAIL ") + label)
    if not ok:
        failures.append(label)


def judge(stems: list[str], branches: list[str]) -> dict:
    stub = stub_pillars(stems, branches)
    strength = layer.build_strength(stub)
    reading = layer.build_pattern(stub, PATTERNS, strength, JUDGE)
    return reading["candidates"][0]["judgement"]


def labels(hits: list[dict]) -> list[str]:
    return [h["id"] for h in hits]


def main() -> None:
    # 正官格：财印并见、不相邻 → 成格（避开月支刑冲破害）
    j = judge(["己", "辛", "甲", "癸"], ["丑", "酉", "寅", "亥"])
    check(j["status"] == "成格", f"正官格财印不相碍 → {j['status']}")
    check("guan_cai_yin" in labels(j["cheng_hits"]), "命中官逢财印")

    # 正官格：伤官透 → 成中有败/破格，必含官逢伤
    j = judge(["己", "辛", "甲", "丁"], ["丑", "酉", "寅", "亥"])
    check("guan_shang" in labels(j["bai_hits"]), f"官逢伤命中（{j['status']}）")
    check(j["status"] in {"成中有败", "成中有败（见救应）", "破格"}, f"官逢伤状态 {j['status']}")

    # 正官格：伤官 + 印透 → 见救应
    j = judge(["丁", "辛", "甲", "癸"], ["丑", "酉", "寅", "亥"])
    check("guan_shang_yin" in labels(j["jiu_hits"]), "官逢伤透印救应命中")

    # 财格：比劫 + 食神透 → 财逢劫透食以化
    j = judge(["甲", "戊", "甲", "丙"], ["寅", "辰", "子", "寅"])
    check(j["group"] == "财格", f"财格归组 {j['group']}")
    check("cai_jie_shi" in labels(j["jiu_hits"]), "财逢劫透食救应命中")

    # 食神格：偏印并见 → 食神逢枭
    j = judge(["壬", "丙", "甲", "戊"], ["申", "巳", "子", "辰"])
    check(j["group"] == "食神格", f"食神格归组 {j['group']}")
    check("shi_xiao" in labels(j["bai_hits"]), "食神逢枭败格命中")

    # 阳刃格：无官杀、无食伤 → 破格
    j = judge(["甲", "乙", "甲", "甲"], ["子", "卯", "亥", "子"])
    check(j["group"] == "阳刃格", f"阳刃格归组 {j['group']}")
    check("ren_wu_guan_sha" in labels(j["bai_hits"]), "阳刃无官煞败格命中")
    check(j["status"] == "破格", f"阳刃无制状态 {j['status']}")

    print()
    if failures:
        print(f"{len(failures)} 项失败")
        raise SystemExit(1)
    print("格局成败救应规则回归通过。")


if __name__ == "__main__":
    main()
