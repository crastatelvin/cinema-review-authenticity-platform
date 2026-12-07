"""P0-06: OMDb aggregate ratings are baseline metadata, never reviews."""

import asyncio

from app.scrapers import api_sources
from app.scrapers.api_sources import OMDBSource

CANNED = {
    "Response": "True",
    "Title": "Jawan",
    "Ratings": [
        {"Source": "Internet Movie Database", "Value": "8.5/10"},
        {"Source": "Rotten Tomatoes", "Value": "91%"},
    ],
}


class _FakeResponse:
    def raise_for_status(self):
        pass

    def json(self):
        return CANNED


class _FakeClient:
    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def get(self, url, params=None):
        return _FakeResponse()


def test_omdb_returns_no_pseudo_reviews(monkeypatch):
    monkeypatch.setattr(api_sources.settings, "omdb_api_key", "test-key")
    monkeypatch.setattr(api_sources.httpx, "AsyncClient", _FakeClient)

    source = OMDBSource()
    rows = asyncio.run(source.fetch_reviews("Jawan"))

    assert rows == []
    assert source.provider_ratings == {
        "Internet Movie Database": "8.5/10",
        "Rotten Tomatoes": "91%",
    }
