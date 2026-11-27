# -*- coding: utf-8 -*-
"""一键全量验收：把 README 里散落的校验命令串成一次可执行、可归档的回归。

用法（须用 07_排盘程序 所属虚拟环境的 python）：

    python verify/verify_all.py                  # 不依赖网页服务
    python verify/verify_all.py --with-web       # 另跑 HTTP 冒烟，需先启动 web/server.py
    python verify/verify_all.py --base-url http://127.0.0.1:9000 --with-web

默认把结果写到 verify/reports/全量验收报告.md；任何一项失败返回退出码 1。
"""
from __future__ import annotations

import argparse
import os
import platform
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # 07_排盘程序
LIB = ROOT.parent / "08_检索库"
REPORT = ROOT / "verify" / "reports" / "全量验收报告.md"
PY = sys.executable
TIMEOUT = 420  # cross_check.py 双库互校实测 280–310 秒，300 秒上限会在负载高时误判超时


def checks(with_web: bool, base_url: str) -> list[tuple[str, list[str]]]:
    items: list[tuple[str, list[str]]] = [
        ("命例回归（校勘白名单 strict）", [PY, "verify/validate.py", "--strict", "--report"]),
        ("双库互校与真太阳时独立算例", [PY, "verify/cross_check.py"]),
        ("派生层 120 组合回归", [PY, "verify/derived_check.py", "--report"]),
        ("流年层回归", [PY, "verify/liunian_check.py", "--report"]),
        ("大运扩展字段回归", [PY, "verify/luck_check.py"]),
        ("格局成败救应回归", [PY, "verify/pattern_check.py"]),
        ("AI 输入包回归", [PY, "verify/ai_check.py", "--report"]),
        ("复核层回归（六亲／喜忌并列／药得力／引动优先级）",
         [PY, "verify/review_check.py", "--report"]),
        ("自动最终裁定层回归", [PY, "verify/adjudication_check.py"]),
        ("断语层回归（授权开关／书证／边界／输入包）",
         [PY, "verify/verdict_check.py", "--report"]),
        ("解释层回归", [PY, "verify/interpret_check.py", "--report"]),
        ("扩展功能回归（细粒度／判断层／模型／追问评分）",
         [PY, "verify/extension_check.py", "--report"]
         + (["--with-server", base_url] if with_web else [])),
        ("本机会话恢复回归", [PY, "verify/session_check.py"]),
        ("命例对照样本库验收", [PY, "verify/case_bank_check.py", "--report"]),
        ("命例引用纪律探针（不调用模型）", [PY, "verify/case_probe.py", "--check", "--report"]),
        ("检索库登记表与语料覆盖审计", [PY, str(LIB / "build.py"), "--check"]),
        ("检索层验收", [PY, str(LIB / "tests" / "test_retrieval.py"), "--report"]),
        ("检索召回扩展与同源异文回归", [PY, str(LIB / "tests" / "test_variants.py")]),
        ("前端 JS 语法检查", ["node", "--check", "web/app.js"]),
    ]
    if with_web:
        items.append(("网页 HTTP 冒烟测试", [PY, "verify/web_smoke.py", "--base-url", base_url]))
    return items


def tail(text: str, n: int = 3, width: int = 360) -> str:
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    return " / ".join(lines[-n:])[:width]


def run_one(name: str, argv: list[str], env: dict) -> dict:
    t0 = time.time()
    try:
        p = subprocess.run(argv, cwd=str(ROOT), env=env, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=TIMEOUT)
        out = (p.stdout or "") + (p.stderr or "")
        return {"name": name, "cmd": " ".join(argv), "ok": p.returncode == 0,
                "code": p.returncode, "seconds": round(time.time() - t0, 1),
                "summary": tail(out), "output": out}
    except FileNotFoundError as exc:
        return {"name": name, "cmd": " ".join(argv), "ok": False, "code": -1,
                "seconds": round(time.time() - t0, 1),
                "summary": f"命令不存在：{exc}", "output": str(exc)}
    except subprocess.TimeoutExpired:
        return {"name": name, "cmd": " ".join(argv), "ok": False, "code": -2,
                "seconds": TIMEOUT, "summary": f"超时（>{TIMEOUT}s）", "output": ""}


def write_report(results: list[dict], skipped: list[str], env_info: str) -> None:
    passed = sum(1 for r in results if r["ok"])
    lines = [
        "# 全量验收报告",
        "",
        f"生成时间：{datetime.now():%Y-%m-%d %H:%M:%S}　脚本：`verify/verify_all.py`",
        f"环境：{env_info}",
        "",
        f"**{passed}/{len(results)} 通过**",
        "",
        "| 项 | 结果 | 耗时 | 摘要 |",
        "|---|---|---|---|",
    ]
    for r in results:
        summary = r["summary"].replace("|", "\\|")
        lines.append(f"| {r['name']} | {'通过' if r['ok'] else '**失败**'} | {r['seconds']}s | {summary} |")
    if skipped:
        lines += ["", "## 未运行", ""] + [f"- {s}" for s in skipped]
    failed = [r for r in results if not r["ok"]]
    if failed:
        lines += ["", "## 失败详情", ""]
        for r in failed:
            lines += [f"### {r['name']}（退出码 {r['code']}）", "",
                      "```", f"$ {r['cmd']}", "", r["output"][-3000:] or "（无输出）", "```", ""]
    lines += [
        "",
        "## 说明",
        "",
        "- 本脚本等价于 `README.md`「验证」一节的命令清单，另加检索库登记审计与前端语法检查。",
        "- 命例回归用 `--strict`：29 处已定谳的底本讹字由 `verify/errata.json` 降级为已知项，"
        "只有新增不一致或白名单漂移才会让该项失败。",
        "- 网页冒烟默认不跑：需先启动 `web/server.py`，再加 `--with-web`。",
        "- 真实模型对照（`verify/model_compare.py`）会调用外部模型并产生费用，"
        "须显式单独运行，不纳入本一键验收；结果见 `verify/reports/真实模型对照报告.md`。",
        "- 改动 `08_检索库` 的切分规则或登记表后，须重建索引并重跑本脚本。",
        f"- 单项超时 {TIMEOUT} 秒；`cross_check.py` 双库互校是主要耗时（约 280–310 秒），"
        "机器负载高时略超 300 秒属正常，不算回归失败。",
    ]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description="07 排盘程序 + 08 检索库一键全量验收")
    ap.add_argument("--with-web", action="store_true", help="额外跑网页 HTTP 冒烟测试")
    ap.add_argument("--base-url", default="http://127.0.0.1:8765")
    ap.add_argument("--no-report", action="store_true", help="不写 Markdown 报告")
    args = ap.parse_args()

    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env_info = f"Python {platform.python_version()} ({PY})"

    todo = checks(args.with_web, args.base_url)
    skipped = [] if args.with_web else ["网页 HTTP 冒烟测试（需 `--with-web` 且服务已启动）"]
    results: list[dict] = []
    for name, argv in todo:
        print(f"[运行] {name} …", flush=True)
        r = run_one(name, argv, env)
        results.append(r)
        print(f"  {'✓ 通过' if r['ok'] else '✗ 失败'}　{r['seconds']}s　{r['summary'][:120]}", flush=True)

    passed = sum(1 for r in results if r["ok"])
    print(f"\n汇总：{passed}/{len(results)} 通过")
    if not args.no_report:
        write_report(results, skipped, env_info)
        print(f"报告：{REPORT}")
    if passed != len(results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
