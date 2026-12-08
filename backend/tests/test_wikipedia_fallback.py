"""Wikipedia key-free fallback resolution (name search without TMDB key)."""

import asyncio
import json

from app.core.config import settings
from app.services import title_resolution
from app.services.source_planner import plan_sources
from app.services.title_resolution import resolve_input


class _FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


class _FakeClient:
    payload = [
        "Jawan film",
        ["Jawan (2023 film)", "Jawan (disambiguation)"],
        ["2023 Indian Hindi-language action thriller film.", "Topics named Jawan."],
        ["https://en.wikipedia.org/wiki/Jawan_(2023_film)", "https://en.wikipedia.org/wiki/Jawan_(disambiguation)"],
    ]

    def __init__(self, *a, **k):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *e):
        return False

    async def get(self, url, params=None):
        assert "wikipedia.org" in url
        return _FakeResponse(self.payload)


def test_resolve_name_falls_back_to_wikipedia_without_tmdb_key(monkeypatch):
    monkeypatch.setattr(settings, "tmdb_api_key", "")
    monkeypatch.setattr(title_resolution.httpx, "AsyncClient", _FakeClient)
    result = asyncio.run(resolve_input("Jawan"))
    assert result.tmdb_available is False
    assert result.candidates, "expected Wikipedia fallback candidates"
    top = result.candidates[0]
    assert top.name == "Jawan (2023 film)"
    assert top.wiki_url == "https://en.wikipedia.org/wiki/Jawan_(2023_film)"
    assert top.year == 2023
    assert top.original_language == "hi"
    assert top.tmdb_id is None


def test_planner_adds_generic_web_for_wiki_candidate(monkeypatch):
    monkeypatch.setattr(settings, "tmdb_api_key", "")
    monkeypatch.setattr(settings, "enable_scraped_sources", True)
    monkeypatch.setattr(title_resolution.httpx, "AsyncClient", _FakeClient)
    result = asyncio.run(resolve_input("Jawan"))
    plan = plan_sources(result, result.candidates[0])
    keys = plan.keys()
    assert "generic_web" in keys
    generic = next(s for s in plan.sources if s.key == "generic_web")
    assert generic.enabled is True


def test_wikipedia_search_failure_is_soft(monkeypatch):
    class BoomClient(_FakeClient):
        async def get(self, url, params=None):
            raise OSError("network down")

    monkeypatch.setattr(title_resolution.httpx, "AsyncClient", BoomClient)
    assert asyncio.run(title_resolution._search_wikipedia("Jawan")) == []


def test_opensearch_payload_shape_guards():
    # malformed payloads return [] rather than raising
    class WeirdClient(_FakeClient):
        async def get(self, url, params=None):
            return _FakeResponse({"unexpected": True})

    import app.services.title_resolution as tr

    orig = tr.httpx.AsyncClient
    tr.httpx.AsyncClient = WeirdClient
    try:
        assert asyncio.run(tr._search_wikipedia("x")) == []
    finally:
        tr.httpx.AsyncClient = orig
    json.dumps({})  # smoke: json import used by fixtures elsewhere


def test_create_run_by_name_persists_wiki_url(factory, monkeypatch):
    """Regression: runs-route upsert must keep wiki_url for the executor."""
    from types import SimpleNamespace

    from fastapi.testclient import TestClient

    from app.api.routes import runs as runs_module
    from app.db.models import Title
    from app.main import app

    monkeypatch.setattr(settings, "tmdb_api_key", "")
    monkeypatch.setattr(title_resolution.httpx, "AsyncClient", _FakeClient)
    monkeypatch.setattr(runs_module, "SessionLocal", factory)
    monkeypatch.setattr(
        runs_module,
        "process_v2_run",
        SimpleNamespace(delay=lambda rid: None, apply_async=lambda args, queue=None: None),
    )
    client = TestClient(app, raise_server_exceptions=False)
    created = client.post("/api/v1/runs", json={"query": "Jawan"}, headers={"x-api-key": "dev-key"})
    assert created.status_code == 201, created.text
    with factory() as db:
        title = db.query(Title).first()
        assert title is not None
        assert (title.extra_metadata or {}).get("wiki_url") == "https://en.wikipedia.org/wiki/Jawan_(2023_film)"


def test_fetch_enabled_sources_routes_generic_query(monkeypatch):
    """Regression: generic_web must receive generic_query, not the name."""
    from app.services import run_execution

    seen = {}

    class FakeSource:
        def __init__(self, label):
            self.label = label

        async def fetch_reviews(self, query):
            seen[self.label] = query
            return []

    monkeypatch.setattr(
        run_execution,
        "_source_class",
        lambda key: (lambda: FakeSource(key)),
    )
    sources, results = asyncio.run(
        run_execution._fetch_enabled_sources(
            "Jawan", ["generic_web", "tmdb"], generic_query="https://en.wikipedia.org/wiki/Jawan_(film)"
        )
    )
    assert seen["generic_web"] == "https://en.wikipedia.org/wiki/Jawan_(film)"
    assert seen["tmdb"] == "Jawan"
