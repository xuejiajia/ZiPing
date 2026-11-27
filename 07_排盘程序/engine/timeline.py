# -*- coding: utf-8 -*-
"""细时间粒度：小运、流月、流日。

只在 payload.fine_time 显式开启时生成，默认不改动既有排盘输出。
三层都只列干支、十神与起止时间，不判吉凶、不论成化、不改写四柱。

口径（各家有异，本层采用其一并在输出里写明）：
- 小运：自时柱起，一岁一步，顺逆与大运一致；仅覆盖起运前的虚岁。
- 流月：以「节」为月界（立春→惊蛰→清明…），月支自寅起，月干由所属流年
  年干五虎遁推出；跨立春即换年干。年界与排盘规则集一致。
- 流日：日柱取当地公历日的农历日干支；日界按规则集的 midnight / zi_start。
"""
from __future__ import annotations

import datetime as dt
from zoneinfo import ZoneInfo

from tyme4py.sixtycycle import HeavenStem, SixtyCycle
from tyme4py.solar import SolarTime

from . import liunian as ln
from . import relations
from .derived import ten_star

BRANCHES_12 = "子丑寅卯辰巳午未申酉戌亥"
MONTH_BRANCHES = "寅卯辰巳午未申酉戌亥子丑"
MAX_XIAOYUN = 12
MAX_LIUYUE = 24
MAX_LIURI = 90
POSITIONS = ("年", "月", "日", "时")


def _dt(t: SolarTime) -> dt.datetime:
    return dt.datetime(t.get_year(), t.get_month(), t.get_day(),
                       t.get_hour(), t.get_minute(), t.get_second())


def _check(config: dict | None) -> dict:
    if config is None:
        return {}
    if not isinstance(config, dict):
        raise ValueError("fine_time 必须是对象")
    for key in ("xiaoyun", "liuyue", "liuri"):
        value = config.get(key)
        if value is not None and not isinstance(value, (bool, dict)):
            raise ValueError(f"fine_time.{key} 必须是布尔值或对象")
    ly = config.get("liuyue")
    if isinstance(ly, dict):
        months = int(ly.get("months", 12))
        year = int(ly.get("year", dt.date.today().year))
        if not 1 <= months <= MAX_LIUYUE:
            raise ValueError(f"流月一次最多 {MAX_LIUYUE} 个月")
        if not 1900 <= year <= 2100:
            raise ValueError("流月年份须在 1900–2100 之间")
    lr = config.get("liuri")
    if isinstance(lr, dict):
        days = int(lr.get("days", 30))
        if not 1 <= days <= MAX_LIURI:
            raise ValueError(f"流日一次最多 {MAX_LIURI} 天")
        start = lr.get("start_date")
        if start:
            try:
                dt.date.fromisoformat(str(start))
            except ValueError as exc:
                raise ValueError("fine_time.liuri.start_date 须为 YYYY-MM-DD") from exc
    return config


def _year_stem_index(year: int, year_boundary: str, at: dt.datetime) -> int:
    """按所选年界给出 at 时刻所属流年的年干索引。"""
    boundary_y, _, cycle = ln._boundary(year, year_boundary)
    if at < boundary_y:  # 尚未交本年界，仍属上一年干
        _, _, cycle = ln._boundary(year - 1, year_boundary)
    return cycle.get_heaven_stem().get_index()


def _month_stem(year_stem_index: int, offset: int) -> str:
    """五虎遁：寅月 offset=0。"""
    return str(HeavenStem.from_index(((year_stem_index % 5) * 2 + 2 + offset) % 10))


def _lichun_term(year: int):
    at = ln._lichun(year)
    st = SolarTime.from_ymd_hms(at.year, at.month, at.day, at.hour, at.minute, at.second)
    term = st.get_term()
    for _ in range(4):
        if term.get_name() == "立春":
            return term
        term = term.next(-1)
    for _ in range(4):
        if term.get_name() == "立春":
            return term
        term = term.next(1)
    raise ValueError(f"{year} 年附近未找到立春")


