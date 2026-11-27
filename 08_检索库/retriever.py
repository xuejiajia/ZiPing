# -*- coding: utf-8 -*-
"""检索 API：过滤、同族去重、带行号引用。

默认行为：
- 只在正文/表格片段里检索，命例盘式默认排除；
- 同一 dedup_key 的多个版本只出一个代表，优先首选本；
- 每条结果都带 书名 / 版本角色 / 卷次 / 章节 / 段落类型 / 行号。
"""
from __future__ import annotations

import re
import threading
from dataclasses import dataclass, field
from typing import Iterable

import indexer
import normalize as nz
import variant_collation
from registry import ROLE_LABEL, SCHOOLS

PHRASE_BONUS = 6.0
COVERAGE_FLOOR = 0.55

_lock = threading.Lock()
_singleton: "Retriever | None" = None


def _as_list(v) -> list[str]:
    if v is None:
        return []
    if isinstance(v, str):
        return [v]
    return list(v)


@dataclass
class Hit:
    chunk: dict
    score: float
    coverage: float
    phrase_hits: int
    matched: list[str] = field(default_factory=list)
    variants: int = 0
    variant_books: list[str] = field(default_factory=list)
    variant_details: dict | None = None

    @property
    def citation(self) -> str:
        c = self.chunk
        parts = []
        if c.get("volume"):
            parts.append(c["volume"])
        if c.get("chapter_path"):
            parts.append(c["chapter_path"][-1])
        tail = "·".join(parts)
        seg = f"（{c['segment']}）" if c["segment"] not in ("正文",) else ""
        loc = f"L{c['line_start']}-{c['line_end']}" if c["line_start"] != c["line_end"] else f"L{c['line_start']}"
        head = f"《{c['short_title']}》" + (f"·{tail}" if tail else "")
        return f"{head}{seg}·{loc}"

    def as_dict(self, text_limit: int | None = None) -> dict:
        c = self.chunk
        text = c["text"]
        if text_limit and len(text) > text_limit:
            text = text[:text_limit] + "…"
        return {
            "chunk_id": c["id"],
            "score": round(self.score, 3),
            "coverage": round(self.coverage, 3),
            "phrase_hits": self.phrase_hits,
            "matched": self.matched,
            "variants": self.variants,
            "variant_books": self.variant_books,
            "variant_collation": self.variant_details,
            "book_id": c["book_id"],
            "book": c["short_title"],
            "title": c["book_title"],
            "family": c["family"],
            "role": c["role"],
            "role_label": ROLE_LABEL.get(c["role"], c["role"]),
            "schools": c["schools"],
            "school_labels": [SCHOOLS.get(s, s) for s in c["schools"]],
            "segment": c["segment"],
            "volume": c.get("volume", ""),
            "chapter": c.get("chapter_path", [])[-1] if c.get("chapter_path") else "",
            "chapter_path": c.get("chapter_path", []),
            "kind": c["kind"],
            "line_start": c["line_start"],
            "line_end": c["line_end"],
            "citation": self.citation,
            "text": text,
            "text_sim": nz.to_simplified(text),
        }


class QueryError(ValueError):
    pass


