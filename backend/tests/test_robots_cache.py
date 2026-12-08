"""P0-07: robots.txt is fetched off the event loop and cached per domain."""

import asyncio
import urllib.robotparser

import pytest

from app.scrapers import base as base_module
from app.scrapers.base import BaseReviewSource


@pytest.fixture(autouse=True)
def _clear_cache():
    base_module._ROBOTS_CACHE.clear()
    yield
    base_module._ROBOTS_CACHE.clear()


def test_robots_fetched_once_per_domain(monkeypatch):
    calls = []

    def fake_read(url: str):
        calls.append(url)
        rp = urllib.robotparser.RobotFileParser()
        rp.set_url(url)
        rp.last_checked = 1  # simulate a completed read() with no rules
        return rp

    monkeypatch.setattr(base_module, "_read_robots", fake_read)
    # Fake hosts do not resolve publicly; SSRF stage is covered in
    # test_security_hardening.py — opt out here to test robots caching only.
    from app.core.config import settings

    monkeypatch.setattr(settings, "fetch_allow_private_hosts", True)
    source = BaseReviewSource()

    async def run():
        assert await source.can_fetch("https://example.com/a") is True
        assert await source.can_fetch("https://example.com/b") is True
        assert await source.can_fetch("https://other.example/c") is True

    asyncio.run(run())
    assert calls == [
        "https://example.com/robots.txt",
        "https://other.example/robots.txt",
    ]


def test_robots_failure_allows_fetch(monkeypatch):
    def boom(url: str):
        raise OSError("network down")

    monkeypatch.setattr(base_module, "_read_robots", boom)
    source = BaseReviewSource()
    assert asyncio.run(source.can_fetch("https://example.com/a")) is True
