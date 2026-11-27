# -*- coding: utf-8 -*-
"""从 08_检索库 抽取派生层规则数据。

产出：
- data/调候.json：《穷通宝鉴》按月令/日主的用神判语（带行号出处）
- data/格局.json：《子平真诠》取格规则与章节出处

调候抽取直接按原书的行结构解析章节，行号即原书 Markdown 的真实行号；
片段号（chunk_id）按行号区间回挂到 08 索引，供引用回查。

用神序列分两层：
1. parse_stems() 按句式（先/次/为尊/忌…）给出初抽候选；
2. REVIEWED 是逐条对照原文的人工复核覆盖层，纠正次序偏差与条件句噪声。
两者都只表示“原文提及”，断语以引文为准，不合成唯一用神。

脚本只做抽取与索引，不改动 08 的索引；可重复运行。
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # 07_排盘程序
LIB = ROOT.parent / "08_检索库"
DATA = ROOT / "data"
sys.path.insert(0, str(LIB))

import retriever  # noqa: E402
import registry  # noqa: E402
import normalize as nz  # noqa: E402

BOOK_ID = "qiongtong_baojian"

MONTH_TO_BRANCH = {
    "正": "寅", "二": "卯", "三": "辰", "四": "巳", "五": "午", "六": "未",
    "七": "申", "八": "酉", "九": "戌", "十": "亥", "十一": "子", "十二": "丑",
}
BRANCH_TO_MONTH = {v: k for k, v in MONTH_TO_BRANCH.items()}
STEMS = "甲乙丙丁戊己庚辛壬癸"
STEM_ELEMENT = {"甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土",
                "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水"}
BRANCH_SEASON = {"寅": "春", "卯": "春", "辰": "春", "巳": "夏", "午": "夏", "未": "夏",
                 "申": "秋", "酉": "秋", "戌": "秋", "亥": "冬", "子": "冬", "丑": "冬"}
SEASON_BRANCHES = {"春": ("寅", "卯", "辰"), "夏": ("巳", "午", "未"),
                   "秋": ("申", "酉", "戌"), "冬": ("亥", "子", "丑")}
SEASON_NAME = {"春": "三春", "夏": "三夏", "秋": "三秋", "冬": "三冬"}

# 节标题：纯标签行，可带全角冒号；内部有句读的不是标题（如“十一月壬水，丙戊并用。”）
HEAD_MONTH = re.compile(r"^(正|二|三|四|五|六|七|八|九|十|十一|十二)月([甲乙丙丁戊己庚辛壬癸])[木火土金水]：?$")
HEAD_SEASON = re.compile(r"^(三春|三夏|三秋|三冬)([甲乙丙丁戊己庚辛壬癸])[木火土金水](总论)?：?$")
HEAD_COMBINED = re.compile(r"^(正二月|八九月)([甲乙丙丁戊己庚辛壬癸])[木火土金水]：?$|^十一二月：?$")
TREATISE = re.compile(r"^论[甲乙丙丁戊己庚辛壬癸][木火土金水]$")
# 季节章内嵌的月条起首（“正月甲木，初春尚有余寒…”“四月甲木退气…”）
EMBED_MONTH = re.compile(r"^(正|二|三|四|五|六|七|八|九|十|十一|十二)月([甲乙丙丁戊己庚辛壬癸])[木火土金水]")
EMBED_COMBINED = re.compile(r"^(正二月|五六月|八九月)([甲乙丙丁戊己庚辛壬癸])[木火土金水]")

CHART_SPLIT = re.compile(r"时日月年|年月日时|日时年月|月日时年")
GANZHI_LIST = re.compile(r"[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥](?:[，、．][甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]){2,}")
CHART_GRID = re.compile(r"^[甲乙丙丁戊己庚辛壬癸子丑寅卯辰巳午未申酉戌亥\s]{2,12}$")

POS_PATTERNS = [
    (re.compile(r"(先用|先取|专用|专取|首用|首取|最喜|最喜用)([甲乙丙丁戊己庚辛壬癸])"), 2, 3.0, None),
    (re.compile(r"先([甲乙丙丁戊己庚辛壬癸])後([甲乙丙丁戊己庚辛壬癸])"), 1, 3.0, 2),
    (re.compile(r"([甲乙丙丁戊己庚辛壬癸])(?:[土火木金水])?为(尊|要|君|主|最|上|先|急)"), 1, 3.0, None),
    (re.compile(r"([甲乙丙丁戊己庚辛壬癸])为(佐|辅)"), 1, 2.0, None),
    (re.compile(r"([甲乙丙丁戊己庚辛壬癸])(?:[土火木金水])?佐之"), 1, 2.0, None),
    (re.compile(r"([甲乙丙丁戊己庚辛壬癸])(?:[土火木金水])?为用"), 1, 2.5, None),
    (re.compile(r"(独爱|最爱|专喜|最喜|喜用)([甲乙丙丁戊己庚辛壬癸])"), 2, 3.0, None),
    (re.compile(r"(得|有|见)([甲乙丙丁戊己庚辛壬癸])([甲乙丙丁戊己庚辛壬癸])?(?:高透|两透|并透|俱透|出干)"), 2, 1.5, 3),
    (re.compile(r"(次用|次取|再次)([甲乙丙丁戊己庚辛壬癸])"), 2, 2.0, None),
    (re.compile(r"([甲乙丙丁戊己庚辛壬癸])次之"), 1, 2.0, None),
    (re.compile(r"([甲乙丙丁戊己庚辛壬癸])为(用|主)"), 1, 2.0, None),
    (re.compile(r"(用|取|须|喜|宜|赖)([甲乙丙丁戊己庚辛壬癸])"), 2, 1.5, None),
    (re.compile(r"(得|有)([甲乙丙丁戊己庚辛壬癸])([甲乙丙丁戊己庚辛壬癸])逢"), 2, 1.2, 3),
    (re.compile(r"([甲乙丙丁戊己庚辛壬癸])藏([甲乙丙丁戊己庚辛壬癸])透"), 1, 1.2, 2),
    (re.compile(r"(无|乏|不见|缺少)([甲乙丙丁戊己庚辛壬癸])"), 2, 1.2, None),
]
NEG_PATTERNS = [
    (re.compile(r"(最忌|忌见|忌|不宜|怕|不可|不用|不取)([甲乙丙丁戊己庚辛壬癸])([甲乙丙丁戊己庚辛壬癸])?"), 2, -2.0, 3),
    (re.compile(r"([甲乙丙丁戊己庚辛壬癸])([甲乙丙丁戊己庚辛壬癸])?为(病|忌)"), 1, -2.0, 2),
]
CLAUSE_SPLIT = re.compile(r"[。；！？\n]")


def parse_stems(quote: str) -> tuple[list[str], list[str], str, list[str]]:
    """从句读里抽用神与忌神。只认显式句式，命中不足时 confidence=low。"""
    pos_score: dict[str, float] = {}
    neg_score: dict[str, float] = {}
    explicit = False
    for clause in CLAUSE_SPLIT.split(quote):
        if not clause.strip():
            continue
        for pattern, group, weight, second_group in NEG_PATTERNS:
            for match in pattern.finditer(clause):
                stem = match.group(group)
                neg_score[stem] = neg_score.get(stem, 0.0) + weight
                explicit = True
                if second_group:
                    other = match.group(second_group)
                    if other:
                        neg_score[other] = neg_score.get(other, 0.0) + weight * 0.8
        for pattern, group, weight, second_group in POS_PATTERNS:
            for match in pattern.finditer(clause):
                stem = match.group(group)
                pos_score[stem] = pos_score.get(stem, 0.0) + weight
                explicit = True
                if second_group:
                    other = match.group(second_group)
                    if other:
                        pos_score[other] = pos_score.get(other, 0.0) + weight * 0.6
    net = {stem: pos_score.get(stem, 0.0) + neg_score.get(stem, 0.0)
           for stem in set(pos_score) | set(neg_score)}
    positive = sorted((stem for stem, score in net.items() if score > 0), key=lambda s: (-net[s], STEMS.index(s)))
    negative = sorted((stem for stem, score in net.items() if score < 0), key=lambda s: (net[s], STEMS.index(s)))
    primary = positive[:2]
    secondary = positive[2:4]
    confidence = "high" if explicit and primary else ("low" if positive else "none")
    return primary, secondary, confidence, negative


def clean_quote(text: str) -> str:
    text = CHART_SPLIT.split(text)[0]
    text = GANZHI_LIST.split(text)[0]
    text = re.sub(r"^(正|二|三|四|五|六|七|八|九|十|十一|十二)月([甲乙丙丁戊己庚辛壬癸])[木火土金水]：?", "", text.strip())
    text = re.sub(r"\s+", "", text)
    return text.lstrip("，。；：、")


def book_lines() -> list[str]:
    return registry.book_path(registry.by_id(BOOK_ID)).read_text(encoding="utf-8").splitlines()


def parse_sections(lines: list[str]) -> list[dict]:
    """按原书行结构切出章节：论X → 月节 / 季节节 / 合论节，记录真实行号。"""
    sections: list[dict] = []
    treatise = ""
    cur: dict | None = None
    for n, raw in enumerate(lines, 1):
        s = raw.strip()
        if not s:
            continue
        if s.startswith("## "):
            treatise, cur = "", None
            continue
        if TREATISE.match(s):
            treatise, cur = s, None
            continue
        if s == "---":
            cur = None
            continue
        if HEAD_MONTH.match(s) or HEAD_SEASON.match(s) or HEAD_COMBINED.match(s):
            cur = {"label": s.rstrip("："), "treatise": treatise, "head_line": n,
                   "body": [], "chart_line": None}
            sections.append(cur)
            continue
        if cur is not None:
            if cur["chart_line"] is None and (CHART_SPLIT.search(s) or GANZHI_LIST.match(s) or CHART_GRID.match(s)):
                cur["chart_line"] = n
            if cur["chart_line"] is None:
                cur["body"].append((n, s))
    return sections


def body_text(section: dict) -> str:
    return "\n".join(s for _, s in section["body"])


def body_end_line(section: dict) -> int:
    if section["body"]:
        return section["body"][-1][0]
    return section["head_line"]


def embed_month_blocks(section: dict) -> list[dict]:
    """季节章内嵌的月条：以“X月Y五行，”起首的段落各成一块。"""
    blocks: list[dict] = []
    cur: dict | None = None
    for n, s in section["body"]:
        m = EMBED_MONTH.match(s)
        mc = EMBED_COMBINED.match(s)
        if m:
            cur = {"month": m.group(1), "stem": m.group(2), "combined": False, "lines": [(n, s)]}
            blocks.append(cur)
        elif mc:
            cur = {"month": None, "stem": mc.group(2), "combined": mc.group(1), "lines": [(n, s)]}
            blocks.append(cur)
        elif cur is not None:
            cur["lines"].append((n, s))
    return blocks


def month_clause(text: str, month_name: str) -> str | None:
    """在合论/季节正文里找含某月名的句读；若该句无用神句式，连同下一句一起取。
    排除“五六月”“八九月”这类合称里嵌出的月名（前一字仍是月数）。"""
    sentences = [s for s in re.split(r"(?<=。)", text) if s.strip()]
    month_chars = "正二三四五六七八九十"

    def has_month(sent: str) -> bool:
        idx = sent.find(month_name)
        while idx >= 0:
            if idx == 0 or sent[idx - 1] not in month_chars:
                return True
            idx = sent.find(month_name, idx + 1)
        return False

    for i, sent in enumerate(sentences):
        if has_month(sent):
            window = sent
            if i + 1 < len(sentences) and not any(p.search(sent) for p, _, _, _ in POS_PATTERNS):
                window += sentences[i + 1]
            if any(p.search(window) for p, _, _, _ in POS_PATTERNS):
                return window
    return None


# ---------------------------------------------------------------------------
# 人工复核覆盖层：逐条对照引文纠正初抽的次序偏差与条件句噪声。
# 每项注明复核依据；primary/secondary/avoid 仍只表示原文提及，断语以引文为准。
# ---------------------------------------------------------------------------
REVIEWED: dict[str, dict] = {
    # ---- 甲木 ----
    "卯|甲": {"primary": ["庚"], "secondary": ["丙", "丁"], "avoid": [],
              "reason": "原文“庚金得所，名阳刃驾杀”“木旺宜火之光辉”“但要财资之”，庚为尊、丙丁泄秀为佐。"},
    "申|甲": {"primary": ["丁", "庚"], "secondary": ["甲"], "avoid": [],
              "reason": "原文“丁火为尊，庚金次之，庚金不可少”“必赖甲木引助”，丁庚为尊、甲引助。"},
    "酉|甲": {"primary": ["丁", "丙"], "secondary": ["庚"], "avoid": [],
              "reason": "原文“丁火为先，次用丙火，庚金再次”，丁丙庚为序；初抽被“支成木局反取庚为先”条件句抬庚。"},
    "戌|甲": {"primary": ["丁"], "secondary": ["壬", "癸", "庚"], "avoid": [],
              "reason": "原文“独爱丁火，壬癸滋扶”“庚金得所，科甲定然”，丁尊、壬癸滋扶、庚得所。"},
    "亥|甲": {"primary": ["庚", "丁"], "secondary": ["丙", "戊"], "avoid": ["壬"],
              "reason": "原文“庚丁为要，丙火次之。忌壬水泛身，须戊土制之”，庚丁为要、丙次、戊制壬。"},
    "子|甲": {"primary": ["丁", "庚"], "secondary": ["丙"], "avoid": ["癸"],
              "reason": "原文“丁先庚後，丙火佐之”“癸水司权，为火金之病”“端取庚丁”，丁庚先、丙佐、癸病。"},
    "午|甲": {"primary": ["癸", "丁"], "secondary": ["庚"], "avoid": [],
              "reason": "原文“五月先癸後丁庚金次之”；与六月同段合论。"},
    "未|甲": {"primary": ["丁", "庚"], "secondary": ["癸"], "avoid": [],
              "reason": "原文“六月三伏生寒，丁火退气，先丁後庚，无癸亦可”“六月庚丁两透亦为上上之格”。"},
    # ---- 乙木 ----
    "卯|乙": {"primary": ["丙", "癸"], "secondary": [], "avoid": [],
              "reason": "原文“以丙为君，癸为臣，丙癸两透…大富大贵”，丙君癸臣。"},
    "辰|乙": {"primary": ["癸", "丙"], "secondary": ["己"], "avoid": [],
              "reason": "原文“先癸後丙，癸丙两透，不见己庚，玉堂之客”，癸先丙后；己庚混杂为下。"},
    "巳|乙": {"primary": ["癸", "辛"], "secondary": ["丙"], "avoid": [],
              "reason": "原文“四月乙木专用癸水，丙火酌用，虽以庚辛佐癸，须辛透为清”，癸尊辛清丙酌。"},
    "未|乙": {"primary": ["癸", "丙"], "secondary": ["庚", "辛"], "avoid": ["戊", "己"],
              "reason": "原文“总之夏月之乙木，端用癸水，丙火酌用，庚辛次之”“用癸水切忌戊己杂乱”。"},
    "申|乙": {"primary": ["己", "丙"], "secondary": ["戊"], "avoid": ["丁"],
              "reason": "原文“七月喜己土为用”“或丙透干…可云科甲”；化金格戊为用神、特忌丙丁煆炼。"},
    "酉|乙": {"primary": ["癸", "丙"], "secondary": ["壬", "丁"], "avoid": [],
              "reason": "原文“白露之後…端用癸水以滋桂萼”“秋分後…又宜用丙，癸水次之”“上半月无癸姑用壬”“金局宜暗藏丁”。"},
    "戌|乙": {"primary": ["癸", "辛"], "secondary": ["甲"], "avoid": [],
              "reason": "原文“必赖癸水滋养”“辛金发水之源，定主科甲”“如见甲申时，名为藤萝系甲”。"},
    "子|乙": {"primary": ["丙"], "secondary": ["戊"], "avoid": ["癸"],
              "reason": "原文“端用丙火”“不宜用癸以冻花木”“冬月之木，虽取戊制水，不可作用，端取丙火则可”。"},
    # ---- 丙火 ----
    "卯|丙": {"primary": ["壬"], "secondary": ["己", "庚"], "avoid": ["丁"],
              "reason": "原文“端用壬水”“加以庚辛己亦透，壬水有根”“己土姑用”“不见丁化”，壬尊、忌丁合。"},
    "辰|丙": {"primary": ["壬", "甲"], "secondary": [], "avoid": ["庚"],
              "reason": "原文“用壬水…取甲木为辅，壬不可离”“惟忌庚出制甲”“无甲用庚”，壬甲为用、庚忌（无甲方用）。"},
    "巳|丙": {"primary": ["壬", "庚"], "secondary": ["癸", "戊"], "avoid": [],
              "reason": "原文“宜专用壬水”“得庚发水源，方为有根之水”“癸亦姑用”“多壬不见戊制…见戊制”，壬庚尊、戊救。"},
    "午|丙": {"primary": ["壬", "庚"], "secondary": [], "avoid": ["戊", "己"],
              "reason": "原文“得壬庚高透，方为上命”“又怕戊己杂乱”，壬庚为尊；初抽把“不见庚辛”条件句计分致庚先壬后。"},
    "未|丙": {"primary": ["壬", "庚"], "secondary": [], "avoid": ["己"],
              "reason": "原文“壬水为用，取庚辅佐”“己土出干混杂，此必庸夫俗子”，壬庚为用、己忌。"},
    "申|丙": {"primary": ["壬"], "secondary": ["戊"], "avoid": [],
              "reason": "原文“仍用壬水辅映光辉”“如壬多，取戊制方妙”，壬尊、戊制壬为救。"},
    "酉|丙": {"primary": ["壬"], "secondary": ["癸"], "avoid": [],
              "reason": "原文“仍用壬水辅映”“一壬高透为奇”“癸亦可用”；辛透贪合非从化则贫，不列正用。"},
    "亥|丙": {"primary": ["甲", "戊", "庚"], "secondary": ["壬", "己"], "avoid": [],
              "reason": "原文“得见甲戊庚出干，可云科甲”；总之木旺宜庚、水旺宜戊、火旺用壬，己土混壬为救。"},
    "子|丙": {"primary": ["壬", "戊"], "secondary": ["甲", "己"], "avoid": [],
              "reason": "原文“壬水为最，戊土佐之”“又须甲木为药”“宜用己土浊壬”，壬君戊佐；初抽“无戊”条件句致戊先壬后。"},
    # ---- 丁火 ----
    "寅|丁": {"primary": ["庚", "甲"], "secondary": ["己"], "avoid": [],
              "reason": "原文“甲木当权，乃为母旺，非庚不能劈甲，何以引丁，姑用庚金”，庚劈甲引丁；己制壬癸为救。"},
    "卯|丁": {"primary": ["庚", "甲"], "secondary": ["乙"], "avoid": [],
              "reason": "原文“湿乙伤丁，先庚後甲”“庚甲两透，科甲定然”“用乙亦无害”，庚先甲后、乙代甲。"},
    "巳|丁": {"primary": ["甲", "庚"], "secondary": ["戊"], "avoid": ["癸"],
              "reason": "原文“虽取甲引丁，必用庚劈甲”“有庚无甲，戊透天干…又取戊为用”“四柱忌见癸水…以癸为病”。"},
    "午|丁": {"primary": ["壬", "庚"], "secondary": ["甲"], "avoid": [],
              "reason": "原文“时归建禄，不宜乱用甲木”“得庚壬两透者，科甲定然”，壬庚为用、甲酌。"},
    "未|丁": {"primary": ["甲", "壬"], "secondary": ["庚"], "avoid": [],
              "reason": "原文“专取甲木，壬水次之”“无庚不妙”“有庚透，无刑伤”，甲尊壬次庚佐。"},
    "申|丁": {"primary": ["甲", "庚"], "secondary": ["丙", "乙"], "avoid": [],
              "reason": "原文“端用甲木…仍取庚劈甲”“三秋甲庚丙并用…七月甲丙，申中有庚”，无甲则乙代（枯草引灯）。"},
    "酉|丁": {"primary": ["甲", "丙", "庚"], "secondary": ["乙"], "avoid": [],
              "scope": "combined", "month_name": "八九月", "months_covered": ["酉", "戌"],
              "chapter": "论丁火·三秋丁火", "quote_lines": [1807, 1833, 1835],
              "line_start": 1807, "line_end": 1835,
              "note": "本版八九月丁火合论；用神据三秋总断“八月甲丙庚皆用”，酉戌共用，戌月另详九月端用甲庚。",
              "reason": "三秋总断“八月甲丙庚皆用”；八九月丁火合论节正文为从才/伤官条件句，用神以总断为准。"},
    "戌|丁": {"primary": ["甲", "庚"], "secondary": ["丙", "乙"], "avoid": [],
              "scope": "combined", "month_name": "八九月", "months_covered": ["酉", "戌"],
              "chapter": "论丁火·三秋丁火", "quote_lines": [1807, 1833, 1835],
              "line_start": 1807, "line_end": 1835,
              "note": "本版八九月丁火合论；用神据三秋总断“九月端用甲庚”，酉戌共用。",
              "reason": "三秋总断“九月端用甲庚，大抵甲一庚，乙不离丙”；九月一派戊土为伤官伤尽，甲透文书清贵。"},
    "亥|丁": {"primary": ["庚", "甲"], "secondary": ["戊", "癸"], "avoid": ["己"],
              "reason": "原文“端用庚甲”“甲庚两透，科甲分明，见己则否”“二壬争合取戊破之”“癸制丙为救”，庚甲尊、己忌。"},
    "子|丁": {"primary": ["甲", "庚"], "secondary": ["戊", "癸"], "avoid": [],
              "reason": "原文“三冬丁火，甲木为尊，庚金佐之，戊癸权宜酌用可也”；水多癸旺作弃命从杀。"},
    # ---- 戊土 ----
    "寅|戊": {"primary": ["丙", "甲"], "secondary": ["癸"], "avoid": [],
              "chapter": "论戊土·正二月戊土", "quote_lines": [1941, 1945, 1947, 1949, 1951],
              "line_start": 1941, "line_end": 1951,
              "reason": "三春戊土总论“正二月先丙後[甲]，癸又次之”（本版後字下脱甲，据三月先甲後丙及用甲条补），丙甲癸为序；合论与卯月共用。"},
    "卯|戊": {"primary": ["丙", "甲"], "secondary": ["癸"], "avoid": [],
              "chapter": "论戊土·正二月戊土", "quote_lines": [1941, 1945, 1947, 1949, 1951],
              "line_start": 1941, "line_end": 1951,
              "reason": "同正二月戊土合论，丙甲癸为序；初抽从“无丙/无甲癸”条件句取字，漏癸且混入庚壬救应之干。"},
    "辰|戊": {"primary": ["甲", "丙"], "secondary": ["癸", "庚"], "avoid": [],
              "chapter": "论戊土·三月戊土", "quote_lines": [1941, 1955, 1957],
              "line_start": 1941, "line_end": 1957,
              "reason": "总论“三月先甲後丙，癸又次之”；三月戊土节“毋癸透者科甲”“官杀会党得一庚透扫除”，甲丙癸为序、庚救。"},
    "午|戊": {"primary": ["壬", "甲"], "secondary": ["丙"], "avoid": [],
              "reason": "原文“先看壬水，次取甲木，丙火酌用，用癸力微”，壬先甲次丙酌。"},
    "未|戊": {"primary": ["癸", "丙"], "secondary": ["甲"], "avoid": [],
              "reason": "原文“先看癸水，次用丙火甲木”，癸先丙甲次。"},
    "戌|戊": {"primary": ["甲", "癸"], "secondary": ["丙"], "avoid": [],
              "reason": "原文“当权，不可专用丙，先看甲木，次取癸水”“见金先用癸水，後取丙火”，甲先癸次、丙酌。"},
    "子|戊": {"primary": ["丙", "甲"], "secondary": [], "avoid": [],
              "reason": "原文“十一二月严寒冰冻，丙火为尊，甲木为佐”；合论条文，与丑月共用。"},
    "丑|戊": {"primary": ["丙", "甲"], "secondary": [], "avoid": [],
              "reason": "同十一二月戊土合论，丙尊甲佐。"},
    # ---- 己土 ----
    "卯|己": {"primary": ["甲", "癸"], "secondary": ["丙", "丁"], "avoid": [],
              "reason": "原文“先取甲木疏之…次取癸水润之”“加以一丙出透，势压百僚”“当用丁泄之”，甲癸尊、丙丁佐。"},
    "辰|己": {"primary": ["丙", "癸"], "secondary": ["甲"], "avoid": ["庚"],
              "reason": "原文“先丙後癸，土暖而润，随用甲疏”“郤以庚金为病”，丙癸尊、甲疏、庚病。"},
    "巳|己": {"primary": ["癸", "丙"], "secondary": [], "avoid": [],
              "reason": "三夏己土合论“取癸为要，次用丙火”，巳午未共用。"},
    "午|己": {"primary": ["癸", "丙"], "secondary": [], "avoid": [],
              "reason": "同三夏己土合论，癸要丙次。"},
    "未|己": {"primary": ["癸", "丙"], "secondary": [], "avoid": [],
              "reason": "同三夏己土合论，癸要丙次。"},
    "申|己": {"primary": ["癸", "丙"], "secondary": ["辛"], "avoid": [],
              "reason": "三秋己土合论“先癸後丙，取辛辅癸”，申酉共用；戌月另见九月甲木疏土夹注。"},
    "酉|己": {"primary": ["癸", "丙"], "secondary": ["辛"], "avoid": [],
              "reason": "同三秋己土合论，癸先丙后辛辅。"},
    "戌|己": {"primary": ["癸", "丙"], "secondary": ["甲", "辛"], "avoid": [],
              "reason": "三秋己土“先癸後丙，取辛辅癸，九月土盛，宜甲木疏之”；戌月特宜甲疏。"},
    "亥|己": {"primary": ["丙"], "secondary": ["甲", "戊", "丁"], "avoid": ["癸"],
              "reason": "三冬己土丙尊甲酌；亥为初冬，壬旺特取戊制，故戊列又及；癸水不用。"},
    "子|己": {"primary": ["丙"], "secondary": ["甲", "丁"], "avoid": ["癸", "戊"],
              "reason": "三冬己土“取丙为尊，甲木参酌，戊土癸水不用，余皆用丙丁”。"},
    "丑|己": {"primary": ["丙"], "secondary": ["甲", "丁"], "avoid": ["癸", "戊"],
              "reason": "同三冬己土合论，丙尊甲酌丁助，戊癸不用。"},
    # ---- 庚金 ----
    "辰|庚": {"primary": ["甲", "丁"], "secondary": ["丙", "壬"], "avoid": ["庚"],
              "reason": "原文“先甲後丁，不用庚劈甲”“顽金宜丁，旺土须甲”，甲先丁后；不用庚（比劫）。"},
    "巳|庚": {"primary": ["壬", "戊"], "secondary": ["丙", "丁"], "avoid": [],
              "reason": "原文“但先壬水，方得中和”“次取戊土，丙火佐之”“支成金局…用丁方妙”“须用壬丙戊”，壬先戊丙佐。"},
    "午|庚": {"primary": ["壬"], "secondary": ["癸"], "avoid": ["戊", "己"],
              "reason": "原文“专用壬水，癸又次之”“切忌戊己透干制水”，壬尊癸次、戊己忌。"},
    "酉|庚": {"primary": ["丁", "甲"], "secondary": ["丙"], "avoid": [],
              "reason": "原文“用丁甲，丙不可少”“若丁甲透，又见一丙，功名显赫”，丁甲尊、丙佐（羊刃架杀）。"},
    "子|庚": {"primary": ["丁", "甲"], "secondary": ["丙"], "avoid": [],
              "reason": "原文“仍取丁甲，次取丙火照暖”“丁甲两透…必主科甲”，丁甲先、丙次。"},
    # ---- 辛金 ----
    "卯|辛": {"primary": ["壬", "甲"], "secondary": ["丙"], "avoid": ["戊", "己"],
              "reason": "原文“壬水为尊，见戊己为病，得甲制伏”“得壬丙齐透，方许大富大贵”，壬尊甲制戊己。"},
    "辰|辛": {"primary": ["壬", "甲"], "secondary": [], "avoid": ["丙"],
              "reason": "原文“先壬後甲，壬甲两透，富贵必然”“所忌者丙贪合也”，壬甲尊、丙忌。"},
    "巳|辛": {"primary": ["壬"], "secondary": ["甲", "癸"], "avoid": ["丙"],
              "reason": "原文“忌丙火之燥烈，喜壬水之洗淘”“有木制戊”“癸透壬藏，富真贵假”，壬尊、丙忌。"},
    "午|辛": {"primary": ["壬", "己"], "secondary": ["癸"], "avoid": [],
              "reason": "原文“须己壬兼用”“壬己并用”“五月辛金，壬癸己三者皆用”，壬己尊癸次。"},
    "酉|辛": {"primary": ["壬"], "secondary": ["甲", "庚"], "avoid": ["戊", "己", "丙"],
              "reason": "原文“专用壬水淘洗”“以土为病，见甲制土方妙”“切忌丙丁离位”，壬尊、甲制土、戊己丙忌。"},
    "戌|辛": {"primary": ["壬", "甲"], "secondary": [], "avoid": ["戊", "己"],
              "reason": "原文“先壬後甲，壬甲两透，桃洞之仙”“九月辛金，火土为病，水木为药”，壬甲尊、火土忌。"},
    "子|辛": {"primary": ["壬", "丙"], "secondary": ["戊", "甲"], "avoid": ["癸"],
              "reason": "原文“壬丙两透，不见戊癸，衣锦腰金”“切忌癸出冻金，而困丙火”“冬月辛金，须丙温暖”，壬丙尊、癸忌。"},
    "丑|辛": {"primary": ["丙", "壬"], "secondary": ["戊", "己"], "avoid": [],
              "reason": "原文“先丙後壬”“丙壬两透，金马玉堂之客”“十二月辛金，丙先壬後，戊己次之”。"},
    # ---- 壬水 ----
    "戌|壬": {"primary": ["甲", "丙"], "secondary": ["戊", "丁"], "avoid": [],
              "reason": "原文“九月壬水，栽用甲木，次用丙火”，甲先丙次；一派戊土取甲制。"},
    "亥|壬": {"primary": ["戊", "丙"], "secondary": ["庚"], "avoid": [],
              "reason": "原文“十月壬水，专用戊丙，次取庚金”“戊庚两全，定主登科及第”，戊丙尊庚次。"},
    "丑|壬": {"primary": ["丙"], "secondary": ["甲", "丁"], "avoid": [],
              "reason": "原文“腊月壬水，先取丙火，丁甲为佐”“专用丙火…甲木佐之”“四柱无壬方妙”，丙尊丁甲佐。"},
    # ---- 癸水 ----
    "卯|癸": {"primary": ["庚", "辛"], "secondary": [], "avoid": ["丁"],
              "reason": "原文“专用庚金为用，辛金次之”“庚辛俱透，无丁出干者，贵由科甲”，庚辛尊、丁忌。"},
    "辰|癸": {"primary": ["丙"], "secondary": ["辛", "甲"], "avoid": [],
              "reason": "原文“清明後…专用丙火”“谷雨後，虽用丙火，尚宜辛甲佐之”，丙尊辛甲佐。"},
    "巳|癸": {"primary": ["辛", "庚"], "secondary": ["壬"], "avoid": ["丁"],
              "reason": "原文“喜辛金为用，无辛用庚”“加以壬透，主科名荣贵”“若有丁破格，贫无立锥”“专用辛金方妙”。"},
    "午|癸": {"primary": ["庚", "辛"], "secondary": ["壬", "癸"], "avoid": [],
              "reason": "原文“必须庚辛为生身之本”“五月癸水，庚辛壬参酌并用可也”，庚辛尊壬癸佐。"},
    "未|癸": {"primary": ["庚", "辛"], "secondary": [], "avoid": ["丁"],
              "reason": "原文“专用庚辛”“又忌丁透，即丁在支亦不吉”，庚辛尊、丁忌。"},
    "戌|癸": {"primary": ["辛", "甲"], "secondary": ["癸"], "avoid": [],
              "reason": "原文“专用辛金发水之源”“九月癸水，辛甲并用”“要比肩滋甲制戊”，辛甲尊。"},
    "亥|癸": {"primary": ["庚", "辛"], "secondary": ["戊", "丁"], "avoid": [],
              "reason": "原文“宜用庚辛为妙”“庚辛两透，不见丁伤者，功名有准”“壬水…得戊透清贵”“庚辛多得丁出制”，庚辛尊。"},
    "子|癸": {"primary": ["丙", "辛"], "secondary": [], "avoid": ["壬"],
              "reason": "原文“专用丙火解冻”“又要辛金滋扶”“要不见壬透，自然登科及第”，丙辛尊、壬忌。"},
}


def make_entry(branch: str, stem: str, scope: str, section: dict, quote: str,
               line_start: int, line_end: int, chunk_id: str, *,
               month_name: str | None = None, section_label: str | None = None,
               months_covered: list[str] | None = None, note: str | None = None) -> dict:
    primary, secondary, confidence, avoid = parse_stems(quote)
    label = section_label or section["label"]
    treatise = section["treatise"]
    chapter = f"{treatise}·{label}" if treatise and label != treatise else (treatise or label)
    citation = f"《穷通宝鉴》·{chapter}·L{line_start}-{line_end}"
    entry = {
        "month_branch": branch,
        "month_name": month_name or (BRANCH_TO_MONTH[branch] + "月"),
        "day_stem": stem,
        "scope": scope,
        "primary": primary,
        "secondary": secondary,
        "avoid": avoid,
        "confidence": confidence,
        "quote": quote[:600],
        "chapter": chapter,
        "citation": citation,
        "source": {"book_id": BOOK_ID, "chunk_id": chunk_id,
                   "line_start": line_start, "line_end": line_end},
    }
    if months_covered:
        entry["months_covered"] = months_covered
    if note:
        entry["note"] = note
    return entry


def build_climate() -> dict:
    chunks = retriever.get_retriever().by_book[BOOK_ID]
    lines = book_lines()
    sections = parse_sections(lines)

    def chunk_for(line: int) -> str:
        for c in chunks:
            if c["line_start"] <= line <= c["line_end"]:
                return c["id"]
        return chunks[-1]["id"]

    entries: dict[str, dict] = {}

    def put(branch: str, stem: str, entry: dict, force: bool = False) -> None:
        key = f"{branch}|{stem}"
        if force or key not in entries:
            entries[key] = entry

    # 1) 按月单列的节标题（X月Y五行：）
    for sec in sections:
        m = HEAD_MONTH.match(sec["label"])
        if not m:
            continue
        branch, stem = MONTH_TO_BRANCH[m.group(1)], m.group(2)
        quote = clean_quote(body_text(sec))
        if not quote:
            continue
        put(branch, stem, make_entry(branch, stem, "exact", sec, quote,
                                     sec["head_line"], body_end_line(sec), chunk_for(sec["head_line"])))

    # 2) 季节章内嵌月条（三春甲木内的“正月甲木，…”等）
    season_sections = [s for s in sections if HEAD_SEASON.match(s["label"])]
    for sec in season_sections:
        for block in embed_month_blocks(sec):
            if block["combined"] or not block["month"]:
                continue
            branch, stem = MONTH_TO_BRANCH[block["month"]], block["stem"]
            quote = clean_quote("\n".join(s for _, s in block["lines"]))
            if not quote:
                continue
            start = block["lines"][0][0]
            end = block["lines"][-1][0]
            put(branch, stem, make_entry(branch, stem, "exact", sec, quote, start, end,
                                         chunk_for(start), section_label=f"{sec['label']}·{block['month']}月{stem}{STEM_ELEMENT[stem]}"))

    # 3) 合论节标题：正二月X / 十一二月（戊土）
    for sec in sections:
        label = sec["label"]
        quote = clean_quote(body_text(sec))
        if not quote:
            continue
        mc = HEAD_COMBINED.match(label)
        if not mc:
            continue
        start, end = sec["head_line"], body_end_line(sec)
        cid = chunk_for(start)
        if label.startswith("正二月"):
            stem = mc.group(2)
            for branch in ("寅", "卯"):
                put(branch, stem, make_entry(branch, stem, "combined", sec, quote, start, end, cid,
                                             month_name="正二月", months_covered=["寅", "卯"],
                                             note="本版正二月合论，寅卯两月共用此条。"), force=True)
        elif label.startswith("八九月"):
            stem = mc.group(2)
            for branch in ("酉", "戌"):
                put(branch, stem, make_entry(branch, stem, "combined", sec, quote, start, end, cid,
                                             month_name="八九月", months_covered=["酉", "戌"],
                                             note="本版八九月合论，酉戌两月共用此条。"), force=True)
        elif label == "十一二月" and sec["treatise"] == "论戊土":
            for branch in ("子", "丑"):
                put(branch, "戊", make_entry(branch, "戊", "combined", sec, quote, start, end, cid,
                                             month_name="十一二月", months_covered=["子", "丑"],
                                             note="本版十一二月合论，子丑两月共用此条。"), force=True)

    # 4) 季节合论：该季三个月都没有单列/内嵌月条时，按季节合论补（己土三夏/三秋/三冬）
    for sec in season_sections:
        ms = HEAD_SEASON.match(sec["label"])
        season, stem = ms.group(1)[1], ms.group(2)   # 三夏 → 夏
        if ms.group(3):                              # 总论不作合论条文
            continue
        branches = SEASON_BRANCHES[season]
        if any(f"{b}|{stem}" in entries for b in branches):
            continue                                 # 已有月条（如三夏丙火下有四月丙火等）
        quote = clean_quote(body_text(sec))
        if not quote:
            continue
        start, end = sec["head_line"], body_end_line(sec)
        cid = chunk_for(start)
        for branch in branches:
            put(branch, stem, make_entry(branch, stem, "combined", sec, quote, start, end, cid,
                                         month_name=SEASON_NAME[season], months_covered=list(branches),
                                         note=f"本版{STEM_ELEMENT[stem]}日主按{SEASON_NAME[season]}合论，{('、'.join(branches))}三月共用此条。"))

    # 5) 夹注：合论/季节正文里含某月名的专属句读（如三秋己土“九月土盛宜甲木疏之”、五六月甲木段）
    inline_sources = season_sections + [s for s in sections if HEAD_COMBINED.match(s["label"])]
    for branch in "寅卯辰巳午未申酉戌亥子丑":
        for stem in STEMS:
            key = f"{branch}|{stem}"
            if key in entries:
                continue
            month_name = BRANCH_TO_MONTH[branch] + "月"
            season = BRANCH_SEASON[branch]
            for sec in inline_sources:
                ms = HEAD_SEASON.match(sec["label"])
                mc = HEAD_COMBINED.match(sec["label"])
                if ms and (ms.group(1)[1] != season or ms.group(2) != stem):
                    continue
                if mc and mc.group(2) and mc.group(2) != stem:
                    continue
                if sec["treatise"] and sec["treatise"] != f"论{stem}{STEM_ELEMENT[stem]}":
                    continue
                clause = month_clause(body_text(sec), month_name)
                if not clause:
                    continue
                quote = clean_quote(clause)
                line = sec["head_line"]
                for n, s in sec["body"]:
                    if month_name in s:
                        line = n
                        break
                put(branch, stem, make_entry(branch, stem, "inline", sec, quote, line, line,
                                             chunk_for(line), section_label=sec["label"],
                                             note="原文夹注：在合论/季节章内单提此月，引文为该月专属句读。"))
                break

    # 6) 缺口：本书确无此月条文。给同季总论作旁证，不冒充本条。
    #    旁证句读直接定位到原书行号（丑乙在三冬乙木章、丑丁在三冬丁火总断）。
    HINT_CLAUSE = {
        "丑|乙": (820, "冬月之木，虽取戊制水，不可作用，端取丙火则可。", "三冬乙木"),
        "丑|丁": (1891, "三冬丁火，甲木为尊，庚金佐之，戊癸权宜酌用可也。", "论丁火·三冬丁火"),
    }
    for branch in "寅卯辰巳午未申酉戌亥子丑":
        for stem in STEMS:
            key = f"{branch}|{stem}"
            if key in entries:
                continue
            entry = {
                "month_branch": branch, "month_name": BRANCH_TO_MONTH[branch] + "月",
                "day_stem": stem, "scope": "missing",
                "primary": [], "secondary": [], "avoid": [], "confidence": "none",
                "quote": "", "chapter": "", "citation": "", "source": None,
            }
            target = HINT_CLAUSE.get(key)
            if target:
                n, text, chapter = target
                entry.update({
                    "quote": text, "chapter": chapter,
                    "citation": f"《穷通宝鉴》·{chapter}·L{n}",
                    "source": {"book_id": BOOK_ID, "chunk_id": chunk_for(n), "line_start": n, "line_end": n},
                    "note": "本版《穷通宝鉴》未单列此月；所引为同季总论句读，仅作旁证，不可代本条调候。",
                })
            else:
                entry["note"] = "本版《穷通宝鉴》未单列此组合，暂缺调候依据；不跨书补足。"
            entries[key] = entry

    # 7) 人工复核覆盖
    for key, rev in REVIEWED.items():
        if key not in entries:
            continue
        e = entries[key]
        e["primary"] = list(rev["primary"])
        e["secondary"] = list(rev["secondary"])
        e["avoid"] = list(rev["avoid"])
        e["confidence"] = "high"
        e["reviewed"] = True
        e["review_note"] = rev["reason"]
        for field in ("scope", "month_name", "months_covered", "note", "chapter"):
            if field in rev:
                e[field] = rev[field]
        if "note" not in rev:
            e["note"] = rev["reason"]
        if "quote_lines" in rev:
            e["quote"] = clean_quote("\n".join(lines[n - 1] for n in rev["quote_lines"]))[:600]
        elif "quote" in rev:
            e["quote"] = rev["quote"]
        if "line_start" in rev:
            ls, le = rev["line_start"], rev.get("line_end", rev["line_start"])
            e["source"] = {"book_id": BOOK_ID, "chunk_id": chunk_for(ls), "line_start": ls, "line_end": le}
            e["citation"] = f"《穷通宝鉴》·{e.get('chapter', '')}·L{ls}-{le}"

    coverage = {"exact": 0, "combined": 0, "inline": 0, "missing": 0}
    for entry in entries.values():
        coverage[entry["scope"]] += 1
    return {
        "version": "1.1",
        "built_at": datetime.now().isoformat(timespec="seconds"),
        "source": {
            "book": "穷通宝鉴", "book_id": BOOK_ID, "family": "穷通宝鉴", "role": "primary",
            "note": "清·余春台编《栏江网》六卷本；句读与用神序列为原文判语，不是规范化调和表。"
                    "行号为原书 Markdown 真实行号；primary/secondary 经逐条人工复核（reviewed 标记）。",
        },
        "coverage": coverage,
        "entries": entries,
    }


PANEL_CHAPTERS = {
    "正官": ("31、论正官", "正官格"),
    "七杀": ("39、论偏官", "七杀格"),
    "偏财": ("33、论财", "偏财格"),
    "正财": ("33、论财", "正财格"),
    "正印": ("35、论印绶", "正印格"),
    "偏印": ("35、论印绶", "偏印格"),
    "食神": ("37、论食神", "食神格"),
    "伤官": ("41、论伤官", "伤官格"),
}
SPECIAL_CHAPTERS = {
    "阳刃": "43、论阳刃",
    "建禄月劫": "45、论建禄月劫",
    "杂气": "16、论杂气如何取用",
    "用神总纲": "8、论用神",
    "用神变化": "10、论用神变化",
    "外格": "22、论外格用舍",
}


def chapter_anchor(chunks: list[dict], chapter: str) -> dict | None:
    for chunk in chunks:
        if chunk["chapter_path"] and chunk["chapter_path"][-1] == chapter:
            return {
                "chapter": chapter,
                "citation": f"《子平真诠评注》·{chapter}·L{chunk['line_start']}",
                "quote": nz.to_simplified(chunk["text"])[:120].replace("\n", ""),
                "source": {
                    "book_id": "ziping_zhenquan_pingzhu",
                    "chunk_id": chunk["id"],
                    "line_start": chunk["line_start"],
                    "line_end": chunk["line_end"],
                },
            }
    return None


def build_patterns() -> dict:
    chunks = retriever.get_retriever().by_book["ziping_zhenquan_pingzhu"]
    rules: list[dict] = []
    for month_god, (chapter, ge) in PANEL_CHAPTERS.items():
        anchor = chapter_anchor(chunks, chapter)
        rules.append({
            "ge": ge,
            "month_god": month_god,
            "chapter": chapter,
            "kind": "正格",
            "note": "月令本气或中余气透干取格；本气不透而中余气透者，格随透神变化。",
            "citations": [anchor] if anchor else [],
        })
    specials = []
    for name, chapter in SPECIAL_CHAPTERS.items():
        anchor = chapter_anchor(chunks, chapter)
        specials.append({"name": name, "chapter": chapter, "citations": [anchor] if anchor else []})
    return {
        "version": "1.0",
        "built_at": datetime.now().isoformat(timespec="seconds"),
        "source": {
            "book": "子平真诠评注",
            "book_id": "ziping_zhenquan_pingzhu",
            "family": "子平真诠",
            "role": "primary",
            "note": "清·沈孝瞻著，徐乐吾评注；取格以月令为经，透干会支为变。",
        },
        "rules": rules,
        "specials": specials,
    }


def main() -> None:
    DATA.mkdir(exist_ok=True)
    climate = build_climate()
    (DATA / "调候.json").write_text(json.dumps(climate, ensure_ascii=False, indent=2), encoding="utf-8")
    patterns = build_patterns()
    (DATA / "格局.json").write_text(json.dumps(patterns, ensure_ascii=False, indent=2), encoding="utf-8")
    print("调候.json:", climate["coverage"], "entries", len(climate["entries"]))
    for key, entry in climate["entries"].items():
        if entry["scope"] in ("inline", "combined"):
            print(entry["scope"], key, entry["primary"], entry["secondary"], "|", entry["quote"][:50], "|", entry["citation"])
    print("格局.json:", len(patterns["rules"]), "rules,", len(patterns["specials"]), "specials")
    for rule in patterns["rules"][:3]:
        print(rule["ge"], rule["citations"][0]["citation"] if rule["citations"] else "无出处")


if __name__ == "__main__":
    main()