def _relations_with(stems: list[str], branches: list[str], stem: str,
                    branch: str, label: str) -> list[dict]:
    items = relations.detect(stems + [stem], branches + [branch],
                             labels=list(POSITIONS) + [label])
    return [{"type": item["type"], "positions": item["positions"],
             "members": item["members"], "note": item.get("note", "")}
            for item in items if label in item["positions"]]


def _xiaoyun(result: dict, enabled: bool) -> dict:
    base = {"available": False, "convention":
            "自时柱起，一岁一步，顺逆与大运一致；仅列起运前的虚岁，不判吉凶。"}
    if not enabled:
        return {**base, "reason": "未启用（fine_time.xiaoyun）"}
    luck = result.get("luck")
    if not luck or not luck.get("steps"):
        return {**base, "reason": "性别未指定或大运未计算，小运顺逆无据，本层不猜。"}
    forward = luck.get("direction") == "顺排"
    start_age = int(luck["steps"][0]["start_age"])
    count = min(MAX_XIAOYUN, max(0, start_age - 1))
    hour = SixtyCycle.from_name(result["pillars"]["时"])
    day_stem = result["derived"]["day_master"]["name"]
    birth_date = dt.date.fromisoformat(result["normalized_time"]["input_local_time"][:10])
    rows = []
    for i in range(1, count + 1):
        gz = hour.next(i if forward else -i)
        try:
            start = birth_date.replace(year=birth_date.year + i - 1)
        except ValueError:
            start = birth_date.replace(year=birth_date.year + i - 1, day=28)
        rows.append({
            "age": i,
            "ganzhi": str(gz),
            "ten_star": ten_star(day_stem, str(gz.get_heaven_stem())),
            "nayin": str(gz.get_sound()),
            "start_date": start.isoformat(),
            "end_date": (start.replace(year=start.year + 1) if start.month != 2 or start.day != 29
                         else start.replace(year=start.year + 1, day=28)).isoformat(),
        })
    return {
        "available": True,
        "direction": luck["direction"],
        "direction_basis": luck["direction_basis"],
        "start_age": start_age,
        "count": len(rows),
        "convention": base["convention"],
        "note": "小运起法各家不一（时柱起／生月起、顺逆口径亦有异），本层只列结构，不据此断吉凶。",
        "rows": rows,
    }


def _liuyue(result: dict, config: dict | bool) -> dict:
    base = {"available": False, "convention":
            "以「节」为月界，月支自寅起，月干由所属流年年干五虎遁推出；跨年界即换年干。"}
    if not config:
        return {**base, "reason": "未启用（fine_time.liuyue）"}
    cfg = config if isinstance(config, dict) else {}
    year = int(cfg.get("year", dt.date.today().year))
    months = int(cfg.get("months", 12))
    rules = result.get("rules") or {}
    year_boundary = rules.get("year_boundary", "lichun")
    boundary_label = "农历正月初一" if year_boundary == "lunar_new_year" else "立春"
    natal = result["pillars"]
    stems = [natal[p][0] for p in POSITIONS]
    branches = [natal[p][1] for p in POSITIONS]
    day_stem = result["derived"]["day_master"]["name"]

    term = _lichun_term(year)
    rows = []
    for offset in range(months):
        start_dt = _dt(term.get_julian_day().get_solar_time())
        nxt = term.next(2)
        end_dt = _dt(nxt.get_julian_day().get_solar_time())
        y_index = _year_stem_index(start_dt.year, year_boundary, start_dt)
        branch = MONTH_BRANCHES[offset % 12]
        stem = _month_stem(y_index, offset % 12)
        gz = SixtyCycle.from_name(stem + branch)
        rows.append({
            "index": offset + 1,
            "year": start_dt.year,
            "term": str(term),
            "month_branch": branch,
            "ganzhi": str(gz),
            "year_stem": str(HeavenStem.from_index(y_index)),
            "ten_star": ten_star(day_stem, stem),
            "nayin": str(gz.get_sound()),
            "start_date": start_dt.date().isoformat(),
            "end_date": end_dt.date().isoformat(),
            "start_time_beijing": start_dt.isoformat(sep=" ", timespec="seconds"),
            "end_time_beijing": end_dt.isoformat(sep=" ", timespec="seconds"),
            "relations": _relations_with(stems, branches, stem, branch, "流月"),
        })
        term = nxt
    return {
        "available": True,
        "start_year": year,
        "count": len(rows),
        "year_boundary": year_boundary,
        "boundary_label": boundary_label,
        "convention": base["convention"],
        "note": "流月一律按节气月列；若规则集采用农历月换月，本表与月柱口径不同，须分别看。关系只登记形法，不判成化。",
        "rows": rows,
    }


