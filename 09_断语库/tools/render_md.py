#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""由 断语库.json 生成人类可读的 断语库.md 与 核验清单.md。

用法：
    python3 tools/render_md.py
"""
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "断语库.json"

TOPIC_LABEL = {
    "婚姻": "婚姻", "事业": "事业", "财运": "财运", "健康": "健康",
    "子女": "子女", "父母": "父母", "性情": "性情", "格局": "格局", "岁运": "岁运",
}
DISPOSITION_DESC = {
    "采信": "可作结构性表述使用，仍须核验条件",
    "限用": "仅在标注口径与条件下使用，禁止绝对化输出",
    "不采信": "仅存档，用于识别与过滤，不进入输出",
}
STRENGTH_DESC = {"强": "结构性强", "中": "中等", "弱": "弱提示"}


def comp_source(src):
    parts = [src["book"]]
    if src.get("chapter"):
        parts.append(src["chapter"])
    return "·".join(parts)


def source_line(src):
    return f"{comp_source(src)}（{src['grade']}／{src['verify']}）"


def main():
    data = json.loads(SRC.read_text(encoding="utf-8"))
    meta = data["meta"]
    entries = data["entries"]
    order = {t: i for i, t in enumerate(meta["topic_order"])}
    entries = sorted(entries, key=lambda e: (order[e["topic"]], e["id"]))

    lines = []
    lines.append(f"# {meta['name']}（v{meta['version']}）\n")
    lines.append(f"> 更新：{meta['updated']}　条目：{len(entries)} 条　口径：男命／女命／通用\n")
    lines.append(f"> 定位：{meta['scope']}\n")
    lines.append("## 使用前提\n")
    lines.append("本库是**文献语料**，不是预测结论生成器。任何一条断语，必须先核对盘面条件是否成立、口径是否匹配，再看处置级别。价值评判、必死必灾、医学与心理学断言一律不采信。\n")
    lines.append("## 统计\n")
    lines.append(f"- 主题分布：{'；'.join(f'{k} {v}' for k, v in Counter(e['topic'] for e in entries).items())}")
    lines.append(f"- 处置分布：{'；'.join(f'{k} {v}' for k, v in Counter(e['disposition'] for e in entries).items())}")
    lines.append(f"- 口径分布：{'；'.join(f'{k} {v}' for k, v in Counter(e['gender_scope'] for e in entries).items())}")
    lines.append(f"- 来源等级：{'；'.join(f'{k} {v}' for k, v in Counter(e['source']['grade'] for e in entries).items())}")
    lines.append(f"- 核验状态：{'；'.join(f'{k} {v}' for k, v in Counter(e['source']['verify'] for e in entries).items())}\n")
    lines.append("## 处置级别定义\n")
    for key, desc in DISPOSITION_DESC.items():
        lines.append(f"- **{key}**：{desc}")
    lines.append("")

    for topic in meta["topic_order"]:
        group = [e for e in entries if e["topic"] == topic]
        lines.append(f"# {topic}（{len(group)} 条）\n")
        for e in group:
            lines.append(f"## {e['id']}　{e['text']}\n")
            lines.append(f"- **释义**：{e['plain']}")
            lines.append(f"- **适用条件**：{'；'.join(e['conditions'])}")
            if e["trigger"]:
                lines.append(f"- **盘面触发（提示）**：{e['trigger']}")
            lines.append(f"- **口径／强度**：{e['gender_scope']}／{STRENGTH_DESC[e['strength']]}")
            lines.append(f"- **处置**：{e['disposition']}　（{DISPOSITION_DESC[e['disposition']]}）")
            lines.append(f"- **出处**：{source_line(e['source'])}")
            if e["source"].get("note"):
                lines.append(f"- **来源备注**：{e['source']['note']}")
            lines.append(f"- **用法约束**：{e['use_note']}")
            lines.append(f"- **标签**：{'、'.join(e['tags'])}\n")

    (ROOT / "断语库.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")

    verify = [e for e in entries if e["source"]["verify"] != "不适用"]
    verify_sorted = sorted(verify, key=lambda e: (e["source"]["verify"] != "待核", e["source"]["book"], e["id"]))
    book_groups = defaultdict(list)
    for e in verify_sorted:
        book_groups[e["source"]["book"]].append(e)

    lines2 = []
    lines2.append(f"# {meta['name']} 核验清单（v{meta['version']}）\n")
    lines2.append(f"> 生成日期：{meta['updated']}\n")
    lines2.append("## 状态说明\n")
    lines2.append("- **已核篇名**：篇名与通行本文字已核对，底本行号仍未核；可直接引用篇名，行号引用前须复核。")
    lines2.append("- **待核**：仅到书级或篇级线索，文字或篇名需对底本核对；**未核前不得当书证使用**。")
    lines2.append("- **不适用**：口诀、俗谚或宫位原则，无书证；不得冒充古籍原文。\n")
    lines2.append(f"共 {len(verify)} 条需核（已核篇名 {sum(1 for e in verify if e['source']['verify']=='已核篇名')} 条，待核 {sum(1 for e in verify if e['source']['verify']=='待核')} 条）。\n")

    priority = [e for e in verify if e["source"]["verify"] == "待核" and e["source"]["grade"] == "书级"]
    if priority:
        lines2.append("## 优先核验（书级待核，共 %d 条）\n" % len(priority))
        lines2.append("| ID | 断语 | 书名 | 篇 | 备注 |")
        lines2.append("|---|---|---|---|---|")
        for e in priority:
            note = (e["source"].get("note") or "").replace("|", "／")
            lines2.append(f"| {e['id']} | {e['text']} | {e['source']['book']} | {e['source']['chapter'] or '—'} | {note} |")
        lines2.append("")

    for book in sorted(book_groups, key=lambda b: (b == "民间口诀", b)):
        group = book_groups[book]
        lines2.append(f"## {book}（{len(group)} 条）\n")
        lines2.append("| ID | 断语 | 篇 | 状态 | 备注 |")
        lines2.append("|---|---|---|---|---|")
        for e in group:
            note = (e["source"].get("note") or "").replace("|", "／")
            lines2.append(f"| {e['id']} | {e['text']} | {e['source']['chapter'] or '—'} | {e['source']['verify']} | {note} |")
        lines2.append("")

    (ROOT / "核验清单.md").write_text("\n".join(lines2).rstrip() + "\n", encoding="utf-8")
    print(f"已生成：{ROOT / '断语库.md'}")
    print(f"已生成：{ROOT / '核验清单.md'}")


if __name__ == "__main__":
    main()
