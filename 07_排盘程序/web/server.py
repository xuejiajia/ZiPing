from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
WEB = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
LIB_ROOT = ROOT.parent / "08_检索库"
if str(LIB_ROOT) not in sys.path:
    sys.path.insert(0, str(LIB_ROOT))

from engine import LABELS, OPTIONS, available_rule_sets, cast, resolve
from engine import case_ratings, model_config, session_store
from engine.ai_input import build_ai_input
from engine.interpret import InterpretError, build_followup, build_interpretation

_LORE_IMPORT_ERROR: Exception | None = None
try:
    import context as lore_context
    import retriever as lore_retriever
    from registry import SCHOOLS as LORE_SCHOOLS
except Exception as exc:  # 检索库缺失时仍可正常排盘
    lore_context = lore_retriever = None
    LORE_SCHOOLS = {}
    _LORE_IMPORT_ERROR = exc

STATIC = {
    "/": (WEB / "index.html", "text/html; charset=utf-8"),
    "/index.html": (WEB / "index.html", "text/html; charset=utf-8"),
    "/style.css": (WEB / "style.css", "text/css; charset=utf-8"),
    "/app.js": (WEB / "app.js", "text/javascript; charset=utf-8"),
}
MAX_BODY_BYTES = 256 * 1024
CASE_BANK_PATH = ROOT / "data" / "命例对照样本库.json"
CITY_PATH = ROOT / "config" / "城市经度.json"
_CITY_CACHE: dict = {"mtime": None, "data": None}


def load_cities() -> dict:
    """城市表带 mtime 缓存：改配置后无需重启服务，下次请求自动重载。"""
    mtime = CITY_PATH.stat().st_mtime
    if _CITY_CACHE["mtime"] != mtime or _CITY_CACHE["data"] is None:
        _CITY_CACHE["data"] = json.loads(CITY_PATH.read_text(encoding="utf-8"))
        _CITY_CACHE["mtime"] = mtime
    return _CITY_CACHE["data"]


def load_case_bank() -> dict:
    if not CASE_BANK_PATH.exists():
        raise FileNotFoundError("样本库未构建，请运行 tools/build_case_bank.py")
    return json.loads(CASE_BANK_PATH.read_text(encoding="utf-8"))


def lore_available() -> bool:
    return lore_retriever is not None and lore_context is not None


def lore_unavailable() -> tuple[dict, int]:
    detail = f"检索库不可用：{_LORE_IMPORT_ERROR}" if _LORE_IMPORT_ERROR else "检索库不可用"
    return {"error": detail}, 503


def build_ai_input_for_payload(target: dict, *, per_query: int = 3,
                                max_passages: int = 18,
                                max_luck_steps: int = 8) -> tuple[dict, dict]:
    """排盘并组装 AI 输入包；供 /api/ai-input 与 /api/interpret 共用。"""
    result = cast(target)
    retrieval = None
    retrieval_warning = None
    if lore_available():
        try:
            retrieval = lore_context.build_context(
                target, per_query=per_query, max_passages=max_passages)
        except Exception as exc:
            retrieval_warning = f"检索上下文生成失败：{type(exc).__name__}"
            print(f"AI 输入包检索失败：{type(exc).__name__}: {exc}", file=sys.stderr)
    else:
        retrieval_warning = "检索库不可用，本包仅含排盘与派生结果。"
    ai_input = build_ai_input(
        result, retrieval, max_luck_steps=max_luck_steps, max_passages=max_passages)
    if retrieval_warning:
        ai_input["retrieval"]["available"] = False
        ai_input["retrieval"]["warning"] = retrieval_warning
        ai_input["coverage"]["retrieval_available"] = False
    ai_input["markdown"] = ai_input["prompt"]
    return ai_input, result


