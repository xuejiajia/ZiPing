# -*- coding: utf-8 -*-
"""命令行入口。

    python cli.py search "月令用神" --top 5
    python cli.py search "伤官见官" --school geju --school bingyao
    python cli.py search "调候" --book qiongtong_baojian --show 3
    python cli.py cite "qiongtong_baojian#0012"
    python cli.py facets
"""
from __future__ import annotations

import argparse
import json
import textwrap

import retriever
from registry import SCHOOLS


def cmd_search(args) -> None:
    r = retriever.get_retriever()
    res = r.search(
        args.query,
        top_k=args.top,
        schools=args.school,
        books=args.book,
        families=args.family,
        segments=args.segment,
        include_charts=args.include_charts,
        include_variants=args.include_variants,
        include_variant_diff=args.variant_diff,
    )
    print(f"查询：{res['query']}　归一：{res['normalized']}　候选：{res['candidate_count']}")
    print(f"分词：{' '.join(res['tokens'])}\n")
    for i, h in enumerate(res["hits"], 1):
        print(f"{i}. [{h['score']:.2f}] {h['citation']}　{h['role_label']}　{wrapper(h)}")
        if args.show:
            body = textwrap.indent(textwrap.fill(h["text"], args.width), "    ")
            print(body)
        if args.variant_diff and h.get("variant_collation"):
            diff = h["variant_collation"]
            print(f"    同源逐字异文：{diff['variant_count']} 本")
            for variant in diff.get("variants") or []:
                print(f"    - 《{variant['book']}》相似度 {variant['similarity']:.1%}，"
                      f"差异 {variant['change_count']} 处，原文 L{variant['line_start']}-{variant['line_end']}")
                for change in variant.get("changes", [])[:12]:
                    print(f"      {change['op']}: {change['base']!r} → {change['variant']!r}")
        print()


def wrapper(h: dict) -> str:
    schools = "/".join(s.split("·")[0] for s in h["school_labels"]) or "-"
    return f"流派：{schools}　短语命中：{h['phrase_hits']}　同族另有 {h['variants']} 本"


def cmd_cite(args) -> None:
    r = retriever.get_retriever()
    c = r.get(args.chunk_id)
    if not c:
        raise SystemExit(f"未找到片段：{args.chunk_id}")
    if args.context:
        for nb in r.neighbors(args.chunk_id, args.context, args.context):
            tag = "▶" if nb["id"] == args.chunk_id else " "
            print(f"{tag} L{nb['line_start']}-{nb['line_end']}：{nb['text']}\n")
        return
    print(f"{c['id']}　《{c['short_title']}》　{c['chapter_path']}　L{c['line_start']}-{c['line_end']}")
    print(c["text"])


def cmd_facets(args) -> None:
    r = retriever.get_retriever()
    f = r.facets()
    print(json.dumps(f, ensure_ascii=False, indent=2))


def main() -> None:
    ap = argparse.ArgumentParser(description="子平古籍检索")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("search", help="关键词检索")
    s.add_argument("query")
    s.add_argument("--top", type=int, default=5)
    s.add_argument("--school", action="append", choices=list(SCHOOLS), help="限定流派，可重复")
    s.add_argument("--book", action="append", help="限定 book_id，可重复")
    s.add_argument("--family", action="append", help="限定版本族，可重复")
    s.add_argument("--segment", action="append", help="限定段落类型：原文/徐注/正文/表格")
    s.add_argument("--include-charts", action="store_true", help="含命例盘式")
    s.add_argument("--include-variants", action="store_true", help="同族各本都列出")
    s.add_argument("--variant-diff", action="store_true", help="显示同源版本字符级异文")
    s.add_argument("--show", action="store_true", help="显示正文")
    s.add_argument("--width", type=int, default=100)
    s.set_defaults(func=cmd_search)

    c = sub.add_parser("cite", help="按 chunk_id 取原文")
    c.add_argument("chunk_id")
    c.add_argument("--context", type=int, default=0, help="前后各取 N 个片段")
    c.set_defaults(func=cmd_cite)

    f = sub.add_parser("facets", help="查看流派/版本族/段落分布")
    f.set_defaults(func=cmd_facets)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
