"""P1-13: TOI / Koimoi / Bollywood Hungama parse >=10 reviews with timestamps."""

import asyncio
from pathlib import Path

import pytest

from app.scrapers import scraped_sources
from app.scrapers.scraped_sources import (
    BollywoodHungamaSource,
    KoimoiSource,
    TimesOfIndiaSource,
)

FIXTURES = Path(__file__).parent / "fixtures"

CASES = [
    (TimesOfIndiaSource, "timesofindia_reviews.html", "https://timesofindia.indiatimes.com/entertainment/hindi/bollywood/reviews/jawan/movie-review/103000000.cms"),
    (KoimoiSource, "koimoi_reviews.html", "https://www.koimoi.com/reviews/bollywood-movie-reviews/jawan-movie-review/"),
    (BollywoodHungamaSource, "bollywoodhungama_reviews.html", "https://www.bollywoodhungama.com/movie/jawan/reviews/"),
]


@pytest.mark.parametrize("source_cls,fixture,url", CASES, ids=["toi", "koimoi", "bollywoodhungama"])
def test_adapter_parses_saved_page(source_cls, fixture, url, monkeypatch):
    monkeypatch.setattr(scraped_sources.settings, "enable_scraped_sources", True)
    html = (FIXTURES / fixture).read_text()

    async def fake_fetch(self, u):
        return html

    monkeypatch.setattr(source_cls, "fetch_html", fake_fetch)
    rows = asyncio.run(source_cls().fetch_reviews(url))

    assert len(rows) >= 10
    assert all(r.posted_at is not None for r in rows), "timestamps required"
    assert all(r.posted_at.tzinfo is not None for r in rows)
    assert all(r.rating is not None for r in rows)
    assert all(r.platform == source_cls.platform for r in rows)
    assert all(r.source_url == url for r in rows)


@pytest.mark.parametrize("source_cls,fixture,url", CASES, ids=["toi", "koimoi", "bollywoodhungama"])
def test_adapter_disabled_without_setting(source_cls, fixture, url, monkeypatch):
    monkeypatch.setattr(scraped_sources.settings, "enable_scraped_sources", False)

    async def boom(self, u):
        raise AssertionError("must not fetch while scraped sources are disabled")

    monkeypatch.setattr(source_cls, "fetch_html", boom)
    assert asyncio.run(source_cls().fetch_reviews(url)) == []
