# -*- coding: utf-8 -*-
"""四柱排盘引擎：计算层。

两条时间线各有分工，不可混用：
  当地计算时间（民用或真太阳时）→ 日柱、时柱、农历日期
  北京时间（UTC+8）             → 节气比较、年柱、月柱、起运间隔
因为 tyme4py 的节气时刻是 UTC+8 naive，拿当地钟表读数去比会整体偏移一个时差。
"""
from __future__ import annotations

import datetime as dt
import importlib.metadata as md
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from tyme4py.eightchar import EightChar
from tyme4py.enums import YinYang
from tyme4py.lunar import LunarHour
from tyme4py.sixtycycle import HeavenStem, SixtyCycle
from tyme4py.solar import SolarTime

from . import adjudication as adjudication_layer
from . import derived as derived_layer
from . import judgement as judgement_layer
from . import review as review_layer
from . import verdict as verdict_layer
from . import liunian as liunian_layer
from . import relations, shensha as shensha_layer, timeline as timeline_layer, true_solar_time
from .rules import CHILD_LIMIT_PROVIDERS, resolve

UTC = dt.timezone.utc
BEIJING = dt.timezone(dt.timedelta(hours=8))

LU = {"甲": "寅", "乙": "卯", "丙": "巳", "丁": "午", "戊": "巳",
      "己": "午", "庚": "申", "辛": "酉", "壬": "亥", "癸": "子"}
YANG_REN = {"甲": "卯", "丙": "午", "戊": "午", "庚": "酉", "壬": "子"}
POSITIONS = ("年", "月", "日", "时")


def _st(naive: dt.datetime) -> SolarTime:
    return SolarTime.from_ymd_hms(naive.year, naive.month, naive.day,
                                  naive.hour, naive.minute, naive.second)


def _dt(solar_time: SolarTime) -> dt.datetime:
    return dt.datetime(solar_time.get_year(), solar_time.get_month(), solar_time.get_day(),
                       solar_time.get_hour(), solar_time.get_minute(), solar_time.get_second())


def _add_years(d: dt.datetime, n: int) -> dt.datetime:
    try:
        return d.replace(year=d.year + n)
    except ValueError:
        return d.replace(year=d.year + n, day=28)


def _yin_yang(obj) -> str:
    return "阳" if obj.get_yin_yang() == YinYang.YANG else "阴"


def _public(d: dict) -> dict:
    return {k: v for k, v in d.items() if not k.startswith("_")}


def _pillars_str(ec: EightChar) -> dict:
    return {pos: str(p) for pos, p in zip(POSITIONS, (ec.get_year(), ec.get_month(),
                                                     ec.get_day(), ec.get_hour()))}


