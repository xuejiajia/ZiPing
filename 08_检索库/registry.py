# -*- coding: utf-8 -*-
"""书籍登记表：版本族、版本角色、流派标签、底本来源。

检索层的第一原则是“不把同源的版本当独立旁证”，所以这里显式记录
family（版本族）与 dedup_key（去重分组）。同一 dedup_key 下的多个本子
只出一个代表，其余标注角色。
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # 项目根：子平术(四柱推命)

SCHOOLS = {
    "geju": "子平格局·月令用神",
    "wangshuai": "旺衰扶抑·日元强弱",
    "tiaohou": "调候·寒暖燥湿",
    "bingyao": "病药·通关·中和",
    "gufa": "古法禄命·纳音神煞",
    "xingming": "五星星命·七政四余",
    "jichu": "五行基础理论",
}

# 版本角色：primary 首选 / original 原文无注 / compare 仅作对校 / abridged 节本 / separate 独立注文系统
ROLE_LABEL = {
    "primary": "首选本",
    "original": "无注原文",
    "compare": "对校本",
    "abridged": "节本",
    "separate": "独立注本",
}


@dataclass
class Book:
    id: str
    title: str
    short_title: str
    author: str
    path: str
    family: str
    role: str = "primary"
    priority: int = 0
    schools: list[str] = field(default_factory=list)
    dedup_key: str = ""
    source: str = ""
    note: str = ""
    segment_schools: dict[str, list[str]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.dedup_key:
            self.dedup_key = self.family


BOOKS: list[Book] = [
    # ---------- 01 核心经典 ----------
    Book(
        id="yuanhai_ziping",
        title="渊海子平",
        short_title="渊海子平",
        author="明·杨淙增补（托名宋·徐子平）",
        path="01_核心经典/渊海子平.md",
        family="渊海子平",
        schools=["geju", "wangshuai"],
        source="维基文库",
        note="子平法早期汇编，十神、格局、赋诀并存。",
    ),
    Book(
        id="sanming_tonghui",
        title="三命通会（四库全书本·十二卷全）",
        short_title="三命通会",
        author="明·万民英",
        path="01_核心经典/三命通会（四库全书本·十二卷全）.md",
        family="三命通会",
        schools=["geju", "gufa"],
        source="维基文库",
        note="四库本为繁体无标点长段，繁简归一后检索；篇幅最大，宜按卷次定位。",
    ),
    Book(
        id="ditiansui_chanwei",
        title="滴天髓阐微（任铁樵注全本）",
        short_title="滴天髓阐微",
        author="托名宋·京图撰，明·刘基注，清·任铁樵阐微",
        path="01_核心经典/滴天髓阐微（任铁樵注全本）.md",
        family="滴天髓",
        dedup_key="滴天髓·任注系统",
        role="primary",
        schools=["wangshuai", "tiaohou", "bingyao"],
        source="古文岛",
        note="旺衰、中和、从化、岁运论述最集中；注文与辑要属不同系统，不可混引。",
    ),
    Book(
        id="ditiansui_jiyao",
        title="滴天髓辑要（陈之遴辑本）",
        short_title="滴天髓辑要",
        author="题宋·京图撰，明·刘基注，清·陈之遴辑",
        path="01_核心经典/滴天髓辑要（陈之遴辑本）.md",
        family="滴天髓",
        dedup_key="滴天髓·辑注系统",
        role="separate",
        schools=["wangshuai"],
        source="维基文库",
        note="四十二论，存旧注系统；与阐微互校可见清代两套解释分歧。",
    ),
    Book(
        id="ziping_zhenquan_pingzhu",
        title="子平真诠评注（徐乐吾·原文徐注分离标注本）",
        short_title="子平真诠评注",
        author="清·沈孝瞻著，民国·徐乐吾注",
        path="01_核心经典/子平真诠评注（徐乐吾·原文徐注分离标注本）.md",
        family="子平真诠",
        role="primary",
        schools=["geju"],
        source="太极书馆",
        note="48 章齐全，289 组【原文】/【徐注】对照；徐注段另标旺衰、病药。",
        segment_schools={"徐注": ["wangshuai", "bingyao"]},
    ),
    Book(
        id="ziping_zhenquan_wuzhu",
        title="子平真诠（太极书馆无注解本·徐氏校补原文）",
        short_title="子平真诠（无注解本）",
        author="清·沈孝瞻（徐乐吾校补）",
        path="01_核心经典/子平真诠（太极书馆无注解本·徐氏校补原文）.md",
        family="子平真诠",
        role="original",
        priority=1,
        schools=["geju"],
        source="太极书馆",
        note="纯原文，引证沈氏本义时用；含胡焜原序。",
    ),
    Book(
        id="ziping_zhenquan_hunbian",
        title="子平真诠（原文混徐乐吾评注·未标注本）",
        short_title="子平真诠（未标注本）",
        author="清·沈孝瞻，民国·徐乐吾评注",
        path="01_核心经典/子平真诠（原文混徐乐吾评注·未标注本）.md",
        family="子平真诠",
        role="compare",
        priority=2,
        schools=["geju"],
        source="殆知阁",
        note="原文与徐注混排无标记，只作版本对校，不宜直接引用。",
    ),
    Book(
        id="qiongtong_baojian",
        title="穷通宝鉴（栏江网·六卷）",
        short_title="穷通宝鉴",
        author="清·余春台编",
        path="01_核心经典/穷通宝鉴（栏江网·六卷）.md",
        family="穷通宝鉴",
        schools=["tiaohou"],
        source="古文岛",
        note="十天干配十二月论寒暖燥湿，调候取用的主干。",
    ),
    # ---------- 02 源头古法 ----------
    Book(
        id="lantai_miaoxuan",
        title="兰台妙选",
        short_title="兰台妙选",
        author="旧题鬼谷子撰，李虚中注",
        path="02_源头古法/兰台妙选.md",
        family="兰台妙选",
        schools=["gufa"],
        source="殆知阁",
        note="纳音地支取象，古法禄命典型。",
    ),
    Book(
        id="lixuzhong_mingshu",
        title="李虚中命书（四库全书本）",
        short_title="李虚中命书",
        author="托名唐·李虚中",
        path="02_源头古法/李虚中命书（四库全书本）.md",
        family="李虚中命书",
        schools=["gufa"],
        source="维基文库",
        note="以年命为主的三命法源头，与子平日主法不同源。",
    ),
    Book(
        id="luoluzi_fuzhu_tanying",
        title="珞琭子赋注（四库本·昙莹注）",
        short_title="珞琭子赋注（昙莹注）",
        author="宋·释昙莹注",
        path="02_源头古法/珞琭子赋注（四库本·昙莹注）.md",
        family="珞琭子",
        dedup_key="珞琭子·昙莹注系统",
        role="primary",
        schools=["gufa"],
        source="殆知阁",
        note="含四库提要；注文系统与徐子平注本不同。",
    ),
    Book(
        id="luoluzi_xiaoxi_siku",
        title="珞琭子三命消息赋注（四库全书本）",
        short_title="珞琭子消息赋注（四库）",
        author="四家注本",
        path="02_源头古法/珞琭子三命消息赋注（四库全书本）.md",
        family="珞琭子",
        dedup_key="珞琭子·消息赋四家注",
        role="primary",
        schools=["gufa"],
        source="维基文库",
        note="四家注合刊，可对照同一赋句的不同解释。",
    ),
    Book(
        id="luoluzi_xiaoxi_bieben",
        title="珞琭子三命消息赋注（另本）",
        short_title="珞琭子消息赋注（另本）",
        author="古法禄命赋注",
        path="02_源头古法/珞琭子三命消息赋注（另本）.md",
        family="珞琭子",
        dedup_key="珞琭子·消息赋另本",
        role="compare",
        schools=["gufa"],
        source="维基文库",
        note="与四库本互有异文，作版本对校。",
    ),
    Book(
        id="xushi_luoluzi_jieben",
        title="徐氏珞琭子赋注（徐子平注·节本）",
        short_title="徐氏珞琭子赋注（节本）",
        author="宋·徐子平注",
        path="02_源头古法/徐氏珞琭子赋注（徐子平注·节本）.md",
        family="珞琭子",
        dedup_key="珞琭子·徐子平注系统",
        role="abridged",
        schools=["gufa"],
        source="殆知阁",
        note="仅 0.3 万字节本，只能起线索作用，不足以据以立论。",
    ),
    Book(
        id="sanming_zbmifu",
        title="三命指迷赋（四库全书本）",
        short_title="三命指迷赋",
        author="宋·岳珂补注",
        path="02_源头古法/三命指迷赋（四库全书本）.md",
        family="三命指迷赋",
        schools=["gufa"],
        source="维基文库",
        note="古法赋文，四库本。",
    ),
    Book(
        id="wuxing_dayi",
        title="五行大义（隋·萧吉）",
        short_title="五行大义",
        author="隋·萧吉",
        path="02_源头古法/五行大义（隋·萧吉）.md",
        family="五行大义",
        schools=["jichu"],
        source="殆知阁",
        note="非命书，五行理论总汇；旺衰生克之理的源头。",
    ),
    Book(
        id="wuxing_jingji",
        title="五行精纪",
        short_title="五行精纪",
        author="宋·廖中",
        path="02_源头古法/五行精纪.md",
        family="五行精纪",
        schools=["gufa"],
        source="维基文库",
        note="大型古法汇编，卷次清晰，纳音神煞最富。",
    ),
    Book(
        id="yuzhao_dingzhenjing",
        title="玉照定真经（四库全书本）",
        short_title="玉照定真经",
        author="托名晋·郭璞撰，张颙注",
        path="02_源头古法/玉照定真经（四库全书本）.md",
        family="玉照",
        dedup_key="玉照·张颙注系统",
        role="primary",
        schools=["gufa"],
        source="维基文库",
        note="四库本，注家系统与徐子平注本不同。",
    ),
    Book(
        id="yuzhao_shenyingzhenjing",
        title="玉照神应真经（徐子平注）",
        short_title="玉照神应真经",
        author="托名晋·郭璞撰，徐子平注",
        path="02_源头古法/玉照神应真经（徐子平注）.md",
        family="玉照",
        dedup_key="玉照·徐子平注系统",
        role="separate",
        schools=["gufa"],
        source="殆知阁",
        note="徐子平注本，与四库张颙注本分属两系统。",
    ),
    Book(
        id="yuetianfu",
        title="月谈赋",
        short_title="月谈赋",
        author="不著撰者",
        path="02_源头古法/月谈赋.md",
        family="月谈赋",
        schools=["geju", "bingyao"],
        source="殆知阁",
        note="虽归档于源头古法，内容实属子平今法，论日主旺衰与格局岁运。",
    ),
    # ---------- 03 明清要籍 ----------
    Book(
        id="mingli_zhengzong",
        title="命理正宗（张神峰·短篇）",
        short_title="命理正宗",
        author="明·张楠（张神峰）",
        path="03_明清要籍/命理正宗（张神峰·短篇）.md",
        family="命理正宗",
        schools=["geju", "bingyao"],
        source="内部整理",
        note="仅 0.15 万字短篇，与《神峰通考》同源，可作提要。",
    ),
    Book(
        id="shenfeng_tongkao",
        title="神峰通考",
        short_title="神峰通考",
        author="明·张楠（张神峰）",
        path="03_明清要籍/神峰通考.md",
        family="神峰通考",
        schools=["geju", "wangshuai", "bingyao"],
        source="内部整理",
        note="保存旧说甚多，同时批评只凭神煞断命；病药说、雕枯旺弱四病最集中。",
    ),
    # ---------- 04 民国 ----------
    Book(
        id="mingli_tanyuan",
        title="命理探源（袁树珊）",
        short_title="命理探源",
        author="民国·袁树珊",
        path="04_民国/命理探源（袁树珊）.md",
        family="命理探源",
        schools=["wangshuai", "tiaohou", "bingyao"],
        source="殆知阁",
        note="八卷本，入门与考据兼具；引书多，可作线索索引。",
    ),
    # ---------- 05 星命旁支 ----------
    Book(
        id="qianyuan_mizhi",
        title="乾元秘旨",
        short_title="乾元秘旨",
        author="清·舒继英",
        path="05_星命旁支/乾元秘旨.md",
        family="乾元秘旨",
        schools=["xingming"],
        source="殆知阁镜像",
        note="七政四余短篇。",
    ),
    Book(
        id="xingming_suyuan",
        title="星命溯源（四库全书本）",
        short_title="星命溯源",
        author="旧题唐·张果",
        path="05_星命旁支/星命溯源（四库全书本）.md",
        family="星命溯源",
        schools=["xingming"],
        source="殆知阁",
        note="五星星命源流，四库本。",
    ),
    Book(
        id="xingming_zongkuo",
        title="星命总括（四库全书本）",
        short_title="星命总括",
        author="辽·耶律纯",
        path="05_星命旁支/星命总括（四库全书本）.md",
        family="星命总括",
        schools=["xingming"],
        source="殆知阁",
        note="星命总纲，四库本。",
    ),
    Book(
        id="xingxue_dacheng",
        title="星学大成（四库全书本·三十卷）",
        short_title="星学大成",
        author="明·万民英",
        path="05_星命旁支/星学大成（四库全书本）.md",
        family="星学大成",
        schools=["xingming"],
        source="维基文库",
        note="五星专著，与《三命通会》同出万民英，但一论五星一论子平，不可混。",
    ),
    Book(
        id="yanqin_tongzuan",
        title="演禽通纂（四库全书本）",
        short_title="演禽通纂",
        author="不著撰者",
        path="05_星命旁支/演禽通纂（四库全书本）.md",
        family="演禽通纂",
        schools=["xingming"],
        source="维基文库",
        note="演禽以禽星宿度推命，与五星七政不同法。",
    ),
    Book(
        id="zhangguo_xingzong",
        title="张果星宗",
        short_title="张果星宗",
        author="明人辑，托名唐·张果",
        path="05_星命旁支/张果星宗.md",
        family="张果星宗",
        schools=["xingming"],
        source="维基文库",
        note="七政四余体系汇编；正文节名紧贴内容，切分依赖短行标题识别。",
    ),
]

# 明确不进入正文检索索引的材料。这不是漏登记，是版本纪律：
# 现代转录的序跋若混进古籍语料，可能被解释层误当「原文依据」引用。
NON_INDEXED: list[dict] = [
    {
        "path": "01_核心经典/穷通宝鉴评注序（徐乐吾·1937）.md",
        "kind": "序跋（1937 年转录，非全书）",
        "reason": "现代转录的徐序、余序，属版本研究材料，不是古籍条文；不进原文检索语料，不计入 29 部典籍",
        "where": "根目录 底本补录报告.md、书目总览.md；06_按流派分类/00_流派总览.md「版本研究材料」",
    },
]

CORPUS_DIRS = ("01_核心经典", "02_源头古法", "03_明清要籍", "04_民国", "05_星命旁支")


def audit_coverage() -> list[str]:
    """返回 01–05 下「既未登记、也未声明排除」的 Markdown 相对路径。

    以后往语料目录新增文件时，build.py --check 与检索层验收会立刻报出，
    不会像 2026-11-25 新增的序跋那样静默落在索引之外。
    """
    registered = {b.path.replace("\\", "/") for b in BOOKS}
    excluded = {d["path"].replace("\\", "/") for d in NON_INDEXED}
    gaps: list[str] = []
    for folder in CORPUS_DIRS:
        for p in sorted((ROOT / folder).glob("*.md")):
            rel = p.relative_to(ROOT).as_posix()
            if rel not in registered and rel not in excluded:
                gaps.append(rel)
    return gaps


def corpus_total() -> int:
    return sum(len(list((ROOT / d).glob("*.md"))) for d in CORPUS_DIRS)


def all_books() -> list[Book]:
    return list(BOOKS)


def by_id(book_id: str) -> Book:
    for b in BOOKS:
        if b.id == book_id:
            return b
    raise KeyError(f"未知 book_id: {book_id}")


def book_path(book: Book) -> Path:
    return ROOT / book.path


def check_paths() -> list[str]:
    missing = [b.path for b in BOOKS if not book_path(b).exists()]
    return missing


if __name__ == "__main__":
    import json

    missing = check_paths()
    if missing:
        print("缺失文件：")
        for m in missing:
            print("  ", m)
    gaps = audit_coverage()
    print(f"登记 {len(BOOKS)} 本，声明排除 {len(NON_INDEXED)} 份，"
          f"01–05 共 {corpus_total()} 个 Markdown，未覆盖 {len(gaps)} 个。")
    for g in gaps:
        print("  [未覆盖]", g)
    print(json.dumps([asdict(b) for b in BOOKS], ensure_ascii=False, indent=2))
