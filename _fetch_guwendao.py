import urllib.request, re, os, time, sys
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.abspath(__file__))
BASE = "https://m.guwendao.net"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}

BOOKS = [
    ("01_核心经典", "穷通宝鉴（栏江网·六卷）", "清·余春台编", "/guwen/book_112f16f9deeb.aspx"),
    ("01_核心经典", "滴天髓阐微（任铁樵注全本）", "托名宋·京图撰，明·刘基注，清·任铁樵阐微", "/guwen/book_74c064ea85bf.aspx"),
]


def get(path):
    url = path if path.startswith("http") else BASE + path
    for i in range(5):
        try:
            req = urllib.request.Request(url, headers=UA)
            return urllib.request.urlopen(req, timeout=50).read().decode("utf-8", "replace")
        except Exception as e:
            print("    retry %d %s" % (i, e), flush=True)
            time.sleep(4 * (i + 1))
    return ""


class P(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.on = False
        self.depth = 0
        self.buf = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "div" and "contson" in a.get("class", ""):
            self.on = True
            self.depth = 1
            return
        if self.on:
            if tag == "div":
                self.depth += 1
            if tag in ("p", "br"):
                self.buf.append("\n")

    def handle_endtag(self, tag):
        if self.on and tag == "div":
            self.depth -= 1
            if self.depth == 0:
                self.on = False
        if self.on and tag == "p":
            self.buf.append("\n")

    def handle_data(self, d):
        if self.on:
            self.buf.append(d)


def body(html):
    p = P()
    p.feed(html)
    t = "".join(p.buf).replace("\u3000", " ").replace("\u00a0", " ")
    t = "\n".join(x.strip() for x in t.split("\n"))
    return re.sub(r"\n{3,}", "\n\n", t).strip()


def title_of(html):
    m = re.search(r"<title>(.*?)</title>", html, re.S)
    if not m:
        return ""
    return m.group(1).split("_")[0].strip()


def main():
    for folder, name, author, index in BOOKS:
        print("== %s" % name, flush=True)
        h = get(index)
        vols = []
        seen = set()
        for m in re.finditer(r'href="(/guwen/bookv_[^"]+)"[^>]*>\s*([^<]{1,40})', h):
            u, t = m.group(1), m.group(2).strip()
            if u not in seen:
                seen.add(u)
                vols.append((u, t))
        print("    %d chapters" % len(vols), flush=True)
        if not vols:
            print("    !! no chapters found", flush=True)
            continue
        parts = []
        for u, t in vols:
            vh = get(u)
            txt = body(vh)
            real = title_of(vh) or t
            if txt:
                parts.append("## %s\n\n%s" % (real, txt))
                print("    ok %-28s %d chars" % (real, len(txt)), flush=True)
            else:
                print("    EMPTY %s" % real, flush=True)
            time.sleep(1.8)
        outdir = os.path.join(ROOT, folder)
        os.makedirs(outdir, exist_ok=True)
        path = os.path.join(outdir, name + ".md")
        head = ("# %s\n\n%s\n\n> 底本来源：古文岛 guwendao.net（原古诗文网，公有领域古籍原文）\n"
                "> 抓取日期：%s　章节数：%d/%d\n\n---\n\n"
                % (name, author, time.strftime("%Y-%m-%d"), len(parts), len(vols)))
        with open(path, "w", encoding="utf-8") as f:
            f.write(head + "\n\n---\n\n".join(parts) + "\n")
        print("    saved %s (%d bytes)" % (path, os.path.getsize(path)), flush=True)


if __name__ == "__main__":
    main()