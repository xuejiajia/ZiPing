# -*- coding: utf-8 -*-
"""同源版本的字符级异文对齐。

只比较同一 dedup_key 的不同文本版本。章节一致时优先对齐同章节片段，
章节名不一致时退化为归一化文本相似度，结果只用于校勘展示，不改变检索排序。
"""
from __future__ import annotations

from difflib import SequenceMatcher

import normalize as nz
from registry import ROLE_LABEL


def _chapter_key(chunk: dict) -> tuple:
    return (tuple(chunk.get("chapter_path") or []), chunk.get("segment"), chunk.get("kind"))


def _similarity(left: dict, right: dict) -> float:
    left_text = nz.match_text(left.get("text") or "")
    right_text = nz.match_text(right.get("text") or "")
    if not left_text or not right_text:
        return 0.0
    return SequenceMatcher(None, left_text, right_text, autojunk=False).ratio()


def _best_match(base: dict, candidates: list[dict]) -> tuple[dict | None, float]:
    if not candidates:
        return None, 0.0
    same_chapter = [item for item in candidates if _chapter_key(item) == _chapter_key(base)]
    pool = same_chapter or candidates
    ranked = sorted(((_similarity(base, item), item) for item in pool),
                    key=lambda pair: pair[0], reverse=True)
    return ranked[0][1], ranked[0][0]


def _diff(left: str, right: str, limit: int = 1800) -> list[dict]:
    left = left[:limit]
    right = right[:limit]
    matcher = SequenceMatcher(None, left, right, autojunk=False)
    out: list[dict] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        out.append({
            "op": tag,
            "base": left[i1:i2],
            "variant": right[j1:j2],
            "base_start": i1,
            "base_end": i2,
            "variant_start": j1,
            "variant_end": j2,
        })
    return out


def collate(base: dict, chunks: list[dict], *, max_chars: int = 1800) -> dict:
    family_chunks = [item for item in chunks
                     if item.get("dedup_key") == base.get("dedup_key")
                     and item.get("book_id") != base.get("book_id")
                     and item.get("kind") == base.get("kind")]
    by_book: dict[str, list[dict]] = {}
    for item in family_chunks:
        by_book.setdefault(item.get("book_id") or "", []).append(item)
    variants: list[dict] = []
    for book_id, candidates in sorted(by_book.items()):
        match, similarity = _best_match(base, candidates)
        if not match:
            continue
        base_text = base.get("text") or ""
        variant_text = match.get("text") or ""
        changes = _diff(base_text, variant_text, max_chars)
        variants.append({
            "book_id": book_id,
            "book": match.get("short_title"),
            "role": match.get("role"),
            "role_label": ROLE_LABEL.get(match.get("role"), match.get("role")),
            "chunk_id": match.get("id"),
            "chapter": match.get("chapter_path") or [],
            "line_start": match.get("line_start"),
            "line_end": match.get("line_end"),
            "text": variant_text[:max_chars],
            "similarity": round(similarity, 4),
            "change_count": len(changes),
            "changes": changes,
            "exact_match": not changes,
        })
    return {
        "available": bool(variants),
        "base": {
            "book_id": base.get("book_id"),
            "book": base.get("short_title"),
            "role": base.get("role"),
            "chunk_id": base.get("id"),
            "chapter": base.get("chapter_path") or [],
            "line_start": base.get("line_start"),
            "line_end": base.get("line_end"),
            "text": (base.get("text") or "")[:max_chars],
        },
        "dedup_key": base.get("dedup_key"),
        "variant_count": len(variants),
        "variants": variants,
        "note": "字符差异只表示所收文本版本之间的异文，不自动判定哪一字为正本。",
    }
