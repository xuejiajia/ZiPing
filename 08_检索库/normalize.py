# -*- coding: utf-8 -*-
"""文本归一：繁简转换、异体字校正、检索用清洗与中文二元组切词。

索引侧和查询侧必须走同一套归一化，否则繁简混排的四库本会检不到。
"""
from __future__ import annotations

import re
import unicodedata

import zhconv

# zhconv 覆盖不到的常见异体／古写字（四库本、殆知阁底本里高频）
VARIANTS = {
    "眞": "真", "旣": "既", "卽": "即", "敎": "教", "汎": "泛", "竝": "并",
    "昬": "昏", "寳": "宝", "麤": "粗", "劒": "剑", "鷄": "鸡", "隂": "阴",
    "尅": "克", "剋": "克", "巻": "卷", "兎": "兔", "䑕": "鼠", "兌": "兑",
    "䘵": "禄", "䘮": "丧", "冨": "富", "凣": "凡", "剏": "创", "匇": "匆",
    "喫": "吃", "嵗": "岁", "峯": "峰", "巭": "功", "庻": "庶", "惣": "总",
    "慾": "欲", "屆": "届", "拕": "拖", "搥": "捶", "敍": "叙", "斈": "学",
    "旹": "时", "昜": "阳", "晳": "晰", "曁": "暨", "枏": "楠", "栢": "柏",
    "棊": "棋", "椀": "碗", "楳": "梅", "榘": "矩", "槩": "概", "樷": "丛",
    "欵": "款", "歛": "敛", "歴": "历", "殭": "僵", "氷": "冰", "汚": "污",
    "泝": "溯", "洩": "泄", "浄": "净", "涼": "凉", "淸": "清", "渇": "渴",
    "漑": "溉", "濶": "阔", "烱": "炯", "煑": "煮", "熈": "熙", "燄": "焰",
    "牀": "床", "狥": "徇", "猨": "猿", "玅": "妙", "珎": "珍", "琯": "管",
    "甎": "砖", "畧": "略", "痳": "麻", "皷": "鼓", "盃": "杯", "盤": "盘",
    "睠": "眷", "矦": "侯", "硏": "研", "碁": "棋", "碪": "砧", "穉": "稚",
    "窓": "窗", "竒": "奇", "筯": "箸", "箒": "帚", "簷": "檐", "籖": "签",
    "粧": "妆", "糉": "粽", "縧": "绦", "繖": "伞", "罇": "樽", "羣": "群",
    "聨": "联", "肎": "肯", "脣": "唇", "腍": "饪", "舘": "馆", "茘": "荔",
    "荅": "答", "蒐": "搜", "蓡": "参", "蔴": "麻", "薫": "熏", "蘂": "蕊",
    "虗": "虚", "蚘": "蛔", "蜨": "蝶", "衞": "卫", "袵": "衽", "裠": "裙",
    "覩": "睹", "觔": "筋", "觧": "解", "訢": "欣", "詠": "咏", "諠": "喧",
    "貍": "狸", "賖": "赊", "趂": "趁", "蹧": "糟", "躭": "耽", "軆": "体",
    "軈": "应", "逈": "迥", "遡": "溯", "邨": "村", "醻": "酬", "釦": "扣",
    "鈎": "钩", "鍊": "炼", "鍼": "针", "鎗": "枪", "鎭": "镇", "闘": "斗",
    "陞": "升", "隣": "邻", "雋": "隽", "霑": "沾", "靑": "青", "鞦": "秋",
    "飜": "翻", "餧": "喂", "駡": "骂", "騘": "匆", "髣": "仿", "鬪": "斗",
    "鴈": "雁", "麪": "面", "鼃": "蛙", "齅": "嗅", "龎": "庞", "龢": "和",
}

# 古籍常用词与现代检索词的补召回映射。只扩展查询，不改原文和引用。
QUERY_ALIASES = {
    "调候": ("寒暖燥湿", "调候用神"),
    "寒暖燥湿": ("调候", "调候用神"),
    "从格": ("从化", "从象", "从财", "从官", "从杀", "从儿", "从势", "专旺", "化气"),
    "从化": ("从格", "从象", "化气", "从财", "从杀"),
    "化气": ("从化", "合化", "真化", "假化"),
    "月令用神": ("格局", "用神", "月令"),
    "身强身弱": ("旺衰", "扶抑", "得令", "得地", "得势"),
    "旺衰": ("身强身弱", "扶抑", "得令", "得地", "得势"),
    "通关": ("病药", "中和", "两神相战"),
    "伤官见官": ("伤官克官", "伤官官星"),
    "建禄月劫": ("建禄", "月劫", "禄劫"),
    "纳音": ("五行纳音", "禄命"),
}

_CJK = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
_CJK_RUN = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]+")

# 检索时统一剥离的噪声：Markdown 标记、标点、所有空白
_MD_NOISE = re.compile(r"[#>*_`~|]|\[|\]|\{|\}")
_PUNCT = re.compile(r"[\s\u3000-\u303f\uff00-\uffef!-/:-@\[-`{-~]")


def apply_variants(text: str) -> str:
    return text.translate(str.maketrans(VARIANTS))


def to_simplified(text: str) -> str:
    """异体校正 + 繁转简。查询与索引都必须过这一道。"""
    if not text:
        return ""
    text = apply_variants(text)
    try:
        return zhconv.convert(text, "zh-cn")
    except Exception:
        return text


def strip_markup(text: str) -> str:
    text = _MD_NOISE.sub("", text)
    text = text.replace("【", "").replace("】", "")
    return text


def match_text(text: str) -> str:
    """生成用于检索匹配的规范串：无标点、无空白、简体。"""
    text = strip_markup(text)
    text = to_simplified(text)
    text = _PUNCT.sub("", text)
    return text.strip()


def tokens(match: str) -> list[str]:
    """中文二元组切词；单字串保留单字。英文数字串按原样。"""
    out: list[str] = []
    for run in _CJK_RUN.findall(match):
        if len(run) == 1:
            out.append(run)
        else:
            out.extend(run[i:i + 2] for i in range(len(run) - 1))
    if not out and match:
        out = re.findall(r"[\w]+", match)
    return out


def term_tokens(term: str) -> list[str]:
    """查询词切词：两字及以上走二元组，单字保留。"""
    return tokens(match_text(term))


def normalize_query(query: str) -> str:
    return match_text(query)


def expand_query(query: str) -> list[str]:
    """返回原查询加古籍术语补召回词；结果已去重且保持顺序。"""
    base = (query or "").strip()
    if not base:
        return []
    out = [base]
    normalized = match_text(base)
    for key, aliases in QUERY_ALIASES.items():
        if match_text(key) in normalized:
            out.extend(aliases)
    seen: set[str] = set()
    result: list[str] = []
    for item in out:
        value = match_text(item)
        if value and value not in seen:
            seen.add(value)
            result.append(item)
    return result


def display_width(text: str) -> int:
    """全角按 2 计，用于判断短行标题。"""
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)


if __name__ == "__main__":
    samples = ["為與陰陽", "萬物之母有物混成", "眞旣卽敎", "乾造坤造", "尅妻破財"]
    for s in samples:
        print(s, "->", to_simplified(s), "| match:", match_text(s))
    print("tokens(月令用神):", term_tokens("月令用神"))
