# -*- coding: utf-8 -*-
"""多轮追问与人工评分的本机会话存储。

文件写在用户目录（与 model_config 同目录），不进项目／同步盘。
只保存八段摘要、提示词前缀、追问轮次与评分，不保存完整排盘 JSON。
"""
from __future__ import annotations

import hashlib
import json
import secrets
import threading
from datetime import datetime
from pathlib import Path

from . import model_config

STORE = model_config.CONFIG_DIR / "sessions.json"
MAX_SESSIONS = 100
MAX_TURNS = 20
MAX_RATINGS = 64
PROMPT_KEEP = 12000
_LOCK = threading.RLock()  # create / add_rating 会在锁内调用 public() / ratings_summary()，必须可重入


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _label(session: dict) -> str:
    payload = session.get("payload") or {}
    birth = payload.get("birth") or {}
    location = (birth.get("location") or {}).get("name") or "未命名地点"
    when = str(birth.get("local_datetime") or "")[:16].replace("T", " ")
    return f"{location} · {when}" if when else location


def _read() -> dict:
    if not STORE.exists():
        return {"version": 1, "sessions": {}}
    try:
        data = json.loads(STORE.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("sessions"), dict):
            return data
    except (OSError, json.JSONDecodeError):
        pass
    return {"version": 1, "sessions": {}}


def _write(data: dict) -> None:
    STORE.parent.mkdir(parents=True, exist_ok=True)
    STORE.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _digest(payload: dict) -> str:
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def create(ai_input: dict, interpretation: dict, payload: dict,
           chart_result: dict | None = None) -> dict:
    """新建会话；返回可下发给网页的会话视图（含 session_id）。"""
    with _LOCK:
        data = _read()
        sessions = data["sessions"]
        if len(sessions) >= MAX_SESSIONS:
            oldest = sorted(sessions, key=lambda k: sessions[k].get("created_at", ""))[0]
            sessions.pop(oldest, None)
        sid = secrets.token_hex(8)
        prompt = str(ai_input.get("prompt") or "")
        sessions[sid] = {
            "id": sid,
            "created_at": _now(),
            "updated_at": _now(),
            "label": _label({"payload": payload}),
            "payload_digest": _digest(payload),
            "payload": payload,
            "chart_result": chart_result,
            "ai_input": ai_input,
            "interpretation": interpretation,
            "provider": interpretation.get("provider"),
            "is_mock": bool(interpretation.get("is_mock")),
            "model": interpretation.get("model"),
            "prompt": prompt[:PROMPT_KEEP],
            "prompt_truncated": len(prompt) > PROMPT_KEEP,
            "sections": [
                {"number": s.get("number"), "title": s.get("title"),
                 "summary": s.get("summary"), "confidence": s.get("confidence")}
                for s in interpretation.get("sections") or []
            ],
            "known_citations": [
                {k: c.get(k) for k in ("citation", "chunk_id", "line_start", "line_end", "quote")}
                for c in (interpretation.get("citations") or [])[:40]
            ],
            "turns": [],
            "ratings": [],
        }
        _write(data)
        return public(sid)


def get(sid: str) -> dict | None:
    with _LOCK:
        return _read()["sessions"].get(sid)


def public(sid: str) -> dict | None:
    session = get(sid)
    if not session:
        return None
    return {
        "session_id": sid,
        "label": session.get("label") or _label(session),
        "created_at": session["created_at"],
        "updated_at": session.get("updated_at") or session["created_at"],
        "provider": session["provider"],
        "is_mock": session["is_mock"],
        "model": session["model"],
        "turns": len(session["turns"]),
        "ratings": len(session["ratings"]),
        "sections": [s["title"] for s in session["sections"]],
        "note": "会话只存于本机用户目录；追问与评分不会上传出生信息。",
    }


def restore(sid: str) -> dict | None:
    """返回可供网页恢复的完整本机会话快照。"""
    session = get(sid)
    if not session:
        return None
    interpretation = dict(session.get("interpretation") or {})
    interpretation["session_id"] = sid
    return {
        "session_id": sid,
        "label": session.get("label") or _label(session),
        "created_at": session.get("created_at"),
        "updated_at": session.get("updated_at") or session.get("created_at"),
        "payload": session.get("payload"),
        "chart_result": session.get("chart_result"),
        "ai_input": session.get("ai_input"),
        "interpretation": interpretation,
        "turns": list(session.get("turns") or []),
        "ratings": list(session.get("ratings") or []),
        "prompt_truncated": bool(session.get("prompt_truncated")),
        "note": "完整快照只保存在本机用户目录，用于历史恢复与导出。",
    }


def append_turn(sid: str, question: str, answer: str, citations: list[dict]) -> dict | None:
    with _LOCK:
        data = _read()
        session = data["sessions"].get(sid)
        if not session:
            return None
        session["turns"].append({
            "at": _now(), "question": question, "answer": answer,
            "citations": citations[:8],
        })
        session["turns"] = session["turns"][-MAX_TURNS:]
        session["updated_at"] = _now()
        _write(data)
        return public(sid)


def add_rating(sid: str, section: int, score: int, note: str = "") -> dict | None:
    with _LOCK:
        data = _read()
        session = data["sessions"].get(sid)
        if not session:
            return None
        ratings = [r for r in session["ratings"] if r.get("section") != section]
        ratings.append({"at": _now(), "section": section, "score": score, "note": note[:200]})
        session["ratings"] = ratings[-MAX_RATINGS:]
        session["updated_at"] = _now()
        _write(data)
        return ratings_summary(sid)


def ratings_summary(sid: str) -> dict | None:
    session = get(sid)
    if not session:
        return None
    ratings = session.get("ratings") or []
    scores = [r["score"] for r in ratings if isinstance(r.get("score"), int)]
    return {
        "session_id": sid,
        "count": len(ratings),
        "average": round(sum(scores) / len(scores), 2) if scores else None,
        "items": ratings,
        "note": "人工评分只用于复核解释层质量，不参与排盘计算，也不改写八段内容。",
    }


def list_sessions() -> dict:
    with _LOCK:
        sessions = _read()["sessions"]
    return {"count": len(sessions), "items": [
        {"session_id": k, "created_at": v.get("created_at"),
         "updated_at": v.get("updated_at") or v.get("created_at"),
         "label": v.get("label") or _label(v),
         "provider": v.get("provider"), "turns": len(v.get("turns") or []),
         "ratings": len(v.get("ratings") or [])}
        for k, v in sorted(sessions.items(), key=lambda kv: kv[1].get("created_at", ""), reverse=True)
    ]}


def clear(sid: str | None = None) -> dict:
    with _LOCK:
        data = _read()
        if sid:
            data["sessions"].pop(sid, None)
        else:
            data["sessions"] = {}
        _write(data)
    return list_sessions()


def delete(sid: str) -> dict:
    """删除单个会话；与 clear(sid) 分开命名供 HTTP 路由使用。"""
    return clear(sid)
