from __future__ import annotations

import asyncio
import random
import re
import time
from dataclasses import dataclass
from datetime import datetime
from urllib import robotparser
from urllib.parse import urlparse

import httpx


# Per-domain robots.txt cache (P0-07): netloc -> (expires_at_monotonic, parser).
_ROBOTS_CACHE: dict[str, tuple[float, robotparser.RobotFileParser]] = {}
ROBOTS_TTL_SECONDS = 3600.0


def _read_robots(robots_url: str) -> robotparser.RobotFileParser:
    rp = robotparser.RobotFileParser()
    rp.set_url(robots_url)
    rp.read()
    return rp


USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
    "Mozilla/5.0 (X11; Linux x86_64)",
]


@dataclass
class NormalizedReview:
    platform: str
    text: str
    rating: float | None = None
    author: str | None = None
    language: str = "en"
    posted_at: datetime | None = None
    source_url: str | None = None
    # v2 adapter fields (P1-07 normalization consumes these when set).
    rating_scale: str | None = None
    verified: bool | None = None
    # Renderer snapshot provenance (P1-28): sha256 of the HTML parsed.
    raw_hash: str | None = None
    # Platform-native review id when the source exposes one (P1-41).
    external_id: str | None = None


class BaseReviewSource:
    platform: str = "unknown"
    crawl_delay_seconds: float = 1.0
    retries: int = 2

    async def can_fetch(self, url: str) -> bool:
        # SSRF (P4-01): never probe robots.txt on non-public hosts.
        from app.core.url_safety import UnsafeUrlError, allow_private_from_settings, validate_fetch_url_async

        try:
            await validate_fetch_url_async(url, allow_private=allow_private_from_settings())
        except UnsafeUrlError:
            return False
        parts = urlparse(url)
        cache_key = parts.netloc
        now = time.monotonic()
        cached = _ROBOTS_CACHE.get(cache_key)
        if cached is None or cached[0] <= now:
            robots_url = f"{parts.scheme}://{parts.netloc}/robots.txt"
            try:
                # P0-07: robots.txt fetching is blocking network IO; keep
                # it off the event loop.
                rp = await asyncio.to_thread(_read_robots, robots_url)
            except Exception:
                return True
            _ROBOTS_CACHE[cache_key] = (now + ROBOTS_TTL_SECONDS, rp)
            cached = _ROBOTS_CACHE[cache_key]
        try:
            return cached[1].can_fetch(USER_AGENTS[0], url)
        except Exception:
            return True

    async def fetch_json(self, url: str) -> dict:
        from app.core.url_safety import allow_private_from_settings, validate_fetch_url_async

        await validate_fetch_url_async(url, allow_private=allow_private_from_settings())
        for attempt in range(self.retries + 1):
            try:
                headers = {"User-Agent": random.choice(USER_AGENTS)}
                async with httpx.AsyncClient(timeout=20.0, headers=headers) as client:
                    resp = await client.get(url)
                    resp.raise_for_status()
                    await asyncio.sleep(self.crawl_delay_seconds)
                    return resp.json()
            except Exception:
                if attempt == self.retries:
                    raise
        return {}

    @staticmethod
    def normalize_text(text: str) -> str:
        cleaned = re.sub(r"\s+", " ", text).strip()
        return cleaned

    @staticmethod
    def parse_dt(value: str | None) -> datetime | None:
        if not value:
            return None
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except Exception:
            return None

    async def fetch_reviews(self, query: str) -> list[NormalizedReview]:
        raise NotImplementedError
