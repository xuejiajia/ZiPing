# -*- coding: utf-8 -*-
"""命例对照样本库的人工评分存储（本机用户目录，不进项目／同步盘）。

与 session_store 的「八段解读评分」分开：这里按 (命例样本, 评分维度) 记录，
用于给解释层建立可量化的质量基准。评分不参与排盘计算，不改写八段内容。
"""
from __future__ import annotations

import json
import threading
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from . import model_config

STORE = model_config.CONFIG_DIR / "case_ratings.json"
BANK_PATH = Path(__file__).resolve().parent.parent / "data" / "命例对照样本库.json"
DIMENSIONS = ("pillars", "luck", "citations", "boundary", "versions")
_LOCK = threading.RLock()


@lru_cache(maxsize=1)
def _valid_ids() -> frozenset[str]:
    """样本库缺失时返回空集合（不校验 id），存在时只允许库内命例。"""
    if not BANK_PATH.exists():
        return frozenset()
    try:
        bank = json.loads(BANK_PATH.read_text(encoding="utf-8"))
        return frozenset(s["id"] for s in bank.get("samples") or [])
    except (OSError, json.JSONDecodeError):
        return frozenset()


class RatingError(ValueError):
    """评分输入不合法。"""


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _read() -> dict:
    if not STORE.exists():
        return {"version": 1, "ratings": [], "updated_at": None}
    try:
        data = json.loads(STORE.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("ratings"), list):
            return data
    except (OSError, json.JSONDecodeError):
        pass
    return {"version": 1, "ratings": [], "updated_at": None}


def _write(data: dict) -> None:
    STORE.parent.mkdir(parents=True, exist_ok=True)
    data["updated_at"] = _now()
    STORE.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def rate(sample_id: str, dimension: str, score: int, note: str = "") -> dict:
    if not sample_id or not isinstance(sample_id, str):
        raise RatingError("sample_id 必须是非空字符串")
    valid = _valid_ids()
    if valid and sample_id not in valid:
        raise RatingError("sample_id 不在命例对照样本库中")
    if dimension not in DIMENSIONS:
        raise RatingError(f"dimension 必须是 {', '.join(DIMENSIONS)} 之一")
    if not isinstance(score, int) or not 1 <= score <= 5:
        raise RatingError("score 必须是 1–5 的整数")
    with _LOCK:
        data = _read()
        kept = [r for r in data["ratings"]
                if not (r.get("sample_id") == sample_id and r.get("dimension") == dimension)]
        kept.append({"sample_id": sample_id, "dimension": dimension, "score": score,
                     "note": str(note or "")[:200], "at": _now()})
        data["ratings"] = kept
        _write(data)
        return summary()


def summary(bank: dict | None = None) -> dict:
    """汇总；传入样本库时额外按「校勘项 / 干净」分组统计。"""
    with _LOCK:
        ratings = list(_read()["ratings"])
    scores = [r["score"] for r in ratings if isinstance(r.get("score"), int)]
    by_dimension = {}
    for dim in DIMENSIONS:
        values = [r["score"] for r in ratings if r.get("dimension") == dim]
        by_dimension[dim] = {
            "count": len(values),
            "average": round(sum(values) / len(values), 2) if values else None,
        }
    status = {}
    if bank:
        lookup = {s["id"]: s["status"] for s in bank.get("samples") or []}
        for label in ("已知校勘项", "干净"):
            values = [r["score"] for r in ratings if lookup.get(r.get("sample_id")) == label]
            status[label] = {
                "count": len(values),
                "average": round(sum(values) / len(values), 2) if values else None,
            }
    rated_samples = len({r.get("sample_id") for r in ratings})
    return {
        "count": len(ratings),
        "rated_samples": rated_samples,
        "average": round(sum(scores) / len(scores), 2) if scores else None,
        "by_dimension": by_dimension,
        "by_status": status,
        "recent": ratings[-5:],
        "storage_path": str(STORE),
        "note": "评分只用于复核解释层质量，不参与排盘计算；同一样本同一维度覆盖旧值。",
    }


def for_sample(sample_id: str) -> dict:
    with _LOCK:
        items = [r for r in _read()["ratings"] if r.get("sample_id") == sample_id]
    return {"sample_id": sample_id, "ratings": items,
            "by_dimension": {r["dimension"]: r["score"] for r in items}}


def clear() -> dict:
    with _LOCK:
        _write({"version": 1, "ratings": [], "updated_at": None})
    return summary()
