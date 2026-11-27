# -*- coding: utf-8 -*-
"""流年层：按年界生成逐年干支、十神、藏干与大运/原局关系。

这一层只列结构，不判吉凶。流年的“年”按所选年界切分：
- 立春：从立春当天起，到下一立春前一天止；
- 农历新年：从正月初一起，到下一正月初一前一天止。
流年与原局、大运的合冲刑害由固定表登记，三合、三会、三刑也只作形法关系，
成化、成败与喜忌不在本层判断。
"""
from __future__ import annotations

import datetime as dt

from tyme4py.lunar import LunarYear
from tyme4py.sixtycycle import SixtyCycle
from tyme4py.solar import SolarTime

from . import relations

DEFAULT_SPAN = 10
MAX_SPAN = 50
MIN_YEAR = 1900
MAX_YEAR = 2100
BEIJING = dt.timezone(dt.timedelta(hours=8))


def _solar_dt(t: SolarTime) -> dt.datetime:
    return dt.datetime(t.get_year(), t.get_month(), t.get_day(),
                       t.get_hour(), t.get_minute(), t.get_second())


def _lichun(year: int) -> dt.datetime:
    """返回指定公历年立春的北京时间（naive）。"""
    probe = SolarTime.from_ymd_hms(year, 2, 4, 12, 0, 0)
    term = probe.get_term()
    for _ in range(6):
        if term.get_name() == "立春":
            return _solar_dt(term.get_julian_day().get_solar_time())
        term = term.next(1)
    raise ValueError(f"{year} 年附近未找到立春")


def _boundary(year: int, year_boundary: str) -> tuple[dt.datetime, str, SixtyCycle]:
    """返回 (切换时刻, 年界名称, 年柱)。"""
    if year_boundary == "lunar_new_year":
        lunar_year = LunarYear.from_year(year)
        solar_day = lunar_year.get_first_month().get_first_day().get_solar_day()
        boundary = dt.datetime(solar_day.get_year(), solar_day.get_month(), solar_day.get_day())
        return boundary, "农历正月初一", lunar_year.get_sixty_cycle()
    boundary = _lichun(year)
    return boundary, "立春", _year_cycle_at(boundary)


def _year_cycle_at(boundary: dt.datetime) -> SixtyCycle:
    solar = SolarTime.from_ymd_hms(boundary.year, boundary.month, boundary.day,
                                   boundary.hour, boundary.minute, boundary.second)
    return solar.get_lunar_hour().get_sixty_cycle_hour().get_year()


def _check_range(config: dict | None, birth_year: int,
                 today: dt.date | None = None) -> dict:
    if config is None:
        config = {}
    if not isinstance(config, dict):
        raise ValueError("liunian 必须是对象：{start_year?, end_year?}")
    start_raw, end_raw = config.get("start_year"), config.get("end_year")
    requested = start_raw not in (None, "") or end_raw not in (None, "")
    try:
        start = int(start_raw) if start_raw not in (None, "") else (today or dt.date.today()).year
        end = int(end_raw) if end_raw not in (None, "") else start + DEFAULT_SPAN - 1
    except (TypeError, ValueError) as exc:
        raise ValueError("liunian.start_year / end_year 必须是整数年份") from exc
    if not requested and start < birth_year:
        start = birth_year
        end = min(start + DEFAULT_SPAN - 1, MAX_YEAR)
    if start < birth_year:
        raise ValueError(f"流年不早于出生年 {birth_year}；请调整 start_year")
    if start < MIN_YEAR or end < MIN_YEAR or start > MAX_YEAR or end > MAX_YEAR:
        raise ValueError(f"流年年份须在 {MIN_YEAR}–{MAX_YEAR} 之间")
    if end < start:
        raise ValueError("liunian.end_year 必须不早于 start_year")
    if end - start + 1 > MAX_SPAN:
        raise ValueError(f"一次最多生成 {MAX_SPAN} 个流年；请缩小范围")
    return {
        "start_year": start,
        "end_year": end,
        "source": "requested" if requested else "default_current_decade",
        "count": end - start + 1,
    }


