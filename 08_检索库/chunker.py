# -*- coding: utf-8 -*-
"""古籍 Markdown 切分器。

三类排版分别处理：
1. 有 Markdown 标题的书（渊海子平、子平真诠评注等）——直接按标题层级。
2. 无标题、但节名独立成短行的书（三命通会、张果星宗、命理探源等）——短行启发式。
3. 正文长行内夹节名的书——只认前面两条规则，宁可少切不可乱切。

每个片段保留原始行号区间，供引用回查。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import normalize as nz
from registry import Book, all_books, book_path

TARGET_CHARS = 520
MAX_CHARS = 900
MIN_CHARS = 140
FRONT_MATTER_SCAN = 90

HEAD_MD = re.compile(r"^(#{1,6})\s*(.+?)\s*$")
VOLUME = re.compile(
    r"(?:第)?[一二三四五六七八九十百零〇]{1,4}卷[上下中]?"
    r"|卷[上下中]"
    r"|卷[一二三四五六七八九十百零〇]{1,4}"
)
BOOK_PART = re.compile(r"^([^\s，。、]{2,8})([一二三四五六七八九十]|上|中|下)$")
NOISE_HEADS = ("欽定四庫全書", "钦定四库全书", "總纂官", "总纂官", "總校官", "总校官", "四庫全書", "四库全书")
LIST_PREFIX = re.compile(r"^(\d{1,3}[、．.]|[一二三四五六七八九十]{1,3}[、．.]|[（(][一二三四五六七八九十0-9]{1,3}[）)])\s*")
GANZHI = "甲乙丙丁戊己庚辛壬癸子丑寅卯辰巳午未申酉戌亥"
ENTRY_START = re.compile(r"^[" + GANZHI[:10] + r"][" + GANZHI[10:] + r"]")
GANZHI_PAIR = re.compile(r"([" + GANZHI[:10] + r"][" + GANZHI[10:] + r"])(?:\s*[" + GANZHI[:10] + r"][" + GANZHI[10:] + r"]){3,}")
PUNCT_SENT = "。，、；：？！,.;:?!"
SKIP_TITLES = {"目录", "目錄", "總目", "总目", "全覽", "全览", "全书总目", "提要", "四库提要", "四庫提要"}
FRONT_NOISE = ("底本", "抓取", "字数", "页面", "来源", "原路径", "版本", "校勘", "标注体例", "撰", "著", "辑校")
MARKERS = {"【原文】": "原文", "【徐注】": "徐注", "【原注】": "原注", "【评注】": "评注"}


@dataclass
class Block:
    kind: str              # head | volume | marker | para | table | chart | code
    text: str
    line_start: int
    line_end: int
    level: int = 0
    title: str = ""
    segment: str = ""


@dataclass
class Chunk:
    book: Book
    chapter_path: list[str]
    volume: str
    segment: str
    kind: str
    text: str
    line_start: int
    line_end: int
    schools: list[str] = field(default_factory=list)

    def as_dict(self, idx: int) -> dict:
        text = self.text.strip()
        match = nz.match_text(text)
        return {
            "id": f"{self.book.id}#{idx:04d}",
            "book_id": self.book.id,
            "book_title": self.book.title,
            "short_title": self.book.short_title,
            "family": self.book.family,
            "dedup_key": self.book.dedup_key,
            "role": self.book.role,
            "priority": self.book.priority,
            "schools": self.schools or self.book.schools,
            "segment": self.segment,
            "volume": self.volume,
            "chapter_path": list(self.chapter_path),
            "kind": self.kind,
            "line_start": self.line_start,
            "line_end": self.line_end,
            "char_len": len(text),
            "text": text,
            "match": match,
        }


def _strip_lead(line: str) -> str:
    return line.strip().strip("\u3000").strip()


def _looks_like_heading(line: str, prev_len: int, next_len: int) -> bool:
    s = _strip_lead(line)
    if not s or len(s) > 16:
        return False
    if s.startswith(("#", ">", "|", "`", "-", "*", "【", "〈", "（", "(")):
        return False
    if any(ch in s for ch in PUNCT_SENT):
        return False
    if any(ch in s for ch in "()（）〈〉【】《》[]"):
        return False
    if s in ("时日月年", "年月日时", "日时年月", "月日时年") or "时日月年" in s or "年月日时" in s:
        return False
    if any(s.startswith(w) for w in NOISE_HEADS):
        return False
    if LIST_PREFIX.match(s) and len(s) <= 6:
        return True
    if GANZHI_PAIR.search(s):
        return False
    # 干支密度过高的行是命例表，不是节名
    gz = sum(1 for ch in s if ch in GANZHI)
    if gz and gz / max(1, len(s.replace(" ", ""))) >= 0.6:
        return False
    if re.search(r"[0-9０-９]", s):
        return False
    if any(w in s for w in FRONT_NOISE):
        return False
    # 五行专论节名（论甲木、论己土等）无条件视为标题：
    # 它们紧邻命例短行时会被下面的长度启发式漏掉，导致己土条文挂在论戊土名下
    if re.fullmatch(r"论[甲乙丙丁戊己庚辛壬癸][木火土金水]", s):
        return True
    # 节名通常明显短于上下文
    if len(s) * 2 <= max(prev_len, next_len):
        return True
    if prev_len == 0 and next_len >= len(s) * 3:
        return True
    return False


def _infer_level(title: str) -> int:
    """以干支开头的短标题是条目录，不是篇目：降一级，保留父级章名。"""
    if ENTRY_START.match(title.strip()):
        return 3
    return 2


def _is_chart_block(text: str) -> bool:
    """识别命例盘式块：天干、地支、十神、长生排成网格。"""
    plain = nz.strip_markup(text).replace(" ", "").replace("\n", "")
    stems = sum(1 for ch in plain if ch in GANZHI[:10])
    branches = sum(1 for ch in plain if ch in GANZHI[10:])
    if stems >= 3 and branches >= 3:
        return True
    return len(GANZHI_PAIR.findall(plain)) >= 1


def split_long_paragraph(text: str, limit: int = 700) -> list[str]:
    """把四库本那种一行数千字的段落，按句读切成 ≤ limit 的可检索片段。"""
    text = text.strip()
    if len(text) <= limit:
        return [text]
    out: list[str] = []
    rest = text
    while len(rest) > limit:
        window = rest[:limit + 80]
        cut = -1
        for sep in ("。", "！", "？", "；"):
            cut = window.rfind(sep, limit // 2)
            if cut > 0:
                break
        if cut <= 0:
            for sep in ("，", "、", "：", "　"):
                cut = window.rfind(sep, limit // 2)
                if cut > 0:
                    break
        if cut <= 0:
            cut = limit
        else:
            cut += 1
        out.append(rest[:cut].strip())
        rest = rest[cut:].lstrip()
    if rest:
        out.append(rest.strip())
    return [p for p in out if p]


def _next_nonblank(lines: list[str], i: int) -> int:
    j = i + 1
    while j < len(lines) and not lines[j].strip():
        j += 1
    return len(lines[j].strip()) if j < len(lines) else 0


def _prev_nonblank(lines: list[str], i: int) -> int:
    j = i - 1
    while j >= 0 and not lines[j].strip():
        j -= 1
    return len(lines[j].strip()) if j >= 0 else 0


def find_body_start(lines: list[str]) -> int:
    for i, line in enumerate(lines[:FRONT_MATTER_SCAN]):
        if line.strip() in ("---", "***", "___", "─────"):
            return i + 1
    # 没有分隔线：跳过标题、作者、来源块
    i = 0
    while i < min(len(lines), 12):
        s = lines[i].strip()
        if s.startswith("#") or s.startswith(">") or s.startswith("**") or not s:
            i += 1
            continue
        break
    return i


def parse_blocks(book: Book, lines: list[str]) -> list[Block]:
    start = find_body_start(lines)
    blocks: list[Block] = []
    buf: list[str] = []
    buf_start = 0
    buf_end = 0
    i = start

    def flush_para() -> None:
        nonlocal buf, buf_start, buf_end
        text = "\n".join(buf).strip()
        if text:
            seg = ""
            for marker, name in MARKERS.items():
                if text.startswith(marker):
                    # 标记本身保留在正文里：行号回查要与原行一致
                    seg = name
                    break
            blocks.append(Block("para", text, buf_start, buf_end, segment=seg))
        buf = []

    while i < len(lines):
        raw = lines[i]
        s = raw.strip()

        if not s:
            flush_para()
            i += 1
            continue

        if s in ("---", "***", "___", "─────"):
            flush_para()
            i += 1
            continue

        m = HEAD_MD.match(s)
        if m:
            flush_para()
            title = m.group(2).strip()
            level = len(m.group(1))
            blocks.append(Block("head", title, i + 1, i + 1, level=level, title=title))
            i += 1
            continue

        if s.startswith("```"):
            flush_para()
            j = i + 1
            body: list[str] = []
            while j < len(lines) and not lines[j].strip().startswith("```"):
                body.append(lines[j])
                j += 1
            text = "\n".join(body).strip()
            if text:
                kinds = "chart" if _is_chart_block(text) else "code"
                blocks.append(Block(kinds, text, i + 1, min(j + 1, len(lines))))
            i = j + 1
            continue

        if s.startswith("|"):
            flush_para()
            j = i
            rows: list[str] = []
            while j < len(lines) and lines[j].strip().startswith("|"):
                rows.append(lines[j].strip())
                j += 1
            text = "\n".join(rows)
            # 纯分隔行没有内容价值
            blocks.append(Block("table", text, i + 1, j))
            i = j
            continue

        seg = MARKERS.get(s)
        if seg:
            flush_para()
            blocks.append(Block("marker", seg, i + 1, i + 1, segment=seg))
            i += 1
            continue

        vm = VOLUME.search(s)
        if vm and vm.start() <= 8 and len(s) <= 30:
            flush_para()
            vol = vm.group(0)
            rest = s[vm.end():].strip(" 　、，．.")
            blocks.append(Block("volume", rest or vol, i + 1, i + 1, level=1, title=vol))
            i += 1
            continue

        if _looks_like_heading(raw, _prev_nonblank(lines, i), _next_nonblank(lines, i)):
            flush_para()
            blocks.append(Block("head", _strip_lead(raw), i + 1, i + 1, level=0, title=_strip_lead(raw)))
            i += 1
            continue

        if not buf:
            buf_start = i + 1
        buf.append(raw.rstrip())
        buf_end = i + 1
        i += 1

    flush_para()
    return blocks


def chunk_book(book: Book) -> list[Chunk]:
    text = book_path(book).read_text(encoding="utf-8")
    lines = text.splitlines()
    blocks = parse_blocks(book, lines)

    chunks: list[Chunk] = []
    path_stack: list[tuple[int, str]] = []   # (level, title)
    volume = ""
    segment = "正文"
    skip_toc = False

    buf_text: list[str] = []
    buf_lines_start = 0
    buf_end = 0
    buf_kind = "text"
    buf_segment = segment

    def current_chapter() -> list[str]:
        return [t for _, t in path_stack if t]

    def flush(kind: str | None = None, seg: str | None = None) -> None:
        nonlocal buf_text, buf_lines_start, buf_end, buf_kind
        text_join = "\n".join(buf_text).strip()
        if not text_join:
            buf_text = []
            return
        # 目录段落不进索引正文
        if skip_toc:
            buf_text = []
            return
        chunk = Chunk(
            book=book,
            chapter_path=current_chapter(),
            volume=volume,
            segment=seg or buf_segment,
            kind=kind or buf_kind,
            text=text_join,
            line_start=buf_lines_start,
            line_end=buf_end,
        )
        if seg and book.segment_schools.get(seg):
            chunk.schools = list(book.segment_schools[seg])
        chunks.append(chunk)
        buf_text = []
        buf_kind = "text"

    for b in blocks:
        if b.kind == "head":
            flush()
            title = b.title.strip()
            if title in SKIP_TITLES:
                skip_toc = True
                path_stack = [(lvl, t) for lvl, t in path_stack if lvl < 1]
                continue
            skip_toc = False
            level = b.level or _infer_level(title)
            if level == 1:
                # 一级标题通常是书名，不进章节路径
                continue
            while path_stack and path_stack[-1][0] >= level:
                path_stack.pop()
            path_stack.append((level, title))
            continue

        if b.kind == "volume":
            flush()
            volume = b.title
            skip_toc = False
            path_stack = [(1, b.title)]
            if b.text and b.text != b.title:
                path_stack.append((2, b.text))
            continue

        if b.kind == "marker":
            flush()
            segment = b.segment
            continue

        if b.kind in ("table",):
            flush()
            chunks.append(Chunk(book, current_chapter(), volume, "表格", "table", b.text, b.line_start, b.line_end))
            continue

        if b.kind in ("chart", "code"):
            flush()
            kind = "chart" if b.kind == "chart" else "code"
            chunks.append(Chunk(book, current_chapter(), volume, "表格" if kind == "chart" else "附录",
                                kind, b.text, b.line_start, b.line_end))
            continue

        # 普通段落（超长段落按句读拆开，避免四库本一行数千字）
        for piece in split_long_paragraph(b.text):
            if buf_text and (len("\n".join(buf_text)) + len(piece) > MAX_CHARS):
                flush()
            if not buf_text:
                buf_lines_start = b.line_start
                buf_kind = "text"
                buf_segment = b.segment or segment
                if b.segment:
                    segment = b.segment
            buf_text.append(piece)
            buf_end = b.line_end
            if len("\n".join(buf_text)) >= TARGET_CHARS:
                flush()

    flush()
    chunks = merge_small(chunks)
    return trim_front_matter(chunks)


def trim_front_matter(chunks: list[Chunk]) -> list[Chunk]:
    """去掉底本说明、分隔线、纯符号等无检索价值的开头碎片。"""
    chunks = [c for c in chunks if len(nz.match_text(c.text)) >= 12]
    if any(c.volume or c.chapter_path for c in chunks):
        while chunks and not (chunks[0].volume or chunks[0].chapter_path):
            chunks.pop(0)
    return chunks


def merge_small(chunks: list[Chunk]) -> list[Chunk]:
    """把过短的相邻片段并回上一段，避免碎片化；跨段/跨卷不并。"""
    out: list[Chunk] = []
    for c in chunks:
        if (
            out
            and c.kind == "text"
            and out[-1].kind == "text"
            and out[-1].segment == c.segment
            and out[-1].volume == c.volume
            and out[-1].chapter_path == c.chapter_path
            and len(c.text.strip()) < MIN_CHARS
            and len(out[-1].text) + len(c.text) <= MAX_CHARS
        ):
            out[-1].text = out[-1].text + "\n" + c.text
            out[-1].line_end = c.line_end
            continue
        out.append(c)
    return out


def chunk_all() -> list[dict]:
    rows: list[dict] = []
    for book in all_books():
        chunks = chunk_book(book)
        for i, c in enumerate(chunks, 1):
            rows.append(c.as_dict(i))
    return rows


if __name__ == "__main__":
    import sys

    rows = chunk_all()
    print(f"总片段 {len(rows)}，总字符 {sum(r['char_len'] for r in rows)}")
    by_book: dict[str, list[dict]] = {}
    for r in rows:
        by_book.setdefault(r["book_id"], []).append(r)
    for book in all_books():
        rs = by_book.get(book.id, [])
        if not rs:
            print(f"⚠ {book.short_title} 未产出片段")
            continue
        kinds = {}
        for r in rs:
            kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
        avg = sum(r["char_len"] for r in rs) // max(1, len(rs))
        print(f"{book.short_title:18s} 片段{len(rs):4d} 平均{avg:4d}字 {kinds} 首个章节: {rs[0]['chapter_path'][:2]}")
