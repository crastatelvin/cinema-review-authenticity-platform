"""P1-02: title/URL resolution returns canonical candidates."""

import asyncio
import json
from pathlib import Path

from app.services import title_resolution
from app.services.title_resolution import resolve_input

FIXTURES = Path(__file__).parent / "fixtures"
ANIMAL = json.loads((FIXTURES / "tmdb_search_animal.json").read_text())


class _FakeResponse:
    def raise_for_status(self):
        pass

    def json(self):
        return ANIMAL


class _FakeClient:
    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def get(self, url, params=None):
        return _FakeResponse()


def _with_tmdb(monkeypatch):
    monkeypatch.setattr(title_resolution.settings, "tmdb_api_key", "test-key")
    monkeypatch.setattr(title_resolution.httpx, "AsyncClient", _FakeClient)


def test_animal_returns_2023_hindi_first(monkeypatch):
    _with_tmdb(monkeypatch)
    result = asyncio.run(resolve_input("Animal"))
    assert result.input_type == "name"
    assert result.candidates, "expected TMDB candidates"
    top = result.candidates[0]
    assert top.name == "Animal"
    assert top.year == 2023
    assert top.original_language == "hi"
    assert top.tmdb_id == 858485
    assert top.confidence >= result.candidates[1].confidence


def test_ambiguous_name_returns_multiple_candidates(monkeypatch):
    _with_tmdb(monkeypatch)
    result = asyncio.run(resolve_input("Animal"))
    assert len(result.candidates) == 2
    assert {c.original_language for c in result.candidates} == {"hi", "en"}


def test_imdb_url_extracts_platform_and_id(monkeypatch):
    _with_tmdb(monkeypatch)
    result = asyncio.run(resolve_input("https://www.imdb.com/title/tt15354916/reviews/"))
    assert result.input_type == "url"
    assert result.platform == "imdb"
    assert result.imdb_id_hint == "tt15354916"


def test_bookmyshow_url_extracts_slug_hint(monkeypatch):
    _with_tmdb(monkeypatch)
    result = asyncio.run(resolve_input("https://in.bookmyshow.com/movies/jawan/ET00323244"))
    assert result.platform == "bookmyshow"
    assert result.title_hint == "jawan"


def test_without_tmdb_key_resolution_degrades(monkeypatch):
    monkeypatch.setattr(title_resolution.settings, "tmdb_api_key", "")
    result = asyncio.run(resolve_input("Animal"))
    # Key-free Wikipedia fallback (see test_wikipedia_fallback.py): candidates
    # are returned with wiki_url instead of an empty list / 422.
    assert result.candidates, "expected Wikipedia fallback candidates"
    assert result.candidates[0].wiki_url
    assert result.tmdb_available is False
