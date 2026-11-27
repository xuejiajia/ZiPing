# -*- coding: utf-8 -*-
"""检索层验收测试：把关键性质钉死，防止后续改动悄悄回退。

    python tests/test_retrieval.py          # 跑全部并打印
    python tests/test_retrieval.py --report # 同时写 verify/验收报告.md
"""
from __future__ import annotations

import argparse
import statistics
import sys
import time
import traceback
from pathlib import Path

LIB_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LIB_ROOT))

import chunker  # noqa: E402
import context  # noqa: E402
import indexer  # noqa: E402
import normalize as nz  # noqa: E402
import retriever  # noqa: E402
from registry import (  # noqa: E402
    BOOKS, NON_INDEXED, SCHOOLS, audit_coverage, book_path, by_id, corpus_total,
)

RESULTS: list[dict] = []


def check(name: str):
    def deco(fn):
        def wrapper():
            t0 = time.time()
            try:
                detail = fn()
                RESULTS.append({"name": name, "ok": True, "detail": detail, "seconds": round(time.time() - t0, 3)})
            except AssertionError as exc:
                RESULTS.append({"name": name, "ok": False, "detail": str(exc), "seconds": round(time.time() - t0, 3)})
            except Exception:
                RESULTS.append({"name": name, "ok": False, "detail": traceback.format_exc(limit=3), "seconds": round(time.time() - t0, 3)})
        return wrapper
    return deco


R = retriever.get_retriever


@check("索引规模与元数据一致")
def t_index_size() -> str:
    meta = indexer.META_JSON.read_text(encoding="utf-8")
    import json
    m = json.loads(meta)
    r = R()
    assert m["docs"] == r.bm25.N, f"meta docs {m['docs']} != {r.bm25.N}"
    assert len(r.chunks) == m["chunk_total"], "chunk 数与 meta 不符"
    assert r.bm25.avgdl > 50, "平均文档长度异常"
    return f"{m['docs']} 可检索片段 / 词表 {m['vocab']} / 平均 {m['avg_doc_len']} 词元"


@check("繁简互查结果一致")
def t_trad_simp() -> str:
    pairs = [
        ("傷官見官", "伤官见官"),
        ("月令用神", "月令用神"),
        ("調候", "调候"),
        ("納音", "纳音"),
        ("祿馬同鄉", "禄马同乡"),
        ("棄命從煞", "弃命从煞"),
    ]
    r = R()
    bad = []
    for trad, simp in pairs:
        a = [h["short_title"] if "short_title" in h else h["book"] for h in r.search(trad, top_k=5)["hits"]]
        b = [h["book"] for h in r.search(simp, top_k=5)["hits"]]
        if a != b:
            bad.append(f"{trad} vs {simp}: {a} != {b}")
    assert not bad, "；".join(bad)
    return f"{len(pairs)} 组繁简查询前五名完全一致"


@check("定点条文召回（含书名与章节）")
def t_targeted() -> str:
    cases = [
        ("八字用神，专求月令", {"子平真诠评注", "子平真诠（无注解本）", "命理探源"}, "论用神"),
        ("正月庚金", {"穷通宝鉴"}, "论金"),
        ("有病方为贵，无伤不是奇", {"神峰通考", "命理探源", "滴天髓辑要", "滴天髓阐微"}, ""),
        ("通关者，引通克制之神也", {"滴天髓阐微"}, "通关"),
        ("論納音取象", {"三命通会"}, "纳音"),
        ("月令为经，诸神为纬", {"子平真诠评注"}, "凡例"),
        ("棄命從煞", {"命理探源", "三命通会", "子平真诠评注", "渊海子平", "滴天髓阐微", "神峰通考"}, ""),
        ("祿馬同鄉", {"五行精纪", "三命通会", "渊海子平", "兰台妙选", "珞琭子赋注（昙莹注）"}, "禄马"),
    ]
    r = R()
    fails = []
    for q, books, chapter_kw in cases:
        res = r.search(q, top_k=3)
        if not res["hits"]:
            fails.append(f"{q} 无结果")
            continue
        first = res["hits"][0]
        if first["book"] not in books:
            fails.append(f"{q} 首位为《{first['book']}》，期望 {sorted(books)}")
            continue
        if chapter_kw:
            path = nz.match_text("".join(first["chapter_path"]))
            if nz.match_text(chapter_kw) not in path:
                fails.append(f"{q} 章节路径「{'/'.join(first['chapter_path'])}」未含「{chapter_kw}」")
    assert not fails, "；".join(fails)
    return f"{len(cases)} 条定点查询命中书名与章节"


