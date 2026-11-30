"""Small OpenAI-compatible vision chat-completions adapter."""

from __future__ import annotations

import base64
import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .settings import get_vlm_settings


ALLOWED_STATUSES = {"通过", "不通过", "人工复核"}


@dataclass
class VLMResult:
    status: str
    reason: str
    model: str
    latency_ms: int
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "reason": self.reason,
            "model": self.model,
            "latency_ms": self.latency_ms,
            "error": self.error,
        }


def _extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.S)
        if not match:
            raise ValueError("模型没有返回 JSON 对象")
        value = json.loads(match.group(0))
    if not isinstance(value, dict):
        raise ValueError("模型 JSON 顶层不是对象")
    return value


def inspect_with_vlm(
    image_path: str | Path,
    requirement: str,
    *,
    api_key: str | None = None,
    base_url: str | None = None,
    model: str | None = None,
    timeout_s: int = 45,
) -> VLMResult:
    """Send a PNG/JPEG image and acceptance requirement to an OpenAI-compatible API."""
    settings = get_vlm_settings()
    api_key = api_key or settings.api_key
    base_url = (base_url or settings.base_url).rstrip("/")
    model = model or settings.model
    if not api_key:
        raise RuntimeError("未配置 VLM 密钥；请填写项目根目录 config.local.json 的 api_key，或设置 OPENAI_API_KEY。")

    image_bytes = Path(image_path).read_bytes()
    encoded = base64.b64encode(image_bytes).decode("ascii")
    suffix = Path(image_path).suffix.lower()
    mime = "image/jpeg" if suffix in {".jpg", ".jpeg"} else "image/png"
    system = (
        "你是游戏背包道具图标审核员。只判断图片内容是否满足用户给出的内容要求；"
        "不判断文件格式、分辨率或透明通道，这些由程序规则检查。若内容清楚且满足要求，返回通过；"
        "明确不满足要求时返回不通过；看不清、证据不足或存在歧义时返回人工复核。"
        "不要猜测。理由用简体中文，指出可见证据。只返回 JSON："
        '{"status":"通过|不通过|人工复核","reason":"简短理由"}。'
    )
    user_text = f"验收要求：{requirement}\n请依据图像中可见内容作出判断。"
    payload = {
        "model": model,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": [
                {"type": "text", "text": user_text},
                {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{encoded}"}},
            ]},
        ],
    }
    request = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout_s) as response:
            result = json.loads(response.read().decode("utf-8"))
        content = result["choices"][0]["message"]["content"]
        if isinstance(content, list):
            content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
        parsed = _extract_json(content)
        status = parsed.get("status")
        reason = parsed.get("reason")
        if status not in ALLOWED_STATUSES or not isinstance(reason, str) or not reason.strip():
            raise ValueError("模型 JSON 缺少有效 status 或 reason")
        return VLMResult(status, reason.strip(), model, round((time.perf_counter() - started) * 1000))
    except (urllib.error.URLError, TimeoutError, KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError) as exc:
        # A provider or parsing failure is uncertainty, never an implicit pass.
        detail = f"VLM 调用/解析失败：{type(exc).__name__}: {exc}"
        return VLMResult("人工复核", detail, model,
                         round((time.perf_counter() - started) * 1000), error=detail)
