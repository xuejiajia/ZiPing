# -*- coding: utf-8 -*-
"""生成 data/从化.json：从格、专旺、化气的规则与可回查引文。

本文件只收“候选判断”所需的原文：从财/从煞/从儿/从势的总则、五类专旺的
支全条件、化气真假与得时失令。具体成立与否仍由派生层按无根、透干、
月令、争合等条件粗判，不把原文直接当成命盘结论。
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
    "ditiansui_chanwei": "滴天髓阐微",
    "sanming_tonghui": "三命通会",
}

# key: (book_id, 参考行, 原文片段)
QUOTES = {
    "ditian_cong": (
        "ditiansui_chanwei", 3066,
        "日主孤立无气，无地人元，绝无一毫生扶之意，财官强甚，乃为真从也。",
    ),
    "ditian_congshi": (
        "ditiansui_chanwei", 3080,
        "从势者，日主无根，四柱财官食伤并旺，不分强弱，又无劫印生扶日主，"
        "又不能从一神而去，惟有和解之可也。",
    ),
    "ziping_cong_general": (
        "ziping_zhenquan_pingzhu", 6959,
        "从财从煞，其理一也。气势偏旺，日主无根，不得不从其旺势也。",
    ),
    "ziping_cong_yin": (
        "ziping_zhenquan_pingzhu", 6959,
        "从财格而有印，须看印是否通根，如印无根，不碍相从。",
    ),
    "ziping_cong_cai": (
        "ziping_zhenquan_pingzhu", 6955,
        "有弃命保财者，四柱皆财而身无气，舍而从之，格成大贵。",
    ),
    "ziping_cong_sha": (
        "ziping_zhenquan_pingzhu", 6955,
        "有弃命从煞者，四柱皆煞，而日主无根，舍而从之，格成大贵。",
    ),
    "ziping_cong_er": (
        "ziping_zhenquan_pingzhu", 7281,
        "从格忌见比劫，而从儿有食伤引化，不忌比劫，此为不同之点。",
    ),
    "mingli_cong_cai": ("mingli_tanyuan", 1035, "日主无根，弃命从财。"),
    "mingli_cong_sha": ("mingli_tanyuan", 1047, "日主无根，弃命从煞。"),
    "sanming_cong_sha": (
        "sanming_tonghui", 3290,
        "棄命從煞須要㑹煞從財忌煞從煞喜財",
    ),
    "ziping_special_all": (
        "ziping_zhenquan_pingzhu", 7028,
        "甲乙日主，支全亥卯未或寅卯辰，乃曲直仁寿格也。气势偏旺于木，"
        "宜行水木火运，官煞运最忌，财运亦不宜。丙丁日主，支全寅午戌、或巳午未，"
        "为炎上格。戊已日主，支全辰戌丑未为稼穑格。庚辛日主，支全巳酉丑或申酉戌，"
        "为从革格。壬癸日主支全甲子辰或亥子丑，为润下格。五种意义相同。",
    ),
    "shenfeng_wood": (
        "shenfeng_tongkao", 1528,
        "此格日干甲乙木，地支要寅卯辰，或亥卯未全，无半分庚辛之气",
    ),
    "shenfeng_earth": (
        "shenfeng_tongkao", 1546,
        "此格日干戊己，地支要辰戌丑未全，无木克制，有水为用，方成此格。",
    ),
    "shenfeng_metal": (
        "shenfeng_tongkao", 1588,
        "且如庚辛日，见巳酉丑全，或申酉戌全者是也。",
    ),
    "shenfeng_water": (
        "shenfeng_tongkao", 1578,
        "且如壬癸日，要申子辰全，或亥子丑全是也。",
    ),
    "ziping_hua_true": (
        "ziping_zhenquan_pingzhu", 646,
        "甲己相合，生于戌月，土旺乘权，化气有余；年得戊辰，原神透出，为甲己化土格。",
    ),
    "ziping_hua_false": (
        "ziping_zhenquan_pingzhu", 646,
        "化气有真有假。上两造为化气之真者，亦有化气有余，而日带根苗劫印者；"
        "有日主无根，而化神不足者；更有合化虽真，而闲神来伤化气者，皆为假化。",
    ),
    "mingli_hua_true_false": (
        "mingli_tanyuan", 1122,
        "化气有得时失令之不同，如化土于季月为得时，反此皆为失令。"
        "化木为亥卯未月，及正月，为得时，反此皆为失令。得时者为真化，失令者为假化。",
    ),
    "mingli_hua_month": (
        "mingli_tanyuan", 1118,
        "甲遇己，得辰戌丑未则旺相。乙遇庚，得巳酉丑则掀轰。丙遇辛，得申子辰则奋发。"
        "丁遇壬，得亥卯未则清高。戊遇癸，得寅午戌则显荣。",
    ),
    "mingli_hua_note": (
        "mingli_tanyuan", 1118,
        "化气主体，首重日干，年月时次之，须要日辰得旺气，始为美备。",
    ),
    "ditian_hua_false": (
        "ditiansui_chanwei", 3232,
        "假化之局，其象不一，有合神真而日主孤弱者，有化神有余而日带根苗者，"
        "有合神不真而日主夫根者，有化神不足而日主无气者，有既合化神而日主得劫印生扶者，"
        "有既合化而闲神来伤化气者，故假化比真化尤难，更宜细究，庶得假化之机。",
    ),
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
    general = [cite("ditian_cong"), cite("ziping_cong_general"), cite("ziping_cong_yin")]
    follow = {
        "财": {
            "name": "从财格",
            "condition": "日主无根，财星独旺；印透而无根不碍相从。",
            "citations": [cite("ziping_cong_cai"), cite("mingli_cong_cai")],
        },
        "官杀": {
            "name": "从官杀格（从煞）",
            "condition": "日主无根，官杀独旺；有印化煞或食伤制煞则不从。",
            "citations": [cite("ziping_cong_sha"), cite("mingli_cong_sha"),
                          cite("sanming_cong_sha")],
        },
        "食伤": {
            "name": "从儿格",
            "condition": "食伤成势、财星有继，官杀不显；从儿不论身强弱。",
            "citations": [cite("ziping_cong_er")],
        },
        "从势": {
            "name": "从势格",
            "condition": "日主无根，财官食伤并旺而不能从一神，宜和解顺其旺势。",
            "citations": [cite("ditian_congshi")],
        },
    }
    special = {
        "木": {"name": "曲直仁寿格", "branches": ["亥卯未", "寅卯辰"],
               "citations": [cite("ziping_special_all"), cite("shenfeng_wood")]},
        "火": {"name": "炎上格", "branches": ["寅午戌", "巳午未"],
               "citations": [cite("ziping_special_all")]},
        "土": {"name": "稼穑格", "branches": ["辰戌丑未"],
               "citations": [cite("ziping_special_all"), cite("shenfeng_earth")]},
        "金": {"name": "从革格", "branches": ["巳酉丑", "申酉戌"],
               "citations": [cite("ziping_special_all"), cite("shenfeng_metal")]},
        "水": {"name": "润下格", "branches": ["申子辰", "亥子丑"],
               "citations": [cite("ziping_special_all"), cite("shenfeng_water")]},
    }
    transformation = {
        "甲己": {"target": "土", "branches": ["辰", "戌", "丑", "未"],
                 "citations": [cite("ziping_hua_true"), cite("mingli_hua_true_false"),
                               cite("mingli_hua_month")]},
        "乙庚": {"target": "金", "branches": ["巳", "酉", "丑"],
                 "citations": [cite("mingli_hua_true_false"), cite("mingli_hua_month")]},
        "丙辛": {"target": "水", "branches": ["申", "子", "辰"],
                 "citations": [cite("mingli_hua_true_false"), cite("mingli_hua_month")]},
        "丁壬": {"target": "木", "branches": ["亥", "卯", "未", "寅"],
                 "citations": [cite("mingli_hua_true_false"), cite("mingli_hua_month")]},
        "戊癸": {"target": "火", "branches": ["寅", "午", "戌"],
                 "citations": [cite("mingli_hua_true_false"), cite("mingli_hua_month")]},
    }
    caveats = [
        {
            "text": "从格最忌逆其旺势；从财忌比劫，从煞忌食伤制煞。",
            "citations": [cite("ziping_cong_general")],
        },
        {
            "text": "化气有真有假：日主有根苗劫印、化神不足、闲神伤化，皆作偏假看。",
            "citations": [cite("ziping_hua_false"), cite("ditian_hua_false")],
        },
        {
            "text": "化气得时者为真、失令者为假；月令与日辰旺气都要看。",
            "citations": [cite("mingli_hua_true_false"), cite("mingli_hua_note")],
        },
        {
            "text": "专旺五格以支全为条件，官煞为破格之首；支未全者只作疑似。",
            "citations": [cite("ziping_special_all")],
        },
    ]
    payload = {
        "version": "1.0",
        "built_at": datetime.now().isoformat(timespec="seconds"),
        "source": {
            "note": "从化候选由日主根气、十神占比、月令、支全与合化条件粗判；"
                    "引文说明取格总则与个别条件，不是逐盘定论。",
        },
        "general": general,
        "follow": follow,
        "special": special,
        "transformation": transformation,
        "caveats": caveats,
    }
    DATA.mkdir(parents=True, exist_ok=True)
    out = DATA / "从化.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"从化.json: {len(follow)} 类从格，{len(special)} 类专旺，"
          f"{len(transformation)} 组化气，{len(caveats)} 条禁例")


if __name__ == "__main__":
    main()
