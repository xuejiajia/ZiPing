#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按主题／口径／处置／关键词检索断语库。

用法：
    python3 tools/query.py --topic 婚姻 --scope 女命
    python3 tools/query.py --keyword 财 --disposition 采信
    python3 tools/query.py --id cai-001
    python3 tools/query.py --keyword 七杀 --json
默认不返回“不采信”条目（它们只作存档），需要时加 --include-rejected。
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "断语库.json"


def match(e, args):
    if args.id and e["id"] != args.id:
        return False
    if args.topic and e["topic"] != args.topic:
        return False
    if args.scope and e["gender_scope"] != args.scope:
        return False
    if args.disposition and e["disposition"] != args.disposition:
        return False
    if not args.include_rejected and e["disposition"] == "不采信" and not args.disposition:
        return False
    if args.keyword:
        k = args.keyword
        pool = " ".join([
            e["id"], e["text"], e["plain"], e["topic"], e["subtopic"],
            " ".join(e["conditions"]), " ".join(e["tags"]), e["source"]["book"],
        ])
        if k not in pool:
            return False
    return True


def fmt(e):
    src = e["source"]
    book = src["book"] + (("·" + src["chapter"]) if src["chapter"] else "")
    lines = [
        f"{e['id']}  {e['text']}",
        f"  主题/口径：{e['topic']}／{e['subtopic']}／{e['gender_scope']}　强度：{e['strength']}　处置：{e['disposition']}",
        f"  条件：{'；'.join(e['conditions'])}" + (f"　触发：{e['trigger']}" if e["trigger"] else ""),
        f"  出处：{book}（{src['grade']}／{src['verify']}）",
        f"  约束：{e['use_note']}",
    ]
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--topic")
    p.add_argument("--scope", choices=["通用", "男命", "女命"])
    p.add_argument("--disposition", choices=["采信", "限用", "不采信"])
    p.add_argument("--keyword")
    p.add_argument("--id")
    p.add_argument("--limit", type=int, default=20)
    p.add_argument("--json", action="store_true")
    p.add_argument("--include-rejected", action="store_true")
    args = p.parse_args()

    data = json.loads(SRC.read_text(encoding="utf-8"))
    hits = [e for e in data["entries"] if match(e, args)]
    if args.json:
        print(json.dumps(hits, ensure_ascii=False, indent=2))
        return
    print(f"命中 {len(hits)} 条（显示前 {min(len(hits), args.limit)} 条）\n")
    for e in hits[: args.limit]:
        print(fmt(e))
        print()


if __name__ == "__main__":
    main()