class Retriever:
    def __init__(self, chunks: list[dict] | None = None, bm25: indexer.BM25 | None = None) -> None:
        self.chunks = chunks if chunks is not None else indexer.load_chunks()
        self.bm25 = bm25 if bm25 is not None else indexer.BM25(self.chunks)
        self.by_id = {c["id"]: c for c in self.chunks}
        self.by_book: dict[str, list[dict]] = {}
        for c in self.chunks:
            self.by_book.setdefault(c["book_id"], []).append(c)

    # ---------- 过滤 ----------
    def _allowed(self, schools, books, families, segments, kinds, include_charts) -> set[int] | None:
        schools = set(_as_list(schools))
        books = set(_as_list(books))
        families = set(_as_list(families))
        segments = set(_as_list(segments))
        if not any((schools, books, families, segments, kinds)) and include_charts:
            return None
        allowed: set[int] = set()
        default_kinds = set(kinds) if kinds else {"text", "table"}
        if include_charts:
            default_kinds |= {"chart", "code"}
        for i, c in enumerate(self.bm25.docs):
            if c["kind"] not in default_kinds:
                continue
            if schools and not (set(c["schools"]) & schools):
                continue
            if books and c["book_id"] not in books:
                continue
            if families and c["family"] not in families:
                continue
            if segments and c["segment"] not in segments:
                continue
            allowed.add(i)
        return allowed

    # ---------- 检索 ----------
    def search(
        self,
        query: str,
        top_k: int = 5,
        schools=None,
        books=None,
        families=None,
        segments=None,
        kinds=None,
        include_charts: bool = False,
        include_variants: bool = False,
        include_variant_diff: bool = False,
        text_limit: int | None = 900,
    ) -> dict:
        q = (query or "").strip()
        if not q:
            raise QueryError("查询为空")
        q_match = nz.match_text(q)
        if not q_match:
            raise QueryError("查询不含可检索的中文内容")

        phrases = re.findall(r"[「“\"]([^」”\"]{2,})[」”\"]", q)
        q_clean = re.sub(r"[「“\"][^」”\"]{0,}[」”\"]", " ", q)
        core_match = nz.match_text(q_clean) or q_match

        core_toks = nz.tokens(core_match)
        toks = list(core_toks)
        for p in phrases:
            toks.extend(nz.tokens(nz.match_text(p)))
        expansions = nz.expand_query(q)[1:]
        for term in expansions:
            toks.extend(nz.tokens(nz.match_text(term)))
        toks = _dedup(toks)
        if not toks:
            raise QueryError("查询分词为空")

        allowed = self._allowed(schools, books, families, segments, kinds, include_charts)
        scores, matched = self.bm25.score(toks, allowed)
        token_set = set(core_toks) or set(toks)
        cand: list[Hit] = []
        for doc, base in scores.items():
            if base <= 0:
                continue
            cov = len(matched.get(doc, ())) / len(token_set)
            phrase_hits = 0
            text = self.bm25.docs[doc]["match"]
            for p in phrases or [core_match]:
                pm = nz.match_text(p)
                if pm and pm in text:
                    phrase_hits += text.count(pm)
            if cov < 0.25 and not phrase_hits:
                continue
            score = base * (COVERAGE_FLOOR + (1 - COVERAGE_FLOOR) * cov)
            if phrase_hits:
                score += PHRASE_BONUS * min(3, phrase_hits)
            cand.append(Hit(self.bm25.docs[doc], score, cov, phrase_hits, sorted(matched.get(doc, ()))))

        cand.sort(key=lambda h: h.score, reverse=True)
        if not cand:
            return {"query": q, "normalized": q_match, "tokens": toks,
                    "expansions": expansions, "hits": [], "candidate_count": 0}

        # 同族去重：每组只留一个代表
        groups: dict[str, list[Hit]] = {}
        for h in cand:
            groups.setdefault(h.chunk["dedup_key"], []).append(h)

        picked: list[Hit] = []
        for key, hs in groups.items():
            hs.sort(key=lambda h: h.score, reverse=True)
            best = hs[0]
            alt = next(
                (h for h in hs if h.chunk["role"] == "primary" and h.score >= best.score * 0.55 and h is not best),
                None,
            )
            if alt is not None and best.chunk["role"] in ("compare", "abridged"):
                best, alt = alt, best
            other_books = sorted({h.chunk["short_title"] for h in hs if h.chunk["book_id"] != best.chunk["book_id"]})
            best.variants = len(other_books)
            best.variant_books = other_books
            if include_variant_diff and best.variants:
                best.variant_details = variant_collation.collate(best.chunk, self.chunks)
            picked.append(best)
            if include_variants:
                for h in hs:
                    if h is not best:
                        h.variants = 0
                        h.variant_books = []
                        picked.append(h)

        picked.sort(key=lambda h: h.score, reverse=True)
        max_score = picked[0].score if picked else 1.0
        picked = [h for h in picked if h.score >= max_score * 0.18][: max(top_k, 1)]
        return {
            "query": q,
            "normalized": q_match,
            "tokens": toks,
            "expansions": expansions,
            "candidate_count": len(cand),
            "hits": [h.as_dict(text_limit) for h in picked],
        }

    def get(self, chunk_id: str) -> dict | None:
        return self.by_id.get(chunk_id)

    def collate_variants(self, chunk_id: str, max_chars: int = 1800) -> dict:
        chunk = self.get(chunk_id)
        if not chunk:
            raise QueryError(f"未找到片段：{chunk_id}")
        return variant_collation.collate(chunk, self.chunks, max_chars=max_chars)

    def neighbors(self, chunk_id: str, before: int = 1, after: int = 1) -> list[dict]:
        c = self.by_id.get(chunk_id)
        if not c:
            return []
        group = self.by_book[c["book_id"]]
        idx = group.index(c)
        lo = max(0, idx - before)
        hi = min(len(group), idx + after + 1)
        return group[lo:hi]

    def facets(self) -> dict:
        schools: dict[str, int] = {}
        families: dict[str, int] = {}
        segments: dict[str, int] = {}
        for c in self.chunks:
            for s in c["schools"]:
                schools[s] = schools.get(s, 0) + 1
            families[c["family"]] = families.get(c["family"], 0) + 1
            segments[c["segment"]] = segments.get(c["segment"], 0) + 1
        return {
            "schools": [{"id": k, "label": SCHOOLS.get(k, k), "chunks": v} for k, v in sorted(schools.items(), key=lambda x: -x[1])],
            "families": sorted(families.items(), key=lambda x: -x[1]),
            "segments": sorted(segments.items(), key=lambda x: -x[1]),
        }


def _dedup(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for i in items:
        if i in seen:
            continue
        seen.add(i)
        out.append(i)
    return out


def get_retriever(force: bool = False) -> Retriever:
    global _singleton
    with _lock:
        if _singleton is None or force:
            _singleton = Retriever()
        return _singleton
