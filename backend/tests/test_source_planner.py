"""P1-03: source planner fans a title out to the right sources."""

import pytest

from app.services import source_planner
from app.services.source_planner import UnknownTitleError, plan_sources
from app.services.title_resolution import ResolutionResult, TitleCandidate


def _candidate(language: str) -> TitleCandidate:
    return TitleCandidate(
        tmdb_id=1,
        imdb_id=None,
        name="Jawan",
        original_name="Jawan",
        year=2023,
        release_date="2023-09-07",
        original_language=language,
        poster_url=None,
        popularity=90.0,
        confidence=0.99,
    )


def _by_key(plan):
    return {s.key: s for s in plan.sources}


def test_jawan_plans_indian_sources(monkeypatch):
    monkeypatch.setattr(source_planner.settings, "enable_scraped_sources", True)
    resolution = ResolutionResult(input_type="name", input_value="Jawan")
    plan = plan_sources(resolution, _candidate("hi"))
    keys = set(plan.keys())
    assert {"tmdb", "reddit", "youtube"} <= keys  # API sources
    assert {"imdb", "bookmyshow", "times_of_india", "koimoi", "bollywood_hungama"} <= keys
    by_key = _by_key(plan)
    # Partner/corpus sources are planned but honestly disabled.
    assert by_key["bookmyshow"].enabled is False and by_key["bookmyshow"].mode == "partner"
    assert by_key["imdb"].enabled is False and by_key["imdb"].mode == "corpus"
    assert by_key["times_of_india"].enabled is True


def test_web_sources_follow_setting(monkeypatch):
    monkeypatch.setattr(source_planner.settings, "enable_scraped_sources", False)
    resolution = ResolutionResult(input_type="name", input_value="Jawan")
    plan = plan_sources(resolution, _candidate("hi"))
    assert _by_key(plan)["koimoi"].enabled is False
    assert "tmdb" in plan.enabled_keys  # API unaffected


def test_english_film_skips_indian_web_sources():
    resolution = ResolutionResult(input_type="name", input_value="Oppenheimer")
    plan = plan_sources(resolution, _candidate("en"))
    assert set(plan.keys()) == {"tmdb", "reddit", "youtube"}


def test_url_input_plans_own_platform_plus_enrichment():
    resolution = ResolutionResult(
        input_type="url",
        input_value="https://www.imdb.com/title/tt15354916/reviews/",
        platform="imdb",
    )
    plan = plan_sources(resolution, None)
    assert plan.sources[0].key == "imdb"
    assert {"tmdb", "reddit", "youtube"} <= set(plan.keys())


def test_unknown_title_errors_clearly():
    resolution = ResolutionResult(input_type="name", input_value="zzqqunknown")
    with pytest.raises(UnknownTitleError, match="Could not resolve"):
        plan_sources(resolution, None)