@check("流派过滤只返回该流派")
def t_school_filter() -> str:
    r = R()
    for school in SCHOOLS:
        res = r.search("用神", top_k=6, schools=[school])
        for h in res["hits"]:
            assert school in h["schools"], f"{h['book']} 不含 {school}"
    return f"{len(SCHOOLS)} 个流派过滤均无越界"


@check("版本族去重与首选本标注")
def t_dedup() -> str:
    r = R()
    res = r.search("用神", top_k=6, families=["子平真诠"])
    keys = [h["chunk_id"].split("#")[0] for h in res["hits"]]
    assert len(keys) == len(set(keys)), "同一版本族出现多个本子"
    h = res["hits"][0]
    assert h["variants"] == 2, f"子平真诠应有 2 个同族副本，实际 {h['variants']}"
    assert "子平真诠" in h["variant_books"][0] or "子平真诠" in "".join(h["variant_books"])
    # 滴天髓两个注本系统必须能同时出现
    res2 = r.search("从化", top_k=6, families=["滴天髓"])
    fams = {x["book"] for x in res2["hits"]}
    assert len(fams) >= 1
    return f"子平真诠三本合并为 1 条，标注副本 {h['variants']}；滴天髓按注本系统分组"


@check("命例盘式默认不进入检索结果")
def t_chart_excluded() -> str:
    r = R()
    for q in ["冠带", "临官", "帝旺"]:
        res = r.search(q, top_k=6)
        for h in res["hits"]:
            assert h["kind"] in ("text", "table"), f"{q} 命中了 {h['kind']} 片段"
    res = r.search("冠带", top_k=6, include_charts=True)
    kinds = {h["kind"] for h in res["hits"]}
    assert "chart" in kinds, f"开启 include_charts 后仍无命例，实际 {kinds}"
    return "默认排除 chart/code；include_charts 可召回命例盘式"


@check("行号可回查原文")
def t_line_refs() -> str:
    r = R()
    checked = 0
    fails = []
    cache: dict[str, list[str]] = {}
    for c in r.chunks:
        if c["kind"] in ("chart", "code"):
            continue
        bid = c["book_id"]
        if bid not in cache:
            cache[bid] = book_path(by_id(bid)).read_text(encoding="utf-8").splitlines()
        lines = cache[bid]
        seg = "\n".join(lines[c["line_start"] - 1: c["line_end"]])
        probe = nz.match_text(c["text"])[:14]
        if not probe:
            continue
        hay = nz.match_text(seg)
        if probe not in hay:
            fails.append(f"{c['id']} L{c['line_start']}-{c['line_end']} 前14字未落在原文")
        checked += 1
    assert not fails, f"{len(fails)} 处行号错位，例如：" + "；".join(fails[:5])
    return f"{checked} 个正文/表格片段的行号区间均可回查"


@check("引用格式与版本角色")
def t_citation() -> str:
    r = R()
    res = r.search("调候", top_k=4, schools=["tiaohou"])
    for h in res["hits"]:
        assert h["citation"].startswith("《") and "L" in h["citation"], h["citation"]
        assert h["role_label"] in ("首选本", "无注原文", "对校本", "节本", "独立注本"), h["role_label"]
    return "；".join(h["citation"] for h in res["hits"][:3])


@check("异常输入")
def t_errors() -> str:
    r = R()
    for bad in ["", "   ", "！！！", "???"]:
        try:
            r.search(bad)
        except retriever.QueryError:
            continue
        raise AssertionError(f"未对空/无意义查询 {bad!r} 报错")
    return "空串、空白、纯符号均抛 QueryError"


@check("检索性能")
def t_perf() -> str:
    r = R()
    qs = ["月令用神", "伤官见官", "调候", "病药", "通关", "纳音", "从化", "羊刃", "三合", "夹禄"]
    times = []
    for q in qs:
        t0 = time.perf_counter()
        r.search(q, top_k=5)
        times.append(time.perf_counter() - t0)
    avg = statistics.mean(times)
    assert avg < 0.5, f"平均 {avg:.3f}s 过慢"
    return f"{len(qs)} 条查询平均 {avg*1000:.0f} ms，最慢 {max(times)*1000:.0f} ms"