class Handler(BaseHTTPRequestHandler):
    server_version = "ZipingLocal/1.0"

    def _headers(self, content_type: str, length: int, *, cache: bool = False) -> None:
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(length))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; script-src 'self'; style-src 'self'; "
                         "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; "
                         "base-uri 'none'; form-action 'self'")
        self.send_header("Cache-Control", "no-cache" if cache else "no-store")
        self.end_headers()

    def _json(self, data: dict, status: int = 200) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/model-config":
            self._json(model_config.public())
            return
        if path == "/api/sessions":
            self._json(session_store.list_sessions())
            return
        if path == "/api/session":
            sid = (parse_qs(urlparse(self.path).query).get("id") or [""])[0]
            full = (parse_qs(urlparse(self.path).query).get("full") or [""])[0] == "1"
            view = session_store.restore(sid) if sid and full else (session_store.public(sid) if sid else None)
            self._json(view if view else {"error": "会话不存在或缺 id"}, 200 if view else 404)
            return
        if path == "/api/ratings":
            sid = (parse_qs(urlparse(self.path).query).get("id") or [""])[0]
            summary = session_store.ratings_summary(sid) if sid else None
            self._json(summary if summary else {"error": "会话不存在或缺 id"},
                       200 if summary else 404)
            return
        if path == "/api/case-bank":
            try:
                bank = load_case_bank()
            except (OSError, json.JSONDecodeError) as exc:
                self._json({"error": f"样本库不可用：{type(exc).__name__}"}, 503)
                return
            self._json({
                "version": bank["version"], "coverage": bank["coverage"],
                "constraints": bank["constraints"], "strategy": bank["strategy"],
                "rubric": bank["rubric"], "dimensions": bank["dimensions"],
                "sample_ids": [s["id"] for s in bank["samples"]],
                "samples_brief": [
                    {"id": s["id"], "status": s["status"], "source": s["source"],
                     "errata_count": len(s["errata"])}
                    for s in bank["samples"]],
                "rating_summary": case_ratings.summary(bank),
            })
            return
        if path == "/api/case-bank/sample":
            sid = (parse_qs(urlparse(self.path).query).get("id") or [""])[0]
            try:
                bank = load_case_bank()
            except (OSError, json.JSONDecodeError) as exc:
                self._json({"error": f"样本库不可用：{type(exc).__name__}"}, 503)
                return
            sample = next((s for s in bank["samples"] if s["id"] == sid), None)
            if not sample:
                self._json({"error": "样本不存在或缺 id"}, 404)
                return
            self._json({**sample, "ratings": case_ratings.for_sample(sid),
                        "rubric": bank["rubric"]})
            return
        if path == "/api/case-ratings":
            try:
                bank = load_case_bank()
            except (OSError, json.JSONDecodeError):
                bank = None
            self._json(case_ratings.summary(bank))
            return
        if path == "/api/config":
            cities = load_cities()
            rule_sets = {name: resolve(name) for name in available_rule_sets()}
            self._json({"cities": cities["cities"], "city_meta": {
                "source_note": cities["source_note"], "updated_at": cities["updated_at"]},
                "rule_sets": rule_sets, "options": OPTIONS, "labels": LABELS,
                "default_rule_set": "ziping_reference"})
            return
        if path == "/api/facets":
            if not lore_available():
                data, status = lore_unavailable()
                self._json(data, status)
                return
            facets = lore_retriever.get_retriever().facets()
            facets["school_labels"] = LORE_SCHOOLS
            self._json(facets)
            return
        if path == "/api/search":
            if not lore_available():
                data, status = lore_unavailable()
                self._json(data, status)
                return
            params = parse_qs(urlparse(self.path).query)
            try:
                result = lore_retriever.get_retriever().search(
                    (params.get("q") or [""])[0],
                    top_k=int((params.get("top") or ["5"])[0]),
                    schools=params.get("school"),
                    families=params.get("family"),
                    books=params.get("book"),
                    segments=params.get("segment"),
                    include_charts=(params.get("charts") or ["0"])[0] == "1",
                )
            except lore_retriever.QueryError as exc:
                self._json({"error": str(exc)}, 400)
                return
            except ValueError as exc:
                self._json({"error": f"参数错误：{exc}"}, 400)
                return
            self._json(result)
            return
        if path == "/api/variants":
            if not lore_available():
                data, status = lore_unavailable()
                self._json(data, status)
                return
            params = parse_qs(urlparse(self.path).query)
            chunk_id = (params.get("chunk_id") or [""])[0]
            try:
                result = lore_retriever.get_retriever().collate_variants(
                    chunk_id, max_chars=int((params.get("max_chars") or ["1800"])[0]))
            except (lore_retriever.QueryError, ValueError) as exc:
                self._json({"error": str(exc)}, 400)
                return
            self._json(result)
            return
        if path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        target = STATIC.get(path)
        if target is None:
            self._json({"error": "页面不存在"}, 404)
            return
        source, content_type = target
        body = source.read_bytes()
        self._headers(content_type, len(body), cache=True)
        self.wfile.write(body)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path not in (
            "/api/cast", "/api/search", "/api/context", "/api/ai-input", "/api/interpret",
            "/api/model-config", "/api/model-config/test", "/api/followup",
            "/api/rating", "/api/session-clear", "/api/session-delete",
            "/api/case-rating", "/api/case-rating-clear",
        ):
            self._json({"error": "接口不存在"}, 404)
            return
        if self.headers.get_content_type() != "application/json":
            self._json({"error": "请求必须是 application/json"}, 415)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._json({"error": "Content-Length 无效"}, 400)
            return
        if not 0 < length <= MAX_BODY_BYTES:
            self._json({"error": "请求体为空或超过 256 KB"}, 413)
            return
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except json.JSONDecodeError as exc:
            self._json({"error": f"JSON 格式错误：{exc.msg}"}, 400)
            return

        if path == "/api/model-config":
            try:
                action = payload.get("action", "save")
                result = model_config.clear() if action == "clear" else model_config.save(payload)
            except model_config.ConfigError as exc:
                self._json({"error": str(exc)}, 400)
                return
            except OSError as exc:
                self._json({"error": f"本机配置写入失败：{type(exc).__name__}"}, 500)
                return
            self._json(result)
            return

        if path == "/api/model-config/test":
            cfg_in = payload.get("config") if isinstance(payload.get("config"), dict) else payload
            try:
                if not str(cfg_in.get("api_key") or "").strip():
                    stored = model_config.secret()
                    if stored:
                        cfg_in = {**cfg_in, "api_key": stored["api_key"]}
                cfg = (model_config.validate(cfg_in)
                       if str(cfg_in.get("api_key") or "").strip() else None)
                result = model_config.test_connection(cfg)
            except model_config.ConfigError as exc:
                self._json({"error": str(exc)}, 400)
                return
            self._json(result)
            return

        if path == "/api/followup":
            sid = str(payload.get("session_id") or "")
            session = session_store.get(sid)
            if not session:
                self._json({"error": "会话不存在或已清理，请先生成解读"}, 404)
                return
            provider = payload.get("provider")
            if provider not in (None, "", "mock", "openai", "auto"):
                self._json({"error": "provider 只能是 mock / openai / auto"}, 400)
                return
            try:
                answer = build_followup(session, payload.get("question", ""),
                                        provider=provider or "auto",
                                        config=model_config.secret())
            except InterpretError as exc:
                text = str(exc)
                status = 503 if any(k in text for k in ("需要", "不可用", "响应", "接口")) else 400
                self._json({"error": text}, status)
                return
            except Exception as exc:
                print(f"追问失败：{type(exc).__name__}: {exc}", file=sys.stderr)
                self._json({"error": "追问失败，详情见服务端日志"}, 500)
                return
            session_store.append_turn(sid, answer["question"], answer["answer"],
                                      answer.get("citations") or [])
            answer["turns"] = len((session_store.get(sid) or {}).get("turns") or [])
            self._json(answer)
            return

        if path == "/api/rating":
            sid = str(payload.get("session_id") or "")
            try:
                section, score = int(payload.get("section")), int(payload.get("score"))
            except (TypeError, ValueError):
                self._json({"error": "section / score 必须是整数"}, 400)
                return
            if not 1 <= section <= 8 or not 1 <= score <= 5:
                self._json({"error": "section 须在 1–8，score 须在 1–5"}, 400)
                return
            summary = session_store.add_rating(sid, section, score,
                                               str(payload.get("note") or ""))
            if not summary:
                self._json({"error": "会话不存在或已清理"}, 404)
                return
            self._json(summary)
            return

        if path == "/api/session-clear":
            sid = payload.get("session_id")
            self._json(session_store.clear(str(sid) if sid else None))
            return

        if path == "/api/case-rating":
            try:
                bank = load_case_bank()
            except (OSError, json.JSONDecodeError) as exc:
                self._json({"error": f"样本库不可用：{type(exc).__name__}"}, 503)
                return
            valid = {s["id"] for s in bank["samples"]}
            sid = str(payload.get("sample_id") or "")
            if sid not in valid:
                self._json({"error": "sample_id 不在样本库中"}, 400)
                return
            try:
                score = int(payload.get("score"))
                result = case_ratings.rate(sid, str(payload.get("dimension") or ""),
                                           score, str(payload.get("note") or ""))
            except (TypeError, ValueError, case_ratings.RatingError) as exc:
                self._json({"error": str(exc)}, 400)
                return
            self._json(result)
            return

        if path == "/api/case-rating-clear":
            self._json(case_ratings.clear())
            return

        if path == "/api/search":
            if not lore_available():
                data, status = lore_unavailable()
                self._json(data, status)
                return
            try:
                result = lore_retriever.get_retriever().search(
                    payload.get("q", ""),
                    top_k=int(payload.get("top", 5)),
                    schools=payload.get("schools"),
                    families=payload.get("families"),
                    books=payload.get("books"),
                    segments=payload.get("segments"),
                    include_charts=bool(payload.get("include_charts", False)),
                    include_variant_diff=bool(payload.get("include_variant_diff", False)),
                )
            except lore_retriever.QueryError as exc:
                self._json({"error": str(exc)}, 400)
                return
            except ValueError as exc:
                self._json({"error": f"参数错误：{exc}"}, 400)
                return
            self._json(result)
            return

        if path == "/api/context":
            if not lore_available():
                data, status = lore_unavailable()
                self._json(data, status)
                return
            try:
                ctx = lore_context.build_context(
                    payload.get("payload", payload),
                    per_query=int(payload.get("per_query", 3)),
                    max_passages=int(payload.get("max_passages", 24)),
                )
            except ValueError as exc:
                self._json({"error": str(exc)}, 400)
                return
            except (KeyError, TypeError) as exc:
                self._json({"error": f"输入字段缺失或类型错误：{exc}"}, 400)
                return
            except Exception as exc:
                print(f"检索上下文失败：{type(exc).__name__}: {exc}", file=sys.stderr)
                self._json({"error": "检索上下文生成失败，详情见服务端日志"}, 500)
                return
            self._json({**ctx, "markdown": lore_context.to_markdown(ctx)})
            return

        if path == "/api/ai-input":
            target = payload.get("payload") if isinstance(payload.get("payload"), dict) else payload
            try:
                per_query = int(payload.get("per_query", 3))
                max_passages = int(payload.get("max_passages", 18))
                max_luck_steps = int(payload.get("max_luck_steps", 8))
            except (TypeError, ValueError):
                self._json({"error": "per_query / max_passages / max_luck_steps 必须是整数"}, 400)
                return
            if not 1 <= per_query <= 8 or not 1 <= max_passages <= 30 or not 1 <= max_luck_steps <= 12:
                self._json({"error": "per_query 1–8，max_passages 1–30，max_luck_steps 1–12"}, 400)
                return
            try:
                ai_input, chart_result = build_ai_input_for_payload(
                    target, per_query=per_query, max_passages=max_passages,
                    max_luck_steps=max_luck_steps)
            except ValueError as exc:
                self._json({"error": str(exc)}, 400)
                return
            except (KeyError, TypeError) as exc:
                self._json({"error": f"输入字段缺失或类型错误：{exc}"}, 400)
                return
            except Exception as exc:
                print(f"AI 输入包生成失败：{type(exc).__name__}: {exc}", file=sys.stderr)
                self._json({"error": "AI 输入包生成失败，详情见服务端日志"}, 500)
                return
            self._json(ai_input)
            return

        if path == "/api/interpret":
            target = payload.get("payload") if isinstance(payload.get("payload"), dict) else payload
            provider = payload.get("provider")
            if provider not in (None, "", "mock", "openai", "auto"):
                self._json({"error": "provider 只能是 mock / openai / auto"}, 400)
                return
            model = payload.get("model")
            if model is not None and (not isinstance(model, str) or not model.strip()):
                self._json({"error": "model 必须是非空字符串"}, 400)
                return
            try:
                per_query = int(payload.get("per_query", 3))
                max_passages = int(payload.get("max_passages", 18))
                max_luck_steps = int(payload.get("max_luck_steps", 8))
            except (TypeError, ValueError):
                self._json({"error": "per_query / max_passages / max_luck_steps 必须是整数"}, 400)
                return
            if not 1 <= per_query <= 8 or not 1 <= max_passages <= 30 or not 1 <= max_luck_steps <= 12:
                self._json({"error": "per_query 1–8，max_passages 1–30，max_luck_steps 1–12"}, 400)
                return
            try:
                ai_input, chart_result = build_ai_input_for_payload(
                    target, per_query=per_query, max_passages=max_passages,
                    max_luck_steps=max_luck_steps)
            except ValueError as exc:
                self._json({"error": str(exc)}, 400)
                return
            except (KeyError, TypeError) as exc:
                self._json({"error": f"输入字段缺失或类型错误：{exc}"}, 400)
                return
            except Exception as exc:
                print(f"解释输入包生成失败：{type(exc).__name__}: {exc}", file=sys.stderr)
                self._json({"error": "解释输入包生成失败，详情见服务端日志"}, 500)
                return
            try:
                interpretation = build_interpretation(
                    ai_input, provider=provider or None, model=model,
                    config=model_config.secret())
            except InterpretError as exc:
                self._json({"error": str(exc)}, 503)
                return
            except Exception as exc:
                print(f"解释生成失败：{type(exc).__name__}: {exc}", file=sys.stderr)
                self._json({"error": "解释生成失败，详情见服务端日志"}, 500)
                return
            try:
                session = session_store.create(ai_input, interpretation, target, chart_result)
                interpretation["session_id"] = session["session_id"]
            except OSError as exc:
                print(f"会话写入失败：{type(exc).__name__}", file=sys.stderr)
                interpretation["session_warning"] = "本机会话存储不可用，追问与评分暂不可用。"
            self._json(interpretation)
            return

        if path == "/api/session-delete":
            sid = str(payload.get("session_id") or "")
            if not sid:
                self._json({"error": "缺少 session_id"}, 400)
                return
            self._json(session_store.delete(sid))
            return

        try:
            result = cast(payload)
        except ValueError as exc:
            self._json({"error": str(exc)}, 400)
            return
        except (KeyError, TypeError) as exc:
            self._json({"error": f"输入字段缺失或类型错误：{exc}"}, 400)
            return
        except Exception as exc:
            print(f"排盘失败：{type(exc).__name__}: {exc}", file=sys.stderr)
            self._json({"error": "排盘计算失败，请检查输入；详情已写入服务端日志"}, 500)
            return
        self._json(result)

    def log_message(self, fmt: str, *args) -> None:
        sys.stderr.write("127.0.0.1 - " + fmt % args + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="启动本地四柱排盘台（仅监听 127.0.0.1）")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true", help="不自动打开浏览器")
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    url = f"http://127.0.0.1:{args.port}/"
    print(f"排盘台已启动：{url}")
    print("数据只在浏览器与本机之间传输；按 Ctrl+C 停止。")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
