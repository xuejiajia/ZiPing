# -*- coding: utf-8 -*-
"""重建 config/城市经度.json：收录全国省 / 地级 / 县级行政区驻地坐标。

数据源：阿里云 DataV.GeoAtlas 行政区划边界数据（areas_v3/bound/all.json），
坐标为行政区驻地（center），用于真太阳时估算与快速填表，不是测绘数据。

用法：
    python tools/build_cities.py            # 联网抓取并重建
    python tools/build_cities.py --offline  # 用 config/行政区划_原始.json 缓存重建
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "config" / "城市经度.json"
RAW = ROOT / "config" / "行政区划_原始.json"
SRC = "https://geo.datav.aliyun.com/areas_v3/bound/all.json"

# 常用置顶：直辖市、省会/首府、计划单列市、港澳台
POPULAR = {
    "北京市", "天津市", "上海市", "重庆市",
    "石家庄市", "太原市", "呼和浩特市", "沈阳市", "长春市", "哈尔滨市",
    "南京市", "杭州市", "合肥市", "福州市", "南昌市", "济南市", "郑州市",
    "武汉市", "长沙市", "广州市", "南宁市", "海口市", "成都市", "贵阳市",
    "昆明市", "拉萨市", "西安市", "兰州市", "西宁市", "银川市", "乌鲁木齐市",
    "大连市", "青岛市", "宁波市", "厦门市", "深圳市",
    "台湾省", "香港特别行政区", "澳门特别行政区",
}

# 台湾省在 DataV 仅有省级点位，补主要市县（坐标为市政府/县治驻地）。
TW_EXTRA = [
    ("台北市", "台湾省", 121.565418, 25.032969),
    ("新北市", "台湾省", 121.465746, 25.012366),
    ("桃园市", "台湾省", 121.300979, 24.993682),
    ("台中市", "台湾省", 120.673648, 24.147736),
    ("台南市", "台湾省", 120.212173, 22.999899),
    ("高雄市", "台湾省", 120.301436, 22.627389),
    ("基隆市", "台湾省", 121.739183, 25.127603),
    ("新竹市", "台湾省", 120.968612, 24.806633),
    ("嘉义市", "台湾省", 120.451987, 23.480075),
    ("宜兰县", "台湾省", 121.753344, 24.754765),
    ("花莲县", "台湾省", 121.606528, 23.991081),
    ("台东县", "台湾省", 121.144383, 22.755753),
    ("南投县", "台湾省", 120.683352, 23.909956),
    ("彰化县", "台湾省", 120.541290, 24.075557),
    ("屏东县", "台湾省", 120.488461, 22.669220),
    ("云林县", "台湾省", 120.540720, 23.709203),
    ("苗栗县", "台湾省", 120.820717, 24.560159),
    ("新竹县", "台湾省", 121.012102, 24.838723),
    ("澎湖县", "台湾省", 119.566120, 23.569356),
]

TIMEZONE_BY_PROVINCE = {
    "台湾省": "Asia/Taipei",
    "香港特别行政区": "Asia/Hong_Kong",
    "澳门特别行政区": "Asia/Macau",
}
DEFAULT_TZ = "Asia/Shanghai"

# 省直辖县级单位（DataV 标为 city，实际由省/自治区直接管辖）
PROVINCE_DIRECT = {
    "仙桃市", "潜江市", "天门市", "神农架林区", "济源市",
    "五指山市", "琼海市", "文昌市", "万宁市", "东方市",
    "定安县", "屯昌县", "澄迈县", "临高县", "白沙黎族自治县",
    "昌江黎族自治县", "乐东黎族自治县", "陵水黎族自治县",
    "保亭黎族苗族自治县", "琼中黎族苗族自治县",
    "石河子市", "阿拉尔市", "图木舒克市", "五家渠市", "北屯市",
    "铁门关市", "双河市", "可克达拉市", "昆玉市", "胡杨河市",
    "新星市", "白杨市",
}

# DataV 中的虚拟汇总条目，不入表
EXCLUDE_NAMES = {"海西蒙古族藏族自治州直辖"}

# 省级简称：用于消歧括注与路径标签
PROVINCE_SUFFIX = ("维吾尔自治区", "壮族自治区", "回族自治区", "特别行政区",
                   "自治区", "省", "市")


def province_short(name: str) -> str:
    for suf in PROVINCE_SUFFIX:
        if name.endswith(suf):
            return name[: -len(suf)]
    return name


def short_city(name: str) -> str:
    for suf in ("市", "地区", "盟"):
        if name.endswith(suf):
            return name[: -len(suf)]
    for suf in ("朝鲜族自治州", "土家族苗族自治州", "苗族侗族自治州",
                "哈尼族彝族自治州", "壮族苗族自治州", "藏族自治州",
                "彝族自治州", "傣族景颇族自治州", "傈僳族自治州",
                "白族自治州", "布依族苗族自治州", "蒙古族藏族自治州",
                "回族自治州", "柯尔克孜自治州", "蒙古自治州",
                "哈萨克自治州", "自治州"):
        if name.endswith(suf):
            return name[: -len(suf)]
    return name


def level_label(p: dict, prov_short: str, city_abbr: str) -> str:
    """下拉灰字：层级标签，便于同名区分。"""
    name = p["name"]
    if p["level"] == "province":
        if name.endswith("特别行政区"):
            return "特别行政区"
        if name.endswith("自治区"):
            return "自治区"
        if name.endswith("市"):
            return "直辖市"
        return "省"
    if p["level"] == "city":
        if p.get("adcode") is None:
            return "台湾 · 市县"
        if name in PROVINCE_DIRECT:
            return f"{prov_short} · 省直辖县级" if prov_short else "省直辖县级"
        if name.endswith("市"):
            kind = "地级市"
        elif "自治州" in name:
            kind = "自治州"
        elif name.endswith("地区"):
            kind = "地区"
        elif name.endswith("盟"):
            kind = "盟"
        else:
            kind = "地级"
        return f"{prov_short} · {kind}" if prov_short else kind
    if name == "神农架林区":
        kind = "林区"
    elif name.endswith("市"):
        kind = "县级市"
    elif name.endswith("区"):
        kind = "市辖区"
    elif name.endswith("县"):
        kind = "县"
    elif name.endswith("旗"):
        kind = "旗"
    else:
        kind = "县级"
    if city_abbr:
        return f"{prov_short} · {city_abbr} · {kind}"
    return f"{prov_short} · {kind}" if prov_short else kind


def fetch() -> list[dict]:
    req = urllib.request.Request(SRC, headers={"User-Agent": "ziping-paipan/1.0"})
    with urllib.request.urlopen(req, timeout=90) as resp:
        return json.loads(resp.read().decode("utf-8"))


def load_raw(offline: bool) -> list[dict]:
    if offline:
        return json.loads(RAW.read_text(encoding="utf-8"))["items"]
    items = fetch()
    slim = [{"adcode": it["adcode"], "name": it["name"], "level": it["level"],
             "parent": it.get("parent"), "lng": it["lng"], "lat": it["lat"]}
            for it in items]
    RAW.write_text(json.dumps({"source": SRC, "fetched_at": date.today().isoformat(),
                               "items": slim}, ensure_ascii=False, indent=0),
                   encoding="utf-8")
    return slim


def build(offline: bool) -> dict:
    raw = load_raw(offline)
    by_code = {it["adcode"]: it for it in raw}
    places = []
    for it in raw:
        if it["level"] == "country":
            continue
        if not it["name"] or it["name"] in EXCLUDE_NAMES or it["lng"] is None or it["lat"] is None:
            continue
        if float(it["lng"]) == 0 or float(it["lat"]) == 0:
            continue
        parent = by_code.get(it.get("parent") or 0)
        province, city = None, None
        if it["level"] == "province":
            province = None
        elif it["level"] == "city":
            province = parent
        else:  # district
            if parent and parent["level"] == "city":
                city = parent
                province = by_code.get(parent.get("parent") or 0)
            else:  # 直辖市 / 港澳下的区
                province, city = parent, None
        places.append({**it, "province": province, "city": city})

    # 台湾补充市县（挂在台湾省下）
    tw = next((p for p in places if p["name"] == "台湾省"), None)
    if tw:
        for name, prov, lng, lat in TW_EXTRA:
            places.append({"adcode": None, "name": name, "level": "city",
                           "lng": lng, "lat": lat,
                           "province": tw, "city": None})

    # 重名消歧：全局同名 → 加省级简称；同省同名 → 加地级简称
    name_count = {}
    for p in places:
        name_count[p["name"]] = name_count.get(p["name"], 0) + 1

    records = []
    for p in places:
        prov = p["province"]
        prov_name = prov["name"] if prov else (p["name"] if p["level"] == "province" else "")
        prov_short = province_short(prov_name) if prov_name else ""
        city = p["city"]
        city_name = city["name"] if city else ""
        city_abbr = short_city(city_name) if city_name else ""
        tz = TIMEZONE_BY_PROVINCE.get(prov_name, DEFAULT_TZ)
        label = level_label(p, prov_short, city_abbr)

        if p["level"] == "province":
            display = p["name"]
        else:
            display = p["name"]

        if name_count[p["name"]] > 1:
            if p["level"] == "district" and city_abbr:
                display = f"{p['name']}（{prov_short}{city_abbr}）"
            else:
                display = f"{p['name']}（{prov_short}）"

        records.append({
            "name": p["name"],
            "display": display,
            "province": prov_name,
            "parent_name": city_name,
            "level": p["level"],
            "label": label,
            "latitude": round(float(p["lat"]), 6),
            "longitude": round(float(p["lng"]), 6),
            "timezone": tz,
            "popular": p["name"] in POPULAR,
            "adcode": p["adcode"],
        })

    # 唯一性校验：display 必须唯一
    seen = {}
    for r in records:
        key = r["display"]
        seen[key] = seen.get(key, 0) + 1
    dup = {k: v for k, v in seen.items() if v > 1}
    if dup:
        raise SystemExit(f"display 仍重名，需再消歧：{list(dup.items())[:10]}")

    records.sort(key=lambda r: (0 if r["popular"] else 1,
                                r["adcode"] if r["adcode"] is not None else 710100))
    counts = {"province": sum(1 for r in records if r["level"] == "province"),
              "city": sum(1 for r in records if r["level"] == "city"),
              "district": sum(1 for r in records if r["level"] == "district")}

    return {
        "schema_version": "2.0",
        "updated_at": date.today().isoformat(),
        "source": f"阿里云 DataV.GeoAtlas 行政区划边界（{SRC}），坐标为行政区驻地；"
                  "台湾市县为公开驻地坐标补充。不是测绘数据。",
        "source_url": SRC,
        "attribution": "© DataV.GeoAtlas（自然资源部标准地图底图）",
        "default_timezone": DEFAULT_TZ,
        "source_note": (
            f"收录全国省级 {counts['province']}、地级 {counts['city']}、"
            f"县级 {counts['district']} 共 {len(records)} 个行政区驻地坐标，"
            "供真太阳时估算与快速填表。坐标为政府驻地近似点，非测绘数据；"
            "出生地精确到乡镇或需高精度时，请手填经度。"
        ),
        "counts": counts,
        "cities": [{k: v for k, v in r.items() if k != "adcode"} for r in records],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="重建城市坐标表")
    ap.add_argument("--offline", action="store_true", help="用本地原始缓存，不联网")
    args = ap.parse_args()
    data = build(args.offline)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"写入 {OUT}：{len(data['cities'])} 条 "
          f"（省级 {data['counts']['province']} / 地级 {data['counts']['city']} / "
          f"县级 {data['counts']['district']}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
