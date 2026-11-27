# -*- coding: utf-8 -*-
"""扩展功能回归：细时间粒度、判断层补细、模型配置、真实模型链路、追问与评分。

    python verify/extension_check.py --report
    python verify/extension_check.py --report --with-server http://127.0.0.1:8766

模型联调用进程内的 OpenAI 兼容 mock 服务，不依赖外部凭据、不联网、不写真实配置：
临时目录覆盖 model_config / session_store 的存储路径，测试结束自动恢复。
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
LIB = ROOT.parent / "08_检索库"
if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))

import jsonschema  # noqa: E402
from engine import case_ratings, cast, model_config, session_store  # noqa: E402
from engine.interpret import build_followup, build_interpretation  # noqa: E402

REPORT = ROOT / "verify" / "reports" / "扩展功能校验报告.md"
RESULTS: list[tuple[str, bool, str]] = []


def check(name: str):
    def deco(fn):
        def wrapper(*args, **kwargs):
            print(f"[运行] {name} …", flush=True)
            try:
                detail = fn(*args, **kwargs)
                RESULTS.append((name, True, str(detail)))
                return detail
            except AssertionError as exc:
                RESULTS.append((name, False, str(exc)))
            except Exception as exc:  # noqa: BLE001
                RESULTS.append((name, False, f"{type(exc).__name__}: {exc}"))
            return None
        return wrapper
    return deco


BASE = {
    "birth": {
        "local_datetime": "1990-02-04T23:30:00", "calendar": "gregorian",
        "timezone": "Asia/Shanghai",
        "location": {"name": "上海", "latitude": 31.2304, "longitude": 121.4737},
        "gender": "male",
    },
    "rules": "ziping_reference",
}

# ---- 进程内的 OpenAI 兼容 mock 服务 ----

MODEL_RESPONSE: dict = {}
SEEN_REQUESTS: list[dict] = []


class MockModel(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length).decode("utf-8"))
        SEEN_REQUESTS.append({"path": self.path, "auth": self.headers.get("Authorization"),
                              "model": body.get("model"), "messages": body.get("messages")})
        content = json.dumps(MODEL_RESPONSE, ensure_ascii=False)
        payload = json.dumps({"choices": [{"message": {"content": content}}]},
                             ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args):
        pass


def _minimal_ai_input() -> dict:
    cite = {
        "citation": "《子平真诠评注》·卷一·论用神·L1",
        "chunk_id": "ziping_zhenquan_pingzhu#0001",
        "line_start": 1, "line_end": 3, "quote": "八字用神，专求月令",
    }
    return {
        "sections": [{"number": i, "title": f"第{i}段"} for i in range(1, 9)],
        "prompt": "测试用输入包：只复述，不推断。",
        "retrieval": {"available": True, "passages": [cite], "groups": []},
        "derived": {"pattern": {"candidates": []}, "climate": {},
                    "bingyao": {}, "conghua": {}, "strength": {}},
        "coverage": {"liunian_years": 10},
        "source_manifest": {"test": True},
    }


def _eight_sections(evidence: list[dict], fake: bool = False) -> dict:
    return {"sections": [
        {"number": i, "title": f"第{i}段", "summary": f"第{i}段复述，不构成结论。",
         "confidence": "medium", "evidence": (evidence if i == 3 else []),
         "disputes": [], "caveats": []}
        for i in range(1, 9)
    ]}


def _http(url: str, method: str = "GET", body: dict | None = None):
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json",
                                          "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=45) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def run_unit(tmp: Path) -> tuple[ThreadingHTTPServer, threading.Thread, str]:
    """返回 mock 模型服务与其地址；同时把本机存储指向临时目录。"""
    model_config.CONFIG_DIR = tmp
    model_config.CONFIG_FILE = tmp / "model.local.json"
    session_store.STORE = tmp / "sessions.json"
    case_ratings.STORE = tmp / "case_ratings.json"
    server = ThreadingHTTPServer(("127.0.0.1", 0), MockModel)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread, f"http://127.0.0.1:{server.server_address[1]}/v1"


@check("细时间粒度：默认关闭、开启后三层齐全")
def t_timeline():
    plain = cast(BASE)
    assert plain["timeline"]["enabled"] == {"xiaoyun": False, "liuyue": False, "liuri": False}
    payload = dict(BASE)
    payload["fine_time"] = {"xiaoyun": True, "liuyue": {"year": 2026, "months": 14},
                            "liuri": {"start_date": "2026-02-04", "days": 5}}
    result = cast(payload)
    xy, ly, lr = (result["timeline"][k] for k in ("xiaoyun", "liuyue", "liuri"))
    assert xy["available"] and 1 <= xy["count"] <= 12, xy
    assert ly["available"] and ly["count"] == 14
    assert lr["available"] and lr["count"] == 5
    assert ly["rows"][0]["ganzhi"] == "庚寅", ly["rows"][0]
    assert ly["rows"][12]["year_stem"] != ly["rows"][0]["year_stem"], "跨立春未换年干"
    assert lr["rows"][0]["ganzhi"] == "己酉", lr["rows"][0]
    return f"小运 {xy['count']} 步 / 流月 {ly['count']} 月（跨年换干正确）/ 流日 {lr['count']} 天"


@check("细时间粒度：上限与非法输入")
def t_timeline_limits():
    for bad in ({"liuyue": {"months": 25}}, {"liuri": {"days": 91}},
                {"liuri": {"start_date": "不是日期"}}):
        payload = dict(BASE)
        payload["fine_time"] = bad
        try:
            cast(payload)
        except ValueError:
            continue
        raise AssertionError(f"未拦截非法输入：{bad}")
    return "3 类越界输入均被 ValueError 拦截"


@check("细时间粒度：输出 schema 与日界口径")
def t_timeline_schema():
    payload = dict(BASE)
    payload["fine_time"] = {"xiaoyun": True, "liuyue": True, "liuri": {"days": 3}}
    payload["rules"] = {"rule_set_id": "ziping_reference", "overrides": {"day_boundary": "zi_start"}}
    result = cast(payload)
    schema = json.loads((ROOT / "schema" / "排盘输出.schema.json").read_text(encoding="utf-8"))
    jsonschema.validate(result, schema)
    assert result["timeline"]["liuri"]["day_boundary"] == "zi_start"
    assert result["timeline"]["liuri"]["rows"][0]["start_time_local"].endswith("23:00:00")
    return "jsonschema 通过；子初换日 23:00 起算"


@check("判断层补细：三块齐全且不改写格局")
def t_judgement():
    result = cast(BASE)
    j = result["derived"]["reading"]["judgement"]
    assert j["available"] and all(k in j for k in ("activation", "position", "hehua"))
    assert j["activation"]["count"] >= 0 and j["position"]["count"] >= 1
    assert all(item.get("grade") == "规则命中（非吉凶断语）"
               for item in j["activation"]["items"]), "引动条目未标注非断语"
    statuses = [c.get("judgement", {}).get("status")
                for c in result["derived"]["reading"]["pattern"]["candidates"]]
    assert all(s is not None for s in statuses), "格局 status 被改写"
    cites = j["activation"]["citations"] + [c for i in j["position"]["items"] for c in i["citations"]]
    assert all(c.get("citation") for c in cites if cites), "引文缺 citation"
    return (f"引动 {j['activation']['count']} 条 / 位置 {j['position']['count']} 条 / "
            f"合化 {j['hehua']['count']} 条；格局 status 未变")


@check("细粒度与判断层补细进入 AI 输入包")
def t_ai_input_layers():
    from engine.ai_input import _appendix, build_ai_input
    payload = dict(BASE)
    payload["fine_time"] = {"xiaoyun": True, "liuyue": {"year": 2026, "months": 6},
                            "liuri": {"start_date": "2026-02-04", "days": 3}}
    result = cast(payload)
    ai = build_ai_input(result, None, max_passages=6)
    prompt = ai["prompt"]
    assert "细时间粒度" in prompt and "小运" in prompt and "流月" in prompt and "流日" in prompt
    assert "判断层补细" in prompt and "岁运引动" in prompt and "位置轻重" in prompt
    assert ai["coverage"]["liuyue_months"] == 6 and ai["coverage"]["liuri_days"] == 3
    assert ai["coverage"]["activation_hits"] >= 1
    assert "不得据单月单日干支断吉凶" in prompt
    schema = json.loads((ROOT / "schema" / "AI输入包.schema.json").read_text(encoding="utf-8"))
    jsonschema.validate(ai, schema)
    hit = {"citation": "《子平真诠评注》·8、论用神·L1153",
           "chunk_id": "ziping_zhenquan_pingzhu#0163", "line_start": 1153,
           "line_end": 1153, "text": "八字用神，专求月令", "role_label": "首选本"}
    appendix = "\n".join(_appendix({"available": True, "groups": [
        {"school": "geju", "school_label": "子平格局", "query": "月令用神",
         "why": "测试", "hits": [hit]}], "passages": [hit], "empty_queries": []}))
    assert "[chunk_id=ziping_zhenquan_pingzhu#0163 L1153-L1153]" in appendix
    return "八段含细粒度与判断层素材、coverage 新字段、附录带 chunk_id；AI 输入包 schema 通过"


@check("模型配置：保存、脱敏、清除与非法输入")
def t_model_config():
    assert not model_config.public()["configured"]
    cfg = {"base_url": "https://example.invalid/v1/", "model": "test-model",
           "api_key": "sk-abcdefgh-1234", "timeout": 15}
    view = model_config.save(cfg)
    assert view["configured"] and view["source"] == "local"
    assert view["api_key_masked"].startswith("sk-") and "abcdefgh" not in view["api_key_masked"]
    assert model_config.secret()["base_url"] == "https://example.invalid/v1"
    for bad in ({"base_url": "file:///etc/passwd"}, {"base_url": "https://x/v1", "model": ""},
                {"base_url": "https://x/v1", "model": "m", "api_key": "k", "timeout": 999}):
        full = {**cfg, **bad}
        try:
            model_config.validate(full)
        except model_config.ConfigError:
            continue
        raise AssertionError(f"未拦截非法配置：{bad}")
    assert not model_config.clear()["configured"]
    return "保存／脱敏／清除通过；3 类非法配置被拦截"


@check("模型联调：OpenAI 兼容请求、八段解析与引用回查")
def t_model_chain(base_url: str):
    global MODEL_RESPONSE
    ai = _minimal_ai_input()
    real = ai["retrieval"]["passages"][0]
    good = {k: real[k] for k in ("citation", "chunk_id", "line_start", "line_end", "quote")}
    fake = {**good, "chunk_id": "nonexistent#9999", "citation": "《伪造》·L999"}
    MODEL_RESPONSE = _eight_sections([good, fake])
    cfg = {"base_url": base_url, "model": "test-model", "api_key": "sk-unit-test", "timeout": 10}
    result = build_interpretation(ai, provider="openai", config=cfg)
    assert result["is_mock"] is False and result["provider"] == "openai"
    assert len(result["sections"]) == 8
    assert result["coverage"]["unsupported"] == 1, result["coverage"]
    assert SEEN_REQUESTS and SEEN_REQUESTS[-1]["auth"] == "Bearer sk-unit-test"
    schema = json.loads((ROOT / "schema" / "解释输出.schema.json").read_text(encoding="utf-8"))
    jsonschema.validate(result, schema)
    return "请求头／八段 JSON／伪造引用 supported=false 全部验证；解释输出 schema 通过"


@check("模型联调：测试连接接口")
def t_test_connection(base_url: str):
    global MODEL_RESPONSE
    MODEL_RESPONSE = {"anything": True}
    cfg = {"base_url": base_url, "model": "test-model", "api_key": "sk-unit-test", "timeout": 10}
    result = model_config.test_connection(cfg, timeout=8)
    assert result["ok"] and result["latency_ms"] >= 0, result
    return f"连通性测试通过，延迟 {result['latency_ms']} ms"


@check("多轮追问与人工评分：会话闭环")
def t_session():
    ai = _minimal_ai_input()
    interpretation = build_interpretation(ai, provider="mock")
    session = session_store.create(ai, interpretation, BASE)
    sid = session["session_id"]
    assert session_store.get(sid) and session_store.public(sid)["turns"] == 0
    answer = build_followup(session_store.get(sid), "第 3 段为什么不是定论？", provider="mock")
    assert answer["is_mock"] and len(answer["answer"]) > 20
    schema = json.loads((ROOT / "schema" / "追问输出.schema.json").read_text(encoding="utf-8"))
    jsonschema.validate(answer, schema)
    session_store.append_turn(sid, answer["question"], answer["answer"], answer["citations"])
    summary = session_store.add_rating(sid, 3, 4, "候选标注清楚")
    assert summary["count"] == 1 and summary["average"] == 4
    session_store.add_rating(sid, 5, 2)
    summary = session_store.ratings_summary(sid)
    assert summary["count"] == 2 and summary["average"] == 3
    assert session_store.public(sid)["turns"] == 1
    assert len(session_store.list_sessions()["items"]) == 1
    return "会话创建／追问 schema／评分同段覆盖／均值／轮次统计通过"


@check("命例样本库评分：覆盖、汇总与非法输入")
def t_case_ratings():
    bank = json.loads((ROOT / "data" / "命例对照样本库.json").read_text(encoding="utf-8"))
    sid = bank["samples"][0]["id"]
    dims = bank["dimensions"]
    for bad in (("不存在的样本", dims[0], 3), (sid, "bad-dim", 3), (sid, dims[0], 9)):
        try:
            case_ratings.rate(*bad)
        except case_ratings.RatingError:
            continue
        raise AssertionError(f"未拦截非法评分：{bad}")
    case_ratings.rate(sid, dims[0], 2, "初评")
    case_ratings.rate(sid, dims[0], 5, "复核覆盖")
    summary = case_ratings.summary(bank)
    assert summary["count"] == 1 and summary["by_dimension"][dims[0]]["average"] == 5
    case_ratings.rate(sid, dims[1], 4)
    summary = case_ratings.summary(bank)
    assert summary["count"] == 2 and summary["rated_samples"] == 1
    assert "已知校勘项" in summary["by_status"]
    case_ratings.clear()
    assert case_ratings.summary()["count"] == 0
    return "3 类非法输入拦截；同维度覆盖、按维度/状态汇总、清空全部通过"


def run_http(base: str) -> None:
    tests = [
        ("GET /api/model-config", lambda: _http(base + "/api/model-config")),
        ("POST /api/cast（细粒度）", lambda: _http(
            base + "/api/cast", "POST", {**BASE, "fine_time": {"xiaoyun": True,
             "liuyue": {"year": 2026, "months": 3}, "liuri": {"days": 3}}})),
        ("POST /api/interpret（mock 会话）", lambda: _http(
            base + "/api/interpret", "POST", {"payload": BASE, "provider": "mock"})),
    ]
    for name, fn in tests:
        try:
            status, data = fn()
            ok = status == 200
            detail = f"HTTP {status}"
            if name.startswith("POST /api/cast"):
                ok = ok and data.get("timeline", {}).get("liuyue", {}).get("count") == 3
            RESULTS.append((name, ok, detail))
        except Exception as exc:  # noqa: BLE001
            RESULTS.append((name, False, f"{type(exc).__name__}: {exc}"))
    # 追问与评分依赖上面的会话
    try:
        _, interp = _http(base + "/api/interpret", "POST", {"payload": BASE, "provider": "mock"})
        sid = interp.get("session_id")
        status, rating = _http(base + "/api/rating", "POST",
                               {"session_id": sid, "section": 3, "score": 5})
        RESULTS.append(("POST /api/rating", status == 200 and rating["count"] == 1, f"HTTP {status}"))
        status, summary = _http(base + "/api/ratings?id=" + str(sid))
        RESULTS.append(("GET /api/ratings", status == 200 and summary["count"] == 1, f"HTTP {status}"))
        status, follow = _http(base + "/api/followup", "POST",
                               {"session_id": sid, "question": "第 3 段依据是什么？", "provider": "mock"})
        RESULTS.append(("POST /api/followup", status == 200 and bool(follow.get("answer")), f"HTTP {status}"))
        status, sessions = _http(base + "/api/sessions")
        RESULTS.append(("GET /api/sessions", status == 200 and sessions["count"] >= 1, f"HTTP {status}"))
        status, bank = _http(base + "/api/case-bank")
        case_ids = (bank.get("sample_ids") or [])
        RESULTS.append(("GET /api/case-bank", status == 200 and len(case_ids) >= 40,
                        f"HTTP {status} / {len(case_ids)} 样本"))
        if case_ids:
            case_id = case_ids[0]
            status, sample = _http(base + "/api/case-bank/sample?id=" + quote(case_id))
            RESULTS.append(("GET /api/case-bank/sample",
                            status == 200 and sample.get("id") == case_id, f"HTTP {status}"))
            status, bad = _http(base + "/api/case-rating", "POST",
                                {"sample_id": case_id, "dimension": "bad", "score": 9})
            RESULTS.append(("POST /api/case-rating 参数校验", status == 400, f"HTTP {status}"))
            status, ratings = _http(base + "/api/case-ratings")
            RESULTS.append(("GET /api/case-ratings", status == 200 and "count" in ratings,
                            f"HTTP {status}"))
        _http(base + "/api/session-clear", "POST", {"session_id": sid})  # 清理本次测试会话
    except Exception as exc:  # noqa: BLE001
        RESULTS.append(("追问 / 评分 HTTP 链", False, f"{type(exc).__name__}: {exc}"))


def write_report(with_server: str | None) -> None:
    passed = sum(1 for _, ok, _ in RESULTS if ok)
    lines = [
        "# 扩展功能校验报告", "",
        f"生成时间：{datetime.now():%Y-%m-%d %H:%M:%S}　脚本：`verify/extension_check.py`",
        f"网页服务：{with_server or '未连接（仅单元与模型链路）'}", "",
        f"**{passed}/{len(RESULTS)} 通过**", "",
        "| 项 | 结果 | 说明 |", "|---|---|---|",
    ]
    for name, ok, detail in RESULTS:
        lines.append(f"| {name} | {'通过' if ok else '**失败**'} | {detail.replace('|', chr(92) + '|')} |")
    lines += [
        "", "## 口径", "",
        "- 模型联调使用进程内 OpenAI 兼容 mock 服务，只验证请求构造、JSON 解析与引用回查，不联网、不产生费用。",
        "- 凭据与会话存储被重定向到临时目录，测试不触碰用户真实配置。",
        "- 真实厂商接口仍需在网页「API 接口设置」填入凭据后点「测试连接」另行验收。",
    ]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description="扩展功能回归")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--with-server", default="", help="已启动的排盘台地址，如 http://127.0.0.1:8766")
    args = ap.parse_args()

    with TemporaryDirectory(prefix="ziping-ext-") as folder:
        tmp = Path(folder)
        server, thread, model_url = run_unit(tmp)
        try:
            t_timeline()
            t_timeline_limits()
            t_timeline_schema()
            t_judgement()
            t_ai_input_layers()
            t_model_config()
            t_model_chain(model_url)
            t_test_connection(model_url)
            t_session()
            t_case_ratings()
            if args.with_server:
                run_http(args.with_server.rstrip("/"))
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

    passed = sum(1 for _, ok, _ in RESULTS if ok)
    for name, ok, detail in RESULTS:
        print(f"{'✓' if ok else '✗'} {name}　{detail}")
    print(f"\n扩展功能验收：{passed}/{len(RESULTS)} 通过")
    if args.report:
        write_report(args.with_server or None)
        print(f"报告已写入：{REPORT}")
    if passed != len(RESULTS):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
