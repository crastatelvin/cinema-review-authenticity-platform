"""BYOK: ephemeral Redis parking, header extraction, TMDB resolve override."""

import asyncio
import json
from types import SimpleNamespace

from app.core.config import settings
from app.services import byok as byok_svc
from app.services import title_resolution
from app.services.title_resolution import resolve_input


class _FakeRedis:
    store = {}

    def __init__(self, *a, **k):
        pass

    def setex(self, key, ttl, value):
        self.store[key] = (ttl, value)

    def get(self, key):
        item = self.store.get(key)
        return item[1] if item else None

    def delete(self, key):
        self.store.pop(key, None)


def test_keys_from_headers_filters_and_strips():
    headers = {
        "x-cv-provider-tmdb": "  abc  ",
        "x-cv-provider-openai": "sk-live",
        "x-cv-provider-youtube": "",
        "x-unrelated": "nope",
    }
    assert byok_svc.keys_from_headers(headers) == {"tmdb": "abc", "openai": "sk-live"}


def test_store_and_load_and_clear_roundtrip(monkeypatch):
    _FakeRedis.store = {}
    monkeypatch.setattr(byok_svc, "_redis_client", lambda: _FakeRedis())
    assert byok_svc.store_run_keys(42, {"tmdb": "k1", "youtube": "k2"}) is True
    ttl, raw = _FakeRedis.store["byok:run:42"]
    assert ttl == byok_svc.TTL_SECONDS
    assert json.loads(raw) == {"tmdb": "k1", "youtube": "k2"}
    loaded = byok_svc.load_and_clear_run_keys(42)
    assert loaded == {"tmdb": "k1", "youtube": "k2"}
    assert "byok:run:42" not in _FakeRedis.store  # deleted after read
    assert byok_svc.load_and_clear_run_keys(42) == {}


def test_store_never_raises_on_redis_failure(monkeypatch):
    def boom():
        raise ConnectionError("redis down")

    monkeypatch.setattr(byok_svc, "_redis_client", boom)
    assert byok_svc.store_run_keys(1, {"tmdb": "k"}) is False
    assert byok_svc.load_and_clear_run_keys(1) == {}


def test_resolve_uses_byok_tmdb_key(monkeypatch):
    seen = {}

    async def fake_search(query, api_key=None):
        seen["key"] = api_key
        return [
            title_resolution.TitleCandidate(
                tmdb_id=999, imdb_id=None, name="Jawan", original_name=None,
                year=2023, release_date="2023-09-07", original_language="hi",
                poster_url=None, popularity=10.0, confidence=0.9, genre_ids=[],
            )
        ]

    monkeypatch.setattr(settings, "tmdb_api_key", "")
    monkeypatch.setattr(title_resolution, "_search_tmdb", fake_search)
    result = asyncio.run(resolve_input("Jawan", tmdb_api_key="byok-tmdb-key"))
    assert seen["key"] == "byok-tmdb-key"
    assert result.candidates and result.candidates[0].tmdb_id == 999


def test_executor_applies_byok_to_source_instances(monkeypatch):
    from app.services import run_execution

    seen = {}

    class FakeTMDB:
        api_key = None

        async def fetch_reviews(self, query):
            seen["tmdb_key"] = self.api_key
            return []

    monkeypatch.setattr(run_execution, "_source_class", lambda key: FakeTMDB if key == "tmdb" else None)
    asyncio.run(run_execution._fetch_enabled_sources("Jawan", ["tmdb"], byok={"tmdb": "byok-123"}))
    assert seen["tmdb_key"] == "byok-123"


def test_byok_provider_synthesis():
    from app.services.ai_gateway import _byok_provider, _provider

    assert _byok_provider(None) is None
    provider = _provider(None, byok_key="sk-test")
    assert provider is not None
    assert provider["name"] == "byok-openai"
    assert provider["api_key"] == "sk-test"
    # env providers still win when present is covered by existing gateway tests
    assert SimpleNamespace  # silence unused import lint in some envs
