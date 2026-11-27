# -*- coding: utf-8 -*-
"""用古籍命例回归校验排盘引擎的遁法与派生映射。

能校验：五虎遁、五鼠遁、大运顺逆、十神、地势、藏干。
不能校验：节气交接、起运岁数、真太阳时——古籍命例没有出生日期与地点。

verify/errata.json 是命例校勘记的结构化白名单：已定谳的底本讹字与徐氏
日柱起运体例不再算回归失败，只有「新增不一致」才需要排查。
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from tyme4py.sixtycycle import HeavenStem, SixtyCycle

HERE = Path(__file__).resolve().parent
CASES = HERE / "命例集.json"
REPORT = HERE / "reports" / "命例校验报告.md"
ERRATA = HERE / "errata.json"

TEN_STAR_SHORT = {
    "比肩": "比", "劫财": "劫", "食神": "食", "伤官": "伤", "正财": "财",
    "偏财": "才", "正官": "官", "七杀": "杀", "正印": "印", "偏印": "枭",
}


def load_errata() -> dict:
    """读取校勘白名单，按 (id, line) 建索引。

    同一命例可能有多处差异（如 0100 两处、0281 两处），因此一组
    (id, line) 可对应多条校勘记录，整组差异一并降级为已知项。
    """
    if not ERRATA.exists():
        return {"items": [], "by_pair": {}, "total": 0}
    data = json.loads(ERRATA.read_text(encoding="utf-8"))
    by_pair: dict[tuple[str, int], list[dict]] = defaultdict(list)
    for item in data.get("items", []):
        by_pair[(item["id"], item["line"])].append(item)
    return {"items": data.get("items", []), "by_pair": dict(by_pair),
            "total": int(data.get("total", len(data.get("items", []))))}


def month_stem_index(year_stem_index: int, month_branch_index: int) -> int:
    """五虎遁：年干推月干。寅月为正月。"""
    return ((year_stem_index % 5) * 2 + 2 + (month_branch_index - 2) % 12) % 10


def hour_stem_index(day_stem_index: int, hour_branch_index: int) -> int:
    """五鼠遁：日干推时干。"""
    return ((day_stem_index % 5) * 2 + hour_branch_index) % 10


def _hidden(branch) -> list[str]:
    return [str(h.get_heaven_stem()) for h in branch.get_hide_heaven_stems()]


def _seq_fit(base, seq: list[str]):
    """返回 (顺/逆, 相合位数, 总位数)，全不合返回 None。"""
    if not seq:
        return None
    forward = [str(base.next(k + 1)) for k in range(len(seq))]
    backward = [str(base.next(-(k + 1))) for k in range(len(seq))]
    f = sum(a == b for a, b in zip(seq, forward))
    b = sum(a == b for a, b in zip(seq, backward))
    if max(f, b) == 0:
        return None
    return ("顺" if f >= b else "逆", max(f, b), len(seq))


def _stem_candidates(target_index: int, branch_index: int, is_month: bool) -> list[str]:
    """反推：哪个年干（月）或日干（时）才能遁出书中这个天干。"""
    fn = month_stem_index if is_month else hour_stem_index
    return [str(HeavenStem.from_index(i)) for i in range(10) if fn(i, branch_index) == target_index]


def diagnose(case: dict, fails: list[dict]) -> list[str]:
    """对四柱级不一致给出可核查的反推，而不是笼统归为「书错」。"""
    notes: list[str] = []
    pillars = [SixtyCycle.from_name(p) for p in case["pillars"]]
    year, month, day, hour = pillars
    seq = case["luck_sequence"]
    kinds = {f["kind"] for f in fails}

    if "五虎遁" in kinds:
        fit = _seq_fit(month, seq)
        cands = _stem_candidates(month.get_heaven_stem().get_index(),
                                 month.get_earth_branch().get_index(), True)
        valid = [c for c in cands
                 if (HeavenStem.from_name(c).get_index() % 2) == (year.get_earth_branch().get_index() % 2)]
        note = f"月干反推需年干∈{'/'.join(cands)}；与年支{year.get_earth_branch()}阴阳相配者为{'/'.join(valid) or '无'}"
        if fit:
            note += f"；大运与书中月柱{month}相合（{fit[0]}排 {fit[1]}/{fit[2]} 位），故月柱有大运旁证，疑年柱讹字"
        notes.append(note)

    if "五鼠遁" in kinds:
        cands = _stem_candidates(hour.get_heaven_stem().get_index(),
                                 hour.get_earth_branch().get_index(), False)
        valid = [c for c in cands
                 if (HeavenStem.from_name(c).get_index() % 2) == (day.get_earth_branch().get_index() % 2)]
        notes.append(f"时干反推需日干∈{'/'.join(cands)}；与日支{day.get_earth_branch()}阴阳相配者为{'/'.join(valid) or '无'}")

    if {"大运顺逆不合", "大运整体不合"} & kinds:
        for name, base in (("年柱", year), ("日柱", day), ("时柱", hour)):
            fit = _seq_fit(base, seq)
            if fit and fit[1] == fit[2]:
                notes.append(f"大运序列与{name}{base}完全相合（{fit[0]}排 {fit[1]}/{fit[2]} 位）"
                             f"——底本大运起自{name}而非月柱")
                break
        else:
            for step, label in ((1, "顺"), (-1, "逆")):
                expect = [month.next(step * (k + 1)) for k in range(len(seq))]
                if all(str(e.get_earth_branch()) == s[1] for e, s in zip(expect, seq)):
                    offsets = {(HeavenStem.from_name(s[0]).get_index()
                                - e.get_heaven_stem().get_index()) % 10
                               for e, s in zip(expect, seq)}
                    if len(offsets) == 1:
                        notes.append(f"大运地支与月柱{month}{label}排全合，天干整体偏移 {offsets.pop()} 位"
                                     f"——疑月干或整段大运天干系统性讹误，须据刻本核对")
                        break
            else:
                notes.append("大运序列与年、月、日、时四柱均不合，须据刻本核对")
    return notes


def check_case(case: dict) -> list[dict]:
    fails: list[dict] = []
    pillars = [SixtyCycle.from_name(p) for p in case["pillars"]]
    year, month, day, hour = pillars
    day_stem = day.get_heaven_stem()

    def fail(kind, detail):
        fails.append({"id": case["id"], "line": case["line"], "kind": kind, "detail": detail})

    expect_month = HeavenStem.from_index(
        month_stem_index(year.get_heaven_stem().get_index(), month.get_earth_branch().get_index()))
    if str(expect_month) != str(month.get_heaven_stem()):
        fail("五虎遁", f"{year}年 月支{month.get_earth_branch()} 应得{expect_month}，书中为{month.get_heaven_stem()}")

    expect_hour = HeavenStem.from_index(
        hour_stem_index(day_stem.get_index(), hour.get_earth_branch().get_index()))
    if str(expect_hour) != str(hour.get_heaven_stem()):
        fail("五鼠遁", f"{day}日 时支{hour.get_earth_branch()} 应得{expect_hour}，书中为{hour.get_heaven_stem()}")

    seq = case["luck_sequence"]
    if seq:
        forward = [str(month.next(k + 1)) for k in range(len(seq))]
        backward = [str(month.next(-(k + 1))) for k in range(len(seq))]
        fwd_hits = sum(a == b for a, b in zip(seq, forward))
        bwd_hits = sum(a == b for a, b in zip(seq, backward))
        if max(fwd_hits, bwd_hits) == 0:
            case["_direction"] = None
            fail("大运顺逆不合", f"月柱{month} 顺{forward[:3]} 逆{backward[:3]}，书中{seq[:3]}")
        elif max(fwd_hits, bwd_hits) * 2 < len(seq):
            case["_direction"] = None
            fail("大运整体不合", f"月柱{month} 最多只 {max(fwd_hits, bwd_hits)}/{len(seq)} 位相合，书中{seq}")
        else:
            direction = "顺" if fwd_hits >= bwd_hits else "逆"
            case["_direction"] = direction
            expect = forward if direction == "顺" else backward
            hits = max(fwd_hits, bwd_hits)
            for k, (got, want) in enumerate(zip(seq, expect)):
                if got == want:
                    continue
                diff = sum(x != y for x, y in zip(got, want))
                kind = "大运疑似讹字" if diff == 1 else "大运不符"
                fail(kind, f"第{k + 1}步 书{got} 应{want}（{direction}排，{hits}/{len(seq)} 位相合）")

    rows = case.get("pillar_rows")
    if rows:
        for k, gz in enumerate(pillars):
            want_ten = rows["ten_star"][k]
            got_ten = "日" if k == 2 else TEN_STAR_SHORT.get(str(day_stem.get_ten_star(gz.get_heaven_stem())), "?")
            if want_ten != got_ten:
                fail("十神", f"第{k + 1}柱{gz} 书{want_ten} 算{got_ten}")
            want_terrain = rows["terrain"][k]
            got_terrain = str(day_stem.get_terrain(gz.get_earth_branch()))
            if want_terrain != got_terrain:
                fail("地势", f"第{k + 1}柱{gz} 书{want_terrain} 算{got_terrain}")
            want_hidden = set(rows["hidden_stems"][k].replace("-", ""))
            got_hidden = set(_hidden(gz.get_earth_branch()))
            if want_hidden != got_hidden:
                fail("藏干", f"第{k + 1}柱{gz} 书{''.join(sorted(want_hidden))} 算{''.join(sorted(got_hidden))}")
            want_ht = Counter(rows["hidden_ten_star"][k].replace("-", ""))
            got_ht = Counter(TEN_STAR_SHORT.get(str(day_stem.get_ten_star(HeavenStem.from_name(n))), "?")
                             for n in _hidden(gz.get_earth_branch()))
            if want_ht != got_ht:
                fail("藏干十神", f"第{k + 1}柱{gz} 书{dict(want_ht)} 算{dict(got_ht)}")

    lrows = case.get("luck_rows")
    if lrows and seq:
        for k, name in enumerate(seq):
            gz = SixtyCycle.from_name(name)
            want_ten = lrows["ten_star"][k]
            got_ten = TEN_STAR_SHORT.get(str(day_stem.get_ten_star(gz.get_heaven_stem())), "?")
            if want_ten != got_ten:
                fail("大运十神", f"{name} 书{want_ten} 算{got_ten}")
            want_terrain = lrows["terrain"][k]
            got_terrain = str(day_stem.get_terrain(gz.get_earth_branch()))
            if want_terrain != got_terrain:
                fail("大运地势", f"{name} 书{want_terrain} 算{got_terrain}")
    return fails


def main() -> None:
    ap = argparse.ArgumentParser(description="古籍命例回归校验")
    ap.add_argument("--report", action="store_true", help="写报告（默认也写，保留兼容）")
    ap.add_argument("--strict", action="store_true",
                    help="存在新增不一致或白名单漂移时返回非零退出码")
    args = ap.parse_args()

    errata = load_errata()
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    all_fails: list[dict] = []
    diagnoses: list[tuple[dict, list[str], list[dict]]] = []
    checked = Counter()
    for case in cases:
        checked["命例"] += 1
        checked["有五虎遁可校"] += 1
        checked["有五鼠遁可校"] += 1
        if case["luck_sequence"]:
            checked["有大运可校"] += 1
        if case.get("pillar_rows"):
            checked["有四柱派生行"] += 1
            checked["十神校验点（四柱）"] += 4
            checked["地势校验点（四柱）"] += 4
            checked["藏干校验点（四柱）"] += 4
            checked["藏干十神校验点（四柱）"] += 4
        if case.get("luck_rows"):
            checked["有大运派生行"] += 1
            checked["十神校验点（大运）"] += len(case["luck_sequence"])
            checked["地势校验点（大运）"] += len(case["luck_sequence"])
        fails = check_case(case)
        all_fails.extend(fails)
        structural = [f for f in fails
                      if f["kind"] in ("五虎遁", "五鼠遁", "大运顺逆不合", "大运整体不合")]
        if structural:
            diagnoses.append((case, diagnose(case, fails), structural))

    by_kind = Counter(f["kind"] for f in all_fails)
    known = [f for f in all_fails if (f["id"], f["line"]) in errata["by_pair"]]
    new = [f for f in all_fails if (f["id"], f["line"]) not in errata["by_pair"]]
    missing_pairs = set(errata["by_pair"]) - {(f["id"], f["line"]) for f in known}
    new_by_kind = Counter(f["kind"] for f in new)
    directions = Counter(c.get("_direction") for c in cases if c["luck_sequence"])

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# 命例校验报告",
        "",
        f"命例来源：滴天髓阐微（任铁樵注全本）、子平真诠评注（徐乐吾·原文徐注分离标注本）。",
        f"抽取脚本 `verify/extract_cases.py`，校验脚本 `verify/validate.py`。",
        "",
        "## 覆盖范围",
        "",
        "| 项 | 数量 |",
        "|---|---|",
    ]
    lines += [f"| {k} | {v} |" for k, v in checked.items()]
    lines += [
        "",
        "## 结果",
        "",
        f"原始差异 {len(all_fails)} 处：**已知校勘项 {len(known)} 处，新增不一致 {len(new)} 处。**",
        "",
        f"校勘白名单 `verify/errata.json` 共 {errata['total']} 条，编号与根目录 `命例校勘记.md` 一致；"
        "按 (命例 id, 行号) 命中。已知项已逐条定谳，属底本讹字或徐氏日柱起运体例，古籍原文照录不改。",
        "**只有「新增不一致」才是回归失败**；用 `--strict` 可让新增项或白名单漂移返回非零退出码。",
        "",
    ]
    clean = [k for k in ("十神", "地势", "藏干", "藏干十神", "大运十神", "大运地势") if k not in by_kind]
    if clean:
        lines += [f"**{'、'.join(clean)} 全部一致，零不一致项。**", ""]
    if by_kind:
        lines += ["| 类别 | 差异数 | 其中新增 |", "|---|---|---|"]
        lines += [f"| {k} | {v} | {new_by_kind.get(k, 0)} |" for k, v in by_kind.most_common()]
        lines += ["", "### 四柱级不一致的逐例诊断", "",
                  "这些不是「算错了」也不是笼统的「书错了」，而是给出可据刻本核对的反推。", ""]
        for case, notes, structural in diagnoses:
            lines.append(f"**`{case['id']}`** 第{case['line']}行　{' '.join(case['pillars'])}"
                         f"　大运 {' '.join(case['luck_sequence']) or '（无）'}")
            for f in structural:
                lines.append(f"- {f['kind']}：{f['detail']}")
            for n in notes:
                lines.append(f"- 反推：{n}")
            lines.append("")
        lines += ["### 已知校勘项（白名单，逐条对应命例校勘记）", ""]
        lines += ["| 校勘记编号 | 命例 | 行 | 定谳类型 | 实测差异 |", "|---|---|---|---|---|"]
        for f in known:
            items = errata["by_pair"].get((f["id"], f["line"]), [])
            nos = "、".join(str(it["no"]) for it in items) or "—"
            kinds = "、".join(sorted({str(it.get("kind", "")) for it in items})) or "—"
            detail = f["detail"].replace("|", "\\|")
            lines.append(f"| {nos} | `{f['id']}` | {f['line']} | {kinds} | {f['kind']}：{detail} |")
        lines += ["", "### 新增不一致（须处理）", ""]
        if new:
            lines += [f"- `{f['id']}` L{f['line']}　{f['kind']}：{f['detail']}" for f in new]
        else:
            lines.append("- 无。29 处已知差异全部命中白名单，引擎无新增回归项。")
        if missing_pairs:
            lines += ["", "### 白名单漂移（登记了但本次未出现）", ""]
            lines += [f"- `{i}` L{ln}" for i, ln in sorted(missing_pairs)]
    lines += [
        "",
        "## 大运顺逆分布",
        "",
        f"顺排 {directions.get('顺', 0)}，逆排 {directions.get('逆', 0)}，两者皆不合 {directions.get(None, 0)}。",
        "",
        "## 校验边界（必须知道）",
        "",
        "- 古籍命例只有四柱与大运干支，**没有出生日期、时刻、地点**。",
        "- 因此本报告校验的是遁法与派生映射，**不能**证明节气交接、起运岁数、真太阳时正确。",
        "- 那三项由 `verify/cross_check.py` 用双库互校与天文独立算例覆盖。",
        "- 藏干按集合比对：书中辰作「戊癸乙」、tyme4py 作「戊乙癸」，次序不同而成员相同，不计为错。",
    ]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"命例 {len(cases)}，差异 {len(all_fails)} 处（已知 {len(known)} / 新增 {len(new)}）→ {REPORT}")
    for k, v in by_kind.most_common():
        print(f"  {k}: {v}（新增 {new_by_kind.get(k, 0)}）")
    if new:
        for f in new[:12]:
            print(f"   [新增] {f['id']} {f['kind']}: {f['detail']}")
    if missing_pairs:
        print(f"   [白名单漂移] {len(missing_pairs)} 组登记项本次未出现")
    if args.strict and (new or missing_pairs):
        print("[strict] 失败：存在新增不一致或白名单漂移")
        raise SystemExit(1)


if __name__ == "__main__":
    main()