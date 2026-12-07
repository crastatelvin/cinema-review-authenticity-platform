"""P1-10: YouTube comments via Data API, quota-aware, timestamps kept."""

import asyncio

from app.scrapers import api_sources
from app.scrapers.api_sources import YouTubeSource

CALLS: list[str] = []


class _FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


class _FakeClient:
    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def get(self, url, params=None):
        CALLS.append(url)
        if url.endswith("/search"):
            return _FakeResponse(
                {"items": [{"id": {"videoId": "vid001"}}, {"id": {"videoId": "vid002"}}]}
            )
        return _FakeResponse(
            {
                "items": [
                    {
                        "snippet": {
                            "topLevelComment": {
                                "snippet": {
                                    "textDisplay": "Goosebumps scene &amp; the interval twist was superb!",
                                    "authorDisplayName": "moviebuff",
                                    "publishedAt": "2023-09-07T18:30:00Z",
                                }
                            }
                        }
                    },
                    {
                        "snippet": {
                            "topLevelComment": {
                                "snippet": {
                                    "textDisplay": "Second feature highlight reel was great too, worth the watch",
                                    "authorDisplayName": "cinephile",
                                    "publishedAt": "2023-09-08T09:15:00Z",
                                }
                            }
                        }
                    },
                ]
            }
        )


def _setup(monkeypatch):
    monkeypatch.setattr(api_sources.settings, "youtube_api_key", "test-key")
    monkeypatch.setattr(api_sources.httpx, "AsyncClient", _FakeClient)
    CALLS.clear()


def test_search_then_comments_with_timestamps(monkeypatch):
    _setup(monkeypatch)
    source = YouTubeSource()
    source.crawl_delay_seconds = 0
    rows = asyncio.run(source.fetch_reviews("Jawan"))

    assert len(rows) == 4  # 2 videos x 2 comments
    assert source.units_spent == 100 + 2  # one search (100) + two comment calls (1 each)
    first = rows[0]
    assert first.platform == "youtube"
    assert "&" in first.text and "&amp;" not in first.text  # HTML-unescaped
    assert first.posted_at is not None and first.posted_at.tzinfo is not None
    assert first.posted_at.year == 2023
    assert any("/search" in u for u in CALLS)


def test_watch_url_skips_search_quota(monkeypatch):
    _setup(monkeypatch)
    source = YouTubeSource()
    source.crawl_delay_seconds = 0
    rows = asyncio.run(source.fetch_reviews("https://www.youtube.com/watch?v=abc123XYZ"))

    assert len(rows) == 2
    assert source.units_spent == 1  # comments only, no 100-unit search
    assert not any("/search" in u for u in CALLS)


def test_quota_budget_blocks_search(monkeypatch):
    _setup(monkeypatch)
    source = YouTubeSource()
    source.crawl_delay_seconds = 0
    source.daily_unit_budget = 50  # below the 100-unit search cost
    rows = asyncio.run(source.fetch_reviews("Jawan"))
    assert rows == []
    assert source.units_spent == 0
