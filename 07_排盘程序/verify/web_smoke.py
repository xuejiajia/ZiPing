# -*- coding: utf-8 -*-
"""对已启动的本地网页做 HTTP 冒烟测试。"""
from __future__ import annotations

import argparse
import http.client
import json
from urllib.parse import quote, urlsplit

VALID = {
    "birth": {
        "local_datetime": "1990-02-04T23:30:00",
        "calendar": "gregorian",
        "timezone": "Asia/Shanghai",
        "location": {"name": "上海", "latitude": 31.2304, "longitude": 121.4737},
        "gender": "male",
    },
    "rules": "ziping_reference",
}
CONG_HUA = {
    "birth": {
        "local_datetime": "2024-02-06T12:00:00",
        "calendar": "gregorian",
        "timezone": "Asia/Shanghai",
        "location": {"name": "北京", "latitude": 39.9042, "longitude": 116.4074},
        "gender": "male",
    },
    "rules": "ziping_reference",
}
LIUNIAN = json.loads(json.dumps(CONG_HUA))
LIUNIAN["liunian"] = {"start_year": 2026, "end_year": 2035}


def request(base, method, path, body=None, headers=None):
    parts = urlsplit(base)
    conn = http.client.HTTPConnection(parts.hostname, parts.port, timeout=30)
    payload = None if body is None else body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode("utf-8")
    conn.request(method, path, body=payload, headers=headers or {})
    response = conn.getresponse()
    data = response.read()
    result = response.status, dict(response.getheaders()), data
    conn.close()
    return result


def declared_length_request(base, length):
    parts = urlsplit(base)
    conn = http.client.HTTPConnection(parts.hostname, parts.port, timeout=30)
    conn.putrequest("POST", "/api/cast")
    conn.putheader("Content-Type", "application/json")
    conn.putheader("Content-Length", str(length))
    conn.endheaders()
    response = conn.getresponse()
    result = response.status, dict(response.getheaders()), response.read()
    conn.close()
    return result


def expect(name, condition, detail=""):
    if not condition:
        raise AssertionError(f"{name}失败：{detail}")
    print(f"PASS {name}")


