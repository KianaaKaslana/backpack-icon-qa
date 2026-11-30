"""Persistent local VLM settings with environment-variable overrides."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOCAL_CONFIG_PATH = PROJECT_ROOT / "config.local.json"


@dataclass(frozen=True)
class VLMSettings:
    api_key: str | None
    base_url: str
    model: str


def get_vlm_settings() -> VLMSettings:
    """Load the ignored project-local config, then let environment vars override it."""
    config: dict[str, Any] = {}
    if LOCAL_CONFIG_PATH.exists():
        try:
            loaded = json.loads(LOCAL_CONFIG_PATH.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"无法读取 {LOCAL_CONFIG_PATH}: {exc}") from exc
        if not isinstance(loaded, dict):
            raise RuntimeError(f"{LOCAL_CONFIG_PATH} 顶层必须是 JSON 对象。")
        config = loaded

    return VLMSettings(
        api_key=os.getenv("OPENAI_API_KEY") or config.get("api_key") or None,
        base_url=(os.getenv("ICONQA_VLM_BASE_URL") or config.get("base_url") or
                  "https://api.openai.com/v1").rstrip("/"),
        model=os.getenv("ICONQA_VLM_MODEL") or config.get("model") or "gpt-4o-mini",
    )
