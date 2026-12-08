"""Source planner (P1-03).

Decides which sources a run will attempt, given the resolved input:

- name input  -> API sources (TMDB, Reddit, YouTube); Indian-language
  titles additionally plan the Indian review platforms. This is the
  fix for the original defect where typing "Jawan" never reached any
  Indian source.
- URL input   -> the platform's own adapter first, then the same API
  enrichment sources.

"Planned" is not "enabled": web-scraping sources follow the
``enable_scraped_sources`` setting, and BookMyShow is planned as a
partner source (disabled until an access agreement lands, P1-30/33),
matching docs/partners/access-matrix.md. A planned-but-disabled source
is reported in coverage, never silently dropped (plan §7.5/§7.6).

The planner is a pure function over the resolution result; the
DB-backed compliance registry lookup lands in P1-31.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.core.config import settings
from app.services.title_resolution import ResolutionResult, TitleCandidate

INDIAN_LANGUAGES = {"hi", "ta", "te", "ml", "kn", "bn", "mr", "pa"}

# name/URL-independent API sources, always planned for enrichment.
_API_SOURCES = ("tmdb", "reddit", "youtube")

# Indian web review platforms planned for Indian-language titles.
_INDIAN_WEB_SOURCES = ("times_of_india", "koimoi", "bollywood_hungama")

# Partner-gated sources: planned, disabled until access is granted.
_PARTNER_SOURCES = {"bookmyshow": "partner access pending (P1-30/P1-33)"}
# Corpus-gated: IMDb public pages are ToS-restricted (P1-11). Planned
# so coverage shows the gap; enabled only when an operator configures
# IMDB_REVIEWS_MODE=corpus|licensed.
_CORPUS_SOURCES = {"imdb": "research corpus / licence path (P1-11)"}


def _imdb_enabled() -> bool:
    return getattr(settings, "imdb_reviews_mode", "disabled") in {"corpus", "licensed"}


class UnknownTitleError(ValueError):
    """Raised when a name input cannot be resolved to a title."""


@dataclass
class PlannedSource:
    key: str
    mode: str  # api | web | partner | corpus
    enabled: bool
    reason: str


@dataclass
class SourcePlan:
    sources: list[PlannedSource] = field(default_factory=list)

    @property
    def enabled_keys(self) -> list[str]:
        return [s.key for s in self.sources if s.enabled]

    def keys(self) -> list[str]:
        return [s.key for s in self.sources]


def _mode_and_reason(key: str, scraped_enabled: bool) -> PlannedSource:
    if key in _PARTNER_SOURCES:
        return PlannedSource(key, "partner", False, _PARTNER_SOURCES[key])
    if key in _CORPUS_SOURCES:
        enabled = _imdb_enabled()
        reason = (
            f"IMDb mode={settings.imdb_reviews_mode}"
            if enabled
            else _CORPUS_SOURCES[key]
        )
        return PlannedSource(key, "corpus", enabled, reason)
    if key in _API_SOURCES:
        return PlannedSource(key, "api", True, "official API")
    return PlannedSource(
        key,
        "web",
        scraped_enabled,
        "enabled by ENABLE_SCRAPED_SOURCES" if scraped_enabled else "web scraping disabled by setting",
    )


def plan_sources(resolution: ResolutionResult, selected: TitleCandidate | None) -> SourcePlan:
    if resolution.input_type == "name" and selected is None:
        raise UnknownTitleError(
            f"Could not resolve a title for {resolution.input_value!r}: "
            "no TMDB candidate matched. Check the spelling or supply a review-page URL."
        )

    scraped_enabled = bool(settings.enable_scraped_sources)
    ordered: list[str] = []

    def add(key: str | None) -> None:
        if key and key not in ordered:
            ordered.append(key)

    if resolution.input_type == "url":
        add(resolution.platform)  # may be generic_web
    if selected is not None and getattr(selected, "wiki_url", None):
        # Key-free fallback resolution: collect from the Wikipedia article
        # via generic_web (executor uses candidate.wiki_url as the fetch URL).
        add("generic_web")
    for key in _API_SOURCES:
        add(key)

    language = selected.original_language if selected else None
    if language in INDIAN_LANGUAGES:
        add("imdb")
        add("bookmyshow")
        for key in _INDIAN_WEB_SOURCES:
            add(key)

    return SourcePlan(sources=[_mode_and_reason(k, scraped_enabled) for k in ordered])
