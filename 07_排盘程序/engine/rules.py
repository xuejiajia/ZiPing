# -*- coding: utf-8 -*-
"""规则配置：加载、校验、回显。

起运换算的可选项对应 tyme4py 的四个真实 provider，不是自造的两种；
`exact_duration` 在草案里指「按真实间隔换算」，但四种传统口径都是三天折一年，
差别只在取整粒度，故不再保留该项。
"""
from __future__ import annotations

import json
from pathlib import Path

from tyme4py.eightchar.provider.impl import (
    China95ChildLimitProvider,
    DefaultChildLimitProvider,
    LunarSect1ChildLimitProvider,
    LunarSect2ChildLimitProvider,
)

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"

OPTIONS = {
    "input_calendar": ["gregorian", "lunar"],
    "year_boundary": ["lichun", "lunar_new_year"],
    "month_boundary": ["solar_term_jie", "lunar_month"],
    "day_boundary": ["midnight", "zi_start"],
    "hour_policy": ["civil_time", "true_solar_time"],
    "direction_rule": [
        "yang_male_yin_female_forward",
        "yang_male_yin_female_backward",
    ],
    "start_age_rule": ["days_div_3_year", "china95", "lunar_sect1", "lunar_sect2"],
}

LABELS = {
    "gregorian": "公历",
    "lunar": "农历",
    "lichun": "立春换年",
    "lunar_new_year": "农历正月初一换年",
    "solar_term_jie": "节气（节）换月",
    "lunar_month": "农历月换月",
    "midnight": "00:00 换日",
    "zi_start": "子初 23:00 换日",
    "civil_time": "当地民用时间",
    "true_solar_time": "真太阳时（经度＋均时差）",
    "yang_male_yin_female_forward": "阳年男／阴年女顺排",
    "yang_male_yin_female_backward": "阳年男／阴年女逆排（反向对照）",
    "days_div_3_year": "三天折一年·秒级（tyme4py 默认）",
    "china95": "三天折一年·分钟截断（元亨利贞口径）",
    "lunar_sect1": "按天数＋时辰数（3天1年·1天4月·1时辰10天）",
    "lunar_sect2": "按分钟数（4320分＝1年）",
}

CHILD_LIMIT_PROVIDERS = {
    "days_div_3_year": DefaultChildLimitProvider,
    "china95": China95ChildLimitProvider,
    "lunar_sect1": LunarSect1ChildLimitProvider,
    "lunar_sect2": LunarSect2ChildLimitProvider,
}


def load_rule_set(rule_set_id: str) -> dict:
    path = CONFIG_DIR / f"rules.{rule_set_id}.json"
    if not path.is_file():
        raise ValueError(f"未知规则集 {rule_set_id}，可用：{available_rule_sets()}")
    return json.loads(path.read_text(encoding="utf-8"))


def available_rule_sets() -> list[str]:
    return sorted(
        p.name[len("rules."):-len(".json")]
        for p in CONFIG_DIR.glob("rules.*.json")
    )


def resolve(rule_set_id: str = "ziping_reference", overrides: dict | None = None) -> dict:
    raw = load_rule_set(rule_set_id)
    calendar = raw.get("calendar", {})
    luck = raw.get("luck", {})
    warn = raw.get("warnings", {})

    rules = {
        "rule_set_id": raw.get("rule_set_id", rule_set_id),
        "version": raw.get("version", "0.0.0"),
        "created_at": raw.get("created_at"),
        "notes": raw.get("notes", ""),
        "input_calendar": calendar.get("input_calendar", "gregorian"),
        "year_boundary": calendar.get("year_boundary", "lichun"),
        "month_boundary": calendar.get("month_boundary", "solar_term_jie"),
        "day_boundary": calendar.get("day_boundary", "midnight"),
        "hour_policy": calendar.get("hour_policy", "civil_time"),
        "direction_rule": luck.get("direction_rule", "yang_male_yin_female_forward"),
        "start_age_rule": luck.get("start_age_rule", "days_div_3_year"),
        "solar_term_boundary_minutes": warn.get("solar_term_boundary_minutes", 120),
        "zi_boundary_minutes": warn.get("zi_boundary_minutes", 120),
    }
    for key, value in (overrides or {}).items():
        if value is None:
            continue
        if key not in OPTIONS:
            raise ValueError(f"未知规则项 {key}")
        rules[key] = value

    for key, allowed in OPTIONS.items():
        if rules[key] not in allowed:
            raise ValueError(f"规则 {key}={rules[key]!r} 不合法，可用：{allowed}")

    rules["true_solar_time_enabled"] = rules["hour_policy"] == "true_solar_time"
    rules["labels"] = {k: LABELS[rules[k]] for k in OPTIONS}
    rules["engine"] = {
        "calendar": "tyme4py（寿星天文历），节气时刻为 UTC+8 naive",
        "year_month_basis": "节气绝对时刻（北京时间）",
        "day_hour_basis": "当地计算时间；日柱按日界取，时干由五鼠遁从日干推，保证日时自洽",
        "day_pillar_anchor": {"date": "1900-01-01", "ganzhi": "甲戌",
                              "note": "两库一致，仅作核对锚点；日柱实际由儒略日推算"},
        "start_age_impl": CHILD_LIMIT_PROVIDERS[rules["start_age_rule"]].__name__,
        "true_solar_time": "engine/true_solar_time.py（经度差＋NOAA 均时差）",
        "cross_check": "lunar-python",
    }
    return rules