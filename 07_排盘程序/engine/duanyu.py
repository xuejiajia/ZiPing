# -*- coding: utf-8 -*-
"""断语库只读加载器：把 09_断语库/断语库.json 接入断语层。

边界：
- 只读，绝不写回断语库；断语库的唯一事实源在 09_断语库/断语库.json。
- 加载时按断语库 validate.py 的硬规则做结构校验（id 前缀／entry_count／
  来源分级／处置约束），校验不过即拒绝加载（load 返回错误，不输出语料）。
- 输出过滤（供 verdict 层调用）：
  - disposition=不采信 一律不进入输出（只存档）；
  - verify=待核 只输出书名，不输出篇名与行号；
  - 其余输出 书名·篇名（来源等级·核验状态）。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # 07_排盘程序
LIB_PATH = ROOT.parent / "09_断语库" / "断语库.json"   # 只放一份，不复制进 data

ID_RE = re.compile(r"^(cai|hun|shi|jk|zn|fu|xq|ge|yun)-[0-9]{3}$")
PREFIX_TOPIC = {
    "cai": "财运", "hun": "婚姻", "shi": "事业", "jk": "健康", "zn": "子女",
    "fu": "父母", "xq": "性情", "ge": "格局", "yun": "岁运",
}
DISPOSITIONS = {"采信", "限用", "不采信"}
GRADES = {"篇级", "书级", "口诀", "原则"}
VERIFYS = {"已核篇名", "待核", "不适用"}

_cache: dict | None = None
_errors: list[str] = []


def _validate(data: dict) -> list[str]:
    """镜像 09_断语库/tools/validate.py 的硬规则。"""
    errs: list[str] = []
    entries = data.get("entries")
    if not isinstance(entries, list):
        return ["entries 缺失或非数组"]
    meta = data.get("meta") or {}
    if meta.get("entry_count") != len(entries):
        errs.append(f"entry_count={meta.get('entry_count')} 与实际 {len(entries)} 条不符")
    seen: set[str] = set()
    for e in entries:
        eid = e.get("id") or ""
        if not ID_RE.match(eid):
            errs.append(f"id 不合法：{eid!r}")
            continue
        if eid in seen:
            errs.append(f"id 重复：{eid}")
        seen.add(eid)
        prefix = eid.split("-")[0]
        if e.get("topic") != PREFIX_TOPIC[prefix]:
            errs.append(f"{eid} topic={e.get('topic')!r} 与前缀不符")
        src = e.get("source") or {}
        grade, verify = src.get("grade"), src.get("verify")
        if e.get("disposition") not in DISPOSITIONS:
            errs.append(f"{eid} disposition 非法：{e.get('disposition')!r}")
        elif e.get("disposition") == "不采信" and "不采信" not in (e.get("use_note") or ""):
            errs.append(f"{eid} 不采信条目 use_note 缺「不采信」三字")
        if grade not in GRADES:
            errs.append(f"{eid} grade 非法：{grade!r}")
        if verify not in VERIFYS:
            errs.append(f"{eid} verify 非法：{verify!r}")
        if grade in ("口诀", "原则") and verify != "不适用":
            errs.append(f"{eid} 口诀/原则 verify 必须=不适用")
        if verify == "待核" and grade not in ("篇级", "书级"):
            errs.append(f"{eid} 待核 grade 必须=篇级/书级")
        if grade == "篇级" and not (src.get("chapter") or "").strip():
            errs.append(f"{eid} 篇级 chapter 不能为空")
    return errs


def load(force: bool = False) -> dict:
    """返回 {"ok","data","by_id","version","entry_count","errors"}；校验不过 ok=False。"""
    global _cache, _errors
    if _cache is not None and not force:
        return _cache
    out: dict = {"ok": False, "data": None, "by_id": {}, "version": None,
                 "entry_count": 0, "errors": []}
    try:
        data = json.loads(LIB_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        out["errors"] = [f"断语库不可读：{exc}"]
        _cache, _errors = out, out["errors"]
        return out
    errs = _validate(data)
    if errs:
        out["errors"] = errs
        _cache, _errors = out, errs
        return out
    entries = data["entries"]
    out.update(
        ok=True, data=data,
        by_id={e["id"]: e for e in entries},
        version=(data.get("meta") or {}).get("version"),
        entry_count=len(entries),
        errors=[],
    )
    _cache, _errors = out, []
    return out


def get(entry_id: str) -> dict | None:
    return load()["by_id"].get(entry_id)


def source_label(entry: dict, with_verify: bool = True) -> str:
    """输出口径：待核只给书名；其余 书名·篇名（来源等级·核验状态）。"""
    src = entry.get("source") or {}
    book = src.get("book") or "来源未注"
    if src.get("verify") == "待核":
        return f"{book}（待核，书名外信息暂不输出）"
    chapter = (src.get("chapter") or "").strip()
    label = f"{book}·{chapter}" if chapter else book
    grade = src.get("grade") or ""
    if with_verify and grade:
        verify = src.get("verify") or ""
        label += f"（{grade}{'·' + verify if verify and verify != '不适用' else ''}）"
    elif grade:
        label += f"（{grade}）"
    return label


def surface(rule: dict) -> list[dict]:
    """把规则 duanyu_id 解析为可输出的语料条目。

    过滤：不采信不输出；待核只输出书名。返回项含 id/text/source/disposition/use_note。
    """
    out = []
    for eid in rule.get("duanyu_id") or []:
        entry = get(eid)
        if not entry or entry.get("disposition") == "不采信":
            continue
        out.append({
            "id": eid,
            "text": entry.get("text"),
            "source": source_label(entry),
            "disposition": entry.get("disposition"),
            "use_note": entry.get("use_note") or "",
        })
    return out
