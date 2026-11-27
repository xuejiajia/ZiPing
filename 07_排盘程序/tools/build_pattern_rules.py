# -*- coding: utf-8 -*-
"""生成《格局成败救应》规则数据与 Markdown 规则表。

骨架取《子平真诠评注》第 9 章“论用神成败救应”的成、败、带忌、救应四层；
条件化只保留可计算的显性标志，原文仍以引文为准。运行：
    python tools/build_pattern_rules.py
产物：
    data/格局成败.json
    格局成败救应规则表.md
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

CITATIONS = {
    "cheng": {
        "chapter": "9、论用神成败救应",
        "citation": "《子平真诠评注》·9、论用神成败救应·L1619",
        "quote": "用神专寻月令，以四柱配之，必有成败。何谓成？如官逢财印，又无刑冲破害，官格成也。",
        "source": {"book_id": "ziping_zhenquan_pingzhu", "chunk_id": "ziping_zhenquan_pingzhu#0230",
                   "line_start": 1619, "line_end": 1619},
    },
    "bai": {
        "chapter": "9、论用神成败救应",
        "citation": "《子平真诠评注》·9、论用神成败救应·L1640",
        "quote": "何谓败？官逢伤克刑冲，官格败也；财轻比重，财透七煞，财格败也；印轻逢财，或身强印重而透煞，印格败也；食神逢枭，或生财露煞，食神格败也；七煞逢财无制，七煞格败也；伤官非金水而见官，或生财而带煞，或佩印而伤轻身旺，伤官格败也；阳刃无官煞，刃格败也；建禄月劫，无财官，透煞印，建禄月劫之格败也。",
        "source": {"book_id": "ziping_zhenquan_pingzhu", "chunk_id": "ziping_zhenquan_pingzhu#0234",
                   "line_start": 1640, "line_end": 1640},
    },
    "dai_ji": {
        "chapter": "9、论用神成败救应",
        "citation": "《子平真诠评注》·9、论用神成败救应·L1655",
        "quote": "成中有败，必是带忌；败中有成，全凭救应。",
        "source": {"book_id": "ziping_zhenquan_pingzhu", "chunk_id": "ziping_zhenquan_pingzhu#0236",
                   "line_start": 1655, "line_end": 1655},
    },
    "jiu": {
        "chapter": "9、论用神成败救应",
        "citation": "《子平真诠评注》·9、论用神成败救应·L1855",
        "quote": "何谓救应？如官逢伤而透印以解之，杂煞而合煞以清之，刑冲而会合以解之；财逢劫而透食以化之，生官以制之，逢煞而食神制煞以生财，或存财而合煞；印逢财而劫财以解之，或合财而存印；食逢枭而就煞以成格，或生财以护食；煞逢食制，印来护煞，而逢财以去印存食；伤官生财透煞而煞逢合；阳刃用官煞带伤食，而重印以护之；建禄月劫用官，遇伤而伤被合，用财带煞而煞被合，是谓之救应也。",
        "source": {"book_id": "ziping_zhenquan_pingzhu", "chunk_id": "ziping_zhenquan_pingzhu#0264",
                   "line_start": 1855, "line_end": 1855},
    },
}


def R(rule_id: str, label: str, check: str, when, text: str) -> dict:
    return {"id": rule_id, "label": label, "check": check, "when": when, "text": text}


PATTERNS = [
    {
        "ge": "正官格", "aliases": ["正官格"],
        "cheng": [
            R("guan_cai_yin", "官逢财印，两不相碍",
              "有财或印；身旺财生官、身弱印化官；财印并见时不直接相邻",
              {"any": [
                  {"all": ["has_cai", "strength_not_weak"]},
                  {"all": ["has_yin", "strength_not_strong"]},
                  {"all": ["has_cai", "has_yin", "cai_yin_not_adjacent"]},
              ]},
              "官格以财生官、印化官为成；财印并见须位置妥贴，不能相邻相克。"),
        ],
        "bai": [
            R("guan_shang", "官逢伤克", "命中正官，又见伤官",
              {"all": ["guan_shang"]}, "伤官克官，官星被制。"),
            R("guan_chong", "官星刑冲破害", "月支或官星所在支见冲、刑、害、破",
              {"all": ["has_guan", "month_bad_relation"]}, "刑冲破害以冲为重，官格受损。"),
            R("guan_he", "官星被合", "正官透干，被另一透干合去",
              {"all": ["has_guan", "guan_combined"]}, "官星被合，官气不清。"),
            R("guan_sha_mixed", "官煞混杂", "正官与七杀并见",
              {"all": ["guan_sha_mixed"]}, "官煞混杂，须合煞或制煞以清。"),
        ],
        "jiu": [
            R("guan_shang_yin", "官逢伤透印以解", "官格见伤，印星透干制伤护官",
              {"all": ["guan_shang", "yin_visible"]}, "透印制伤，去病护官。"),
            R("guan_sha_he", "杂煞合煞以清", "官煞混杂，七杀透干被合",
              {"all": ["guan_sha_mixed", "sha_combined"]}, "合去七杀，官星自清。"),
            R("guan_chong_he", "刑冲会合以解", "月支见冲刑，又有六合、三合、三会解冲",
              {"all": ["month_bad_relation", "month_relation_resolved"]}, "会合解冲，破而得救。"),
        ],
    },
    {
        "ge": "财格", "aliases": ["正财格", "偏财格"],
        "cheng": [
            R("cai_guan", "财旺生官", "财星与正官并见，日主不弱",
              {"all": ["cai_guan", "strength_not_weak"]}, "财旺自生官，财格成。"),
            R("cai_shi_bi", "财逢食生而身强带比", "财、食神、比劫并见，日主偏强",
              {"all": ["shi_cai", "strength_strong", "has_bijie"]}, "食神泄秀转而生财，比劫不专夺财。"),
            R("cai_yin", "财格透印而位置妥贴", "财与印俱透，不相邻，或中间隔官星",
              {"all": ["cai_visible", "yin_visible",
                       {"any": ["cai_yin_not_adjacent", "cai_yin_separated_by_guan"]}]},
              "财印两不相克，财格成。"),
        ],
        "bai": [
            R("cai_light_bijie", "财轻比重", "财星占比低，比劫占比高",
              {"all": ["cai_light", "bijie_heavy"]}, "财被分夺。"),
            R("cai_sha", "财透七煞", "财星透干，七杀也透干",
              {"all": ["cai_visible", "sha_visible"]}, "财不为自己所用，反党煞克身。"),
            R("cai_he", "财星被合", "财星透干，被另一透干合去",
              {"all": ["has_cai", "cai_combined"]}, "财被合去，气势不流通。"),
            R("cai_yin_adjacent", "财印相邻相克", "财星与印星透干且直接相邻",
              {"all": ["cai_yin_adjacent"]}, "财印相碍，位置不贴。"),
            R("cai_jie", "财逢劫", "财与比劫并见，不见食伤化劫",
              {"all": ["cai_bijie", "no_shishang"]}, "比劫争财。"),
            R("cai_guan_weak", "身弱透官", "财官并见而日主偏弱",
              {"all": ["cai_guan", "strength_weak"]}, "身弱不能任财官，成中有败。"),
        ],
        "jiu": [
            R("cai_jie_shi", "财逢劫透食以化", "财、比劫并见，食伤透干",
              {"all": ["cai_bijie", "shishang_visible"]}, "比劫生食，转而生财。"),
            R("cai_sha_shi", "财逢煞而食神制煞以生财", "财、七杀并见，食神透干",
              {"all": ["cai_sha", "shi_visible"]}, "食神制煞，财不受党。"),
            R("cai_sha_he", "存财而合煞", "财、七杀并见，七杀被合",
              {"all": ["cai_sha", "sha_combined"]}, "合煞以存财。"),
            R("cai_jie_guan", "透官制劫", "财、比劫并见，正官透干",
              {"all": ["cai_bijie", "guan_visible"]}, "官制比劫，财得保全。"),
        ],
    },
    {
        "ge": "印格", "aliases": ["正印格", "偏印格"],
        "cheng": [
            R("yin_sha", "印轻逢煞", "印星偏轻，七杀并见",
              {"all": ["yin_light", "yin_sha"]}, "煞生印，煞印相生。"),
            R("yin_guan", "官印双全", "印与正官并见",
              {"all": ["yin_guan"]}, "官生印，印生身。"),
            R("yin_shi", "身印两旺而用食伤泄气", "日主偏强、印重，食伤并见",
              {"all": ["strength_strong", "yin_heavy", "yin_shi"]}, "印旺身强，以食伤泄秀。"),
            R("yin_duo_cai", "印多逢财而财透根轻", "印重，财星透而根轻",
              {"all": ["yin_heavy", "cai_visible_light"]}, "去其有余，补其不足。"),
        ],
        "bai": [
            R("yin_qing_cai", "印轻逢财", "印星偏轻，财星并见",
              {"all": ["yin_light", "has_cai"]}, "财破印。"),
            R("yin_zhong_sha", "身强印重而透煞", "日主偏强、印重，七杀透干",
              {"all": ["strength_strong", "yin_heavy", "sha_visible"]}, "煞生印、印生身，旺无极。"),
            R("yin_cai_adjacent", "财印相邻相克", "财星与印星透干且直接相邻",
              {"all": ["cai_yin_adjacent"]}, "财印相碍。"),
            R("yin_he", "印星被合", "印星透干，被另一透干合去",
              {"all": ["has_yin", "yin_combined"]}, "印被合去，生身无力。"),
        ],
        "jiu": [
            R("yin_cai_jie", "印逢财而劫财以解", "印、财并见，比劫透干",
              {"all": ["yin_cai", "bijie_visible"]}, "劫财制财，护印。"),
            R("yin_cai_he", "合财以存印", "印、财并见，财星被合",
              {"all": ["yin_cai", "cai_combined"]}, "合去财星，印得保全。"),
            R("yin_cai_guan", "透官隔财", "财印俱透，中间隔官星",
              {"all": ["cai_yin_separated_by_guan"]}, "官星间隔，财印不相碍。"),
        ],
    },
    {
        "ge": "食神格", "aliases": ["食神格"],
        "cheng": [
            R("shi_cai", "食神生财", "食神与财星并见",
              {"all": ["shi_cai"]}, "食神泄秀，转而生财。"),
            R("shi_sha_yin", "食带煞而无财，弃食就煞而透印", "食神、七杀并见，无财，印星透干",
              {"all": ["shi_sha", "no_cai", "yin_visible"]}, "弃食就煞，以印化煞。"),
            R("shi_sha", "食神制煞", "食神与七杀并见",
              {"all": ["shi_sha"]}, "食神制煞为用。"),
        ],
        "bai": [
            R("shi_xiao", "食神逢枭", "食神与偏印并见",
              {"all": ["shi_xiao"]}, "枭印夺食。"),
            R("shi_cai_sha", "食神生财露煞", "食神、财星、七杀透干",
              {"all": ["shi_cai_sha"]}, "财转生煞，食神制煞之功被夺。"),
            R("shi_he", "食神被合", "食神透干，被另一透干合去",
              {"all": ["has_shi", "shi_combined"]}, "食神被合，泄秀无力。"),
            R("shi_sha_yin_cai", "食神带煞印而又逢财", "食神、七杀、印、财并见",
              {"all": ["shi_sha_yin_cai"]}, "财来党煞破印，格局俱损。"),
        ],
        "jiu": [
            R("shi_xiao_sha", "食逢枭而就煞以成格", "食神、偏印、七杀并见",
              {"all": ["shi_xiao_sha"]}, "弃食就煞，以煞成格。"),
            R("shi_xiao_cai", "食逢枭而生财以护食", "食神、偏印、财星并见",
              {"all": ["shi_xiao_cai"]}, "财制枭护食。"),
            R("shi_cai_sha_he", "食神生财露煞而煞逢合", "食神、财、七杀并见，七杀被合",
              {"all": ["shi_cai_sha", "sha_combined"]}, "合煞以护食财。"),
        ],
    },
    {
        "ge": "七杀格", "aliases": ["七杀格"],
        "cheng": [
            R("sha_shi", "身强七煞逢制", "七杀与食伤并见，日主不弱",
              {"all": ["sha_shi", "strength_not_weak"]}, "食伤制煞，煞为我用。"),
            R("sha_yin", "煞印相生", "七杀与印星并见",
              {"all": ["sha_yin"]}, "印化煞生身。"),
            R("sha_shi_liangting", "身煞两停，食神制煞", "七杀、食神并见，日主接近中和",
              {"all": ["sha_shi", "strength_mid"]}, "身煞两停，方可制伏。"),
        ],
        "bai": [
            R("sha_cai_wuzhi", "七煞逢财无制", "七杀、财星并见，不见食伤",
              {"all": ["sha_cai_wuzhi"]}, "财党煞，煞肆逞而身危。"),
            R("sha_shi_yin", "煞逢食制而印夺食", "七杀、食伤、印星并见",
              {"all": ["sha_shi_yin"]}, "印夺食，制煞之功被破。"),
            R("sha_wuzhi", "七煞无制", "七杀既无食伤制，又无印化",
              {"all": ["sha_wuzhi"]}, "煞无制化，攻身。"),
        ],
        "jiu": [
            R("sha_shi_yin_cai", "煞逢食制，印来护煞，而逢财去印存食", "七杀、食伤、印、财并见",
              {"all": ["sha_shi_yin_cai"]}, "财去印，存食制煞。"),
            R("sha_cai_shi", "煞逢财无制，透食制煞", "七杀、财并见，食神透干",
              {"all": ["sha_cai", "shi_visible"]}, "食神制煞，财不党煞。"),
            R("sha_he_shi", "煞被合而透食制煞", "七杀被合，食伤并见",
              {"all": ["sha_he_shi"]}, "合煞兼制，去病成格。"),
        ],
    },
    {
        "ge": "伤官格", "aliases": ["伤官格"],
        "cheng": [
            R("shang_cai", "伤官生财", "伤官与财星并见",
              {"all": ["shang_cai"]}, "伤官泄秀，转而生财。"),
            R("shang_yin", "伤官佩印而伤官旺，印有根", "伤官、印星并见，伤官偏旺，印藏支有根",
              {"all": ["shang_yin", "shishang_heavy", "yin_hidden"]}, "印制伤，伤不肆虐。"),
            R("shang_sha_yin", "伤官旺、身主弱而透煞印", "伤官旺、日主弱，七杀与印透干",
              {"all": ["shang_sha_yin", "strength_weak", "shishang_heavy"]}, "印制伤、化煞、滋身。"),
            R("shang_sha_nocai", "伤官带煞而无财", "伤官、七杀并见，无财",
              {"all": ["shang_sha_nocai"]}, "伤官驾煞，忌财党煞。"),
        ],
        "bai": [
            R("shang_guan", "伤官见官（非金水）", "伤官与正官并见，非金水伤官",
              {"all": ["shang_guan_non_goldwater"]}, "伤官见官为忌；金水伤官调候为急，另论。"),
            R("shang_cai_sha", "伤官生财带煞", "伤官、财、七杀并见",
              {"all": ["shang_cai_sha"]}, "财转生煞。"),
            R("shang_yin_qing", "佩印而伤轻身旺", "伤官、印星并见，伤官偏轻，日主偏强",
              {"all": ["shang_yin_qing"]}, "印制伤，秀气不能发舒。"),
            R("shang_he", "伤官被合", "伤官透干，被另一透干合去",
              {"all": ["has_shang", "shang_combined"]}, "伤官被合，泄秀无力。"),
        ],
        "jiu": [
            R("shang_guan_cai", "伤官见官，透财以解", "伤官、正官并见，财星透干",
              {"all": ["shang_guan", "has_cai"]}, "伤官生财，财生官，反成通关。"),
            R("shang_cai_sha_he", "伤官生财透煞而煞逢合", "伤官、财、七杀并见，七杀被合",
              {"all": ["shang_cai_sha_he"]}, "合煞以存伤官生财。"),
            R("shang_yin_cai_jie", "佩印而印遭财伤，透比劫去财", "伤官、印、财并见，比劫透干",
              {"all": ["shang_yin_cai", "bijie_visible"]}, "比劫去财，护印。"),
        ],
    },
    {
        "ge": "阳刃格", "aliases": ["阳刃格"],
        "cheng": [
            R("ren_guan_sha_cai_yin", "阳刃透官煞而露财印，不见伤官", "阳刃、官杀、财、印并见，不见伤官",
              {"all": ["ren_guan_sha", "has_cai", "has_yin", "no_shang"]}, "官煞制刃，财印相随。"),
            R("ren_guan_sha", "阳刃用官煞制刃", "阳刃与官杀并见",
              {"all": ["ren_guan_sha"]}, "刃宜伏制，官煞为用。"),
            R("ren_shishang", "刃旺用食伤泄秀", "阳刃无官杀，食伤并见",
              {"all": ["has_shishang", "no_guan_sha"]}, "刃旺无制，以食伤泄秀。"),
        ],
        "bai": [
            R("ren_wu_guan_sha", "阳刃无官煞", "阳刃既无官杀，又无食伤",
              {"all": ["no_guan_sha", "no_shishang"]}, "刃旺无裁抑之神。"),
            R("ren_guan_sha_shishang", "阳刃带伤食", "阳刃有官杀，又见伤食",
              {"all": ["ren_guan_sha_shishang"]}, "伤食制官杀，失制刃之用。"),
            R("ren_guan_sha_he", "阳刃官煞被合", "阳刃有官杀，官或煞被合",
              {"all": ["ren_guan_sha_he"]}, "官煞被合，制刃无力。"),
        ],
        "jiu": [
            R("ren_guan_sha_shishang_yin", "阳刃用官煞带伤食，重印以护", "阳刃、官杀、伤食并见，印重",
              {"all": ["ren_guan_sha_shishang", "yin_heavy"]}, "重印去伤食，护官煞制刃。"),
        ],
    },
    {
        "ge": "建禄月劫", "aliases": ["建禄格", "月劫格"],
        "cheng": [
            R("lu_guan_cai_yin", "透官而逢财印", "正官透干，财或印透干",
              {"all": ["lu_guan_cai_yin"]}, "同官格，财生官、印化官。"),
            R("lu_cai_shishang", "透财而逢食伤", "财星透干，食伤并见",
              {"all": ["lu_cai_shishang"]}, "同财格，食伤生财。"),
            R("lu_sha_zhi", "透煞而遇制伏", "七杀透干，食伤并见",
              {"all": ["lu_sha_zhi"]}, "同煞格，食伤制煞。"),
        ],
        "bai": [
            R("lu_wu_cai_guan_sha_yin", "无财官，透煞印", "无财无官，七杀与印透干",
              {"all": ["lu_wu_cai_guan_sha_yin"]}, "煞生印、印生身，旺无极。"),
            R("lu_guan_shang", "用官遇伤", "正官透干，伤官透干",
              {"all": ["lu_guan_shang"]}, "伤官克官，失制劫之用。"),
            R("lu_cai_sha", "用财带煞", "财星透干，七杀透干",
              {"all": ["lu_cai_sha"]}, "财党煞以伤身。"),
            R("lu_guan_he", "用官而官被合", "正官透干，被另一透干合去",
              {"all": ["lu_guan_he"]}, "官星被合，制劫无力。"),
        ],
        "jiu": [
            R("lu_guan_shang_he", "用官遇伤而伤被合", "正官、伤官透干，伤官被合",
              {"all": ["lu_guan_shang_he"]}, "合伤护官。"),
            R("lu_cai_sha_he", "用财带煞而煞被合", "财、七杀透干，七杀被合",
              {"all": ["lu_cai_sha_he"]}, "合煞存财。"),
            R("lu_guan_shang_yin", "用官遇伤透印", "正官、伤官透干，印星透干",
              {"all": ["lu_guan_shang_yin"]}, "印制伤护官。"),
            R("lu_cai_sha_shi", "用财带煞透食", "财、七杀透干，食神透干",
              {"all": ["lu_cai_sha_shi"]}, "食神制煞，财不受党。"),
        ],
    },
]


def main() -> None:
    data = {
        "version": "1.0",
        "built_at": datetime.now().isoformat(timespec="seconds"),
        "source": {
            "book": "子平真诠评注",
            "book_id": "ziping_zhenquan_pingzhu",
            "chapter": "9、论用神成败救应",
            "line_start": 1619,
            "line_end": 1855,
            "note": "成、败、带忌、救应四层取自原章；条件化只保留可计算的显性标志，位置轻重与会合变化仍留解释层。",
        },
        "confidence": "规则命中（粗判）",
        "status_definitions": {
            "成格": "成格条件命中，败格条件未命中。",
            "成中有败": "成格与败格条件同时命中；有救应条目者标“见救应”。",
            "败中有成": "败格条件命中，同时命中救应条件。",
            "破格": "败格条件命中，未见救应条件。",
            "待核": "成、败、救应条件均未命中，须人工复核。",
        },
        "patterns": [],
    }
    for pattern in PATTERNS:
        pattern = dict(pattern)
        pattern["citations"] = {k: CITATIONS[k] for k in ("cheng", "bai", "jiu", "dai_ji")}
        data["patterns"].append(pattern)

    out = ROOT / "data" / "格局成败.json"
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# 格局成败救应规则表",
        "",
        "来源：《子平真诠评注》·9、论用神成败救应（L1619–L1855）。",
        "机读数据：`data/格局成败.json`；判定代码：`engine/pattern_judge.py`。",
        "",
        "**用法**：这张表只把原章的成、败、带忌、救应条目条件化，输出“规则命中”状态；"
        "位置轻重、会合变化、岁运引动仍须解释层复核。状态不是吉凶断语。",
        "",
        "## 状态口径",
        "",
        "| 状态 | 含义 |",
        "|---|---|",
    ]
    for status, meaning in data["status_definitions"].items():
        lines.append(f"| {status} | {meaning} |")
    lines += ["", "## 规则明细", ""]
    for pattern in data["patterns"]:
        lines += [f"### {pattern['ge']}", "", "| 层 | 编号 | 条件 | 盘面核对 | 原文 |", "|---|---|---|---|---|"]
        for layer, label in (("cheng", "成"), ("bai", "败"), ("jiu", "救应")):
            for rule in pattern[layer]:
                lines.append(
                    f"| {label} | `{rule['id']}` | {rule['label']} | {rule['check']} | "
                    f"{CITATIONS[layer]['citation']} |")
        lines.append("")
    lines += [
        "## 程序边界",
        "",
        "- 只用四柱显性十神、透藏、旺衰粗判与四柱刑冲合会；大运、流年不参与本层判定。",
        "- “财印不相碍”只按透干位置是否相邻、是否隔官星粗判，不判地支暗合与轻重。",
        "- “被合”只登记天干五合，不判合化成败；合化另在从化层处理。",
        "- 规则命中数不等于格局高低；成中有败、败中有成仍须看救应是否得力。",
    ]
    (ROOT / "格局成败救应规则表.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {out} ({len(data['patterns'])} patterns)")
    print(f"wrote {ROOT / '格局成败救应规则表.md'}")


if __name__ == "__main__":
    main()
