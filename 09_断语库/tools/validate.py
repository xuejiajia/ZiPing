#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校验断语库 JSON 的结构、枚举、唯一性与口径一致性。

用法：
    python3 tools/validate.py            # 校验 data/断语库.json（默认）
    python3 tools/validate.py path.json   # 校验指定文件
退出码：0 通过，1 失败。
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT = ROOT / "断语库.json"

TOPIC_ORDER = ["婚姻", "事业", "财运", "健康", "子女", "父母", "性情", "格局", "岁运"]
TOPIC_PREFIX = {
    "财运": "cai", "婚姻": "hun", "事业": "shi", "健康": "jk",
    "子女": "zn", "父母": "fu", "性情": "xq", "格局": "ge", "岁运": "yun",
}
GENDERS = {"通用", "男命", "女命"}
KINDS = {"原则", "取象", "断语", "口诀"}
STRENGTHS = {"强", "中", "弱"}
DISPOSITIONS = {"采信", "限用", "不采信"}
GRADES = {"篇级", "书级", "口诀", "原则"}
VERIFIES = {"已核篇名", "待核", "不适用"}
REQUIRED = ["id", "text", "plain", "topic", "subtopic", "gender_scope", "kind",
            "conditions", "trigger", "strength", "disposition", "use_note",
            "source", "tags"]
SOURCE_REQUIRED = ["book", "chapter", "grade", "verify", "note"]


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT
    if not path.exists():
        print(f"FAIL: 文件不存在 {path}")
        return 1

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"FAIL: JSON 解析失败 {exc}")
        return 1

    errors = []
    warns = []
    meta = data.get("meta", {})
    entries = data.get("entries", [])

    for key in ["name", "version", "updated", "scope", "entry_count", "topic_order", "principles"]:
        if key not in meta:
            errors.append(f"meta 缺字段: {key}")

    if meta.get("entry_count") != len(entries):
        errors.append(f"meta.entry_count={meta.get('entry_count')} 与实际 {len(entries)} 不一致")

    if meta.get("topic_order") != TOPIC_ORDER:
        errors.append("meta.topic_order 与九主题标准顺序不一致")

    ids = []
    texts = []
    for idx, e in enumerate(entries, 1):
        tag = e.get("id") or f"#{idx}"
        for key in REQUIRED:
            if key not in e:
                errors.append(f"{tag}: 缺字段 {key}")
        if any(k not in e for k in REQUIRED):
            continue

        if not re.fullmatch(r"(cai|hun|shi|jk|zn|fu|xq|ge|yun)-\d{3}", e["id"]):
            errors.append(f"{tag}: id 不符合 {topic}-001 格式")
        if e["topic"] not in TOPIC_ORDER:
            errors.append(f"{tag}: topic 非法 {e['topic']}")
        elif not e["id"].startswith(TOPIC_PREFIX[e["topic"]] + "-"):
            errors.append(f"{tag}: id 前缀与 topic {e['topic']} 不匹配")
        if e["gender_scope"] not in GENDERS:
            errors.append(f"{tag}: gender_scope 非法 {e['gender_scope']}")
        if e["kind"] not in KINDS:
            errors.append(f"{tag}: kind 非法 {e['kind']}")
        if e["strength"] not in STRENGTHS:
            errors.append(f"{tag}: strength 非法 {e['strength']}")
        if e["disposition"] not in DISPOSITIONS:
            errors.append(f"{tag}: disposition 非法 {e['disposition']}")
        if not isinstance(e["conditions"], list) or not e["conditions"]:
            errors.append(f"{tag}: conditions 必须是非空数组")
        if not isinstance(e["tags"], list) or not e["tags"]:
            errors.append(f"{tag}: tags 必须是非空数组")
        if not e["use_note"].strip():
            errors.append(f"{tag}: use_note 不能为空")
        if e["disposition"] == "不采信" and "不采信" not in e["use_note"]:
            errors.append(f"{tag}: 处置为不采信时 use_note 必须写明“不采信”")

        src = e["source"]
        for key in SOURCE_REQUIRED:
            if key not in src:
                errors.append(f"{tag}: source 缺字段 {key}")
        if all(k in src for k in SOURCE_REQUIRED):
            if src["grade"] not in GRADES:
                errors.append(f"{tag}: source.grade 非法 {src['grade']}")
            if src["verify"] not in VERIFIES:
                errors.append(f"{tag}: source.verify 非法 {src['verify']}")
            if src["grade"] == "口诀" and src["verify"] != "不适用":
                errors.append(f"{tag}: 口诀类来源 verify 应为“不适用”")
            if src["grade"] == "原则" and src["verify"] != "不适用":
                errors.append(f"{tag}: 原则类来源 verify 应为“不适用”")
            if src["verify"] == "已核篇名" and src["grade"] != "篇级":
                errors.append(f"{tag}: 已核篇名 必须配 grade=篇级")
            if src["verify"] == "待核" and src["grade"] not in {"篇级", "书级"}:
                errors.append(f"{tag}: 待核 必须配 grade=篇级/书级")
            if src["grade"] == "篇级" and not src["chapter"].strip():
                errors.append(f"{tag}: 篇级来源必须填写 chapter")

        ids.append(e["id"])
        texts.append(e["text"].strip())

        if len(e["plain"]) < 10:
            warns.append(f"{tag}: plain 过短，可能释义不足")

    dup_ids = [k for k, v in Counter(ids).items() if v > 1]
    if dup_ids:
        errors.append(f"重复 id: {dup_ids}")
    dup_texts = [k for k, v in Counter(texts).items() if v > 1]
    if dup_texts:
        warns.append(f"重复断语文本: {dup_texts}")

    counts = Counter(e.get("disposition") for e in entries)
    print(f"文件: {path}")
    print(f"条目: {len(entries)}")
    print(f"主题: {dict(Counter(e.get('topic') for e in entries))}")
    print(f"处置: {dict(counts)}")
    print(f"口径: {dict(Counter(e.get('gender_scope') for e in entries))}")
    print(f"核验: {dict(Counter(e.get('source', {}).get('verify') for e in entries))}")

    for w in warns:
        print(f"WARN: {w}")
    if errors:
        for err in errors:
            print(f"FAIL: {err}")
        print(f"\n未通过：{len(errors)} 项错误")
        return 1
    print("\n通过：结构、枚举、id、口径、来源分级均一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())
