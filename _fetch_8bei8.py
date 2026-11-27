# -*- coding: utf-8 -*-
"""太极书馆 8bei8《子平真诠评注》：保留「原文 / 徐注」分离标注。

站点正文里混有第三方今人批注（如「(林注：…)」），著作权状态不明，
按只收公有领域原文的原则一律剔除，剔除数量记入抓取清单。
"""
import os, re, sys, time, json, urllib.request
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.abspath(__file__))
IDX = "http://www.8bei8.com/book/zipingzhenquanpingzhu.html"
BASE = "http://www.8bei8.com/book/zipingzhenquanpingzhu%s.html"
CACHE = os.path.join(ROOT, "_cache_8bei8")
OUT = os.path.join(ROOT, "01_核心经典")

DROP_CLASS = {"chapterContent", "chapterTurnpage", "chapter", "left", "right",
              "center", "bigImg", "fullTips", "wenkuZhushi", "articleEnd",
              "articleEndInfo", "nav", "navOuter", "navTop", "readerSet",
              "readSetList", "buttonDiv", "buttonIcon", "bookmark-menu", "hide"}
DROP_TAG = {"style", "script", "sup", "noscript"}


def get(url, tries=5):
    for k in range(tries):
        try:
            r = urllib.request.Request(url, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120"})
            return urllib.request.urlopen(r, timeout=60).read().decode("utf-8", "replace")
        except Exception as e:
            if k == tries - 1:
                raise
            print("   retry %d: %s" % (k + 1, e), flush=True)
            time.sleep(5 * (k + 1))


def cached(url, key):
    p = os.path.join(CACHE, key)
    if os.path.exists(p) and os.path.getsize(p) > 5000:
        return open(p, encoding="utf-8").read()
    h = get(url)
    os.makedirs(CACHE, exist_ok=True)
    open(p, "w", encoding="utf-8").write(h)
    time.sleep(2)
    return h


class Extract(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.buf, self.drop = [], []
        self.depth = 0
        self.mute = 0           # tips 标签自身的「原文」「译文」字样不输出
        self.table = 0
        self.cell, self.row, self.rows = [], [], []

    def handle_starttag(self, tag, attrs):
        self.depth += 1
        cls = (dict(attrs).get("class") or "").strip("'\" ")
        first = cls.split()[0] if cls.split() else ""
        if tag in DROP_TAG or first in DROP_CLASS:
            self.drop.append(self.depth)
            return
        if self.drop:
            return
        if tag == "div" and "tips_" in cls:
            self.buf.append("\n\n【原文】\n" if "tips_yuanwen" in cls else "\n\n【徐注】\n")
            self.mute = self.depth
            return
        if tag == "table":
            self.table += 1
            self.rows = []
        elif tag == "tr" and self.table:
            self.row = []
        elif tag in ("td", "th") and self.table:
            self.cell = []
        elif tag in ("p", "br"):
            self.buf.append("\n")

    def handle_endtag(self, tag):
        if self.drop and self.depth <= self.drop[-1]:
            self.drop.pop()
        if self.mute and self.depth <= self.mute:
            self.mute = 0
        if not self.drop:
            if tag in ("td", "th") and self.table:
                self.row.append("".join(self.cell).strip())
                self.cell = []
            elif tag == "tr" and self.table:
                if any(self.row):
                    self.rows.append(self.row)
                self.row = []
            elif tag == "table" and self.table:
                self.table -= 1
                if self.rows and not self.table:
                    self.buf.append("\n```\n")
                    for r in self.rows:
                        self.buf.append(" | ".join(r) + "\n")
                    self.buf.append("```\n")
                self.rows = []
            elif tag == "div":
                self.buf.append("\n")
        self.depth -= 1

    def handle_data(self, d):
        if self.drop or self.mute:
            return
        (self.cell if self.table else self.buf).append(d)

    def text(self):
        t = "".join(self.buf)
        t = re.sub(r"[ \t　]+", " ", t)
        t = re.sub(r" *\n *", "\n", t)
        t = re.sub(r"\n{3,}", "\n\n", t)
        return t.strip()


MODERN = re.compile(r"(?:<p>)?\s*[(（]\s*(?:林|网友|编者|今人|白话)\s*注"
                    r".*?(?=<p>|<div|</div>|$)", re.S)


def page(n):
    h = cached(BASE % ("" if n == 1 else "_%d" % n), "p%02d.html" % n)
    m = re.search(r"<div[^>]*(?:class|id)\s*=\s*[\"']?(?:article|wenzhang|zhengwen)[\"']?", h)
    e = re.search(r"<div[^>]*(?:class|id)\s*=\s*[\"']?footer[\"']?", h)
    if not m:
        raise RuntimeError("no content div on p%d" % n)
    seg = h[m.start():e.start() if e else len(h)]
    seg, cut = MODERN.subn("", seg)
    p = Extract()
    p.feed(seg)
    t = p.text()
    t = re.sub(r"^徐注[：:]\s*", "", t, flags=re.M)
    return t, cut


def titles():
    h = cached(IDX, "index.html")
    d = {}
    for suf, txt in re.findall(
            r"zipingzhenquanpingzhu(_\d+)?\.html['\"][^>]*>([^<]+)<", h):
        n = int(suf[1:]) if suf else 1
        d.setdefault(n, re.sub(r"^\d+\.\s*", "", txt.strip()))
    return d


HEADER = """# 子平真诠评注（原文·徐注 分离标注本）

- **原文**：清·沈孝瞻（讳燡燔，乾隆己未进士）撰，山阴人
- **评注**：民国·徐乐吾（1886–1949，已过著作权保护期）
- **底本**：太极书馆 http://www.8bei8.com/book/zipingzhenquanpingzhu.html
  第 1–51 页（p1 目录、p2 凡例、p3–p50 正文四十八章、p51 后记）
- **抓取**：2026-11-18，脚本 `_fetch_8bei8.py`，原始 HTML 存 `_cache_8bei8/`

## 标注体例

| 标记 | 含义 |
|---|---|
| `【原文】` | 站点标为沈孝瞻原文（站点标签作「原文」） |
| `【徐注】` | 徐乐吾评注（站点标签作「译文」，**实为徐注，不是白话翻译**） |

全书 289 组原文／徐注对照。命例四柱与大运保留为代码块表格（上排十神、中排干支、
下排藏干与十神；大运表另附长生十二宫）。

**已剔除 17 处今人批注**：站点正文混入署名「(林注：…)」的第三方注解，用「制忌神时得忌喜」
等当代格局派术语，作者与著作权状态不明，按只收公有领域原文的原则全部删除，
分布见 `_抓取清单_真诠评注.json`。

**第 48 章「附论杂格取运」与 p51「后记 命理书籍点评」通篇为徐乐吾自撰**，无原文对照，
故无标注对。原序不见于 p1（该页仅目录），全文见同目录《子平真诠（太极书馆无注解本·徐氏校补原文）》。

## 校勘存疑：「五种取用」段不能径认为沈孝瞻原文

第 8 章「论用神」中，自「取用之法不一，约略归纳，可分为下列五种：」至「（五）通关……
此以通关为用也。」一段，本站标为【原文】，第 52 页无注解本亦收入。**但归属有争议。**

倾向徐乐吾窜入的三点理由：

1. **文体不类**：沈氏原文为文言短句；此段作「约略归纳，可分为下列五种」加 (一)(二) 编号，
   是民国教科书体例。
2. **义理不类**：沈氏「用神」专指月令格局用神（「八字用神，专求月令」）；此段却以日元扶抑、
   病药、调候、专旺、通关并列取用，正是徐氏「日元扶抑平衡用神」框架。徐注紧接其后曰
   「取用之法，大约不外此五者，皆从月令推定」，形同自列自纠。
3. **徐氏自述改动过原文**：凡例一「坊本仅四十四篇半……今照原本补足，以成完璧」；
   凡例首段谓据友人何寄重所藏赵展如中丞原刊本「互相校正」。可见通行本原文出自徐氏校补，
   非沈氏手录原貌。

**反面证据不独立**：本站无注解本与坊间各本同出徐氏校补系统，故「无注解本也收了这段」
不足以证明它是沈氏原文。欲定谳须以赵展如原刊本或更早刻本（如民国十五年上海文明书局
秦慎安批注本）对校。

> 做 AI 断命时：不要把「扶抑／病药／调候／专旺／通关」五种取用法当作沈孝瞻的主张。

底本另有讹字（如附论杂格取运「壬癸日主支全甲子辰」当作申子辰、「戊已日主」当作戊己），
一律照录不改。

---
"""

HEADER52 = """# 子平真诠（太极书馆无注解本）

- **原文**：清·沈孝瞻撰
- **底本**：太极书馆《子平真诠评注》第 52 页「子平真诠无注解版」
  http://www.8bei8.com/book/zipingzhenquanpingzhu_52.html
- **抓取**：2026-11-18，脚本 `_fetch_8bei8.py 52`

含原序（清·胡焜倬空甫撰，乾隆四十一年丙申〔1776〕初夏；评注本 p1 仅目录、缺此序）
与正文四十八章（一：论十干十二支 … 四十八、附论杂格取运），并附命例四柱／大运表格。
**不含凡例**——凡例为徐乐吾自撰，见分离标注本 p2。

## 底本性质

**这不是沈孝瞻手录原貌，而是徐乐吾校补系统的原文层。** 徐氏凡例一自述
「坊本仅四十四篇半……今照原本补足，以成完璧」，即据赵展如中丞原刊本校正补阙。
故本文件与坊间各「无注解本」同源，**不能作为独立旁证**来判定某段是否沈氏原文。

典型争议：第 8 章「论用神」的「五种取用」（扶抑／病药／调候／专旺／通关）段，
本文件收入，但文体与义理均近徐氏而不类沈氏，详见
《子平真诠评注（徐乐吾·原文徐注分离标注本）》头部校勘说明。

用途：需要纯原文（不夹徐注）作检索或引证时用此本；需要看徐氏如何解释时用分离标注本。

---
"""


def write(path, header, body):
    open(path, "w", encoding="utf-8").write(header + "\n" + body.lstrip("\n"))


if __name__ == "__main__":
    if len(sys.argv) > 1:
        n = int(sys.argv[1])
        t, cut = page(n)
        if n == 52:
            p = os.path.join(OUT, "子平真诠（太极书馆无注解本·徐氏校补原文）.md")
            write(p, HEADER52, t)
            print("WROTE %s  %d bytes  剔除今注%d" % (p, os.path.getsize(p), cut))
        else:
            print("(剔除今人批注 %d 处)\n" % cut)
            print(t)
        sys.exit()
    os.makedirs(OUT, exist_ok=True)
    T = titles()
    toc = ["- 原序（清·胡焜，乾隆四十一年）——本站评注本缺，见无注解本",
           "- 凡例（徐乐吾自撰，七条）"]
    toc += ["- %d、%s" % (n - 2, T[n]) for n in range(3, 51) if n in T]
    toc += ["- 后记 命理书籍点评（徐乐吾自撰）"]
    parts, log = [], []
    for n in range(1, 52):                    # p52 无注解版另存，不并入
        b, cut = page(n)
        name = T.get(n, "第%d页" % n)
        head = name if n < 3 or n > 50 else "%d、%s" % (n - 2, name)
        if n == 1:
            head, b = "目录", "\n".join(toc)
        elif b.split("\n", 1)[0].strip() == name:
            b = b.split("\n", 1)[1].lstrip("\n")
        parts.append("\n\n---\n\n## %s\n\n%s" % (head, b))
        log.append({"page": n, "title": head, "chars": len(b),
                    "yuanwen": b.count("【原文】"), "xuzhu": b.count("【徐注】"),
                    "modern_removed": cut})
        print("p%-2d %-28s %6d字 原文%2d 徐注%2d 剔今注%d" % (
            n, head[:28], len(b), b.count("【原文】"), b.count("【徐注】"), cut), flush=True)
    body = "".join(parts)
    path = os.path.join(OUT, "子平真诠评注（徐乐吾·原文徐注分离标注本）.md")
    write(path, HEADER, body)
    json.dump(log, open(os.path.join(ROOT, "_抓取清单_真诠评注.json"), "w",
                        encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\nWROTE %s  %d bytes" % (path, os.path.getsize(path)))
    print("总计 原文%d 段 / 徐注%d 段 / 剔除今人批注%d 处" % (
        sum(x["yuanwen"] for x in log), sum(x["xuzhu"] for x in log),
        sum(x["modern_removed"] for x in log)))