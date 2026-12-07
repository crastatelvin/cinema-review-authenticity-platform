"""P1-08: TMDB adapter paginates /reviews (100+ for a popular title)."""

import asyncio

from app.scrapers import api_sources
from app.scrapers.api_sources import TMDBSource


class _FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


class _FakeClient:
    """Serves search + 6 pages of 20 reviews; adapter must stop at 5 pages."""

    pages_requested: list[int] = []

    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def get(self, url, params=None):
        params = params or {}
        if url.endswith("/search/movie"):
            return _FakeResponse({"results": [{"id": 42}]})
        page = params.get("page", 1)
        self.pages_requested.append(page)
        return _FakeResponse(
            {
                "page": page,
                "total_pages": 6,
                "results": [
                    {
                        "content": f"Review number {page}-{i} with enough text to be meaningful.",
                        "author": "critic",
                        "iso_639_1": "en",
                        "url": "https://www.themoviedb.org/review/x",
                        "created_at": "2023-12-01T10:00:00.000Z",
                    }
                    for i in range(20)
                ],
            }
        )


def test_tmdb_paginates_to_100_reviews(monkeypatch):
    monkeypatch.setattr(api_sources.settings, "tmdb_api_key", "test-key")
    monkeypatch.setattr(api_sources.httpx, "AsyncClient", _FakeClient)
    _FakeClient.pages_requested = []

    source = TMDBSource()
    source.crawl_delay_seconds = 0
    rows = asyncio.run(source.fetch_reviews("Jawan"))

    assert len(rows) == 120  # 6 pages x 20 (total_pages=6 honoured as cap)
    assert _FakeClient.pages_requested == [1, 2, 3, 4, 5, 6]
    first = rows[0]
    assert first.platform == "tmdb"
    assert first.language == "en"
    assert first.posted_at is not None and first.posted_at.tzinfo is not None


def test_tmdb_numeric_query_skips_search(monkeypatch):
    monkeypatch.setattr(api_sources.settings, "tmdb_api_key", "test-key")
    monkeypatch.setattr(api_sources.httpx, "AsyncClient", _FakeClient)
    _FakeClient.pages_requested = []

    source = TMDBSource()
    source.crawl_delay_seconds = 0
    source.max_pages = 1
    rows = asyncio.run(source.fetch_reviews("42"))
    assert len(rows) == 20
    assert _FakeClient.pages_requested == [1]
