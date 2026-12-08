"""Browser-only provider keys (BYOK): ephemeral, never persisted in the DB.

Keys are saved in the user's browser (localStorage) by the frontend and
sent per-request as ``x-cv-provider-*`` headers. For async run execution
they are parked in Redis with a short TTL keyed by run id, read once by
the executor at fetch time, and deleted immediately — they never touch
Postgres, logs (values), or long-lived storage.
"""

from __future__ import annotations

import json

# header suffix -> canonical field name
HEADER_FIELDS = {
    "x-cv-provider-tmdb": "tmdb",
    "x-cv-provider-youtube": "youtube",
    "x-cv-provider-omdb": "omdb",
    "x-cv-provider-reddit-id": "reddit_id",
    "x-cv-provider-reddit-secret": "reddit_secret",
    "x-cv-provider-openai": "openai",
}

TTL_SECONDS = 600


def keys_from_headers(headers) -> dict[str, str]:
    """Extract non-empty BYOK provider keys from request headers."""
    out: dict[str, str] = {}
    for header, field in HEADER_FIELDS.items():
        value = headers.get(header) if hasattr(headers, "get") else None
        if value and value.strip():
            out[field] = value.strip()
    return out


def _redis_client():
    import redis

    from app.core.config import settings

    return redis.Redis.from_url(settings.redis_url, socket_connect_timeout=2, socket_timeout=2)


def store_run_keys(run_id: int, keys: dict[str, str]) -> bool:
    """Park keys for one run in Redis (TTL). Best-effort; never raises."""
    if not keys:
        return False
    try:
        client = _redis_client()
        client.setex(f"byok:run:{run_id}", TTL_SECONDS, json.dumps(keys))
        return True
    except Exception:
        return False


def load_and_clear_run_keys(run_id: int) -> dict[str, str]:
    """Read + immediately delete parked keys for a run. Best-effort."""
    try:
        client = _redis_client()
        raw = client.get(f"byok:run:{run_id}")
        if raw:
            client.delete(f"byok:run:{run_id}")
            data = json.loads(raw.decode() if isinstance(raw, bytes) else raw)
            return {k: v for k, v in data.items() if isinstance(v, str) and v}
    except Exception:
        return {}
    return {}
