"""AI gateway (P3-10): OpenAI-compatible providers behind one interface.

Providers come from env JSON (keys never touch the DB). The gateway
never computes risk scores — tools return stored run aggregates and
the model only explains them (plan §12.3 guardrail).
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator

import httpx

from app.core.config import settings

RUN_SUMMARY_TOOL = {
    "type": "function",
    "function": {
        "name": "get_run_summary",
        "description": "Get the stored aggregation summary (risk, CI, coverage, per-platform) for a completed analysis run.",
        "parameters": {
            "type": "object",
            "properties": {"run_id": {"type": "integer", "description": "The analysis run id"}},
            "required": ["run_id"],
        },
    },
}


def list_providers() -> list[dict]:
    try:
        providers = json.loads(settings.ai_providers_json or "[]")
    except ValueError:
        return []
    return [
        {"name": p.get("name"), "model": p.get("model"), "base_url": p.get("base_url")}
        for p in providers
        if isinstance(p, dict) and p.get("base_url")
    ]


def _byok_provider(api_key: str | None) -> dict | None:
    if not api_key:
        return None
    return {"name": "byok-openai", "base_url": "https://api.openai.com/v1", "api_key": api_key, "model": "gpt-4o-mini"}


def _provider(name: str | None, byok_key: str | None = None) -> dict | None:
    try:
        providers = json.loads(settings.ai_providers_json or "[]")
    except ValueError:
        return []
    for provider in providers:
        if isinstance(provider, dict) and provider.get("base_url"):
            if name is None or provider.get("name") == name:
                return provider
    return _byok_provider(byok_key)


def _headers(provider: dict) -> dict:
    headers = {"Content-Type": "application/json"}
    if provider.get("api_key"):
        headers["Authorization"] = f"Bearer {provider['api_key']}"
    return headers


async def chat(messages: list[dict], provider_name: str | None = None, tools: bool = True, byok_key: str | None = None) -> dict:
    """One chat completion round. Returns the raw assistant message dict."""
    provider = _provider(provider_name, byok_key=byok_key)
    if provider is None:
        raise RuntimeError("no AI provider configured")
    payload: dict = {
        "model": provider.get("model", "gpt-4o-mini"),
        "messages": messages,
    }
    if tools:
        payload["tools"] = [RUN_SUMMARY_TOOL]
    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.post(
            f"{provider['base_url'].rstrip('/')}/chat/completions",
            json=payload,
            headers=_headers(provider),
        )
        response.raise_for_status()
        data = response.json()
    return data["choices"][0]["message"]


async def chat_stream(messages: list[dict], provider_name: str | None = None, byok_key: str | None = None) -> AsyncIterator[str]:
    """Yield content deltas from a streaming completion."""
    provider = _provider(provider_name, byok_key=byok_key)
    if provider is None:
        raise RuntimeError("no AI provider configured")
    payload = {"model": provider.get("model", "gpt-4o-mini"), "messages": messages, "stream": True}
    async with httpx.AsyncClient(timeout=120.0) as client:
        async with client.stream(
            "POST",
            f"{provider['base_url'].rstrip('/')}/chat/completions",
            json=payload,
            headers=_headers(provider),
        ) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    chunk = json.loads(data)
                    delta = chunk["choices"][0]["delta"].get("content") or ""
                except Exception:
                    continue
                if delta:
                    yield delta
