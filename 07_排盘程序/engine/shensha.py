# -*- coding: utf-8 -*-
"""常用神煞：固定表与命中检查。

只收本项目明确采用、可逐项复核的常用项：
  天乙贵人、文昌、驿马、桃花、华盖、将星、劫煞、亡神、金舆、魁罡、空亡。
阴刃、天德、月德等各家取法不一或须兼看月令，本层不列；神煞只作结构提示，
不单独断吉凶，也不替代格局、旺衰与岁运判断。
"""
from __future__ import annotations

POSITIONS = ("年", "月", "日", "时")

# 日干起例：天乙贵人、文昌、金舆
TIANYI = {
    "甲": "丑未", "戊": "丑未", "庚": "丑未",
    "乙": "子申", "己": "子申",
    "丙": "亥酉", "丁": "亥酉",
    "壬": "卯巳", "癸": "卯巳",
    "辛": "寅午",
}
WENCHANG = {
    "甲": "巳", "乙": "午", "丙": "申", "戊": "申",
    "丁": "酉", "己": "酉", "庚": "亥", "辛": "子",
    "壬": "寅", "癸": "卯",
}
JINYU = {
    "甲": "辰", "乙": "巳", "丙": "未", "丁": "申",
    "戊": "未", "己": "申", "庚": "戌", "辛": "亥",
    "壬": "丑", "癸": "寅",
}

# 年支／日支三合起例
YIMA = {"申子辰": "寅", "寅午戌": "申", "巳酉丑": "亥", "亥卯未": "巳"}
TAOHUA = {"申子辰": "酉", "寅午戌": "卯", "巳酉丑": "午", "亥卯未": "子"}
HUAGAI = {"申子辰": "辰", "寅午戌": "戌", "巳酉丑": "丑", "亥卯未": "未"}
JIANGXING = {"申子辰": "子", "寅午戌": "午", "巳酉丑": "酉", "亥卯未": "卯"}
JIESHA = {"申子辰": "巳", "寅午戌": "亥", "巳酉丑": "寅", "亥卯未": "申"}
WANGSHEN = {"申子辰": "亥", "寅午戌": "巳", "巳酉丑": "申", "亥卯未": "寅"}

TRINE_RULES = (
    ("驿马", YIMA, "三合驿马：申子辰寅、寅午戌申、巳酉丑亥、亥卯未巳"),
    ("桃花", TAOHUA, "三合桃花：申子辰酉、寅午戌卯、巳酉丑午、亥卯未子"),
    ("华盖", HUAGAI, "三合华盖：申子辰辰、寅午戌戌、巳酉丑丑、亥卯未未"),
    ("将星", JIANGXING, "三合将星：申子辰子、寅午戌午、巳酉丑酉、亥卯未卯"),
    ("劫煞", JIESHA, "三合劫煞：申子辰巳、寅午戌亥、巳酉丑寅、亥卯未申"),
    ("亡神", WANGSHEN, "三合亡神：申子辰亥、寅午戌巳、巳酉丑申、亥卯未寅"),
)

KUIGANG = {"庚辰", "庚戌", "壬辰", "戊戌"}


def _group_of(branch: str) -> str | None:
    for group in YIMA:
        if branch in group:
            return group
    return None


def _hit(day_stem: str, branch: str, table: dict[str, str]) -> bool:
    return branch in table.get(day_stem, "")


def hits(day_stem: str, year_branch: str, day_branch: str, branch: str,
         stem: str | None = None, day_ganzhi: str | None = None,
         day_kong: set[str] | None = None) -> list[dict]:
    """返回某支（及可选的干）命中的常用神煞；只列命中项。"""
    out: list[dict] = []

    def add(name: str, basis: str, rule_source: str, kind: str = "branch") -> None:
        out.append({"name": name, "basis": basis, "hit": branch if kind == "branch" else (stem or ""),
                    "rule_source": rule_source})

    if _hit(day_stem, branch, TIANYI):
        add("天乙贵人", f"日干{day_stem}，天乙在{TIANYI[day_stem]}；见{branch}", "日干起例·天乙贵人表")
    if _hit(day_stem, branch, WENCHANG):
        add("文昌", f"日干{day_stem}，文昌在{WENCHANG[day_stem]}；见{branch}", "日干起例·文昌表")
    if _hit(day_stem, branch, JINYU):
        add("金舆", f"日干{day_stem}，金舆在{JINYU[day_stem]}；见{branch}", "日干起例·金舆表")

    for name, table, source in TRINE_RULES:
        for base_name, base_branch in (("年支", year_branch), ("日支", day_branch)):
            expect = table.get(_group_of(base_branch) or "", "")
            if expect == branch:
                add(name, f"{base_name}{base_branch}属{_group_of(base_branch)}局，{name}在{expect}；见{branch}", source)

    if day_ganzhi in KUIGANG and branch == day_ganzhi[1]:
        add("魁罡", f"日柱{day_ganzhi}为魁罡；见{branch}", "魁罡四日：庚辰、庚戌、壬辰、戊戌")

    if day_kong and branch in day_kong:
        add("空亡", f"日旬空亡在{'、'.join(sorted(day_kong))}；见{branch}", "日柱旬空")

    # 去重：同名只保留第一条，避免年支/日支同局重复
    seen: set[str] = set()
    unique: list[dict] = []
    for item in out:
        if item["name"] in seen:
            continue
        seen.add(item["name"])
        unique.append(item)
    return unique


def natal(day_stem: str, year_branch: str, day_branch: str, branches: list[str],
          day_ganzhi: str, day_kong: set[str] | None = None) -> list[dict]:
    """四柱神煞：按四支逐个检查，聚合同名神煞的位置。"""
    by_name: dict[str, dict] = {}
    for position, branch in zip(POSITIONS, branches):
        for hit in hits(day_stem, year_branch, day_branch, branch,
                        day_ganzhi=day_ganzhi if position == "日" else None,
                        day_kong=day_kong):
            item = by_name.setdefault(hit["name"], {
                "name": hit["name"], "detail": hit["basis"], "positions": [],
                "present": True, "rule_source": hit["rule_source"],
            })
            if position not in item["positions"]:
                item["positions"].append(position)
    return list(by_name.values())
