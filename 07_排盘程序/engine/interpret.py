# -*- coding: utf-8 -*-
"""解释层：把 AI 输入包转成结构化的八段解读稿。

本模块只负责“接线”和“校验”，不重新排盘，也不合成唯一用神。默认 provider
是 `mock`，用于在没有外部模型时跑通网页、schema 与引用校验；配置环境变量后
可切换到 OpenAI 兼容的 `/chat/completions` 接口。
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

from . import model_config

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT / "schema" / "解释输出.schema.json"
VERSION = "0.1.0"
DISCLAIMER = (
    "本稿是程序结构稿：只复述排盘、候选与输入包中的原文，不构成命理结论；"
    "候选是否成立、是否取用，仍须由解释层结合成败救应与岁运复核。"
)
MODEL_DISCLAIMER = (
    "本稿由外部模型按输入包生成，引用已做回查，但模型仍可能误读原文或过度推断；"
    "不构成命理结论，须由人工结合成败救应与岁运复核。"
)


class InterpretError(RuntimeError):
    """解释层不可用或输出不合契约。"""


def _sections(ai_input: dict) -> list[dict]:
    sections = ai_input.get("sections") or []
    if not sections:
        raise InterpretError("AI 输入包缺少 sections")
    return sections


def _clip(text: Any, limit: int = 260) -> str:
    value = str(text or "").strip()
    if len(value) > limit:
        return value[:limit].rstrip() + "……"
    return value


def _evidence_from_citation(item: dict) -> dict | None:
    citation = item.get("citation")
    source = item.get("source") or {}
    chunk_id = item.get("chunk_id") or source.get("chunk_id")
    if not citation or not chunk_id:
        return None
    quote = item.get("quote") or item.get("text") or ""
    return {
        "citation": citation,
        "chunk_id": chunk_id,
        "line_start": item.get("line_start", source.get("line_start", 0)),
        "line_end": item.get("line_end", source.get("line_end", 0)),
        "quote": _clip(quote) or "（原文见所列章节与行号）",
        "supported": True,
    }


def _evidence_from_passage(item: dict) -> dict | None:
    citation = item.get("citation")
    chunk_id = item.get("chunk_id")
    if not citation or not chunk_id:
        return None
    return {
        "citation": citation,
        "chunk_id": chunk_id,
        "line_start": item.get("line_start", 0),
        "line_end": item.get("line_end", 0),
        "quote": _clip(item.get("quote") or item.get("text") or "") or "（原文见所列章节与行号）",
        "supported": True,
    }


def _group_passages(ai_input: dict, schools: tuple[str, ...], limit: int) -> list[dict]:
    retrieval = ai_input.get("retrieval") or {}
    groups = retrieval.get("groups") or []
    out: list[dict] = []
    for group in groups:
        if group.get("school") not in schools:
            continue
        for hit in group.get("hits") or []:
            evidence = _evidence_from_passage(hit)
            if evidence:
                out.append(evidence)
            if len(out) >= limit:
                return out
    for passage in retrieval.get("passages") or []:
        evidence = _evidence_from_passage(passage)
        if evidence:
            out.append(evidence)
        if len(out) >= limit:
            break
    return out[:limit]


def _citations_from_reading(reading: dict, section: int) -> list[dict]:
    evidence: list[dict] = []
    if section == 3:
        for candidate in (reading.get("pattern") or {}).get("candidates") or []:
            for item in candidate.get("citations") or []:
                ev = _evidence_from_citation(item)
                if ev:
                    evidence.append(ev)
    elif section == 5:
        item = reading.get("climate") or {}
        ev = _evidence_from_citation(item)
        if ev:
            evidence.append(ev)
    elif section == 6:
        for item in (reading.get("bingyao") or {}).get("citations") or []:
            ev = _evidence_from_citation(item)
            if ev:
                evidence.append(ev)
        for item in (reading.get("conghua") or {}).get("citations") or []:
            ev = _evidence_from_citation(item)
            if ev:
                evidence.append(ev)
    return evidence


def _pattern_summary(reading: dict) -> str:
    candidates = (reading.get("pattern") or {}).get("candidates") or []
    if not candidates:
        return "程序未列出明确格局候选。"
    return "；".join(
        f"{item.get('ge')}（权重 {item.get('weight')}）" for item in candidates[:3]
    )


def _strength_summary(reading: dict) -> str:
    strength = reading.get("strength") or {}
    verdict = strength.get("verdict") or "未判"
    support = strength.get("support_ratio")
    support_text = f"{support:.0%}" if isinstance(support, (int, float)) else "—"
    return f"旺衰粗判：{verdict}；扶助占比 {support_text}。这只是十神占比粗判，未计刑冲合会与岁运。"


def _climate_summary(reading: dict) -> str:
    climate = reading.get("climate") or {}
    primary = "、".join(climate.get("primary") or []) or "—"
    secondary = "、".join(climate.get("secondary") or []) or "—"
    avoid = "、".join(climate.get("avoid") or []) or "—"
    return f"调候：主用 {primary}；又及 {secondary}；忌 {avoid}；scope={climate.get('scope', '—')}。"


def _bingyao_summary(reading: dict) -> str:
    bingyao = reading.get("bingyao") or {}
    if not bingyao.get("applicable"):
        return f"病药暂不立：{bingyao.get('reason') or '未满足立病条件'}。"
    disease = bingyao.get("disease") or {}
    medicines = "、".join(item.get("god", "—") for item in bingyao.get("medicines") or [])
    return f"病类：{disease.get('group') or '—'}；药类：{medicines or '—'}；只作候选，不作唯一取用。"


def _conghua_summary(reading: dict) -> str:
    cg = reading.get("conghua") or {}
    if cg.get("follow"):
        return f"从格候补：{cg['follow'].get('type')}（{cg['follow'].get('grade')}）。"
    if cg.get("special"):
        return f"专旺候补：{cg['special'].get('name')}（{cg['special'].get('grade')}）。"
    return "未见明确的从格、专旺或化气候选。"


def _mock_section(number: int, title: str, ai_input: dict) -> dict:
    result = ai_input
    reading = result.get("derived") or {}
    chart = result.get("chart") or {}
    luck = result.get("luck") or {}
    liunian = result.get("liunian") or {}
    if number == 1:
        birth = ((result.get("input") or {}).get("birth") or {})
        rules = result.get("rules") or {}
        summary = (
            f"出生 {birth.get('local_datetime', '—')}；时区 {birth.get('timezone', '—')}；"
            f"规则集 {rules.get('rule_set_id', '—')}；warning {len(result.get('warnings') or [])} 条。"
        )
        evidence = []
        confidence = "high"
    elif number == 2:
        pillars = result.get("pillars") or {}
        day_master = chart.get("day_master") or {}
        summary = (
            "四柱：" + " ".join(f"{key}{pillars.get(key, '—')}" for key in ("年", "月", "日", "时"))
            + f"；日主 {day_master.get('name', '—')}；"
            f"大运 {len(luck.get('steps') or [])} 步；流年 {len(liunian.get('rows') or [])} 年。"
        )
        evidence = []
        confidence = "high"
    elif number == 3:
        summary = "格局候选：" + _pattern_summary(reading) + "；程序只列候选，不合成唯一用神。"
        evidence = _citations_from_reading(reading, 3)[:8]
        confidence = "medium"
    elif number == 4:
        summary = _strength_summary(reading)
        evidence = _group_passages(ai_input, ("wangshuai",), 3)
        confidence = "medium"
    elif number == 5:
        summary = _climate_summary(reading)
        evidence = _citations_from_reading(reading, 5)[:6]
        confidence = "medium"
    elif number == 6:
        summary = _bingyao_summary(reading).rstrip("。") + "；" + _conghua_summary(reading)
        evidence = _citations_from_reading(reading, 6)[:6]
        confidence = "medium"
    elif number == 7:
        summary = "各体系并列展示；格局、旺衰、调候、病药、从化、流年之间不强行合成一个唯一答案。"
        evidence = _group_passages(ai_input, ("gufa", "xingming", "jichu"), 3)
        confidence = "low"
    else:
        summary = "本稿是本地结构稿，只复述程序结果与原文候选，不构成命理结论。"
        evidence = []
        confidence = "low"
    return {
        "number": number,
        "title": title,
        "summary": summary,
        "confidence": confidence,
        "evidence": evidence,
        "disputes": [],
        "caveats": [] if number != 8 else ["结构稿，不替代解释层复核。"],
    }


def build_mock(ai_input: dict) -> dict:
    sections = []
    for item in _sections(ai_input):
        sections.append(_mock_section(item["number"], item["title"], ai_input))
    citations = []
    for section in sections:
        for evidence in section["evidence"]:
            citations.append({**evidence, "section": section["number"]})
    unsupported = sum(1 for item in citations if not item.get("supported"))
    return {
        "available": True,
        "version": VERSION,
        "provider": "mock",
        "is_mock": True,
        "model": "ziping-mock-v0",
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "sections": sections,
        "citations": citations,
        "coverage": {
            "sections": len(sections),
            "evidence": len(citations),
            "unsupported": unsupported,
            "prompt_chars": len(ai_input.get("prompt") or ""),
            "retrieval_available": bool((ai_input.get("retrieval") or {}).get("available")),
            "liunian_years": int((ai_input.get("coverage") or {}).get("liunian_years") or 0),
        },
        "source_manifest": ai_input.get("source_manifest") or {},
        "disclaimer": DISCLAIMER,
        "warnings": [
            "本地结构稿：未调用外部模型，只复述程序结果与输入包原文。"
        ] + ([ai_input["retrieval"]["warning"]] if (ai_input.get("retrieval") or {}).get("warning") else []),
    }


def _model_prompt(ai_input: dict) -> str:
    """精简输出契约：不再把 3 KB 的完整 JSON Schema 塞进提示词。

    长提示词会显著拖慢小参数模型，且模型容易照抄 schema 里的注释与字段说明。
    服务端仍用 schema/解释输出.schema.json 做硬校验，提示词只描述必需结构。
    """
    contract = (
        "输出契约：只输出一个 JSON 对象，顶层只允许 sections 一个字段，值为恰好 8 个元素的数组。\n"
        "每个元素必须含 number（1–8 整数）、title（与输入包八段标题一致的中文）、"
        "summary（非空中文，120–200 字）、confidence（high / medium / low 之一）、"
        "evidence（数组）、disputes（中文字符串数组，不超过 3 条）、caveats（中文字符串数组，不超过 3 条）。\n"
        "evidence 每项必须含 citation（书名·卷·章节·L行号）、chunk_id、line_start、line_end、quote；"
        "chunk_id 必须原样复制附录 [chunk_id=...] 或末尾「可引用书证索引」表中的值，"
        "line_start / line_end 取同一行的 L 行号；禁止用章节号拼接或自造 ID；不要编造古籍原文。\n"
        "不要 Markdown、不要代码围栏、不要注释、不要 sections 之外的顶层字段；全程中文。\n"
    )
    raw = ai_input.get("prompt") or ""
    # 断语层开启时尾部多了主题推论与命中引文索引，预算相应放宽，避免断语块被截掉。
    budget = 11000 if "## 断语层（Y先生" in raw else 9000
    truncated = len(raw) > budget
    if truncated:
        # 头部必须整段保留第 1–2 段：四柱、大运逐步结构与流年表都在那里，
        # 按固定 3000 字切会把大运后半段和流年切掉，解释层就只剩“候选”可讲。
        head = 3000
        section3 = raw.find("\n## 3.")
        if section3 > 0:
            head = min(max(head, section3), 4500)
        # 尾部保留更多：使用约束与「可引用书证索引」都在末尾，不能被截掉。
        tail = max(budget - head, 3000)
        raw = (raw[:head]
               + "\n……（中段原文附录按提示词预算截断；未列出的书证不得引用）……\n"
               + raw[-tail:])
    note = "本输入包原文附录已按预算截断，未列出的书证不得引用。\n" if truncated else ""
    return (
        "你是子平术解释层。只根据下面的 AI 输入包写八段结构化解读，"
        "不得重新排盘，不得合成唯一用神，不得把候选当定论，"
        "所有引用必须来自输入包中的 passage 或 derived citation；"
        "所有标题、摘要、分歧、提示和免责声明必须使用中文，不得输出英文段落或英文术语（古籍书名与原文除外）。\n"
        + contract + note + "\n=== AI 输入包 ===\n" + raw + "\n"
    )


def _extract_json_object(text: str) -> dict:
    """容忍模型在 JSON 前后加说明文字或代码围栏；截断时给出明确错误。"""
    raw = (text or "").strip()
    if raw.startswith("```"):
        lines = raw.splitlines()
        if lines and lines[0].strip().startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        raw = "\n".join(lines).strip()
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    start = raw.find("{")
    if start < 0:
        raise InterpretError("模型响应中没有 JSON 对象")
    depth, in_string, escape = 0, False, False
    for i in range(start, len(raw)):
        ch = raw[i]
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                try:
                    parsed = json.loads(raw[start:i + 1])
                except json.JSONDecodeError as exc:
                    raise InterpretError(f"模型未返回合法 JSON：{exc}") from exc
                if not isinstance(parsed, dict):
                    raise InterpretError("模型返回的 JSON 不是对象")
                return parsed
    raise InterpretError("模型返回的 JSON 不完整，可能被 max_tokens 截断，请调大超时或缩短输入包")


def _openai_completion(prompt: str, *, base_url: str, api_key: str, model: str,
                       timeout: int, max_tokens: int = 8192) -> dict:
    """OpenAI 兼容 /chat/completions。

    推理型模型（如 deepseek-flash）会把 tokens 大量花在 reasoning_content 上：
    4096 时 content 为空、finish_reason=length，因此八段稿默认给 8192。
    若接口声明的上限较小（HTTP 400 且提示 max_tokens），自动降级到 4096 重试一次。
    """
    endpoint = base_url.rstrip("/")
    if not endpoint.endswith("/chat/completions"):
        endpoint += "/chat/completions"

    def once(limit: int, extra: dict) -> dict:
        body = json.dumps({
            "model": model,
            "messages": [
                {"role": "system", "content": "只输出符合给定结构的中文 JSON 对象，不要 Markdown。"},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.1,
            "max_tokens": limit,
            **extra,
        }, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            endpoint, data=body,
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {api_key}"},
            method="POST")
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:240]
            detail = detail.replace(api_key, "***")
            raise InterpretError(f"模型接口返回 HTTP {exc.code}：{detail}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise InterpretError(f"模型接口不可用：{exc}") from exc

    # 首选关闭思考（DeepSeek V3.2 系支持 thinking.type=disabled）：推理模型
    # 会把 tokens 全花在 reasoning_content 上，正文为空。其余档位是兼容降级：
    # 不支持该参数 → 去掉并放宽预算 → 接口上限较小 → 4096。
    attempts = [
        (max_tokens, {"thinking": {"type": "disabled"}}),
        (16384, {}),
        (4096, {}),
    ]
    last: InterpretError | None = None
    for limit, extra in attempts:
        try:
            payload = once(limit, extra)
        except InterpretError as exc:
            last = exc
            text = str(exc)
            if "HTTP 400" in text or "max_tokens" in text or "thinking" in text:
                continue
            raise
        try:
            message = payload["choices"][0]["message"]
            content = message.get("content")
        except (KeyError, IndexError, TypeError, AttributeError) as exc:
            raise InterpretError("模型响应缺少 choices[0].message.content") from exc
        if content:
            return _extract_json_object(content)
        last = InterpretError(
            f"模型正文为空（输出预算 {limit}，reasoning 用了 "
            f"{len(message.get('reasoning_content') or '')} 字符），正在尝试下一档配置")
    raise last or InterpretError("模型未返回正文")


def _known_evidence(ai_input: dict) -> set[tuple[str, int, int]]:
    known: set[tuple[str, int, int]] = set()
    for passage in (ai_input.get("retrieval") or {}).get("passages") or []:
        chunk_id = passage.get("chunk_id")
        if chunk_id:
            known.add((chunk_id, int(passage.get("line_start") or 0), int(passage.get("line_end") or 0)))
    for group in (ai_input.get("retrieval") or {}).get("groups") or []:
        for hit in group.get("hits") or []:
            chunk_id = hit.get("chunk_id")
            if chunk_id:
                known.add((chunk_id, int(hit.get("line_start") or 0), int(hit.get("line_end") or 0)))
    reading = ai_input.get("derived") or {}
    for candidate in (reading.get("pattern") or {}).get("candidates") or []:
        for item in candidate.get("citations") or []:
            source = item.get("source") or {}
            chunk_id = item.get("chunk_id") or source.get("chunk_id")
            if chunk_id:
                known.add((chunk_id, int(source.get("line_start") or 0),
                          int(source.get("line_end") or 0)))
    for item in (
        [reading.get("climate") or {}]
        + (reading.get("bingyao") or {}).get("citations", [])
        + (reading.get("conghua") or {}).get("citations", [])
    ):
        source = item.get("source") or {}
        chunk_id = item.get("chunk_id") or source.get("chunk_id")
        if chunk_id:
            known.add((chunk_id, int(source.get("line_start") or 0),
                      int(source.get("line_end") or 0)))
    # 与提示词「可引用书证索引」完全同步：索引已收录断语命中引文与复核层引文，
    # 回查集合直接采用索引条目，避免模型照录的合法断语书证被误判未回查。
    for item in ai_input.get("evidence_index") or []:
        chunk_id = item.get("chunk_id")
        if chunk_id:
            known.add((chunk_id, int(item.get("line_start") or 0),
                       int(item.get("line_end") or 0)))
    return known


def _normalize_evidence(raw: dict, known: set[tuple[str, int, int]]) -> dict | None:
    citation = raw.get("citation")
    chunk_id = raw.get("chunk_id")
    if not citation or not chunk_id:
        return None
    start = int(raw.get("line_start") or 0)
    end = int(raw.get("line_end") or 0)
    supported = (chunk_id, start, end) in known
    return {
        "citation": citation,
        "chunk_id": chunk_id,
        "line_start": start,
        "line_end": end,
        "quote": _clip(raw.get("quote") or raw.get("text") or "") or "（原文见所列章节与行号）",
        "supported": supported,
    }


def _normalize_model(raw: dict, ai_input: dict, *, model: str) -> dict:
    sections_raw = raw.get("sections")
    if not isinstance(sections_raw, list) or len(sections_raw) != 8:
        raise InterpretError("模型输出 sections 必须是 8 段")
    titles = {item["number"]: item["title"] for item in _sections(ai_input)}
    known = _known_evidence(ai_input)
    sections = []
    for index, item in enumerate(sections_raw, start=1):
        if not isinstance(item, dict):
            raise InterpretError(f"第 {index} 段不是对象")
        evidence = []
        for raw_evidence in item.get("evidence") or []:
            if not isinstance(raw_evidence, dict):
                continue
            normalized = _normalize_evidence(raw_evidence, known)
            if normalized:
                evidence.append(normalized)
        summary = _clip(item.get("summary") or "")
        if not summary:
            raise InterpretError(f"第 {index} 段缺少 summary")
        sections.append({
            "number": index,
            "title": titles.get(index, f"第{index}段"),
            "summary": summary,
            "confidence": item.get("confidence") if item.get("confidence") in ("high", "medium", "low") else "low",
            "evidence": evidence,
            "disputes": [str(x) for x in (item.get("disputes") or [])][:8],
            "caveats": [str(x) for x in (item.get("caveats") or [])][:8],
        })
    citations = []
    for section in sections:
        for evidence in section["evidence"]:
            citations.append({**evidence, "section": section["number"]})
    unsupported = sum(1 for item in citations if not item.get("supported"))
    warnings = ["模型稿：按输入包生成，引用已回查，但仍需人工复核。"]
    if unsupported:
        warnings.append("模型输出未提供可回查引用的断言已标为 unsupported。")
    return {
        "available": True,
        "version": VERSION,
        "provider": "openai",
        "is_mock": False,
        "model": model,
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "sections": sections,
        "citations": citations,
        "coverage": {
            "sections": 8,
            "evidence": len(citations),
            "unsupported": unsupported,
            "prompt_chars": len(ai_input.get("prompt") or ""),
            "retrieval_available": bool((ai_input.get("retrieval") or {}).get("available")),
            "liunian_years": int((ai_input.get("coverage") or {}).get("liunian_years") or 0),
        },
        "source_manifest": ai_input.get("source_manifest") or {},
        "disclaimer": MODEL_DISCLAIMER,
        "warnings": warnings,
    }


def _config(provider: str | None, model: str | None,
            override: dict | None = None) -> tuple[str, dict | None]:
    """凭据优先级：请求内显式配置 > 本机配置 > 环境变量 > mock。

    provider 缺省为 auto：已配置凭据时走模型，否则退回本地结构稿，不静默
    发起外部请求。显式 mock 永远不联网，显式 openai 缺凭据直接报错。
    """
    cfg = override or model_config.secret()
    selected = (provider or os.getenv(model_config.ENV["provider"]) or "auto").strip().lower()
    if selected not in ("mock", "openai", "auto"):
        raise InterpretError("provider 只能是 mock、openai 或 auto")
    if selected == "auto":
        selected = "openai" if cfg else "mock"
    if selected == "mock":
        return "mock", None
    if not cfg:
        raise InterpretError(
            "openai provider 需要本机「API 接口设置」或环境变量 "
            "ZIPING_MODEL_BASE_URL / ZIPING_MODEL_API_KEY / ZIPING_MODEL_NAME"
        )
    model_name = (model or cfg.get("model") or os.getenv(model_config.ENV["model"]) or "").strip()
    if not model_name:
        raise InterpretError("未指定模型名称")
    # 输入包 1.1–1.6 万字，小参数模型生成八段 JSON 常需 40–90 秒；
    # 配置低于 90 秒时自动放宽，避免把「超时」误判为「接口不可用」。
    timeout = max(int(cfg.get("timeout") or 120), 90)
    return "openai", {
        "base_url": cfg["base_url"], "api_key": cfg["api_key"],
        "model": model_name, "timeout": timeout,
    }


def build_interpretation(ai_input: dict, *, provider: str | None = None,
                         model: str | None = None, config: dict | None = None) -> dict:
    """生成结构化解读；默认 auto，配置本机凭据后可走 OpenAI 兼容接口。"""
    selected, resolved = _config(provider, model, config)
    if selected == "mock":
        return build_mock(ai_input)
    assert resolved is not None
    raw = _openai_completion(
        _model_prompt(ai_input),
        base_url=resolved["base_url"],
        api_key=resolved["api_key"],
        model=resolved["model"],
        timeout=resolved["timeout"],
    )
    return _normalize_model(raw, ai_input, model=resolved["model"])


# ---------------- 多轮追问 ----------------

FOLLOWUP_DISCLAIMER = (
    "追问回答只依据已有八段稿与输入包原文；候选不是定论，不合成唯一用神，"
    "不重新排盘，不构成现实决策依据。"
)


def _mock_followup(session: dict, question: str) -> dict:
    sections = session.get("sections") or []
    picked = []
    keywords = [s.get("title") or "" for s in sections]
    for index, section in enumerate(sections):
        title = (section.get("title") or "")
        if any(ch and ch in question for ch in title[:2]) or str(section.get("number")) in question:
            picked.append(section)
    if not picked:
        picked = [s for s in sections if s.get("number") in (3, 6, 8)]
    lines = [f"{s.get('number')}. {s.get('title')}：{s.get('summary')}" for s in picked[:3]]
    answer = (
        f"关于「{_clip(question, 60)}」，本地结构稿只能复述已有八段：\n"
        + "\n".join(lines)
        + "\n\n本稿未调用外部模型；若需要真正的追问推理，请在「API 接口设置」中配置并选择外部模型稿。"
    )
    return {
        "available": True, "provider": "mock", "is_mock": True,
        "session_id": session.get("id"), "question": question, "answer": answer,
        "citations": [dict(c) for c in (session.get("known_citations") or [])[:2]],
        "disclaimer": FOLLOWUP_DISCLAIMER,
        "warnings": ["本地结构稿：仅复述已有八段，不生成新判断。"],
    }


def _followup_prompt(session: dict, question: str) -> str:
    sections = "\n".join(
        f"{s.get('number')}. {s.get('title')}：{s.get('summary')}"
        for s in session.get("sections") or [])
    history = "\n".join(
        f"问：{t.get('question')}\n答：{_clip(t.get('answer'), 400)}"
        for t in (session.get("turns") or [])[-6:])
    evidence = "\n".join(
        f"{c.get('citation')} [{c.get('chunk_id')} L{c.get('line_start')}-L{c.get('line_end')}]"
        for c in (session.get("known_citations") or [])[:20])
    return (
        "你是子平术解释层的追问助手。只依据已有八段稿与输入包原文回答用户追问，"
        "不得重新排盘，不得合成唯一用神，不得把候选当定论，不得编造古籍原文；"
        "引用只能来自下方「可用书证」，必须带 chunk_id 与行号。全程中文。\n"
        "只输出一个 JSON 对象，格式为 {\"answer\": \"中文回答\", "
        "\"citations\": [{\"citation\": \"...\", \"chunk_id\": \"...\", "
        "\"line_start\": 0, \"line_end\": 0, \"quote\": \"...\"}]}，不要代码围栏。\n\n"
        f"=== 已有八段 ===\n{sections}\n\n"
        f"=== 历史追问 ===\n{history or '（无）'}\n\n"
        f"=== 可用书证 ===\n{evidence or '（无）'}\n\n"
        f"=== 输入包原文（可能截断）===\n{(session.get('prompt') or '')[:6000]}\n\n"
        f"=== 本次追问 ===\n{question}\n"
    )


def _normalize_followup(raw: dict, session: dict, question: str, *, model: str) -> dict:
    if not isinstance(raw, dict) or not str(raw.get("answer") or "").strip():
        raise InterpretError("模型追问响应缺少 answer")
    known = {
        (c.get("chunk_id"), int(c.get("line_start") or 0), int(c.get("line_end") or 0))
        for c in session.get("known_citations") or [] if c.get("chunk_id")
    }
    citations = []
    for item in (raw.get("citations") or [])[:8]:
        if not isinstance(item, dict):
            continue
        chunk_id = item.get("chunk_id")
        if not chunk_id:
            continue
        start, end = int(item.get("line_start") or 0), int(item.get("line_end") or 0)
        citations.append({
            "citation": item.get("citation") or "（未注明出处）",
            "chunk_id": chunk_id, "line_start": start, "line_end": end,
            "quote": _clip(item.get("quote") or "") or "（原文见所列章节与行号）",
            "supported": (chunk_id, start, end) in known,
        })
    unsupported = sum(1 for c in citations if not c["supported"])
    return {
        "available": True, "provider": "openai", "is_mock": False, "model": model,
        "session_id": session.get("id"), "question": question,
        "answer": _clip(raw["answer"], 1600), "citations": citations,
        "unsupported": unsupported,
        "disclaimer": FOLLOWUP_DISCLAIMER,
        "warnings": ["模型稿：引用已回查，仍须人工复核。"]
                    + (["存在未能回查的引用，已标 supported=false。"] if unsupported else []),
    }


def build_followup(session: dict, question: str, *, provider: str | None = None,
                   config: dict | None = None) -> dict:
    """基于已有会话做一轮追问；引用必须回查到会话的已知书证集合。"""
    question = str(question or "").strip()
    if not question:
        raise InterpretError("追问内容不能为空")
    if len(question) > 500:
        raise InterpretError("追问内容请控制在 500 字以内")
    selected, resolved = _config(provider or "auto", None, config)
    if selected == "mock":
        return _mock_followup(session, question)
    assert resolved is not None
    raw = _openai_completion(
        _followup_prompt(session, question),
        base_url=resolved["base_url"], api_key=resolved["api_key"],
        model=resolved["model"], timeout=resolved["timeout"], max_tokens=4096)
    return _normalize_followup(raw, session, question, model=resolved["model"])
