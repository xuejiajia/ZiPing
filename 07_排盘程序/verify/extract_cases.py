# -*- coding: utf-8 -*-
"""从古籍正文抽取命例，作为排盘引擎的回归测试集。

滴天髓阐微：四柱行 ＋ 大运序列行。
子平真诠评注：四柱行 ＋ 大运行 ＋ 两个代码块（地势／十神／天干／地支／藏干／藏干十神）。

这些命例没有出生日期，只能校验遁法与派生映射，不能校验节气与起运岁数。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SOURCES = [
    ("滴天髓阐微", ROOT / "01_核心经典" / "滴天髓阐微（任铁樵注全本）.md"),
    ("子平真诠评注", ROOT / "01_核心经典" / "子平真诠评注（徐乐吾·原文徐注分离标注本）.md"),
]
OUT = Path(__file__).resolve().parent / "命例集.json"

G = r"[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]"
FOUR = re.compile(r"^\s*" + G + r"(?:[ \u3000]+" + G + r"){3}\s*$")
SEQ = re.compile(r"^\s*" + G + r"(?:[ \u3000]+" + G + r")+\s*$")
STEMS = set("甲乙丙丁戊己庚辛壬癸")
BRANCHES = set("子丑寅卯辰巳午未申酉戌亥")


def _rows(block: list[str]) -> list[list[str]]:
    return [[c.strip() for c in line.split("|")] for line in block]


def _blocks(lines: list[str], start: int, stop: int) -> list[list[list[str]]]:
    out, cur, inside = [], [], False
    for line in lines[start:stop]:
        if line.strip().startswith("```"):
            if inside:
                if cur:
                    out.append(_rows(cur))
                cur = []
            inside = not inside
            continue
        if inside and "|" in line:
            cur.append(line)
    return out


def _match_block(blocks, expected: list[str]) -> dict | None:
    for rows in blocks:
        if len(rows) != 6 or len(rows[0]) != len(expected):
            continue
        if not all(len(r) == len(expected) for r in rows):
            continue
        stems, branches = rows[2], rows[3]
        if not all(s in STEMS for s in stems) or not all(b in BRANCHES for b in branches):
            continue
        if [s + b for s, b in zip(stems, branches)] != expected:
            continue
        return {"terrain": rows[0], "ten_star": rows[1],
                "hidden_stems": rows[4], "hidden_ten_star": rows[5]}
    return None


def extract() -> list[dict]:
    cases: list[dict] = []
    for source, path in SOURCES:
        lines = path.read_text(encoding="utf-8").split("\n")
        hits = [i for i, line in enumerate(lines) if FOUR.match(line)]
        for n, i in enumerate(hits):
            pillars = lines[i].split()
            stop = hits[n + 1] if n + 1 < len(hits) else min(len(lines), i + 40)
            luck: list[str] = []
            j = i + 1
            while j < stop and not lines[j].strip():
                j += 1
            if j < stop and SEQ.match(lines[j]):
                luck = lines[j].split()
            blocks = _blocks(lines, i + 1, stop)
            cases.append({
                "id": f"{source}-{n + 1:04d}",
                "source": source,
                "file": path.name,
                "line": i + 1,
                "pillars": list(pillars),
                "luck_sequence": luck,
                "pillar_rows": _match_block(blocks, list(pillars)),
                "luck_rows": _match_block(blocks, luck) if luck else None,
            })
    return cases


if __name__ == "__main__":
    cases = extract()
    OUT.write_text(json.dumps(cases, ensure_ascii=False, indent=1), encoding="utf-8")
    by_source: dict[str, int] = {}
    for c in cases:
        by_source[c["source"]] = by_source.get(c["source"], 0) + 1
    print(f"命例 {len(cases)} 条 → {OUT.name}")
    for source, count in by_source.items():
        sub = [c for c in cases if c["source"] == source]
        print(f"  {source}: {count} 条，带大运 {sum(1 for c in sub if c['luck_sequence'])}，"
              f"带四柱派生行 {sum(1 for c in sub if c['pillar_rows'])}，"
              f"带大运派生行 {sum(1 for c in sub if c['luck_rows'])}")