def main():
    parser = argparse.ArgumentParser(description="本地网页 HTTP 冒烟测试")
    parser.add_argument("--base-url", default="http://127.0.0.1:8765")
    args = parser.parse_args()

    status, headers, body = request(args.base_url, "GET", "/")
    expect("首页", status == 200 and "子平排盘台" in body.decode("utf-8"))
    expect("CSP", "default-src 'self'" in headers.get("Content-Security-Policy", ""))
    expect("禁止嵌入", headers.get("X-Frame-Options") == "DENY")
    expect("静态资源版本号已升", "?v=20261127a" in body.decode("utf-8"))
    expect("断语开关入口", 'id="verdict-enabled"' in body.decode("utf-8"))

    status, _, body = request(args.base_url, "GET", "/api/config")
    config = json.loads(body)
    expect("配置接口", status == 200 and "ziping_reference" in config["rule_sets"]
           and "alternative_comparison" in config["rule_sets"])

    cities = config.get("cities") or []
    names = [c.get("display") or c.get("name") for c in cities]
    expect("全国行政区坐标表完整",
           len(cities) >= 3000
           and all(c.get("latitude") and c.get("longitude") and c.get("timezone")
                   and c.get("label") for c in cities)
           and len(set(names)) == len(names),
           detail=f"{len(cities)} 条，重名 display 0")
    expect("省市县三级与常用置顶",
           sum(1 for c in cities if c.get("level") == "province") >= 34
           and sum(1 for c in cities if c.get("level") == "city") >= 360
           and sum(1 for c in cities if c.get("level") == "district") >= 2800
           and {"北京市", "郑州市", "义乌市", "巩义市", "台北市", "中西区"} <= set(names)
           and cities[0].get("popular") is True,
           detail=f"省级/地级/县级计数与抽样命中")

    status, headers, body = request(args.base_url, "POST", "/api/cast", VALID,
                                   {"Content-Type": "application/json"})
    result = json.loads(body)
    expect("正常排盘", status == 200 and result["pillars"] == {
        "年": "庚午", "月": "戊寅", "日": "庚子", "时": "丙子"})
    expect("流年默认范围", status == 200 and result["liunian"]["count"] == 10
           and result["liunian"]["source"] == "default_current_decade"
           and result["liunian"]["boundary_label"] == "立春")
    reading = result["derived"]["reading"]
    expect("候选格局与调候", status == 200 and reading["available"]
           and reading["pattern"]["candidates"]
           and all(item["citations"] for item in reading["pattern"]["candidates"])
           and reading["climate"]["scope"] in ("exact", "combined", "inline", "missing"))
    expect("从化字段", reading["conghua"]["available"]
           and isinstance(reading["conghua"]["triggered"], bool)
           and isinstance(reading["conghua"]["transformations"], list))
    expect("候选带行号引用", all(
        citation["source"]["line_start"] > 0
        for item in reading["pattern"]["candidates"] for citation in item["citations"]))
    expect("旺衰与病药", reading["strength"]["verdict"] in ("偏强", "偏弱", "接近中和")
           and reading["bingyao"]["available"]
           and (reading["bingyao"].get("applicable") or reading["bingyao"].get("reason")))
    expect("API 安全头", headers.get("X-Content-Type-Options") == "nosniff"
           and headers.get("Cache-Control") == "no-store")

    status, _, body = request(args.base_url, "POST", "/api/cast", CONG_HUA,
                              {"Content-Type": "application/json"})
    cong = json.loads(body)
    cg = cong["derived"]["reading"]["conghua"]
    expect("从化候选", status == 200 and cg["triggered"] and cg["follow"]
           and cg["follow"]["type"] == "从势格"
           and cg["citations"] and cg["caveats"],
           detail=str(cg.get("basis")))

    status, _, body = request(args.base_url, "POST", "/api/cast", LIUNIAN,
                              {"Content-Type": "application/json"})
    ln = json.loads(body).get("liunian") or {}
    rows = {row["year"]: row for row in ln.get("rows", [])}
    expect("流年逐年表", status == 200 and ln.get("count") == 10
           and rows.get(2026, {}).get("ganzhi") == "丙午"
           and rows.get(2033, {}).get("luck_status") == "交运年"
           and any(item["type"] == "六冲" for item in rows.get(2026, {}).get("relations", {}).get("natal", [])),
           detail=f"count={ln.get('count')} years={sorted(rows)}")

    bad_timezone = json.loads(json.dumps(VALID))
    bad_timezone["birth"]["timezone"] = "Not/AZone"
    status, _, body = request(args.base_url, "POST", "/api/cast", bad_timezone,
                              {"Content-Type": "application/json"})
    expect("未知时区返回 400", status == 400 and "时区" in json.loads(body)["error"])

    bad_liunian = json.loads(json.dumps(VALID))
    bad_liunian["liunian"] = {"start_year": 2030, "end_year": 2029}
    status, _, body = request(args.base_url, "POST", "/api/cast", bad_liunian,
                              {"Content-Type": "application/json"})
    expect("流年范围倒置返回 400", status == 400 and "end_year" in json.loads(body)["error"])

    status, _, body = request(args.base_url, "POST", "/api/cast", b"{bad json",
                             {"Content-Type": "application/json"})
    expect("坏 JSON 返回 400", status == 400 and "JSON" in json.loads(body)["error"])

    status, _, body = request(args.base_url, "POST", "/api/cast", VALID,
                              {"Content-Type": "text/plain"})
    expect("错误媒体类型返回 415", status == 415)

    status, _, body = declared_length_request(args.base_url, 256 * 1024 + 1)
    expect("超大请求体返回 413", status == 413)

    status, _, body = request(args.base_url, "POST", "/api/cast", b"",
                              {"Content-Type": "application/json"})
    expect("空请求体返回 413", status == 413)

    status, _, _ = request(args.base_url, "GET", "/missing")
    expect("未知页面返回 404", status == 404)
    status, _, _ = request(args.base_url, "POST", "/missing", VALID,
                           {"Content-Type": "application/json"})
    expect("未知接口返回 404", status == 404)

    status, _, body = request(args.base_url, "GET", "/")
    expect("查原文入口", 'id="lore"' in body.decode("utf-8") and "查原文" in body.decode("utf-8"))

    status, _, body = request(args.base_url, "GET", "/api/facets")
    facets = json.loads(body)
    school_ids = {item["id"] for item in facets.get("schools", [])}
    expect("检索 facets", status == 200 and school_ids == {
        "geju", "wangshuai", "tiaohou", "bingyao", "gufa", "xingming", "jichu"}, detail=str(school_ids))

    status, _, body = request(args.base_url, "POST", "/api/search",
                              {"q": "伤官见官", "top": 4}, {"Content-Type": "application/json"})
    hits = json.loads(body)["hits"]
    expect("检索 POST", status == 200 and len(hits) >= 2
           and any("子平真诠" in hit["book"] for hit in hits)
           and all(hit["line_start"] > 0 and "L" in hit["citation"] for hit in hits)
           and all(hit.get("text_sim") for hit in hits),
           detail=str(hits[:1]))

    status, _, body = request(args.base_url, "GET",
                              f"/api/search?q={quote('夹禄')}&top=3")
    get_hits = json.loads(body)["hits"]
    expect("检索 GET 与繁简归一", status == 200 and get_hits
           and any("夹" in hit["text"] or "夾" in hit["text"] for hit in get_hits),
           detail=str(get_hits[:1]))

    status, _, body = request(args.base_url, "POST", "/api/search", {"q": "  "},
                              {"Content-Type": "application/json"})
    expect("空检索词返回 400", status == 400 and "查询" in json.loads(body)["error"])

    status, _, body = request(args.base_url, "POST", "/api/search", {"q": "伤官", "top": "abc"},
                              {"Content-Type": "application/json"})
    expect("检索参数错误返回 400", status == 400)

    status, _, body = request(args.base_url, "POST", "/api/context", VALID,
                              {"Content-Type": "application/json"})
    ctx = json.loads(body)
    expect("检索上下文", status == 200 and len(ctx["groups"]) >= 10 and len(ctx["passages"]) >= 10
           and ctx["markdown"].startswith("#") and "《" in ctx["markdown"],
           detail=f"groups={len(ctx.get('groups', []))} passages={len(ctx.get('passages', []))}")
    expect("上下文引用可回查", all(p["line_start"] > 0 and p["line_end"] >= p["line_start"]
                                for p in ctx["passages"]))
    expect("上下文分流派", len({g["school"] for g in ctx["groups"]}) >= 4,
           detail=str(sorted({g["school"] for g in ctx["groups"]})))

    status, _, body = request(args.base_url, "POST", "/api/context", {"birth": {}},
                              {"Content-Type": "application/json"})
    expect("上下文坏输入返回 400", status == 400)

    status, headers, body = request(args.base_url, "POST", "/api/ai-input", CONG_HUA,
                                    {"Content-Type": "application/json"})
    ai = json.loads(body)
    expect("AI 输入包", status == 200 and ai["coverage"]["sections"] == 8
           and len(ai["sections"]) == 8 and len(ai["outline"]) == 8
           and ai["coverage"]["passages"] >= 6
           and ai["coverage"]["liunian_years"] == 10
           and ai["prompt"].count("## ") >= 9
           and "## 附录：检索原文" in ai["prompt"]
           and "- 流年：" in ai["prompt"]
           and "从化候补" in ai["prompt"], detail=str(ai.get("coverage")))
    expect("AI 输入包引用", all(
        item.get("citation") and item.get("chunk_id") and item.get("line_start", 0) > 0
        for item in ai["retrieval"]["passages"]))
    expect("AI 输入包安全头", headers.get("Cache-Control") == "no-store")

    status, _, body = request(args.base_url, "POST", "/api/ai-input",
                              {"birth": CONG_HUA["birth"], "per_query": 0},
                              {"Content-Type": "application/json"})
    expect("AI 输入包参数错误返回 400", status == 400)

    status, headers, body = request(args.base_url, "POST", "/api/interpret",
                                    {"payload": CONG_HUA, "provider": "mock"},
                                    {"Content-Type": "application/json"})
    interpretation = json.loads(body)
    expect("解释层 mock 八段", status == 200
           and interpretation["provider"] == "mock"
           and interpretation["is_mock"]
           and len(interpretation["sections"]) == 8
           and len(interpretation["citations"]) >= 8
           and interpretation["coverage"]["unsupported"] == 0
           and interpretation["sections"][0]["title"] == "输入与规则核对"
           and interpretation["sections"][7]["title"] == "综合意见",
           detail=str(interpretation.get("coverage")))
    expect("解释层引用可回查", all(
        item.get("chunk_id") and item.get("citation") and item.get("quote")
        and item.get("supported") for item in interpretation["citations"]))
    expect("解释层安全头", headers.get("Cache-Control") == "no-store")

    status, _, body = request(args.base_url, "POST", "/api/interpret",
                              {"payload": CONG_HUA, "provider": "bad"},
                              {"Content-Type": "application/json"})
    expect("解释层 provider 错误返回 400", status == 400)

    # ---- 复核层（结构登记，非断语） ----
    rv = reading.get("review") or {}
    expect("复核层可用", rv.get("available")
           and len((rv.get("kin") or {}).get("variants") or []) == 3
           and len((rv.get("preference") or {}).get("systems") or []) == 4
           and rv.get("boundary", {}).get("no_unique_yongshen"),
           detail=str(rv.get("reason")))

    # ---- 断语层（默认关闭 / 男命开启 / 女命规则集 / 流月应期） ----
    expect("断语层默认关闭", not (reading.get("verdict") or {}).get("enabled"))
    v_payload = json.loads(json.dumps(LIUNIAN))
    v_payload["birth"] = {
        "local_datetime": "1992-11-27T18:00:00", "calendar": "gregorian",
        "timezone": "Asia/Shanghai",
        "location": {"name": "郑州", "latitude": 34.7466, "longitude": 113.6254},
        "gender": "male",
    }
    v_payload["verdict"] = {"enabled": True}
    status, _, body = request(args.base_url, "POST", "/api/cast", v_payload,
                              {"Content-Type": "application/json"})
    vv = json.loads(body)["derived"]["reading"]["verdict"]
    expect("断语层男命开启", status == 200 and vv.get("available")
           and vv.get("gender_ruleset") == "male"
           and len(vv.get("topics") or []) == 9
           and any(r["id"] == "cai_duo_shen_ruo" for r in vv.get("matched") or [])
           and vv.get("boundary", {}).get("fact") is False,
           detail=str(vv.get("reason")))

    f_payload = json.loads(json.dumps(v_payload))
    f_payload["birth"]["gender"] = "female"
    status, _, body = request(args.base_url, "POST", "/api/cast", f_payload,
                              {"Content-Type": "application/json"})
    fv = json.loads(body)["derived"]["reading"]["verdict"]
    expect("断语层女命规则集", status == 200 and fv.get("available")
           and fv.get("gender_ruleset") == "female"
           and any(r["id"] == "nv_guan_sha_wei_fu" for r in fv.get("matched") or [])
           and not any(r["id"] == "cai_duo_shen_ruo" for r in fv.get("matched") or []),
           detail=str(fv.get("reason")))

    m_payload = json.loads(json.dumps(v_payload))
    m_payload["fine_time"] = {"liuyue": {"year": 2027, "months": 14}}
    status, _, body = request(args.base_url, "POST", "/api/cast", m_payload,
                              {"Content-Type": "application/json"})
    mv = json.loads(body)["derived"]["reading"]["verdict"]
    expect("断语层流月应期候补", status == 200
           and (mv.get("timing") or {}).get("month_count", 0) > 0
           and all(m.get("grade", "").startswith("应期候补") for m in mv["timing"]["months"]),
           detail=str((mv.get("timing") or {}).get("month_count")))

    d_payload = json.loads(json.dumps(v_payload))
    d_payload["fine_time"] = {"liuyue": {"year": 2027, "months": 14},
                              "liuri": {"start_date": "2027-01-01", "days": 40}}
    status, _, body = request(args.base_url, "POST", "/api/cast", d_payload,
                              {"Content-Type": "application/json"})
    dv = json.loads(body)["derived"]["reading"]["verdict"]
    dt = dv.get("timing") or {}
    expect("断语层流日应期候补", status == 200 and dt.get("day_count", 0) > 0
           and dt.get("day_count", 0) <= 10
           and all(d.get("grade", "").startswith("应期候补") for d in dt["days"])
           and all(d.get("citations") for d in dt["days"]),
           detail=str(dt.get("day_count")))

    status, _, body = request(args.base_url, "GET", "/app.js?v=20261127a")
    js = body.decode("utf-8")
    expect("断语/复核面板已接入", "function renderVerdict" in js
           and "function renderReview" in js
           and "payload.verdict = { enabled: true }" in js
           and "timing.days" in js
           and "rv.rescue" in js)

    status, _, body = request(args.base_url, "POST", "/api/cast", v_payload,
                              {"Content-Type": "application/json"})
    rr = json.loads(body)["derived"]["reading"]
    hh_items = rr["judgement"]["hehua"].get("items") or []
    expect("救应得力与合化分级接入", rr["review"]["rescue"]["available"] is True
           and rr["review"]["rescue"].get("overall")
           and hh_items and "checklist" in hh_items[0]
           and "transform_strength" in hh_items[0])

    print("HTTP 冒烟测试全部通过")


if __name__ == "__main__":
    main()
