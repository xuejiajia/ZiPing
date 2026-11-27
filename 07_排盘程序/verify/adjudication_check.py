# -*- coding: utf-8 -*-
"""自动最终裁定层回归。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import cast  # noqa: E402
from engine.ai_input import build_ai_input  # noqa: E402


def main() -> None:
    payload = json.loads((ROOT / "templates" / "排盘输入示例.json").read_text(encoding="utf-8"))
    payload["liunian"] = {"start_year": 2026, "end_year": 2030}
    result = cast(payload)
    reading = result["derived"]["reading"]
    final = reading.get("adjudication") or {}
    assert final.get("available") is True
    assert final.get("program_final") is None or final.get("boundary", {}).get("program_final") is True
    assert final.get("version") == "0.3.0"
    assert final.get("pattern", {}).get("status")
    assert final.get("system_priority", {}).get("selected_system")
    assert "citations" in final
    ai = build_ai_input(result, retrieval=None)
    assert "自动最终裁定" in ai["prompt"]
    assert ai["derived"].get("adjudication", {}).get("available") is True
    print("自动最终裁定验收：6/6 通过")
    print(f"格局={final['pattern']['status']}；取用={final['system_priority']['selected_name']}；"
          f"救应={final['rescue']['label']}；合化={final['hehua']['overall']}")


if __name__ == "__main__":
    main()
