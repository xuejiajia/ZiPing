# -*- coding: utf-8 -*-
"""BM25 索引：中文二元组倒排，带标题加权与短语加分。

不依赖第三方检索库，索引在进程内构建，重建一次约数秒；chunks 落盘为 gz。
"""
from __future__ import annotations

import gzip
import json
import math
import time
from array import array
from collections import defaultdict
from pathlib import Path

import normalize as nz

INDEX_DIR = Path(__file__).resolve().parent / "index"
CHUNKS_GZ = INDEX_DIR / "chunks.jsonl.gz"
META_JSON = INDEX_DIR / "meta.json"

K1 = 1.2
B = 0.75
TITLE_WEIGHT = 3      # 章节标题与书名参与索引的重复次数
MIN_MATCH_LEN = 10


def save_chunks(chunks: list[dict]) -> Path:
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    with gzip.open(CHUNKS_GZ, "wt", encoding="utf-8", compresslevel=6) as f:
        for c in chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    return CHUNKS_GZ


def load_chunks(path: Path | None = None) -> list[dict]:
    path = path or CHUNKS_GZ
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def indexable(chunk: dict) -> bool:
    """命例盘式也进索引，但默认被 kinds 过滤器挡在检索结果之外。"""
    return len(chunk.get("match") or "") >= MIN_MATCH_LEN


def _title_tokens(chunk: dict) -> list[str]:
    parts = ["".join(chunk["chapter_path"]), chunk["short_title"]]
    out: list[str] = []
    for p in parts:
        out.extend(nz.tokens(nz.match_text(p)))
    return out


class BM25:
    def __init__(self, chunks: list[dict]) -> None:
        self.chunks = chunks
        self.docs = [c for c in chunks if indexable(c)]
        self.doc_index = {c["id"]: i for i, c in enumerate(self.docs)}
        self.postings: dict[str, array] = {}
        self.df: dict[str, int] = {}
        self.doc_len = array("i", [0]) * len(self.docs)
        self._build()

    def _build(self) -> None:
        postings = self.postings
        doc_len = array("i", [0]) * len(self.docs)
        for i, c in enumerate(self.docs):
            toks = nz.tokens(c["match"])
            toks.extend(_title_tokens(c) * TITLE_WEIGHT)
            doc_len[i] = len(toks)
            freq: dict[str, int] = defaultdict(int)
            for t in toks:
                freq[t] += 1
            for t, tf in freq.items():
                postings.setdefault(t, array("i"))
                postings[t].append(i)
                postings[t].append(tf)
        self.df = {t: len(p) // 2 for t, p in postings.items()}
        self.doc_len = doc_len
        self.N = len(self.docs)
        self.avgdl = sum(doc_len) / max(1, self.N)

    def idf(self, term: str) -> float:
        df = self.df.get(term, 0)
        if df == 0:
            return 0.0
        return math.log(1 + (self.N - df + 0.5) / (df + 0.5))

    def score(
        self,
        query_tokens: list[str],
        allowed: set[int] | None = None,
    ) -> dict[int, float]:
        scores: dict[int, float] = defaultdict(float)
        matched: dict[int, set[str]] = defaultdict(set)
        for t in query_tokens:
            post = self.postings.get(t)
            if not post:
                continue
            idf = self.idf(t)
            for k in range(0, len(post), 2):
                doc = post[k]
                if allowed is not None and doc not in allowed:
                    continue
                tf = post[k + 1]
                dl = self.doc_len[doc]
                scores[doc] += idf * tf * (K1 + 1) / (tf + K1 * (1 - B + B * dl / self.avgdl))
                matched[doc].add(t)
        return scores, matched

    def stats(self) -> dict:
        return {
            "docs": self.N,
            "vocab": len(self.postings),
            "postings": sum(len(p) // 2 for p in self.postings.values()),
            "avg_doc_len": round(self.avgdl, 1),
            "total_chars": sum(len(c["text"]) for c in self.docs),
        }


def build(chunks: list[dict] | None = None, verbose: bool = True) -> tuple[BM25, dict]:
    t0 = time.time()
    chunks = chunks or load_chunks()
    save_chunks(chunks)
    t1 = time.time()
    bm25 = BM25(chunks)
    t2 = time.time()
    stats = bm25.stats()
    meta = {
        "built_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "chunk_total": len(chunks),
        "chunks_path": str(CHUNKS_GZ.name),
        "seconds": {"write": round(t1 - t0, 2), "index": round(t2 - t1, 2)},
        **stats,
    }
    META_JSON.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    if verbose:
        print(json.dumps(meta, ensure_ascii=False, indent=2))
    return bm25, meta


if __name__ == "__main__":
    build()
