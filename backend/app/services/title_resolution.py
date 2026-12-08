"""Title resolution service (P1-02).

Turns free-form user input — a movie name or a review-page URL — into
a canonical film candidate list. This is step [1] Resolve in the
primary flow (plan §1.2): without it, downstream source planning has
no year, language or release calendar to work with.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urlparse

import httpx

from app.core.config import settings

TMDB_SEARCH_URL = "https://api.themoviedb.org/3/search/movie"
POSTER_BASE = "https://image.tmdb.org/t/p/w185"
MAX_CANDIDATES = 5

# Domain fragment -> platform key (plan Appendix C). Unknown domains
# fall back to generic_web, matching GenericReviewPageSource.
_DOMAIN_PLATFORMS = (
    ("imdb.com", "imdb"),
    ("bookmyshow.com", "bookmyshow"),
    ("timesofindia.indiatimes.com", "times_of_india"),
    ("koimoi.com", "koimoi"),
    ("bollywoodhungama.com", "bollywood_hungama"),
    ("reddit.com", "reddit"),
    ("youtube.com", "youtube"),
    ("youtu.be", "youtube"),
    ("letterboxd.com", "letterboxd"),
    ("rottentomatoes.com", "rotten_tomatoes"),
    ("metacritic.com", "metacritic"),
    ("themoviedb.org", "tmdb"),
)

_IMDB_ID_RE = re.compile(r"tt\d{7,8}")


@dataclass
class TitleCandidate:
    tmdb_id: int | None
    imdb_id: str | None
    name: str
    original_name: str | None
    year: int | None
    release_date: str | None
    original_language: str | None
    poster_url: str | None
    popularity: float
    confidence: float
    genre_ids: list[int] = None  # type: ignore[assignment]
    wiki_url: str | None = None  # key-free fallback article (no-TMDB deployments)


@dataclass
class ResolutionResult:
    input_type: str  # "name" | "url"
    input_value: str
    candidates: list[TitleCandidate] = field(default_factory=list)
    platform: str | None = None  # for URL inputs
    title_hint: str | None = None  # humanized slug extracted from a URL
    imdb_id_hint: str | None = None
    tmdb_available: bool = True


def _normalize_title(value: str) -> str:
    return re.sub(r"[^a-z0-9 ]+", "", value.lower()).strip()


def detect_platform(url: str) -> str:
    host = urlparse(url).netloc.lower()
    for fragment, platform in _DOMAIN_PLATFORMS:
        if fragment in host:
            return platform
    return "generic_web"


def _slug_hint(url: str) -> str | None:
    segments = [s for s in urlparse(url).path.split("/") if s]
    for segment in reversed(segments):
        # Skip bare IDs (IMDb tt… handled separately; ticketing codes
        # like ET00323244) and pure numbers; first descriptive segment wins.
        if _IMDB_ID_RE.fullmatch(segment) or segment.isdigit():
            continue
        if re.fullmatch(r"[A-Z]{2,}\d{4,}", segment):
            continue
        humanized = re.sub(r"[-_]+", " ", segment).strip()
        if len(humanized) >= 2:
            return humanized
    return None


def _confidence(result: dict, query_norm: str, max_popularity: float) -> float:
    score = 0.0
    titles = {_normalize_title(result.get("title", "")), _normalize_title(result.get("original_title", ""))}
    if query_norm and query_norm in titles:
        score += 0.55
    popularity = float(result.get("popularity") or 0.0)
    if max_popularity > 0:
        score += 0.45 * (popularity / max_popularity)
    return round(min(score, 0.99), 3)


async def _search_tmdb(query: str, api_key: str | None = None) -> list[TitleCandidate]:
    params = {"api_key": api_key or settings.tmdb_api_key, "query": query, "page": 1}
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get(TMDB_SEARCH_URL, params=params)
        response.raise_for_status()
        data = response.json()
    results = data.get("results", [])[:MAX_CANDIDATES]
    if not results:
        return []
    max_popularity = max(float(r.get("popularity") or 0.0) for r in results)
    query_norm = _normalize_title(query)
    candidates = []
    for result in results:
        release_date = result.get("release_date") or None
        poster_path = result.get("poster_path")
        candidates.append(
            TitleCandidate(
                tmdb_id=result.get("id"),
                imdb_id=None,  # enriched by external_ids lookup in P1-04 if needed
                name=result.get("title") or query,
                original_name=result.get("original_title"),
                year=int(release_date[:4]) if release_date and release_date[:4].isdigit() else None,
                release_date=release_date,
                original_language=result.get("original_language"),
                poster_url=f"{POSTER_BASE}{poster_path}" if poster_path else None,
                popularity=float(result.get("popularity") or 0.0),
                confidence=_confidence(result, query_norm, max_popularity),
                genre_ids=result.get("genre_ids") or [],
            )
        )
    candidates.sort(key=lambda c: (c.confidence, c.popularity), reverse=True)
    return candidates


def upsert_title(db, candidate: TitleCandidate | None):
    """Insert-or-return the titles row for a candidate (shared by API + executor)."""
    from app.db.models import Title

    if candidate is None:
        return None
    title = None
    if candidate.tmdb_id is not None:
        title = db.query(Title).filter(Title.tmdb_id == candidate.tmdb_id).one_or_none()
    if title is None:
        title = Title(
            tmdb_id=candidate.tmdb_id,
            imdb_id=candidate.imdb_id,
            name=candidate.name,
            original_name=candidate.original_name,
            year=candidate.year,
            original_language=candidate.original_language,
            extra_metadata={
                k: v
                for k, v in {
                    "genres": candidate.genre_ids or None,
                    "wiki_url": candidate.wiki_url,
                }.items()
                if v
            }
            or None,
        )
        db.add(title)
        db.flush()
    return title


async def resolve_input(value: str, tmdb_api_key: str | None = None) -> ResolutionResult:
    """Resolve a movie name or review URL to canonical candidates."""
    value = value.strip()
    if value.startswith(("http://", "https://")):
        result = ResolutionResult(
            input_type="url",
            input_value=value,
            platform=detect_platform(value),
            title_hint=_slug_hint(value),
            imdb_id_hint=next(iter(_IMDB_ID_RE.findall(value)), None),
        )
        search_query = result.title_hint
    else:
        result = ResolutionResult(input_type="name", input_value=value)
        search_query = value

    effective_key = tmdb_api_key or settings.tmdb_api_key
    if not effective_key:
        result.tmdb_available = False
        if result.input_type == "name":
            result.candidates = await _search_wikipedia(value)
        return result
    if search_query:
        try:
            result.candidates = await _search_tmdb(search_query, api_key=effective_key)
        except Exception:
            # Bad/expired key (incl. BYOK): degrade to Wikipedia fallback
            # for names instead of failing the whole resolve.
            result.candidates = []
    if result.input_type == "name" and not result.candidates:
        result.candidates = await _search_wikipedia(value)
    return result


WIKI_API_URL = "https://en.wikipedia.org/w/api.php"
_WIKI_LANG_KEYWORDS = (
    ("hindi", "hi"), ("tamil", "ta"), ("telugu", "te"), ("malayalam", "ml"),
    ("kannada", "kn"), ("bengali", "bn"), ("marathi", "mr"), ("punjabi", "pa"),
)


async def _search_wikipedia(query: str) -> list[TitleCandidate]:
    """Key-free fallback resolution via Wikipedia OpenSearch.

    Used when no TMDB key is configured (or TMDB finds nothing) so a bare
    movie name still resolves to a fetchable article instead of a 422.
    The generic_web source then collects from the article URL.
    """
    params = {
        "action": "opensearch",
        "search": f"{query} film",
        "limit": MAX_CANDIDATES,
        "namespace": 0,
        "format": "json",
    }
    try:
        async with httpx.AsyncClient(timeout=15.0, headers={"User-Agent": "Cineverity/1.0 (research; contact via deployment)"}) as client:
            response = await client.get(WIKI_API_URL, params=params)
            response.raise_for_status()
            data = response.json()
    except Exception:
        return []
    # opensearch shape: [term, [titles], [descriptions], [urls]]
    if not (isinstance(data, list) and len(data) == 4):
        return []
    titles, descriptions, urls = data[1], data[2], data[3]
    query_norm = _normalize_title(query)
    candidates: list[TitleCandidate] = []
    for i, (title, desc, url) in enumerate(zip(titles, descriptions, urls)):
        desc = desc or ""
        year_match = (
            re.search(r"\((\d{4})[^)]*film", desc)
            or re.search(r"\b((?:19|20)\d\d)\b", desc)
            or re.search(r"\(((?:19|20)\d\d)[^)]*\)", title)
        )
        language = next((code for kw, code in _WIKI_LANG_KEYWORDS if kw in desc.lower()), None)
        exact = _normalize_title(title) == query_norm or title.lower().startswith(query_norm)
        confidence = 0.85 if exact and i == 0 else max(0.35, 0.7 - i * 0.1)
        candidates.append(
            TitleCandidate(
                tmdb_id=None,
                imdb_id=None,
                name=title,
                original_name=None,
                year=int(year_match.group(1)) if year_match else None,
                release_date=None,
                original_language=language,
                poster_url=None,
                popularity=0.0,
                confidence=round(confidence, 3),
                genre_ids=[],
                wiki_url=url,
            )
        )
    return candidates
