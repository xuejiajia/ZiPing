# -*- coding: utf-8 -*-
"""生成 data/病药.json：病类→药类映射与可回查引文。

规则映射由派生层按十神占比推导，引文只负责说明“病药”这套取用法的出处，
不是把每一条映射都倒写成原文直断。所有引文都从 08_检索库 的 chunk 中截取，
并记录 chunk_id、起止行，供 derived_check.py 回查。
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT.parent / "08_检索库"
DATA = ROOT / "data"
sys.path.insert(0, str(LIB))

import retriever  # noqa: E402

BOOK_TITLE = {
    "mingli_tanyuan": "命理探源",
    "shenfeng_tongkao": "神峰通考",
    "ziping_zhenquan_pingzhu": "子平真诠评注",
    "yuanhai_ziping": "渊海子平",
    "ditiansui_chanwei": "滴天髓阐微",
    "sanming_tonghui": "三命通会",
}

# key: (book_id, 参考行, 原文片段)
QUOTES = {
    "mingli_def": (
        "mingli_tanyuan", 1061,
        "何以为之病？原八字中原有所害之神也。何以为之药？如八字有所害之字，而得一字而去之之谓也。",
    ),
    "mingli_bi": ("mingli_tanyuan", 1061, "如用财见比肩为病，喜官煞为药也"),
    "mingli_yin": ("mingli_tanyuan", 1061, "如用食神伤官，以印为病，喜财为药也"),
    "shenfeng_general": (
        "shenfeng_tongkao", 82,
        "如用财见比肩为病，喜见官杀为药也。如用食神伤官，以印为病，喜财为药也。",
    ),
    "shenfeng_cong": (
        "shenfeng_tongkao", 634,
        "亦有身弱全克根气，满局财杀，弃命从之者",
    ),
    "ziping_method": (
        "ziping_zhenquan_pingzhu", 1161,
        "(二)病药。以扶为喜，则以伤其扶者为病；以抑为喜，则以去其抑者为病。除其病神，即谓之药。",
    ),
    "ziping_zhuanwang": (
        "ziping_zhenquan_pingzhu", 1161,
        "(四)专旺。四柱之气势，偏于一方其势不可逆，惟有顺其气势为用",
    ),
    "ziping_food": ("ziping_zhenquan_pingzhu", 5338, "食重喜印，财重喜劫"),
    "yuanhai_sha": ("yuanhai_ziping", 2538, "杀重身轻，制乡为福"),
    "yuanhai_yin": ("yuanhai_ziping", 2538, "身旺印多，喜行财地"),
    "yuanhai_cai": ("yuanhai_ziping", 2538, "财多身弱，畏入财乡"),
    "ditian_sha": ("ditiansui_chanwei", 1358, "杀重喜印"),
    "sanming_cai1": ("sanming_tonghui", 3326, "身弱財多喜兄弟羊刃為助"),
    "sanming_cai2": ("sanming_tonghui", 3326, "財多身弱要印扶身"),
}

PRINCIPLES = {
    "比劫": {
        "disease": "比劫偏重（帮身太过）",
        "medicines": [
            {"god": "官杀", "direction": "制", "rank": 1,
             "basis": "比劫过旺，取官杀制之"},
            {"god": "食伤", "direction": "泄", "rank": 2,
             "basis": "原局无官杀可倚时，取食伤泄身"},
        ],
        "citations": ["mingli_bi", "ziping_method"],
    },
    "印": {
        "disease": "印星偏重（生身太过）",
        "medicines": [
            {"god": "财", "direction": "破", "rank": 1,
             "basis": "印重以财破印"},
        ],
        "citations": ["yuanhai_yin", "mingli_yin", "ziping_method"],
    },
    "财": {
        "disease": "财星偏重（财多身弱）",
        "medicines": [
            {"god": "比劫", "direction": "帮", "rank": 1,
             "basis": "财多身弱，取比劫帮身"},
            {"god": "印", "direction": "生", "rank": 2,
             "basis": "比劫不足时，取印星生身"},
        ],
        "citations": ["sanming_cai1", "sanming_cai2", "yuanhai_cai", "ziping_food"],
    },
    "官杀": {
        "disease": "官杀偏重（攻身太过）",
        "medicines": [
            {"god": "印", "direction": "化", "rank": 1,
             "basis": "杀重喜印，以印化杀生身"},
            {"god": "食伤", "direction": "制", "rank": 2,
             "basis": "印星不足时，取食伤制杀"},
        ],
        "citations": ["yuanhai_sha", "ditian_sha", "ziping_method"],
    },
    "食伤": {
        "disease": "食伤偏重（泄身太过）",
        "medicines": [
            {"god": "印", "direction": "制", "rank": 1,
             "basis": "食重喜印，以印制食伤"},
            {"god": "比劫", "direction": "帮", "rank": 2,
             "basis": "印星不足时，取比劫帮身"},
        ],
        "citations": ["ziping_food", "ziping_method"],
    },
}


def cite(key: str) -> dict:
    book, near_line, quote = QUOTES[key]
    chunks = retriever.get_retriever().by_book[book]
    candidates = [c for c in chunks if c["line_start"] <= near_line <= c["line_end"]]
    chunk = next((c for c in candidates if quote in c["text"]), None)
    if chunk is None:
        chunk = next((c for c in chunks if quote in c["text"]), None)
    if chunk is None:
        raise SystemExit(f"引文未能定位：{key} / {quote}")
    index = chunk["text"].find(quote)
    line_start = chunk["line_start"] + chunk["text"][:index].count("\n")
    line_end = line_start + quote.count("\n")
    chapter = "·".join(chunk.get("chapter_path") or [])
    title = BOOK_TITLE[book]
    citation = f"《{title}》·{chapter}·L{line_start}" + (f"-{line_end}" if line_end > line_start else "")
    return {
        "chapter": chapter,
        "citation": citation,
        "quote": quote,
        "source": {
            "book_id": book,
            "chunk_id": chunk["id"],
            "line_start": line_start,
            "line_end": line_end,
        },
    }


def main() -> None:
    general = [cite("mingli_def"), cite("shenfeng_general"), cite("ziping_method")]
    principles = {}
    for group, rule in PRINCIPLES.items():
        principles[group] = {
            "disease": rule["disease"],
            "medicines": rule["medicines"],
            "citations": [cite(key) for key in rule["citations"]],
        }
    caveats = [
        {
            "text": "若日主全无根气、满局财杀，须先辨从格；从格不立病药。",
            "citations": [cite("shenfeng_cong")],
        },
        {
            "text": "若气势偏于一方、其势不可逆，须先辨专旺；专旺不立病药。",
            "citations": [cite("ziping_zhuanwang")],
        },
    ]
    payload = {
        "version": "1.0",
        "built_at": datetime.now().isoformat(timespec="seconds"),
        "source": {
            "note": "病类→药类映射由派生层按十神占比推导；引文只说明病药取用法与个别对应，"
                    "不是逐条原文直断。旺衰为粗判，须结合刑冲合会、调候与成败救应复核。",
        },
        "general": general,
        "principles": principles,
        "caveats": caveats,
    }
    DATA.mkdir(parents=True, exist_ok=True)
    out = DATA / "病药.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"病药.json: {len(principles)} 类病药，{len(general)} 条总说，{len(caveats)} 条禁例")


if __name__ == "__main__":
    main()
