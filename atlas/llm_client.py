"""OpenAI-compatible JSON client with environment-only credentials."""

from __future__ import annotations

import json
import os
from typing import Any


def _provider_config() -> dict[str, str]:
    provider = os.getenv("LLM_PROVIDER", "openai").strip().lower()
    if provider == "deepseek":
        api_key = os.getenv("DEEPSEEK_API_KEY", "").strip()
        base_url = os.getenv("DEEPSEEK_BASE_URL", os.getenv("DEEPSEEK_BASE", "https://api.deepseek.com")).strip()
        model = os.getenv("DEEPSEEK_MODEL", "deepseek-chat").strip()
    elif provider == "openrouter":
        api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
        base_url = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").strip()
        model = os.getenv("OPENROUTER_MODEL", "").strip()
    else:
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        base_url = os.getenv("OPENAI_BASE_URL", os.getenv("OPENAI_BASE", "https://api.openai.com/v1")).strip()
        model = os.getenv("OPENAI_MODEL", "gpt-5.2").strip()

    if not api_key:
        raise RuntimeError(f"Missing API key for provider '{provider}'. Configure it with an environment variable.")
    if not model:
        raise RuntimeError(f"Missing model for provider '{provider}'. Configure the model environment variable.")
    return {"provider": provider, "api_key": api_key, "base_url": base_url.rstrip("/"), "model": model}


def _parse_json(content: str) -> dict[str, Any]:
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        start = content.find("{")
        end = content.rfind("}")
        if start >= 0 and end > start:
            return json.loads(content[start : end + 1])
        raise


def chat_json(prompt: str, system: str = "Return only valid JSON.", temperature: float = 0.1, timeout: int = 120) -> dict[str, Any]:
    try:
        from openai import OpenAI
    except ImportError as exc:
        raise RuntimeError("The optional 'openai' package is required for LLM refinement.") from exc

    cfg = _provider_config()
    client = OpenAI(base_url=cfg["base_url"], api_key=cfg["api_key"])
    kwargs: dict[str, Any] = {
        "model": cfg["model"],
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
        "temperature": temperature,
        "timeout": timeout,
    }
    if cfg["provider"] in {"openai", "deepseek"}:
        kwargs["response_format"] = {"type": "json_object"}

    response = client.chat.completions.create(**kwargs)
    content = response.choices[0].message.content or "{}"
    return _parse_json(content)
