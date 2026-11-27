import json, urllib.request, urllib.parse, time, os, re, sys
from html.parser import HTMLParser

API = "https://zh.wikisource.org/w/api.php"
ROOT = os.path.dirname(os.path.abspath(__file__))
UA = {"User-Agent": "ZipingArchive/1.0 (personal offline study of public-domain classics)"}

BOOKS = [
    ("01_核心经典", "渊海子平", "明·杨淙增补（托名宋·徐子平）", ["淵海子平"]),
    ("01_核心经典", "三命通会（四库全书本·十二卷全）", "明·万民英", ["三命通會 (四庫全書本)/全覽"]),
    # 滴天髓改用古文岛《滴天髓阐微》六十四章全本，见 _fetch_guwendao.py
    ("02_源头古法", "李虚中命书（四库全书本）", "托名唐·李虚中", ["李虛中命書 (四庫全書本)/全覽"]),
    ("02_源头古法", "珞琭子三命消息赋注（四库全书本）", "宋·徐子平、释昙莹等注", ["珞琭子三命消息賦註 (四庫全書本)/全覽"]),
    ("02_源头古法", "珞琭子三命消息赋注（另本）", "古法禄命赋注", ["珞琭子三命消息賦注"]),
    ("02_源头古法", "五行精纪", "宋·廖中", ["五行精紀"]),
    ("02_源头古法", "玉照定真经（四库全书本）", "托名晋·郭璞撰，张颙注", ["玉照定真經 (四庫全書本)"]),
    ("02_源头古法", "三命指迷赋（四库全书本）", "宋·岳珂补注", ["三命指迷賦 (四庫全書本)/全覽"]),
    ("03_明清要籍", "神峰通考", "明·张楠（张神峰）", ["神峰通考"]),
]


def api(**kw):
    kw.setdefault("format", "json")
    url = API + "?" + urllib.parse.urlencode(kw)
    for attempt in range(7):
        try:
            req = urllib.request.Request(url, headers=UA)
            return json.load(urllib.request.urlopen(req, timeout=60))
        except Exception as e:
            wait = 6 * (attempt + 1)
            print("    retry %d (%s) sleep %ds" % (attempt, e, wait), flush=True)
            time.sleep(wait)
    return None


class Extract(HTMLParser):
    SKIP = {"script", "style", "sup", "table"}
    BLOCK = {"p", "br", "div", "li", "dd", "dt", "h1", "h2", "h3", "h4", "h5", "tr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []
        self.skip = 0
        self.heading = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        if self.skip:
            return
        a = dict(attrs)
        cls = a.get("class", "")
        if "mw-editsection" in cls or "noprint" in cls or "ws-noexport" in cls:
            self.skip += 1
            self._bad = tag
        if tag in ("h2", "h3", "h4"):
            self.heading = int(tag[1])
            self.out.append("\n\n" + "#" * (self.heading - 1) + " ")
        elif tag in self.BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if getattr(self, "_bad", None) == tag:
            self.skip -= 1
            self._bad = None
            return
        if tag in self.SKIP and self.skip:
            self.skip -= 1
            return
        if self.skip:
            return
        if tag in ("h2", "h3", "h4"):
            self.heading = 0
            self.out.append("\n")
        elif tag in self.BLOCK:
            self.out.append("\n")

    def handle_data(self, d):
        if not self.skip:
            self.out.append(d)


def to_text(html):
    p = Extract()
    p.feed(html)
    t = "".join(p.out)
    t = t.replace("\u00a0", " ").replace("\u3000", " ")
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    t = "\n".join(line.strip() for line in t.split("\n"))
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def fetch_page(title):
    d = api(action="parse", page=title, prop="text", disableeditsection="1", redirects="1")
    if not d or "parse" not in d:
        return None
    return to_text(d["parse"]["text"]["*"])


def main():
    manifest = []
    for folder, name, author, pages in BOOKS:
        outdir = os.path.join(ROOT, folder)
        os.makedirs(outdir, exist_ok=True)
        path = os.path.join(outdir, name + ".md")
        if os.path.exists(path) and os.path.getsize(path) > 2000:
            print("== %s  SKIP (already downloaded)" % name, flush=True)
            manifest.append((folder, name, author, os.path.getsize(path), pages, []))
            continue
        print("== %s (%d page(s))" % (name, len(pages)), flush=True)
        chunks, ok, fail = [], [], []
        for pg in pages:
            txt = fetch_page(pg)
            time.sleep(4)
            if txt and len(txt) > 30:
                chunks.append((pg, txt))
                ok.append(pg)
            else:
                fail.append(pg)
                print("    FAILED: %s" % pg, flush=True)
        if not chunks:
            print("    !! nothing retrieved", flush=True)
            manifest.append((folder, name, author, 0, pages, fail))
            continue
        header = "# %s\n\n%s\n\n> 底本来源：维基文库 zh.wikisource.org（公有领域古籍原文）\n" % (name, author)
        header += "> 抓取日期：%s　页面数：%d/%d\n\n---\n\n" % (
            time.strftime("%Y-%m-%d"), len(ok), len(pages))
        body = []
        for pg, txt in chunks:
            if len(pages) > 1:
                body.append("<!-- source: %s -->\n\n%s" % (pg, txt))
            else:
                body.append(txt)
        with open(path, "w", encoding="utf-8") as f:
            f.write(header + "\n\n---\n\n".join(body) + "\n")
        size = os.path.getsize(path)
        print("    saved %s  (%d bytes)" % (path, size), flush=True)
        manifest.append((folder, name, author, size, ok, fail))

    with open(os.path.join(ROOT, "_抓取清单.json"), "w", encoding="utf-8") as f:
        json.dump([{"folder": a, "name": b, "author": c, "bytes": d, "ok": e, "failed": f}
                   for a, b, c, d, e, f in manifest], f, ensure_ascii=False, indent=2)
    print("\nDONE. total bytes:", sum(m[3] for m in manifest), flush=True)


if __name__ == "__main__":
    main()