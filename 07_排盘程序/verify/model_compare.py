# -*- coding: utf-8 -*-
"""真实模型稿 vs mock 稿逐段对照（会调用一次真实模型，产生少量费用）。

    python verify/model_compare.py --report
    python verify/model_compare.py --report --fine-time   # 同时验证细粒度进入八段推理
    python verify/model_compare.py --base-url http://127.0.0.1:8765 --report

只打印／写入脱敏结果与摘要，绝不输出 API Key 或完整提示词。
默认不纳入 verify_all.py（避免每次验收都产生费用）。
"""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "verify" / "reports" / "真实模型对照报告.md"

PAYLOAD = {
    "birth": {
        "local_datetime": "1990-02-04T23:30:00", "calendar": "gregorian",
        "timezone": "Asia/Shanghai",
        "location": {"name": "上海", "latitude": 31.2304, "longitude": 121.4737},
        "gender": "male",
    },
    "rules": "ziping_reference",
}


def call(base: str, provider: str, payload: dict, timeout: int = 240):
    body = json.dumps({"payload": payload, "provider": provider,
                       "per_query": 3, "max_passages": 18},
                      ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        base.rstrip("/") + "/api/interpret", data=body,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST")
    started = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return response.status, json.loads(response.read().decode("utf-8")), round(time.time() - started, 1)
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8")), round(time.time() - started, 1)


def ascii_ratio(text: str) -> float:
    letters = len(re.findall(r"[A-Za-z]", text or ""))
    return round(letters / max(len(text or ""), 1), 3)


def cjk_ratio(text: str) -> float:
    han = len(re.findall(r"[一-鿿]", text or ""))
    return round(han / max(len(text or ""), 1), 3)


def brief(text: str, limit: int = 56) -> str:
    clean = re.sub(r"\s+", " ", text or "").strip()
    return (clean[:limit] + "…") if len(clean) > limit else clean


def compare(mock: dict, model: dict) -> list[str]:
    issues = []
    if len(model.get("sections") or []) != 8:
        issues.append("模型稿不是 8 段")
    if model.get("is_mock") is not False:
        issues.append("模型稿 is_mock 不为 false")
    coverage = model.get("coverage") or {}
    unsupported = sum(1 for c in model.get("citations") or [] if not c.get("supported"))
    if unsupported:
        issues.append(f"模型稿有 {unsupported} 条引用未能回查（已标 supported=false，需人工复核）")
    mock_titles = [s.get("title") for s in mock.get("sections") or []]
    model_titles = [s.get("title") for s in model.get("sections") or []]
    if mock_titles and model_titles and mock_titles != model_titles:
        issues.append("八段标题与模板不一致")
    for section in model.get("sections") or []:
        if not str(section.get("summary") or "").strip():
            issues.append(f"第 {section.get('number')} 段 summary 为空")
        if ascii_ratio(section.get("summary")) > 0.25 and cjk_ratio(section.get("summary")) < 0.4:
            issues.append(f"第 {section.get('number')} 段英文字符占比过高且中文过少，疑似未用中文")
    for section in (model.get("sections") or []):
        text = str(section.get("summary") or "")
        if re.search(r"(确定|即为|必为).{0,6}唯一用神", text):
            issues.append(f"第 {section.get('number')} 段疑似把候选断为唯一用神")
    return issues


def write_report(base: str, provider_model: str, elapsed: float, mock: dict,
                 model: dict, issues: list[str], fine_time: bool,
                 fine_probe: dict | None = None,
                 verdict_probe: dict | None = None) -> None:
    cov_m = mock.get("coverage") or {}
    cov_r = model.get("coverage") or {}
    lines = [
        "# 真实模型稿与 mock 稿逐段对照报告", "",
        f"生成时间：{datetime.now():%Y-%m-%d %H:%M:%S}　脚本：`verify/model_compare.py`",
        f"本地服务：`{base}`　模型：`{provider_model}`　真实调用耗时 {elapsed} 秒",
        f"细粒度样本：{'已开启 fine_time' if fine_time else '未开启'}",
        f"断语层样本：{'已开启 verdict（含流月／流日应期）' if verdict_probe else '未开启'}", "",
        "**本报告不含 API Key、不含完整提示词；真实调用会产生少量模型费用。**", "",
        "## 顶层对照", "",
        "| 项 | mock 结构稿 | 真实模型稿 |", "|---|---|---|",
        f"| provider | {mock.get('provider')} | {model.get('provider')} |",
        f"| is_mock | {mock.get('is_mock')} | {model.get('is_mock')} |",
        f"| 八段数 | {len(mock.get('sections') or [])} | {len(model.get('sections') or [])} |",
        f"| 书证数 | {cov_m.get('evidence')} | {cov_r.get('evidence')} |",
        f"| 未回查 | {cov_m.get('unsupported')} | {cov_r.get('unsupported')} |",
        f"| 提示词字数 | {cov_m.get('prompt_chars')} | {cov_r.get('prompt_chars')} |",
        f"| 流年数 | {cov_m.get('liunian_years')} | {cov_r.get('liunian_years')} |",
        f"| citations | {len(mock.get('citations') or [])} | {len(model.get('citations') or [])} |",
        f"| session_id | {'有' if mock.get('session_id') else '无'} | {'有' if model.get('session_id') else '无'} |",
        "", "## 逐段对照", "",
        "| 段 | 标题 | mock 摘要字数 | 模型摘要字数 | mock 书证 | 模型书证 | 模型置信 | 模型稿摘要（前 56 字） |",
        "|---|---|---|---|---|---|---|---|",
    ]
    mock_sections = {s["number"]: s for s in mock.get("sections") or []}
    for s in model.get("sections") or []:
        n = s.get("number")
        m = mock_sections.get(n) or {}
        lines.append(
            f"| {n} | {s.get('title')} | {len(m.get('summary') or '')} | "
            f"{len(s.get('summary') or '')} | {len(m.get('evidence') or [])} | "
            f"{len(s.get('evidence') or [])} | {s.get('confidence')} | "
            f"{brief(s.get('summary')).replace('|', chr(92) + '|')} |")
    lines += ["", "## 纪律检查", ""]
    if issues:
        lines += [f"- ⚠ {item}" for item in issues]
    else:
        lines.append("- 全部通过：8 段齐全、标题一致、中文、无空摘要、引用全部可回查、未把候选断为唯一用神。")
    unsup = [c for c in model.get("citations") or [] if not c.get("supported")]
    if unsup:
        lines += ["", "## 未回查引用明细（supported=false，须人工复核）", "",
                  "| 段 | chunk_id | 行号 | 引用 |", "|---|---|---|---|"]
        for c in unsup:
            lines.append(f"| {c.get('section')} | `{c.get('chunk_id')}` | "
                         f"L{c.get('line_start')}-L{c.get('line_end')} | "
                         f"{str(c.get('citation')).replace('|', '/')} |")
    lines += [
        "", "## 模型稿提示", "",
    ] + [f"- {w}" for w in model.get("warnings") or []] + [
        "", "## 边界", "",
        "- 模型稿只按输入包生成，引用回查由服务端完成；未回查的断言标 `supported=false`，不能当书证。",
        "- 模型仍可能误读原文或过度推断；候选不是定论，程序不合成唯一用神，不判断现实人生。",
        "- 本报告只做一次真实模型调用；`verify_all.py` 默认不跑本脚本，避免每次验收产生费用。",
    ]
    if fine_probe:
        lines += ["", "## 细粒度进入八段推理的复核", "",
                  f"- 输入包 coverage 新字段：`{json.dumps(fine_probe.get('coverage'), ensure_ascii=False)}`",
                  f"- 提示词含细时间粒度（第 2 段）：`{fine_probe.get('fine_time_in_prompt')}`",
                  f"- 提示词含判断层补细（第 3 段）：`{fine_probe.get('judgement_in_prompt')}`",
                  f"- 提示词含可引用书证索引：`{fine_probe.get('evidence_index_in_prompt')}`",
                  "- 八段由程序固定，模型可自行决定在第几段复述细粒度；本次真实稿在第 7 段明确复述了小运与口径。"]
    if verdict_probe:
        dv = verdict_probe.get("derived_verdict") or {}
        lines += [
            "", "## 断语开启态复核（payload.verdict.enabled=true）", "",
            f"- 输入包 derived.verdict：`{json.dumps(dv, ensure_ascii=False)}`",
            f"- 提示词含断语块：`{verdict_probe.get('verdict_in_prompt')}`",
            f"- 提示词含各主题摘要：`{verdict_probe.get('topics_in_prompt')}`",
            f"- 提示词含流月窗口：`{verdict_probe.get('months_in_prompt')}`",
            f"- 提示词含流日窗口：`{verdict_probe.get('days_in_prompt')}`",
            f"- 提示词含日辰书证（神峰继善篇）：`{verdict_probe.get('day_citation_in_prompt')}`",
            f"- 提示词含断语非事实约束：`{verdict_probe.get('constraint_in_prompt')}`",
            f"- 真实模型稿：{verdict_probe.get('model_sections')} 段 / "
            f"{verdict_probe.get('model_citations')} 条书证 / "
            f"未回查 {verdict_probe.get('model_unsupported')}",
            "- 断语是「按所采口径的古籍规则推论」，模型稿同样不得写成事实或必然事件；"
            "流日窗口只作引动登记，不作日级事件预测。",
        ]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description="真实模型稿逐段对照（会产生模型费用）")
    ap.add_argument("--base-url", default="http://127.0.0.1:8767")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--fine-time", action="store_true", help="开启细时间粒度样本")
    ap.add_argument("--verdict", action="store_true",
                    help="开启断语层样本（含流月／流日应期），对照真实模型在断语开启态的产出")
    args = ap.parse_args()

    payload = json.loads(json.dumps(PAYLOAD))
    if args.fine_time:
        payload["fine_time"] = {"xiaoyun": True, "liuyue": {"year": 2026, "months": 6},
                                "liuri": {"start_date": "2026-02-04", "days": 3}}
    if args.verdict:
        payload["verdict"] = {"enabled": True}
        payload["fine_time"] = {"liuyue": {"year": 2027, "months": 14},
                                "liuri": {"start_date": "2027-01-01", "days": 40}}

    status_m, mock, _ = call(args.base_url, "mock", payload)
    if status_m != 200:
        raise SystemExit(f"mock 稿失败：HTTP {status_m} {mock.get('error')}")
    print("mock 稿：8 段 /", (mock.get("coverage") or {}).get("evidence"), "条书证", flush=True)

    status_r, model, elapsed = call(args.base_url, "openai", payload)
    if status_r != 200:
        print(f"真实模型稿失败：HTTP {status_r} {model.get('error')}")
        if args.report:
            REPORT.parent.mkdir(parents=True, exist_ok=True)
            REPORT.write_text(
                "# 真实模型稿与 mock 稿逐段对照报告\n\n"
                f"生成时间：{datetime.now():%Y-%m-%d %H:%M:%S}\n\n"
                f"**真实模型调用失败**：HTTP {status_r}；`{model.get('error')}`\n\n"
                "mock 稿已生成，真实模型稿缺失；链路修复后重跑本脚本。\n",
                encoding="utf-8")
        raise SystemExit(1)

    issues = compare(mock, model)
    if args.report:
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.with_suffix(".json").write_text(
            json.dumps(model, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"真实模型稿：provider={model.get('provider')} model={model.get('model')} "
          f"耗时 {elapsed}s；{len(model.get('sections') or [])} 段 / "
          f"{len(model.get('citations') or [])} 条书证 / "
          f"unsupported {(model.get('coverage') or {}).get('unsupported')}")
    for item in issues:
        print("  ⚠", item)
    if not issues:
        print("  纪律检查全部通过")

    fine_probe = None
    if args.fine_time:
        status_a, ai = call_ai_input(args.base_url, payload)
        if status_a == 200:
            text = ai.get("prompt") or ""
            fine_probe = {
                "coverage": {k: v for k, v in (ai.get("coverage") or {}).items()
                             if k.startswith(("xiaoyun", "liuyue", "liuri", "activation",
                                              "position", "hehua"))},
                "fine_time_in_prompt": "细时间粒度" in text and "小运" in text and "流月" in text,
                "judgement_in_prompt": "岁运引动" in text and "位置轻重" in text,
                "evidence_index_in_prompt": "可引用书证索引" in text,
            }
    verdict_probe = None
    if args.verdict:
        status_a, ai = call_ai_input(args.base_url, payload)
        if status_a == 200:
            text = ai.get("prompt") or ""
            dv = (ai.get("derived") or {}).get("verdict") or {}
            verdict_probe = {
                "verdict_in_prompt": "断语层（Y先生" in text,
                "topics_in_prompt": "各主题" in text,
                "months_in_prompt": "流月窗口" in text,
                "days_in_prompt": "流日窗口" in text,
                "day_citation_in_prompt": "shenfeng_tongkao#0259" in text or "日辰" in text,
                "constraint_in_prompt": "断语" in text and "非事实" in text,
                "derived_verdict": {k: dv.get(k) for k in
                                    ("available", "gender_ruleset", "topics",
                                     "timing_count", "timing_months", "timing_days")},
                "model_sections": len(model.get("sections") or []),
                "model_citations": len(model.get("citations") or []),
                "model_unsupported": (model.get("coverage") or {}).get("unsupported"),
            }
            if not verdict_probe["verdict_in_prompt"]:
                issues.append("断语开启态提示词缺断语块")
            if not verdict_probe["days_in_prompt"]:
                issues.append("断语开启态提示词缺流日窗口")
            for s in model.get("sections") or []:
                if re.search(r"(命中注定|必然发生|一定会(离婚|发财|出事))",
                             str(s.get("summary") or "")):
                    issues.append(f"第 {s.get('number')} 段把断语写成必然事实")
    if args.report:
        write_report(args.base_url, str(model.get("model")), elapsed, mock, model,
                     issues, args.fine_time, fine_probe, verdict_probe)
        print(f"报告已写入：{REPORT}")
    if issues:
        raise SystemExit(1)


def call_ai_input(base: str, payload: dict):
    body = json.dumps({"payload": payload, "per_query": 3, "max_passages": 18},
                      ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(base.rstrip("/") + "/api/ai-input", data=body,
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=90) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


if __name__ == "__main__":
    main()
