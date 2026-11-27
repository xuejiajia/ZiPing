# -*- coding: utf-8 -*-
"""干支作用关系：合、冲、刑、害、破。

引擎一律用固定表，便于逐项审阅；tyme4py 自带的两两关系另由
library_relations() 给出，供校验脚本做独立对照。
"""
from __future__ import annotations

POSITIONS = ("年", "月", "日", "时")

STEM_COMBINE = {
    "甲己": "土", "乙庚": "金", "丙辛": "水", "丁壬": "木", "戊癸": "火",
}
BRANCH_COMBINE = {
    "子丑": "土", "寅亥": "木", "卯戌": "火", "辰酉": "金", "巳申": "水", "午未": "土",
}
BRANCH_CLASH = ("子午", "丑未", "寅申", "卯酉", "辰戌", "巳亥")
BRANCH_HARM = ("子未", "丑午", "寅巳", "卯辰", "申亥", "酉戌")
BRANCH_PO = ("子酉", "午卯", "申巳", "寅亥", "辰丑", "戌未")
SAN_HE = {"申子辰": "水", "亥卯未": "木", "寅午戌": "火", "巳酉丑": "金"}
SAN_HUI = {
    "寅卯辰": "木（东方）", "巳午未": "火（南方）",
    "申酉戌": "金（西方）", "亥子丑": "水（北方）",
}
SAN_XING = {"寅巳申": "无恩之刑", "丑戌未": "恃势之刑"}
SELF_XING = "辰午酉亥"


def _pairs(n: int):
    return [(i, j) for i in range(n) for j in range(i + 1, n)]


def _lookup(table, a: str, b: str):
    return table.get(a + b) or table.get(b + a)


def _in_pairs(pairs, a: str, b: str) -> bool:
    return any(a + b == p or b + a == p for p in pairs)


def _unique_group_hit(branches: list[str], group: set[str]) -> list[int]:
    """同一支重复出现时只取第一次，避免把同支当成两个三合成员。"""
    seen: set[str] = set()
    hit: list[int] = []
    for i, branch in enumerate(branches):
        if branch in group and branch not in seen:
            seen.add(branch)
            hit.append(i)
    return hit


def detect(stems: list[str], branches: list[str], labels: tuple[str, ...] | list[str] = POSITIONS) -> list[dict]:
    """按给定标签检测干支关系；四柱默认用年/月/日/时。

    流年层会传入 5–6 个成员（四柱＋流年＋大运），用 labels 区分来源。
    """
    if len(stems) != len(branches) or len(stems) != len(labels):
        raise ValueError("stems、branches、labels 长度必须一致")

    out: list[dict] = []

    def add(kind, idx, members, note=""):
        out.append({
            "type": kind,
            "positions": [labels[i] for i in idx],
            "members": members,
            "note": note,
            "rule_source": "engine/relations.py 固定表",
        })

    for i, j in _pairs(len(stems)):
        element = _lookup(STEM_COMBINE, stems[i], stems[j])
        if element:
            add("天干五合", (i, j), stems[i] + stems[j],
                f"合化{element}；成化与否须另判，本层只登记")

    for i, j in _pairs(len(stems)):
        a, b = branches[i], branches[j]
        element = _lookup(BRANCH_COMBINE, a, b)
        if element:
            add("地支六合", (i, j), a + b, f"合化{element}")
        if _in_pairs(BRANCH_CLASH, a, b):
            add("六冲", (i, j), a + b)
        if _in_pairs(BRANCH_HARM, a, b):
            add("六害", (i, j), a + b)
        if _in_pairs(BRANCH_PO, a, b):
            add("六破", (i, j), a + b)
        if {a, b} == set("子卯"):
            add("三刑", (i, j), a + b, "子卯无礼之刑")

    for group, element in SAN_HE.items():
        hit = _unique_group_hit(branches, set(group))
        present = {branches[i] for i in hit}
        if len(present) == 3:
            add("三合局", hit, group, f"合化{element}")
        elif len(present) == 2:
            add("三合半合", hit, "".join(sorted(present)),
                f"{element}局缺{''.join(sorted(set(group) - present))}")

    for group, element in SAN_HUI.items():
        hit = _unique_group_hit(branches, set(group))
        if {branches[i] for i in hit} == set(group):
            add("三会局", hit, group, f"会{element}")

    for group, name in SAN_XING.items():
        hit = _unique_group_hit(branches, set(group))
        present = {branches[i] for i in hit}
        if len(present) == 3:
            add("三刑", hit, group, f"{name}三支齐")
        elif len(present) == 2:
            add("三刑", hit, "".join(sorted(present)), f"{name}两支相刑")

    for b in SELF_XING:
        hit = [i for i, x in enumerate(branches) if x == b]
        if len(hit) >= 2:
            add("自刑", hit, b * len(hit), f"{b}自刑")

    return out


def library_relations(stem_objs: list, branch_objs: list) -> list[dict]:
    """tyme4py 自带的两两关系，用作固定表的独立对照。"""
    out = []
    for i, j in _pairs(4):
        if str(stem_objs[i].get_combine()) == str(stem_objs[j]):
            out.append({"type": "天干五合", "members": f"{stem_objs[i]}{stem_objs[j]}"})
        a, b = branch_objs[i], branch_objs[j]
        for kind, getter in (("地支六合", "get_combine"),
                             ("六冲", "get_opposite"),
                             ("六害", "get_harm")):
            if str(getattr(a, getter)()) == str(b):
                out.append({"type": kind, "members": f"{a}{b}"})
    return out