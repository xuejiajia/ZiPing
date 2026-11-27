# -*- coding: utf-8 -*-
"""补抓遗漏书目：维基文库四种（滴天髓辑要/星学大成/演禽通纂/张果星宗）+ 乾元秘旨（殆知阁镜像）。
只取公有领域古籍原文；命理约言通行本属韦千里选辑系统，不取。"""
import json, urllib.request, urllib.parse, time, os, re
from html.parser import HTMLParser

ROOT = r"D:\Google同步云盘\钰的云端硬盘\子平术(四柱推命)"
API = "https://zh.wikisource.org/w/api.php"
UA = {"User-Agent": "ZipingArchive/1.0 (personal offline study of public-domain classics)"}

class Extract(HTMLParser):
    SKIP = {"script", "style", "sup"}
    BLOCK = {"p", "br", "div", "li", "dd", "dt", "h1", "h2", "h3", "h4", "h5", "tr", "td", "th"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip, self._bad = [], 0, None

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
            self.out.append("\n\n" + "#" * (int(tag[1]) - 1) + " ")
        elif tag in self.BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if self._bad == tag:
            self.skip -= 1; self._bad = None; return
        if tag in self.SKIP and self.skip:
            self.skip -= 1; return
        if self.skip:
            return
        if tag in self.BLOCK:
            self.out.append("\n")

    def handle_data(self, d):
        if not self.skip:
            self.out.append(d)

def to_text(html):
    p = Extract(); p.feed(html)
    t = "".join(p.out).replace("\u00a0", " ").replace("\u3000", " ")
    t = re.sub(r"[ \t]+", " ", t)
    t = "\n".join(line.strip() for line in t.split("\n"))
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()

def api(**kw):
    kw.setdefault("format", "json")
    url = API + "?" + urllib.parse.urlencode(kw)
    for attempt in range(6):
        try:
            req = urllib.request.Request(url, headers=UA)
            return json.load(urllib.request.urlopen(req, timeout=90))
        except Exception as e:
            wait = 5 * (attempt + 1)
            print("    retry %d (%s)" % (attempt, e), flush=True)
            time.sleep(wait)
    return None

def strip_license(t):
    """仅删除维基文库版权模板句，不动正文。"""
    t = re.sub(r"此[^。\n]{0,60}在全世界都属于公有领域[^。\n]*。?", "", t)
    t = t.replace("Public domainPublic domainfalsefalse", "")
    t = re.sub(r"维基文库，自由的图书馆", "", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()

def fetch_ws(title):
    d = api(action="parse", page=title, prop="text", disableeditsection="1", redirects="1")
    if not d or "parse" not in d:
        return None
    return strip_license(to_text(d["parse"]["text"]["*"]))

def cjk(t):
    return len(re.findall(r"[\u3400-\u9fff]", t))

def save(folder, name, author, source_line, note, body):
    outdir = os.path.join(ROOT, folder)
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, name + ".md")
    hdr = "# %s\n\n%s\n\n> %s\n> 抓取日期：%s　字数：约 %d\n\n**底本说明**：%s\n\n---\n\n" % (
        name, author, source_line, time.strftime("%Y-%m-%d"), cjk(body), note)
    with open(path, "w", encoding="utf-8") as f:
        f.write(hdr + body + "\n")
    print("    saved %s (%d bytes, %d cjk)" % (path, os.path.getsize(path), cjk(body)), flush=True)
    return path

def get_gushu(url):
    for attempt in range(6):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            return urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
        except Exception as e:
            print("    gushu retry %d (%s)" % (attempt, e), flush=True)
            time.sleep(4 * (attempt + 1))
    return None

def do_wikisource():
    books = []

    # 1) 滴天髓辑要：42 子页
    d = api(action="query", list="allpages", apprefix="滴天髓/", aplimit="100")
    pages = [p["title"] for p in d["query"]["allpages"]]
    pages.sort(key=lambda x: int(re.search(r"/(\d+)$", x).group(1)) if re.search(r"/(\d+)$", x) else 0)
    books.append(dict(folder="01_核心经典", name="滴天髓辑要（陈之遴辑本）",
        author="题宋·京图撰，明·刘基注，清·陈之遴（素庵）辑",
        note="陈素庵辑注本，四十二论，维基文库页面题为《滴天髓》。存旧注系统，与已收任铁樵《滴天髓阐微》注本不同，两本可互校。",
        pages=pages))

    # 2) 星学大成：先试全览，短则逐卷
    books.append(dict(folder="05_星命旁支", name="星学大成（四库全书本）",
        author="明·万民英", note="四库全书术数类命书相书之属，三十卷。以五星为主、兼收三命，为星命学汇编；与四柱子平相邻而互补。",
        pages=["星學大成 (四庫全書本)/全覽"], fallback=["星學大成 (四庫全書本)/卷%02d" % i for i in range(1, 31)], minchars=120000))

    # 3) 演禽通纂
    books.append(dict(folder="05_星命旁支", name="演禽通纂（四库全书本）",
        author="不著撰人（四库提要考其源出西域，明人所传）",
        note="演禽禄命书，四库全书命书相书之属。以二十八宿禽星推禄命，与三命之学相为表里；提要考《都利聿斯经》《秤星经》源流。",
        pages=["演禽通纂 (四庫全書本)/全覽"], fallback=["演禽通纂 (四庫全書本)/卷上", "演禽通纂 (四庫全書本)/卷下"], minchars=8000))

    # 4) 张果星宗：单页
    books.append(dict(folder="05_星命旁支", name="张果星宗",
        author="明人辑，托名唐·张果", note="七政四余星命体系汇编，与《星学大成》同为星命旁支要籍。维基文库全文（约五十八万字节）。",
        pages=["張果星宗"], fallback=None, minchars=50000))

    for b in books:
        outdir = os.path.join(ROOT, b["folder"])
        path = os.path.join(outdir, b["name"] + ".md")
        if os.path.exists(path) and os.path.getsize(path) > 2000:
            print("== %s SKIP (exists)" % b["name"], flush=True)
            continue
        print("== %s (%d pages)" % (b["name"], len(b["pages"])), flush=True)
        chunks, fail = [], []
        for pg in b["pages"]:
            txt = fetch_ws(pg)
            time.sleep(3)
            if txt and len(txt) > 30:
                chunks.append((pg, txt))
            else:
                fail.append(pg)
                print("    FAILED: %s" % pg, flush=True)
        body = "\n\n---\n\n".join(
            ("<!-- source: %s -->\n\n%s" % (pg, t) if len(chunks) > 1 else t) for pg, t in chunks)
        if b.get("fallback") and cjk(body) < b["minchars"]:
            print("    全览过短(%d)，改逐卷抓取" % cjk(body), flush=True)
            chunks, fail = [], []
            for pg in b["fallback"]:
                txt = fetch_ws(pg)
                time.sleep(3)
                if txt and len(txt) > 30:
                    chunks.append((pg, txt))
                else:
                    fail.append(pg)
                    print("    FAILED: %s" % pg, flush=True)
            body = "\n\n---\n\n".join("<!-- source: %s -->\n\n%s" % (pg, t) for pg, t in chunks)
        if not chunks:
            print("    !! nothing", flush=True)
            continue
        src = "底本来源：维基文库 zh.wikisource.org（公有领域古籍原文）\n> 页面：%d/%d，失败：%s" % (
            len(chunks), len(chunks) + len(fail), "、".join(fail) if fail else "无")
        save(b["folder"], b["name"], b["author"], src, b["note"], body)

def do_gushu():
    path = os.path.join(ROOT, "05_星命旁支", "乾元秘旨.md")
    if os.path.exists(path) and os.path.getsize(path) > 2000:
        print("== 乾元秘旨 SKIP (exists)", flush=True); return
    print("== 乾元秘旨 (gushu mirror)", flush=True)
    url = "https://gushu.net.cn/guji/%E6%98%93%E8%97%8F/%E6%9C%AF%E6%95%B0/%E4%B9%BE%E5%85%83%E7%A7%98%E6%97%A8.html"
    h = get_gushu(url)
    if not h:
        print("    !! fetch failed"); return
    t = re.sub(r"<script[\s\S]*?</script>", "", h)
    t = re.sub(r"<style[\s\S]*?</style>", "", t)
    t = re.sub(r"<[^>]+>", "\n", t)
    t = t.replace("\u00a0", " ").replace("\u3000", " ")
    t = re.sub(r"[ \t]+", " ", t)
    lines = [ln.strip() for ln in t.split("\n")]
    lines = [ln for ln in lines if ln]
    text = "\n".join(lines)
    i1 = text.find("《楚词》言")
    i2 = text.find("下一页", i1)
    body = text[i1:i2].strip() if i1 >= 0 else ""
    body = re.sub(r"\n{3,}", "\n\n", body)
    body = "[七政四余]乾元秘旨——舒继英\n\n" + body
    save("05_星命旁支", "乾元秘旨", "清·舒继英",
         "底本来源：殆知阁古代文献语料库镜像 gushu.net.cn（公有领域古籍）\n> 原路径：易藏/术数/乾元秘旨.txt",
         "七政四余星命书，一卷。参中西历法论星命吉凶，与四柱子平为不同体系而互补；镜像文本含少量 OCR 讹字，引用需校。", body)

if __name__ == "__main__":
    print("START", time.strftime("%H:%M:%S"), flush=True)
    do_wikisource()
    do_gushu()
    print("DONE", time.strftime("%H:%M:%S"), flush=True)