def _liuri(result: dict, config: dict | bool) -> dict:
    base = {"available": False, "convention":
            "日柱取当地公历日的农历日干支；日界按规则集 midnight（00:00）或 zi_start（23:00）。"}
    if not config:
        return {**base, "reason": "未启用（fine_time.liuri）"}
    cfg = config if isinstance(config, dict) else {}
    start_raw = cfg.get("start_date")
    start = dt.date.fromisoformat(str(start_raw)) if start_raw else dt.date.today()
    days = int(cfg.get("days", 30))
    rules = result.get("rules") or {}
    day_boundary = rules.get("day_boundary", "midnight")
    tz_name = result["normalized_time"]["timezone"]
    boundary_hour = 23 if day_boundary == "zi_start" else 0
    day_stem = result["derived"]["day_master"]["name"]
    year_boundary = rules.get("year_boundary", "lichun")

    rows = []
    for i in range(days):
        day = start + dt.timedelta(days=i)
        noon = SolarTime.from_ymd_hms(day.year, day.month, day.day, 12, 0, 0)
        gz = noon.get_lunar_hour().get_lunar_day().get_sixty_cycle()
        stem = str(gz.get_heaven_stem())
        begin = dt.datetime.combine(day, dt.time(boundary_hour, 0))
        if boundary_hour == 23:
            begin -= dt.timedelta(days=1)
        end = begin + dt.timedelta(days=1)
        boundary_day, _, year_cycle = ln._boundary(day.year, year_boundary)
        if day < boundary_day.date():
            _, _, year_cycle = ln._boundary(day.year - 1, year_boundary)
        rows.append({
            "date": day.isoformat(),
            "ganzhi": str(gz),
            "ten_star": ten_star(day_stem, stem),
            "nayin": str(gz.get_sound()),
            "year_ganzhi": str(year_cycle),
            "start_time_local": begin.isoformat(sep=" ", timespec="seconds"),
            "end_time_local": end.isoformat(sep=" ", timespec="seconds"),
        })
    return {
        "available": True,
        "start_date": start.isoformat(),
        "end_date": rows[-1]["date"] if rows else start.isoformat(),
        "count": len(rows),
        "day_boundary": day_boundary,
        "timezone": tz_name,
        "convention": base["convention"],
        "note": "流日时间用出生地时区标注，不重算真太阳时；只列日干支与所属流年，不判吉凶。",
        "rows": rows,
    }


def build(result: dict, payload: dict | None = None) -> dict:
    cfg = _check((payload or {}).get("fine_time"))
    return {
        "enabled": {k: bool(cfg.get(k)) for k in ("xiaoyun", "liuyue", "liuri")},
        "xiaoyun": _xiaoyun(result, bool(cfg.get("xiaoyun"))),
        "liuyue": _liuyue(result, cfg.get("liuyue", False)),
        "liuri": _liuri(result, cfg.get("liuri", False)),
        "limits": {"xiaoyun": MAX_XIAOYUN, "liuyue": MAX_LIUYUE, "liuri": MAX_LIURI},
        "note": "细时间粒度只作结构补列；小运起法、流月换年、流日日界各家有异，均已在各表 convention 注明，不合成吉凶断语。",
    }
