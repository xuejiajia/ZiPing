# -*- coding: utf-8 -*-
"""本机会话保存、恢复、追问、评分与删除回归。"""
from __future__ import annotations

import tempfile
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import session_store


def main() -> None:
    old_store = session_store.STORE
    with tempfile.TemporaryDirectory(prefix="ziping-session-") as folder:
        session_store.STORE = Path(folder) / "sessions.json"
        payload = {"birth": {"local_datetime": "1990-02-04T23:30:00+08:00",
                             "location": {"name": "上海"}}, "rules": "ziping_reference"}
        chart = {"pillars": {"年": "庚午"}}
        ai_input = {"prompt": "测试提示词", "coverage": {"sections": 8}}
        interpretation = {"provider": "mock", "is_mock": True, "model": "mock",
                          "sections": [{"number": 1, "title": "输入与规则核对"}],
                          "citations": []}
        created = session_store.create(ai_input, interpretation, payload, chart)
        sid = created["session_id"]
        session_store.append_turn(sid, "测试问题", "测试回答", [])
        session_store.add_rating(sid, 1, 5, "通过")
        restored = session_store.restore(sid)
        assert restored and restored["payload"] == payload
        assert restored["chart_result"] == chart
        assert restored["ai_input"] == ai_input
        assert len(restored["turns"]) == 1 and len(restored["ratings"]) == 1
        session_store.delete(sid)
        assert session_store.restore(sid) is None
    session_store.STORE = old_store
    print("会话保存／恢复／追问／评分／删除验收：通过")


if __name__ == "__main__":
    main()
