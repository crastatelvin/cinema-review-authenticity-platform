"""P1-12: BookMyShow adapter — JSON-first, compliance-gated, fixture-tested."""

import asyncio
from pathlib import Path

import pytest

from app.scrapers import scraped_sources
from app.scrapers.scraped_sources import BookMyShowSource

FIXTURES = Path(__file__).parent / "fixtures"
URL = "https://in.bookmyshow.com/movies/jawan/ET00323244"


def _serve(monkeypatch, fixture_name: str):
    html = (FIXTURES / fixture_name).read_text()

    async def fake_fetch(self, url):
        return html

    monkeypatch.setattr(BookMyShowSource, "fetch_html", fake_fetch)


def test_disabled_by_default(monkeypatch):
    monkeypatch.setattr(scraped_sources.settings, "enable_scraped_sources", False)

    async def boom(self, url):
        raise AssertionError("must not fetch while disabled")

    monkeypatch.setattr(BookMyShowSource, "fetch_html", boom)
    source = BookMyShowSource()
    assert asyncio.run(source.fetch_reviews(URL)) == []
    assert "disabled" in (source.coverage_note or "")


def test_json_ld_reviews_with_rating_and_date(monkeypatch):
    monkeypatch.setattr(scraped_sources.settings, "enable_scraped_sources", True)
    _serve(monkeypatch, "bookmyshow_jsonld.html")
    source = BookMyShowSource()
    rows = asyncio.run(source.fetch_reviews(URL))
    assert len(rows) == 2
    assert rows[0].rating == 9.0
    assert rows[0].author == "BollywoodFan99"
    assert rows[0].posted_at is not None and rows[0].posted_at.year == 2023
    assert rows[1].rating == 4.0


def test_next_data_reviews_with_verified_flag(monkeypatch):
    monkeypatch.setattr(scraped_sources.settings, "enable_scraped_sources", True)
    _serve(monkeypatch, "bookmyshow_nextdata.html")
    source = BookMyShowSource()
    rows = asyncio.run(source.fetch_reviews(URL))
    assert len(rows) == 2
    assert rows[0].rating == 8.0
    assert rows[0].verified is True
    assert rows[1].rating == 6.0
    assert rows[1].verified is None


def test_unfetchable_page_fails_soft(monkeypatch):
    monkeypatch.setattr(scraped_sources.settings, "enable_scraped_sources", True)

    async def empty_fetch(self, url):
        return ""

    monkeypatch.setattr(BookMyShowSource, "fetch_html", empty_fetch)
    source = BookMyShowSource()
    assert asyncio.run(source.fetch_reviews(URL)) == []
    assert source.coverage_note
