# -*- coding: utf-8 -*-
"""召回扩展与同源逐字异文回归。"""
from __future__ import annotations

import sys
from pathlib import Path

LIB_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LIB_ROOT))

import normalize  # noqa: E402
import retriever  # noqa: E402


def main() -> None:
    assert "寒暖燥湿" in normalize.expand_query("调候")
    assert "从象" in normalize.expand_query("从格")
    r = retriever.get_retriever(force=True)
    expanded = r.search("从格", top_k=5)
    assert expanded.get("expansions")
    assert expanded["hits"]
    collated = r.search("月令用神", top_k=8, include_variant_diff=True)
    with_diff = [h for h in collated["hits"] if h.get("variant_collation")]
    assert with_diff, "未找到同源版本校勘结果"
    diff = with_diff[0]["variant_collation"]
    assert diff["variant_count"] >= 1
    assert all("changes" in item for item in diff["variants"])
    print("检索召回与同源异文验收：通过")
    print(f"从格补召回 {len(expanded['hits'])} 条；月令用神校勘 {diff['variant_count']} 本")


if __name__ == "__main__":
    main()
