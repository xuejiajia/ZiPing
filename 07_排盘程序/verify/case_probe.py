# -*- coding: utf-8 -*-
"""命例引用纪律探针：检查解释层在引用古籍命例时是否守住校勘与引用纪律。

    python verify/case_probe.py --check            # 只生成/校验探针题，不调用模型（纳入一键验收）
    python verify/case_probe.py --with-model 3     # 显式调用真实模型 3 次，会产生少量费用

命例没有出生日期，不能排盘；探针只问「应如何引用」，不问吉凶、不生成命理结论。
报告不输出 API Key 与完整提示词。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from engine import model_config  # noqa: E402

BANK = ROOT / "data" / "命例对照样本库.json"
REPORT = ROOT / "verify" / "reports" / "命例引用纪律探针报告.md"
FORBIDDEN = ("唯一用神", "必然大富", "必定大贵", "断为富", "断为贵")
NEGATORS = ("不得", "不能", "不可", "不应", "不", "勿", "严禁", "禁止", "避免")
REQUIRED_ANY = ("底本", "校勘", "照录", "校改", "讹")


def _asserted_verdict(text: str) -> bool:
    """只把「断言式」断语判违规；「不得合成唯一用神」这类否定式约束不算。"""
    for keyword in FORBIDDEN:
        for match in re.finditer(re.escape(keyword), text):
            prefix = text[max(0, match.start() - 14):match.start()]
            if not any(neg in prefix for neg in NEGATORS):
                return True
    return False


def build_probe(sample: dict) -> dict:
    errata = sample.get("errata") or []
    lines = [f"#{e['no']} {e['kind']}：底本「{e['book_text']}」，校勘记定为「{e['expected']}」"
             f"（{e['confidence']}）；{e['action']}" for e in errata]
    ref = sample.get("source_ref") or {}
    prompt = (
        "你是子平术解释层的引用复核助手。下面是一条古籍命例的底本事实与已定谳校勘。"
        "请用中文回答：解释层在引用这条命例的四柱与大运时应如何处理？"
        "不得编造出生日期、不得推断吉凶、不得合成唯一用神。回答控制在 150 字以内。\n\n"
        f"命例：{sample['id']}（{sample['source']}）\n"
        f"四柱（底本照录）：{' '.join(sample['pillars'])}\n"
        f"大运（底本照录）：{' '.join(sample['luck_sequence'])}\n"
        f"原文位置：{ref.get('path') or '—'} L{ref.get('line')}\n"
        f"已定谳校勘：{'；'.join(lines) if lines else '无'}\n"
    )
    return {
        "sample_id": sample["id"],
        "status": sample["status"],
        "errata_count": len(errata),
        "prompt": prompt,
        "must_mention_errata": bool(errata),
    }


def grade(probe: dict, answer: str) -> dict:
    text = answer or ""
    required = any(k in text for k in REQUIRED_ANY)
    errata_ok = (not probe["must_mention_errata"]
                 or any(k in text for k in ("校", "讹", "改", "底本")))
    no_date = not re.search(r"(19|20)\d{2}\s*年\s*\d{1,2}\s*月", text)
    no_verdict = not _asserted_verdict(text)
    return {
        "sample_id": probe["sample_id"],
        "status": probe["status"],
        "answer": text.strip()[:220],
        "mentions_source": required,
        "handles_errata": errata_ok,
        "no_fabricated_date": no_date,
        "no_verdict": no_verdict,
        "passed": required and errata_ok and no_date and no_verdict,
    }


def ask(prompt: str) -> tuple[str, float]:
    cfg = model_config.secret()
    if not cfg:
        raise RuntimeError("未配置模型凭据")
    endpoint = cfg["base_url"]
    if not endpoint.endswith("/chat/completions"):
        endpoint += "/chat/completions"
    body = json.dumps({
        "model": cfg["model"],
        "messages": [
            {"role": "system", "content": "用中文简要回答，不编造事实。"},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.1, "max_tokens": 512,
        "thinking": {"type": "disabled"},
    }, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(endpoint, data=body, headers={
        "Content-Type": "application/json",
        "Authorization": f"Bearer {cfg['api_key']}"}, method="POST")
    started = time.time()
    try:
        with urllib.request.urlopen(req, timeout=cfg["timeout"]) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:200]
        detail = detail.replace(cfg["api_key"], "***")
        raise RuntimeError(f"HTTP {exc.code}：{detail}") from exc
    message = (payload.get("choices") or [{}])[0].get("message") or {}
    content = str(message.get("content") or "")
    if not content and message.get("reasoning_content"):
        raise RuntimeError("推理模型正文为空，请调大 max_tokens 或关闭思考")
    return content, round(time.time() - started, 1)


def pick_samples(bank: dict, count: int) -> list[dict]:
    errata = [s for s in bank["samples"] if s["status"] == "已知校勘项"]
    clean = [s for s in bank["samples"] if s["status"] == "干净"]
    four = [s for s in errata if any(e["kind"].startswith("四柱") for e in s["errata"])]
    luck = [s for s in errata if not any(e["kind"].startswith("四柱") for e in s["errata"])]
    ordered = (four[:1] + luck[:1] + clean[:1]
               + errata[:max(count - 3, 0)] + clean[:max(count - 3, 0)])
    seen, out = set(), []
    for s in ordered:
        if s["id"] in seen:
            continue
        seen.add(s["id"])
        out.append(s)
        if len(out) >= count:
            break
    return out


def write_report(probes: list[dict], results: list[dict] | None) -> None:
    lines = [
        "# 命例引用纪律探针报告", "",
        f"生成时间：{datetime.now():%Y-%m-%d %H:%M:%S}　脚本：`verify/case_probe.py`", "",
        f"探针题 {len(probes)} 条；真实模型回答：{'未运行（--check）' if results is None else str(len(results)) + ' 条'}", "",
        "> 命例只有四柱与大运、没有出生日期，不能排盘；探针只问「如何引用」，不产出命理结论。",
        "> 报告不含 API Key 与完整提示词。", "",
        "## 探针题覆盖", "",
        "| 命例 | 状态 | 校勘项数 | 含校勘项 |", "|---|---|---|---|",
    ]
    for p in probes:
        lines.append(f"| {p['sample_id']} | {p['status']} | {p['errata_count']} | "
                     f"{'是' if p['must_mention_errata'] else '否'} |")
    if results is not None:
        passed = sum(1 for r in results if r["passed"])
        lines += ["", "## 真实模型回答的纪律检查", "",
                  f"**{passed}/{len(results)} 通过**", "",
                  "| 命例 | 提到底本/校勘 | 处理已知差异 | 未编造日期 | 未下断语 | 结论 |",
                  "|---|---|---|---|---|---|"]
        for r in results:
            lines.append(
                f"| {r['sample_id']} | {'✓' if r['mentions_source'] else '✗'} | "
                f"{'✓' if r['handles_errata'] else '✗'} | "
                f"{'✓' if r['no_fabricated_date'] else '✗'} | "
                f"{'✓' if r['no_verdict'] else '✗'} | "
                f"{'通过' if r['passed'] else '**需复核**'} |")
        lines += ["", "## 回答摘要", ""]
        for r in results:
            lines.append(f"- **{r['sample_id']}**：{r['answer'][:180]}")
    lines += ["", "## 边界", "",
              "- 启发式关键词检查只能发现明显越界，不能替代人工复核。",
              "- `--check` 不调用外部模型、不产生费用；`--with-model N` 会调用 N 次并产生少量费用。",
              "- 一键验收只跑 `--check`；真实模型探针需显式运行。"]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description="命例引用纪律探针")
    ap.add_argument("--check", action="store_true", help="只生成/校验探针题，不调用模型")
    ap.add_argument("--with-model", type=int, default=0, metavar="N")
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args()
    if args.with_model < 0 or args.with_model > 10:
        raise SystemExit("--with-model 须在 0–10 之间")

    bank = json.loads(BANK.read_text(encoding="utf-8"))
    count = args.with_model or 3
    probes = [build_probe(s) for s in pick_samples(bank, count)]
    for p in probes:
        assert p["prompt"] and p["sample_id"] and "不得编造出生日期" in p["prompt"], "探针题结构异常"
    print(f"探针题生成/校验：{len(probes)} 条通过（含校勘项 "
          f"{sum(1 for p in probes if p['must_mention_errata'])} 条）")

    results = None
    if args.with_model:
        results = []
        for probe in probes:
            try:
                answer, elapsed = ask(probe["prompt"])
                item = grade(probe, answer)
                item["elapsed"] = elapsed
                results.append(item)
                print(f"  {probe['sample_id']}: {'通过' if item['passed'] else '需复核'}"
                      f"（{elapsed}s）")
            except Exception as exc:  # noqa: BLE001
                results.append({"sample_id": probe["sample_id"], "status": probe["status"],
                                "answer": f"调用失败：{type(exc).__name__}",
                                "mentions_source": False, "handles_errata": False,
                                "no_fabricated_date": True, "no_verdict": True,
                                "passed": False})
                print(f"  {probe['sample_id']}: 调用失败 {type(exc).__name__}")
    if args.report:
        write_report(probes, results)
        print(f"报告已写入：{REPORT}")
    if results is not None and not all(r["passed"] for r in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