def _hidden_stems(branch, day_stem) -> list[dict]:
    roles = (("本气", branch.get_hide_heaven_stem_main()),
             ("中气", branch.get_hide_heaven_stem_middle()),
             ("余气", branch.get_hide_heaven_stem_residual()))
    return [{
        "name": str(h), "role": role,
        "element": str(h.get_element()),
        "ten_star": str(day_stem.get_ten_star(h)),
    } for role, h in roles if h is not None]


def _relation_row(item: dict) -> dict:
    return {
        "type": item["type"],
        "positions": item["positions"],
        "members": item["members"],
        "note": item.get("note", ""),
        "rule_source": item.get("rule_source", ""),
    }


def _relation_key(item: dict) -> tuple:
    return (item["type"], "".join(sorted(item["members"])),
            tuple(sorted(item["positions"])))


def _append_unique(items: list[dict], extra: list[dict]) -> list[dict]:
    keys = {_relation_key(item) for item in items}
    for item in extra:
        if item["type"] == "三合半合":
            members = set(item["members"])
            if any(other["type"] in ("三合局", "三会局")
                   and members.issubset(set(other["members"])) for other in items):
                continue
        key = _relation_key(item)
        if key not in keys:
            items.append(item)
            keys.add(key)
    return items


def _pair_relations(pos_a: str, stem_a: str, branch_a: str,
                    pos_b: str, stem_b: str, branch_b: str) -> list[dict]:
    items = relations.detect([stem_a, stem_b], [branch_a, branch_b],
                             labels=[pos_a, pos_b])
    return [_relation_row(r) for r in items]


def _natal_relations(stems: list[str], branches: list[str],
                     ln_stem: str, ln_branch: str) -> list[dict]:
    items = relations.detect(stems + [ln_stem], branches + [ln_branch],
                             labels=["年", "月", "日", "时", "流年"])
    kept = [_relation_row(r) for r in items if "流年" in r["positions"]]
    # 原局中已有同支时，五元检测会合并重复支；再逐柱补一次二元关系，
    # 保证流年与每一柱的直连关系不会被去重掉。
    for pos, stem, branch in zip(("年", "月", "日", "时"), stems, branches):
        kept = _append_unique(
            kept, _pair_relations("流年", ln_stem, ln_branch, pos, stem, branch))
    return kept


def _luck_relations(stems: list[str], branches: list[str],
                    ln_stem: str, ln_branch: str, step: dict) -> list[dict]:
    luck_cycle = SixtyCycle.from_name(step["ganzhi"])
    luck_stem, luck_branch = str(luck_cycle.get_heaven_stem()), str(luck_cycle.get_earth_branch())
    items = relations.detect(
        stems + [ln_stem, luck_stem],
        branches + [ln_branch, luck_branch],
        labels=["年", "月", "日", "时", "流年", "大运"],
    )
    kept = [_relation_row(r) for r in items
            if "流年" in r["positions"] and "大运" in r["positions"]]
    return _append_unique(kept, _pair_relations("流年", ln_stem, ln_branch,
                                                "大运", luck_stem, luck_branch))


def _overlaps(steps: list[dict], start: dt.date, end: dt.date) -> list[dict]:
    out = []
    for step in steps:
        step_start = dt.date.fromisoformat(step["start_date"])
        step_end = dt.date.fromisoformat(step["end_date"])
        if step_start >= end or step_end <= start:
            continue
        out.append({
            "index": step["index"],
            "ganzhi": step["ganzhi"],
            "start_date": step["start_date"],
            "end_date": step["end_date"],
            "overlap_start": max(start, step_start).isoformat(),
            "overlap_end": min(end, step_end).isoformat(),
        })
    return out