def _validate(birth: dict, rules: dict) -> None:
    try:
        dt.datetime.fromisoformat(birth["local_datetime"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"local_datetime 不是合法 ISO 时间：{birth.get('local_datetime')!r}") from exc
    try:
        ZoneInfo(birth["timezone"])
    except (KeyError, ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError(f"未知 IANA 时区：{birth.get('timezone')!r}") from exc

    loc = birth.get("location") or {}
    lon, lat = loc.get("longitude"), loc.get("latitude")
    if rules["true_solar_time_enabled"] and not isinstance(lon, (int, float)):
        raise ValueError("启用真太阳时必须提供出生地经度，不静默退回民用时间")
    for name, value, limit in (("latitude", lat, 90), ("longitude", lon, 180)):
        if value is not None and not (isinstance(value, (int, float)) and -limit <= value <= limit):
            raise ValueError(f"{name}={value!r} 越界，须在 ±{limit} 之间")


def _normalize(birth: dict, rules: dict) -> dict:
    parsed = dt.datetime.fromisoformat(birth["local_datetime"])
    tz = ZoneInfo(birth["timezone"])
    local_naive = parsed.replace(tzinfo=None)
    notes: list[str] = []

    if rules["input_calendar"] == "lunar":
        month = -local_naive.month if birth.get("is_leap_month") else local_naive.month
        lh = LunarHour.from_ymd_hms(local_naive.year, month, local_naive.day,
                                    local_naive.hour, local_naive.minute, local_naive.second)
        converted = _dt(lh.get_solar_time())
        notes.append(f"农历 {local_naive:%Y-%m-%d} → 公历 {converted:%Y-%m-%d}")
        local_naive = converted

    aware = local_naive.replace(tzinfo=tz)
    if aware.replace(fold=1).utcoffset() != aware.utcoffset():
        notes.append("该当地时刻在夏令时回拨中重复出现两次，取 fold=0（较早的一次）")
    utc_aware = aware.astimezone(UTC)
    roundtrip = utc_aware.astimezone(tz).replace(tzinfo=None)
    if roundtrip != local_naive:
        notes.append(f"当地 {local_naive:%Y-%m-%d %H:%M} 在夏令时跳表中不存在，"
                     f"按同一 UTC 瞬间顺延为 {roundtrip:%Y-%m-%d %H:%M}")
        local_naive = roundtrip
        aware = local_naive.replace(tzinfo=tz)
        utc_aware = aware.astimezone(UTC)
    if parsed.tzinfo is not None and parsed.utcoffset() != aware.utcoffset():
        notes.append(f"输入串偏移 {parsed.utcoffset()} 与 IANA 时区在出生时刻的偏移 "
                     f"{aware.utcoffset()} 不一致，以 IANA 时区为准")

    beijing_naive = utc_aware.astimezone(BEIJING).replace(tzinfo=None)
    tst = None
    calc_naive = local_naive
    if rules["true_solar_time_enabled"]:
        tst = true_solar_time.correct(aware, birth["location"]["longitude"])
        calc_naive = dt.datetime.fromisoformat(tst["true_solar_time"])

    return {
        "input_local_time": local_naive.isoformat(sep=" ", timespec="seconds"),
        "normalized_utc_time": utc_aware.isoformat(sep=" ", timespec="seconds"),
        "beijing_time": beijing_naive.isoformat(sep=" ", timespec="seconds"),
        "calculation_local_time": calc_naive.isoformat(sep=" ", timespec="seconds"),
        "timezone": birth["timezone"],
        "utc_offset": str(aware.utcoffset()),
        "true_solar_time_detail": tst,
        "notes": notes,
        "_aware": aware,
        "_local": local_naive,
        "_calc": calc_naive,
        "_beijing": beijing_naive,
    }


def _four_pillars(ctx: dict, rules: dict) -> EightChar:
    local_lh = _st(ctx["_calc"]).get_lunar_hour()
    local_sch = local_lh.get_sixty_cycle_hour()
    bj_sch = _st(ctx["_beijing"]).get_lunar_hour().get_sixty_cycle_hour()

    lunar_month = local_lh.get_lunar_day().get_lunar_month()
    year = (bj_sch.get_year() if rules["year_boundary"] == "lichun"
            else lunar_month.get_lunar_year().get_sixty_cycle())
    month = (bj_sch.get_month() if rules["month_boundary"] == "solar_term_jie"
             else lunar_month.get_sixty_cycle())

    if rules["day_boundary"] == "zi_start":
        day = local_sch.get_day()
    else:
        day = local_lh.get_lunar_day().get_sixty_cycle()

    # 时干一律由所选日柱的日干经五鼠遁推出。tyme4py 的 sect2 provider 在晚子时
    # 保留当日日柱却沿用次日时干，会给出「戊午日甲子时」这类日时不自洽的组合。
    hour_branch = local_sch.get_sixty_cycle().get_earth_branch()
    stem_index = ((day.get_heaven_stem().get_index() % 5) * 2 + hour_branch.get_index()) % 10
    hour = SixtyCycle.from_name(f"{HeavenStem.from_index(stem_index)}{hour_branch}")
    return EightChar(year, month, day, hour)


def _pillar_detail(gz, day_stem, position: str) -> dict:
    hs, eb = gz.get_heaven_stem(), gz.get_earth_branch()
    roles = (("本气", eb.get_hide_heaven_stem_main()),
             ("中气", eb.get_hide_heaven_stem_middle()),
             ("余气", eb.get_hide_heaven_stem_residual()))
    hidden = [
        {"name": str(h), "role": role, "element": str(h.get_element()),
         "ten_star": str(day_stem.get_ten_star(h))}
        for role, h in roles if h is not None
    ]
    return {
        "position": position,
        "ganzhi": str(gz),
        "stem": {"name": str(hs), "element": str(hs.get_element()),
                 "yin_yang": _yin_yang(hs),
                 "ten_star": "日主" if position == "日" else str(day_stem.get_ten_star(hs))},
        "branch": {"name": str(eb), "element": str(eb.get_element()),
                   "yin_yang": _yin_yang(eb), "hidden_stems": hidden,
                   "terrain": str(day_stem.get_terrain(eb))},
        "nayin": str(gz.get_sound()),
    }


def _derived(ec: EightChar) -> dict:
    pillars = [ec.get_year(), ec.get_month(), ec.get_day(), ec.get_hour()]
    day_stem = ec.get_day().get_heaven_stem()
    stems = [p.get_heaven_stem() for p in pillars]
    branches = [p.get_earth_branch() for p in pillars]
    branch_names = [str(b) for b in branches]

    surface: dict[str, int] = {}
    for obj in list(stems) + [b.get_hide_heaven_stem_main() for b in branches]:
        key = str(obj.get_element())
        surface[key] = surface.get(key, 0) + 1
    with_hidden: dict[str, int] = {}
    hidden_stems = [h.get_heaven_stem() for b in branches for h in b.get_hide_heaven_stems()]
    for obj in list(stems) + hidden_stems:
        key = str(obj.get_element())
        with_hidden[key] = with_hidden.get(key, 0) + 1

    lu_branch = LU[str(day_stem)]
    ren_branch = YANG_REN.get(str(day_stem))
    lu_positions = [POSITIONS[i] for i, b in enumerate(branch_names) if b == lu_branch]
    shensha = [{
        "name": "禄神",
        "detail": f"日干{day_stem}禄在{lu_branch}"
                  + ("；月支见禄即建禄" if "月" in lu_positions else ""),
        "positions": lu_positions,
        "present": lu_branch in branch_names,
        "rule_source": "十干禄位固定表",
    }]
    if ren_branch:
        shensha.append({
            "name": "羊刃",
            "detail": f"阳干{day_stem}刃在{ren_branch}",
            "positions": [POSITIONS[i] for i, b in enumerate(branch_names) if b == ren_branch],
            "present": ren_branch in branch_names,
            "rule_source": "阳干羊刃固定表",
        })
    else:
        shensha.append({
            "name": "羊刃", "detail": f"日干{day_stem}为阴干，阴刃取法各家不一，本层不判",
            "positions": [], "present": None, "rule_source": "存疑不判",
        })

    day_ganzhi = str(pillars[2])
    day_kong = {str(x) for x in ec.get_day().get_extra_earth_branches()}
    shensha += shensha_layer.natal(
        str(day_stem), branch_names[0], branch_names[2], branch_names, day_ganzhi, day_kong)

    return {
        "pillar_details": [_pillar_detail(p, day_stem, pos) for p, pos in zip(pillars, POSITIONS)],
        "day_master": {"name": str(day_stem), "element": str(day_stem.get_element()),
                       "yin_yang": _yin_yang(day_stem)},
        "element_count": {"surface": surface, "including_hidden": with_hidden,
                          "note": "仅为字数统计，不等于旺衰结论；旺衰须另按得时得地得势判断"},
        "xun": {"day": str(ec.get_day().get_ten()), "year": str(ec.get_year().get_ten())},
        "kong_wang": {"day": [str(x) for x in ec.get_day().get_extra_earth_branches()],
                      "year": [str(x) for x in ec.get_year().get_extra_earth_branches()]},
        "relations": relations.detect([str(s) for s in stems], branch_names),
        "shensha": shensha,
        "fetal_origin": str(ec.get_fetal_origin()),
        "fetal_breath": str(ec.get_fetal_breath()),
        "own_sign": str(ec.get_own_sign()),
        "body_sign": str(ec.get_body_sign()),
    }


def _jie_around(bj: dt.datetime) -> dict:
    birth = _st(bj)
    term = birth.get_term()
    if not term.is_jie():
        term = term.next(-1)
    prev_jie, next_jie = term, term.next(2)

    def describe(t):
        as_dt = _dt(t.get_julian_day().get_solar_time())
        return {"name": str(t),
                "beijing_time": as_dt.isoformat(sep=" ", timespec="seconds"),
                "minutes_from_birth": round((as_dt - bj).total_seconds() / 60.0, 3)}

    return {"current_term": str(birth.get_term()),
            "prev_jie": describe(prev_jie), "next_jie": describe(next_jie),
            "_prev": prev_jie, "_next": next_jie}


def _luck(ctx: dict, ec: EightChar, gender: str | None, rules: dict, terms: dict) -> dict | None:
    if gender not in ("male", "female"):
        return None
    birth = _st(ctx["_beijing"])
    year_stem = ec.get_year().get_heaven_stem()
    yang = year_stem.get_yin_yang() == YinYang.YANG
    man = gender == "male"
    forward = (yang and man) or (not yang and not man)
    if rules["direction_rule"] == "yang_male_yin_female_backward":
        forward = not forward

    target = terms["_next"] if forward else terms["_prev"]
    provider = CHILD_LIMIT_PROVIDERS[rules["start_age_rule"]]()
    info = provider.get_info(birth, target)
    end_naive = _dt(info.get_end_time())
    interval = abs(target.get_julian_day().get_solar_time().subtract(birth))
    base_age = end_naive.year - birth.get_year() + 1
    tz = ctx["_aware"].tzinfo

    natal_stems = [str(p.get_heaven_stem()) for p in
                   (ec.get_year(), ec.get_month(), ec.get_day(), ec.get_hour())]
    natal_branches = [str(p.get_earth_branch()) for p in
                      (ec.get_year(), ec.get_month(), ec.get_day(), ec.get_hour())]
    day_stem = str(ec.get_day().get_heaven_stem())
    year_branch = natal_branches[0]
    day_branch = natal_branches[2]
    day_kong = {str(x) for x in ec.get_day().get_extra_earth_branches()}

    steps = []
    for i in range(10):
        start_local = _add_years(end_naive, 10 * i).replace(tzinfo=BEIJING).astimezone(tz)
        stop_local = _add_years(end_naive, 10 * i + 10).replace(tzinfo=BEIJING).astimezone(tz)
        gz_text = str(ec.get_month().next(i + 1 if forward else -(i + 1)))
        gz = SixtyCycle.from_name(gz_text)
        detail = _pillar_detail(gz, ec.get_day().get_heaven_stem(), "大运")
        step_relations = [
            item for item in relations.detect(
                natal_stems + [str(gz.get_heaven_stem())],
                natal_branches + [str(gz.get_earth_branch())],
                ("年", "月", "日", "时", "大运"))
            if "大运" in item["positions"]
        ]
        step_shensha = [
            {"name": item["name"], "detail": item["basis"],
             "hit": item["hit"], "rule_source": item["rule_source"]}
            for item in shensha_layer.hits(
                day_stem, year_branch, day_branch, str(gz.get_earth_branch()),
                stem=str(gz.get_heaven_stem()), day_kong=day_kong)
        ]
        steps.append({
            "index": i + 1,
            "ganzhi": gz_text,
            "ten_star": detail["stem"]["ten_star"],
            "hidden_stems": detail["branch"]["hidden_stems"],
            "nayin": detail["nayin"],
            "terrain": detail["branch"]["terrain"],
            "relations": step_relations,
            "shensha": step_shensha,
            "start_age": base_age + 10 * i,
            "end_age": base_age + 10 * i + 9,
            "start_date": start_local.date().isoformat(),
            "end_date": stop_local.date().isoformat(),
            "start_time_local": start_local.isoformat(sep=" ", timespec="seconds"),
        })

    return {
        "gender": gender,
        "direction": "顺排" if forward else "逆排",
        "direction_rule": rules["direction_rule"],
        "direction_basis": f"年干{year_stem}为{_yin_yang(year_stem)}，{'男' if man else '女'}命",
        "start_age_rule": rules["start_age_rule"],
        "start_age_impl": type(provider).__name__,
        "term_used": str(target),
        "term_used_beijing_time": terms["next_jie" if forward else "prev_jie"]["beijing_time"],
        "interval_seconds": interval,
        "interval_readable": f"{interval // 86400}日 {interval % 86400 // 3600}时 "
                             f"{interval % 3600 // 60}分 {interval % 60}秒",
        "converted": {"years": info.get_year_count(), "months": info.get_month_count(),
                      "days": info.get_day_count(), "hours": info.get_hour_count(),
                      "minutes": info.get_minute_count()},
        "start_time_beijing": end_naive.isoformat(sep=" ", timespec="seconds"),
        "start_time_local": end_naive.replace(tzinfo=BEIJING).astimezone(tz).isoformat(sep=" ", timespec="seconds"),
        "age_convention": "虚岁口径：起运公历年 − 出生公历年 + 1",
        "date_convention": "start_date 含当日，end_date 不含（即下一运起始日）；交运精确时刻见 start_time_local",
        "steps": steps,
    }


def _warnings(ctx: dict, terms: dict, ec: EightChar, alt_ec: EightChar,
              other_boundary: str, rules: dict) -> list[dict]:
    out = [{"code": "time_normalization", "message": n} for n in ctx["notes"]]

    nearest = min(abs(terms["prev_jie"]["minutes_from_birth"]),
                  abs(terms["next_jie"]["minutes_from_birth"]))
    if nearest <= rules["solar_term_boundary_minutes"]:
        out.append({"code": "solar_term_boundary",
                    "message": f"距最近节交接仅 {nearest:.1f} 分钟，月柱可能因节气算法或时间修正而变",
                    "minutes": round(nearest, 3)})

    calc = ctx["_calc"]
    minutes_of_day = calc.hour * 60 + calc.minute + calc.second / 60.0
    zi_distance = min(abs(minutes_of_day - 1380), minutes_of_day, 1440 - minutes_of_day)
    if zi_distance <= rules["zi_boundary_minutes"]:
        out.append({"code": "zi_boundary",
                    "message": f"计算时刻距子时边界 {zi_distance:.1f} 分钟，日界规则会改变日柱与时柱",
                    "minutes": round(zi_distance, 3)})

    if str(alt_ec.get_day()) != str(ec.get_day()):
        out.append({"code": "day_boundary_divergence",
                    "message": f"两种日界给出不同日柱：{rules['day_boundary']} → {ec.get_day()}，"
                               f"{other_boundary} → {alt_ec.get_day()}",
                    "alternative_rule": other_boundary})

    if calc.hour == 23:
        out.append({"code": "late_zi_hour_school",
                    "message": "晚子时（23:00–23:59）另有「日柱留当日、时干用次日」一派，"
                               "本引擎不采用：时干一律由所选日柱的日干经五鼠遁推出，保证日时自洽",
                    "adopted": "五鼠遁自洽"})

    tst = ctx["true_solar_time_detail"]
    if tst:
        if calc.date() != ctx["_local"].date():
            out.append({"code": "true_solar_time_changes_day",
                        "message": f"真太阳时修正跨日：民用 {ctx['_local']:%Y-%m-%d %H:%M} → "
                                   f"真太阳时 {calc:%Y-%m-%d %H:%M}，日柱随之改变",
                        "correction_minutes": tst["total_correction_minutes"]})
        civil = _st(ctx["_local"]).get_lunar_hour().get_sixty_cycle_hour().get_sixty_cycle()
        used = _st(calc).get_lunar_hour().get_sixty_cycle_hour().get_sixty_cycle()
        if str(civil) != str(used):
            out.append({"code": "true_solar_time_changes_hour",
                        "message": f"真太阳时修正改变时支：民用 {civil} → 真太阳时 {used}",
                        "correction_minutes": tst["total_correction_minutes"]})
    return out


def cast(payload: dict) -> dict:
    rule_arg = payload.get("rules", "ziping_reference")
    if isinstance(rule_arg, dict):
        rules = resolve(rule_arg.get("rule_set_id", "ziping_reference"), rule_arg.get("overrides"))
    else:
        rules = resolve(rule_arg)

    birth = payload["birth"]
    calendar = birth.get("calendar", "gregorian")
    rules["input_calendar"] = "gregorian" if calendar == "gregorian" else "lunar"
    rules["labels"]["input_calendar"] = "公历" if calendar == "gregorian" else "农历"
    _validate(birth, rules)

    ctx = _normalize(birth, rules)
    ec = _four_pillars(ctx, rules)
    terms = _jie_around(ctx["_beijing"])

    other_boundary = "midnight" if rules["day_boundary"] == "zi_start" else "zi_start"
    alt_ec = _four_pillars(ctx, {**rules, "day_boundary": other_boundary})

    candidates = []
    if str(alt_ec.get_day()) != str(ec.get_day()):
        candidates.append({"changed_rule": {"day_boundary": other_boundary},
                           "pillars": _pillars_str(alt_ec)})

    derived = _derived(ec)
    derived["reading"] = derived_layer.build_reading(derived, rules["rule_set_id"])

    result = {
        "input": payload,
        "rules": rules,
        "normalized_time": _public(ctx),
        "solar_terms": _public(terms),
        "pillars": _pillars_str(ec),
        "derived": derived,
        "luck": _luck(ctx, ec, birth.get("gender"), rules, terms),
        "warnings": _warnings(ctx, terms, ec, alt_ec, other_boundary, rules),
        "candidates": candidates,
        "engine_versions": {n: md.version(n) for n in ("tyme4py", "lunar-python", "astral")},
    }
    result["liunian"] = liunian_layer.build(
        result, birth_year=ctx["_beijing"].year, config=payload.get("liunian"))
    result["timeline"] = timeline_layer.build(result, payload)
    result["derived"]["reading"]["judgement"] = judgement_layer.build(result)
    result["derived"]["reading"]["review"] = review_layer.build(result)
    result["derived"]["reading"]["adjudication"] = adjudication_layer.build(result)
    result["derived"]["reading"]["verdict"] = verdict_layer.build(result, payload.get("verdict"))
    return result
