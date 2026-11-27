# -*- coding: utf-8 -*-
"""真太阳时修正：经度差 ＋ 均时差。

计算走 UTC 路径（UTC + 经度*4分 + 均时差），标准经线只用于回显，
不参与计算，避免把某条经线写死成全球默认。
"""
from __future__ import annotations

import datetime as dt

from astral.julian import julianday, julianday_to_juliancentury
from astral.sun import eq_of_time

EOT_ALGORITHM = "NOAA solar position equations, astral 3.2 eq_of_time()"
EOT_SIGN = "apparent_minus_mean"


def equation_of_time_minutes(utc_naive: dt.datetime) -> float:
    """均时差（分钟），符号为「视太阳 − 平太阳」：11 月为正，2 月为负。"""
    return eq_of_time(julianday_to_juliancentury(julianday(utc_naive)))


def correct(utc_aware: dt.datetime, longitude: float) -> dict:
    """把出生 UTC 时刻修正为出生地真太阳时（ naive 当地钟表读数）。"""
    utc_naive = utc_aware.astimezone(dt.timezone.utc).replace(tzinfo=None)
    offset_hours = utc_aware.utcoffset().total_seconds() / 3600.0
    standard_meridian = offset_hours * 15.0

    eot = equation_of_time_minutes(utc_naive)
    true_solar = utc_naive + dt.timedelta(minutes=longitude * 4.0 + eot)
    civil_local = utc_naive + dt.timedelta(hours=offset_hours)

    longitude_correction = (longitude - standard_meridian) * 4.0
    return {
        "enabled": True,
        "longitude": longitude,
        "utc_offset_hours": offset_hours,
        "standard_meridian": standard_meridian,
        "standard_meridian_source": "出生时刻实际 UTC 偏移 × 15",
        "longitude_correction_minutes": round(longitude_correction, 4),
        "equation_of_time_minutes": round(eot, 4),
        "total_correction_minutes": round(longitude_correction + eot, 4),
        "civil_local_time": civil_local.isoformat(sep=" ", timespec="seconds"),
        "true_solar_time": true_solar.isoformat(sep=" ", timespec="seconds"),
        "eot_algorithm": EOT_ALGORITHM,
        "eot_sign_convention": EOT_SIGN,
    }