def _luck_status(steps: list[dict], overlaps: list[dict],
                 start: dt.date, end: dt.date) -> tuple[str, str]:
    if not steps:
        return "未计算大运", "性别未指定，未计算依赖传统顺逆规则的大运。"
    first_start = dt.date.fromisoformat(steps[0]["start_date"])
    last_end = dt.date.fromisoformat(steps[-1]["end_date"])
    if end <= first_start:
        return "未起运", f"首运自 {first_start.isoformat()} 起。"
    if start >= last_end:
        return "超出十步", f"本盘十步大运截至 {last_end.isoformat()}。"
    if not overlaps:
        return "运外空档", "本年未落入已列十步大运。"
    if any(o["overlap_start"] != start.isoformat() or o["overlap_end"] != end.isoformat()
           for o in overlaps):
        changed = "；".join(f"第{o['index']}步 {o['ganzhi']} 自 {o['start_date']} 起运"
                           for o in overlaps if o["overlap_start"] != start.isoformat())
        return "交运年", (changed + "，交运时刻见大运表").strip("；")
    return "在运", "整年处于同一大运步。"


def build(result: dict, *, birth_year: int,
          config: dict | None = None, today: dt.date | None = None) -> dict:
    """根据已排好的 result 生成流年表；不改变四柱和大运。"""
    range_info = _check_range(config, birth_year, today)
    rules = result.get("rules") or {}
    year_boundary = rules.get("year_boundary", "lichun")
    boundary_label = "农历正月初一" if year_boundary == "lunar_new_year" else "立春"
    natal = result.get("pillars") or {}
    stems = [natal[pos][0] for pos in ("年", "月", "日", "时")]
    branches = [natal[pos][1] for pos in ("年", "月", "日", "时")]
    day_stem = SixtyCycle.from_name(natal["日"]).get_heaven_stem()
    luck = result.get("luck")
    steps = (luck or {}).get("steps") or []

    rows = []
    for year in range(range_info["start_year"], range_info["end_year"] + 1):
        start_dt, _, cycle = _boundary(year, year_boundary)
        end_dt, _, _ = _boundary(year + 1, year_boundary)
        start_date, end_date = start_dt.date(), end_dt.date()
        stem, branch = cycle.get_heaven_stem(), cycle.get_earth_branch()
        overlaps = _overlaps(steps, start_date, end_date) if steps else []
        status, note = _luck_status(steps, overlaps, start_date, end_date)
        luck_relations = []
        for step in overlaps:
            items = _luck_relations(stems, branches, str(stem), str(branch), step)
            luck_relations.append({
                "index": step["index"],
                "ganzhi": step["ganzhi"],
                "items": items,
            })
        rows.append({
            "year": year,
            "ganzhi": str(cycle),
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "start_time_beijing": start_dt.isoformat(sep=" ", timespec="seconds"),
            "end_time_beijing": end_dt.isoformat(sep=" ", timespec="seconds"),
            "age": year - birth_year + 1,
            "stem": {
                "name": str(stem),
                "element": str(stem.get_element()),
                "yin_yang": "阳" if str(stem) in "甲丙戊庚壬" else "阴",
                "ten_star": str(day_stem.get_ten_star(stem)),
            },
            "branch": {
                "name": str(branch),
                "element": str(branch.get_element()),
                "yin_yang": "阳" if str(branch) in "子寅辰午申戌" else "阴",
                "hidden_stems": _hidden_stems(branch, day_stem),
                "terrain": str(day_stem.get_terrain(branch)),
            },
            "nayin": str(cycle.get_sound()),
            "luck_status": status,
            "luck_note": note,
            "luck_steps": overlaps,
            "relations": {
                "natal": _natal_relations(stems, branches, str(stem), str(branch)),
                "luck": luck_relations,
            },
        })

    return {
        "start_year": range_info["start_year"],
        "end_year": range_info["end_year"],
        "count": range_info["count"],
        "source": range_info["source"],
        "year_boundary": year_boundary,
        "boundary_label": boundary_label,
        "age_convention": "虚岁口径：流年公历年 − 出生公历年 + 1",
        "date_convention": "start_date 含当日，end_date 为下一年的切换日、不含；精确交节见 start_time_beijing。",
        "luck_convention": "大运归属按日期段重叠粗分；交运当日按新运处理，精确时刻见大运表。",
        "note": "只登记流年干支、十神、藏干、所属大运与合冲刑害；三合、三会、三刑、自刑仅为形法关系，不判吉凶、不论成化。",
        "rows": rows,
    }
