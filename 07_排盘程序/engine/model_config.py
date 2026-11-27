# -*- coding: utf-8 -*-
"""本机模型接口配置：只写用户目录，不写项目目录、不进同步盘、不回显、不写日志。

优先级：请求内显式配置 > 本机配置 > 环境变量 > mock。
测试连接只发一次最小 chat/completions 请求，返回值不含密钥。
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

CONFIG_DIR = Path.home() / ".workbuddy" / "ziping"
CONFIG_FILE = CONFIG_DIR / "model.local.json"
ENV = {
    "provider": "ZIPING_INTERPRET_PROVIDER",
    "base_url": "ZIPING_MODEL_BASE_URL",
    "api_key": "ZIPING_MODEL_API_KEY",
    "model": "ZIPING_MODEL_NAME",
    "timeout": "ZIPING_MODEL_TIMEOUT",
}


class ConfigError(ValueError):
    """配置不合法。"""


def _read_local() -> dict:
    if not CONFIG_FILE.exists():
        return {}
    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _write_local(data: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, ensure_ascii=False, indent=2)
    CONFIG_FILE.write_text(payload + "\n", encoding="utf-8")
    try:
        os.chmod(CONFIG_FILE, 0o600)
    except OSError:
        pass  # Windows 上 chmod 语义有限，目录本身在用户配置下


def mask(key: str) -> str:
    if not key:
        return ""
    if len(key) <= 8:
        return "*" * len(key)
    return f"{key[:3]}{'*' * 6}{key[-4:]}"


def validate(cfg: dict, *, require_key: bool = True) -> dict:
    if not isinstance(cfg, dict):
        raise ConfigError("配置必须是对象")
    base_url = str(cfg.get("base_url") or "").strip().rstrip("/")
    model = str(cfg.get("model") or "").strip()
    api_key = str(cfg.get("api_key") or "").strip()
    if not re.match(r"^https?://[^\s]+$", base_url):
        raise ConfigError("Base URL 必须是 http:// 或 https:// 开头的完整地址")
    if not model:
        raise ConfigError("模型名称不能为空")
    if require_key and not api_key:
        raise ConfigError("API Key 不能为空")
    try:
        timeout = int(cfg.get("timeout", 120))
    except (TypeError, ValueError) as exc:
        raise ConfigError("超时必须是整数秒") from exc
    if not 3 <= timeout <= 180:
        raise ConfigError("超时须在 3–180 秒之间")
    return {"base_url": base_url, "model": model, "api_key": api_key, "timeout": timeout}


def public() -> dict:
    """脱敏视图：可直接返回给网页。"""
    local = _read_local()
    env_base = os.getenv(ENV["base_url"], "").strip()
    env_key = os.getenv(ENV["api_key"], "").strip()
    source = "none"
    base_url, model, api_key, updated = "", "", "", None
    if local.get("base_url"):
        source = "local"
        base_url = str(local.get("base_url") or "")
        model = str(local.get("model") or "")
        api_key = str(local.get("api_key") or "")
        updated = local.get("updated_at")
    elif env_base and env_key:
        source = "env"
        base_url, model, api_key = env_base, os.getenv(ENV["model"], ""), env_key
    return {
        "configured": bool(base_url and api_key and model),
        "source": source,
        "base_url": base_url,
        "model": model,
        "api_key_masked": mask(api_key),
        "updated_at": updated,
        "storage_path": str(CONFIG_FILE),
        "storage_note": "凭据仅存于本机用户目录，不写入项目／同步盘；网页只显示脱敏值，服务端日志不记录密钥。",
    }


def secret() -> dict | None:
    """完整凭据：只在服务端进程内使用，绝不下发到网页。"""
    local = _read_local()
    if local.get("base_url") and local.get("api_key") and local.get("model"):
        try:
            return validate(local)
        except ConfigError:
            return None
    base_url = os.getenv(ENV["base_url"], "").strip()
    api_key = os.getenv(ENV["api_key"], "").strip()
    model = os.getenv(ENV["model"], "").strip()
    if base_url and api_key and model:
        try:
            return validate({"base_url": base_url, "api_key": api_key, "model": model,
                             "timeout": os.getenv(ENV["timeout"], "30")})
        except ConfigError:
            return None
    return None


def save(cfg: dict) -> dict:
    clean = validate(cfg)
    _write_local({**clean, "provider": "openai",
                  "updated_at": datetime.now().astimezone().isoformat(timespec="seconds")})
    return public()


def clear() -> dict:
    if CONFIG_FILE.exists():
        CONFIG_FILE.unlink()
    return public()


def test_connection(cfg: dict | None = None, *, timeout: int = 12) -> dict:
    """最小连通性测试：只判断接口可达与返回结构，不解析命理内容。"""
    target = cfg if cfg and cfg.get("api_key") else secret()
    if not target:
        raise ConfigError("尚未配置 Base URL / API Key / 模型名称")
    clean = validate(target)
    endpoint = clean["base_url"]
    if not endpoint.endswith("/chat/completions"):
        endpoint += "/chat/completions"
    def once(extra: dict) -> dict:
        body = json.dumps({
            "model": clean["model"],
            "messages": [{"role": "user", "content": "请只回复 OK 两个字符。"}],
            "max_tokens": 16,
            "temperature": 0,
            **extra,
        }, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            endpoint, data=body,
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {clean['api_key']}"},
            method="POST")
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))

    started = time.time()
    try:
        try:
            payload = once({"thinking": {"type": "disabled"}})
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:200]
            if exc.code == 400 and ("thinking" in detail or "unexpected" in detail.lower()):
                payload = once({})  # 接口不认识该参数，退回标准请求
            else:
                raise
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:200]
        detail = detail.replace(clean["api_key"], "***")
        raise ConfigError(f"接口返回 HTTP {exc.code}：{detail}") from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise ConfigError(f"接口不可用：{type(exc).__name__}") from exc
    elapsed = round((time.time() - started) * 1000)
    message = (payload.get("choices") or [{}])[0].get("message") or {}
    content = str(message.get("content") or "").strip()
    return {
        "ok": bool(content),
        "latency_ms": elapsed,
        "model": clean["model"],
        "endpoint": endpoint,
        "content_preview": content[:40],
        "reasoning_used": bool(message.get("reasoning_content")),
        "detail": ("已收到模型正文，接口可正常输出" if content
                   else "接口可达但正文为空：推理模型可能占满输出预算，请改用支持关闭思考的模型或调大超时"),
    }
