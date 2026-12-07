"""P1-28: renderer backends, snapshot hashing, factory selection."""

import asyncio

import pytest

from app.renderer.backends import HttpBackend, PlaywrightBackend, get_backend, snapshot_hash


class _FakeResponse:
    url = "https://example.com/final"
    status_code = 200
    text = "<html>rendered reviews page</html>"

    def raise_for_status(self):
        pass


class _FakeClient:
    def __init__(self, *a, **k):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *e):
        return False

    async def get(self, url):
        return _FakeResponse()


def test_http_backend_fetches_and_hashes(monkeypatch):
    import app.renderer.backends as backends

    monkeypatch.setattr(backends.httpx, "AsyncClient", _FakeClient)
    page = asyncio.run(HttpBackend().fetch("https://example.com/movies/x"))
    assert page.status == 200
    assert page.final_url == "https://example.com/final"
    assert page.snapshot_hash == snapshot_hash(page.html)
    assert len(page.snapshot_hash) == 64


def test_snapshot_hash_is_deterministic():
    assert snapshot_hash("abc") == snapshot_hash("abc")
    assert snapshot_hash("abc") != snapshot_hash("abcd")


def test_factory_selects_backends(monkeypatch):
    monkeypatch.setattr("app.core.config.settings.renderer_backend", "http")
    assert isinstance(get_backend(), HttpBackend)
    assert isinstance(get_backend("playwright"), PlaywrightBackend)
    with pytest.raises(ValueError, match="Unknown renderer backend"):
        get_backend("stealth-mode")


def test_playwright_backend_clear_error_when_missing(monkeypatch):
    # The test venv deliberately has no playwright installed.
    backend = PlaywrightBackend()
    with pytest.raises(RuntimeError, match="not installed"):
        asyncio.run(backend.fetch("https://example.com/"))