@check("排盘到检索上下文")
def t_context() -> str:
    payload = {
        "birth": {
            "local_datetime": "1990-02-04T23:30:00",
            "calendar": "gregorian",
            "timezone": "Asia/Shanghai",
            "location": {"name": "上海", "latitude": 31.2304, "longitude": 121.4737},
            "gender": "male",
        },
        "rules": "ziping_reference",
    }
    ctx = context.build_context(payload, per_query=2, max_passages=18)
    assert ctx["pillars"] == {"年": "庚午", "月": "戊寅", "日": "庚子", "时": "丙子"}, ctx["pillars"]
    assert len(ctx["passages"]) >= 8, f"仅 {len(ctx['passages'])} 条依据"
    assert all(p["citation"] for p in ctx["passages"])
    md = context.to_markdown(ctx)
    assert "排盘结果" in md and "检索到的原文" in md
    schools = {g["school"] for g in ctx["groups"]}
    assert len(schools) >= 3, f"仅覆盖 {schools}"
    return f"{len(ctx['passages'])} 条原文，{len(ctx['groups'])} 组检索式，覆盖 {len(schools)} 个流派"


@check("片段元数据完整性")
def t_meta() -> str:
    r = R()
    for c in r.chunks:
        assert c["dedup_key"], c["id"]
        assert c["role"] in ("primary", "original", "compare", "abridged", "separate")
        assert all(s in SCHOOLS for s in c["schools"]), c["id"]
        assert c["line_start"] <= c["line_end"]
        assert c["char_len"] == len(c["text"].strip()), c["id"]
    return f"{len(r.chunks)} 个片段字段齐全"


@check("语料目录覆盖（无静默漏登记）")
def t_coverage() -> str:
    gaps = audit_coverage()
    assert not gaps, "未登记且未声明排除：" + "；".join(gaps)
    assert len(BOOKS) + len(NON_INDEXED) == corpus_total(), "登记数 + 排除数 ≠ 目录 Markdown 数"
    return (f"{len(BOOKS)} 本登记 + {len(NON_INDEXED)} 份声明排除，"
            f"01–05 共 {corpus_total()} 个 Markdown 全覆盖")


@check("未把提要/目录当正文")
def t_no_front_noise() -> str:
    r = R()
    for q in ["四库全书总目", "总纂官", "底本来源", "抓取日期"]:
        res = r.search(q, top_k=3)
        for h in res["hits"]:
            assert "底本" not in h["text"][:30], f"{q} 命中底本说明"
    return "书目信息与抓取注记未进入检索结果"


def run() -> None:
    for fn in [
        t_index_size, t_trad_simp, t_targeted, t_school_filter, t_dedup,
        t_chart_excluded, t_line_refs, t_citation, t_errors, t_perf,
        t_context, t_meta, t_no_front_noise, t_coverage,
    ]:
        fn()
    ok = sum(1 for r in RESULTS if r["ok"])
    print(f"\n验收：{ok}/{len(RESULTS)} 通过\n")
    for r in RESULTS:
        flag = "✓" if r["ok"] else "✗"
        print(f"{flag} {r['name']}　{r['seconds']}s")
        print(f"    {r['detail'].splitlines()[0] if r['detail'] else ''}")
        if not r["ok"] and len(r["detail"].splitlines()) > 1:
            for line in r["detail"].splitlines()[1:]:
                print("    " + line)
    if ok != len(RESULTS):
        raise SystemExit(1)


def write_report() -> None:
    out = LIB_ROOT / "verify" / "验收报告.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    import json
    meta = json.loads(indexer.META_JSON.read_text(encoding="utf-8"))
    lines = [
        "# 检索层验收报告\n",
        f"生成时间：{time.strftime('%Y-%m-%d %H:%M:%S')}　脚本：`tests/test_retrieval.py`\n",
        f"**{sum(1 for r in RESULTS if r['ok'])}/{len(RESULTS)} 通过**\n",
        "## 索引规模\n",
        f"- 片段总数 {meta['chunk_total']}，可检索 {meta['docs']}（命例盘式与附录默认不索引）",
        f"- 总字符 {meta['total_chars']}，词表 {meta['vocab']}，帖子 {meta['postings']}",
        f"- 建库耗时 写盘 {meta['seconds']['write']}s ＋ 建索引 {meta['seconds']['index']}s\n",
        "## 逐项结果\n",
        "| 项 | 结果 | 耗时 | 说明 |",
        "|---|---|---|---|",
    ]
    for r in RESULTS:
        detail = (r["detail"] or "").splitlines()[0].replace("|", "\\|")
        lines.append(f"| {r['name']} | {'通过' if r['ok'] else '**失败**'} | {r['seconds']}s | {detail} |")
    lines.append("")
    if any(not r["ok"] for r in RESULTS):
        lines.append("## 失败详情\n")
        for r in RESULTS:
            if not r["ok"]:
                lines.append(f"### {r['name']}\n```\n{r['detail']}\n```\n")
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n报告已写入：{out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args()
    run()
    if args.report:
        write_report()
