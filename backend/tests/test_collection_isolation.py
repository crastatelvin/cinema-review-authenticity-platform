"""P0-05: one failing/blocked source must never fail the whole run."""

import asyncio

import pytest

from app.scrapers.base import NormalizedReview
from app.services import analysis_service


class _GoodSource:
    platform = "tmdb"

    async def fetch_reviews(self, query: str):
        return [NormalizedReview(platform="tmdb", text="A perfectly ordinary review text here.")]


class _BrokenSource:
    platform = "omdb"

    async def fetch_reviews(self, query: str):
        raise RuntimeError("upstream 403")


class _SlowSource:
    platform = "reddit"

    async def fetch_reviews(self, query: str):
        await asyncio.sleep(60)
        return []


@pytest.fixture
def patched_sources(monkeypatch):
    monkeypatch.setattr(analysis_service, "TMDBSource", _GoodSource)
    monkeypatch.setattr(analysis_service, "OMDBSource", _BrokenSource)
    monkeypatch.setattr(analysis_service, "RedditSource", _SlowSource)
    monkeypatch.setattr(analysis_service, "SOURCE_TIMEOUT_SECONDS", 0.2)


def test_one_broken_source_still_completes(patched_sources):
    rows, failures, _provider_ratings = asyncio.run(analysis_service.collect_reviews("Jawan"))
    assert len(rows) == 1
    assert rows[0]["platform"] == "tmdb"
    platforms_failed = {f["platform"] for f in failures}
    assert platforms_failed == {"omdb", "reddit"}  # raised + timed out
    assert all(f["error"] for f in failures)
