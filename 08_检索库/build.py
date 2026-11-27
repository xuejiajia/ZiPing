# -*- coding: utf-8 -*-
"""全量重建：切分古籍 → 写 chunks → 建 BM25 索引 → 写 meta。

用法：
    python build.py            # 重建
    python build.py --check    # 只检查登记表与文件是否齐全
"""
from __future__ import annotations

import argparse
import json

import chunker
import indexer
from registry import BOOKS, NON_INDEXED, audit_coverage, check_paths, corpus_total


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只校验登记表")
    args = ap.parse_args()

    missing = check_paths()
    if missing:
        print("登记表中的文件缺失：")
        for m in missing:
            print("  ", m)
        raise SystemExit(1)

    gaps = audit_coverage()
    if gaps:
        print("01–05 下有未登记、也未声明排除的 Markdown（新增语料须先登记或声明排除）：")
        for g in gaps:
            print("  ", g)
        raise SystemExit(1)

    if args.check:
        print(f"登记表 {len(BOOKS)} 本，声明排除 {len(NON_INDEXED)} 份，"
              f"01–05 共 {corpus_total()} 个 Markdown，覆盖完整。")
        return

    print(f"切分 {len(BOOKS)} 本…")
    chunks = chunker.chunk_all()
    print(f"得到 {len(chunks)} 个片段，开始建索引…")
    bm25, meta = indexer.build(chunks)
    print("\n索引概况：")
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    print(f"\n每个片段的平均长度 {meta['avg_doc_len']} 词元，词表 {meta['vocab']} 项。")


if __name__ == "__main__":
    main()
