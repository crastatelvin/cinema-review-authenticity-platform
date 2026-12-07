"""Normalization v1 (P1-07, plan §8).

Pure functions that turn adapter output into the v2 review shape:
script-aware language labels (with a Hinglish class), rating
normalization to a 0-10 scale, relative-timestamp parsing with an
explicit precision label, and salted author hashing.

Full statistical language ID (fastText lid.176 / IndicLID) lands in
P1-42; this v1 is deterministic heuristics + the existing langdetect
fallback, sufficient for the adapters in P1-08..P1-13.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from datetime import datetime, timedelta, timezone

from app.core.config import settings
from app.ml.multilingual import detect_language as _langdetect_fallback

# Unicode block ranges -> script labels.
_SCRIPT_RANGES: tuple[tuple[str, int, int], ...] = (
    ("devanagari", 0x0900, 0x097F),
    ("bengali", 0x0980, 0x09FF),
    ("tamil", 0x0B80, 0x0BFF),
    ("telugu", 0x0C00, 0x0C7F),
    ("kannada", 0x0C80, 0x0CFF),
    ("malayalam", 0x0D00, 0x0D7F),
    ("arabic", 0x0600, 0x06FF),
    ("latin", 0x0041, 0x024F),
)

_SCRIPT_TO_LANGUAGE = {
    "devanagari": "hi",  # refined by Marathi markers below
    "bengali": "bn",
    "tamil": "ta",
    "telugu": "te",
    "kannada": "kn",
    "malayalam": "ml",
    "arabic": "ur",
}

_MARATHI_MARKERS = {"आहे", "नाही", "म्हणजे", "आणि", "होता", "झाला"}
_HINGLISH_MARKERS = {
    "bakwas", "bekar", "faltu", "paisa", "vasool", "ekdum", "mast",
    "zabardast", "shandar", "yaar", "bhai", "picture", "dhamaka",
    "bhaukaal", "wahiyat", "zaroor", "dekho", "hua", "nahi",
    "hai", "ka", "ki", "ke", "mein", "aur", "tha", "toh", "kamaal",
    "dhamaal", "maza", "gaya", "bahut", "bohot", "bhi", "hi",
}

# Platform -> rating scale adapters report on (until adapters emit
# rating_scale themselves in the P1-08..P1-13 v2 pass).
PLATFORM_RATING_SCALES = {
    "imdb": "10",
    "bookmyshow": "10",
    "times_of_india": "10",
    "koimoi": "10",
    "bollywood_hungama": "10",
    "rotten_tomatoes": "100",
    "metacritic": "100",
}


def script_shares(text: str) -> dict[str, float]:
    """Share of alphabetic characters per script (sums to ~1)."""
    counts: dict[str, int] = {}
    for char in text:
        if not char.isalpha():
            continue
        code = ord(char)
        for label, lo, hi in _SCRIPT_RANGES:
            if lo <= code <= hi:
                counts[label] = counts.get(label, 0) + 1
                break
        else:
            counts["other"] = counts.get("other", 0) + 1
    total = sum(counts.values())
    if not total:
        return {}
    return {label: count / total for label, count in counts.items()}


def detect_script(text: str) -> str:
    """Dominant script by alphabetic character share."""
    shares = script_shares(text)
    if not shares:
        return "unknown"
    return max(shares, key=shares.get)


def _latin_tokens(text: str) -> list[str]:
    return re.findall(r"[a-z']+", text.lower())


_ENGLISH_COMMON = {
    "the", "is", "was", "are", "were", "and", "but", "of", "to", "with",
    "this", "that", "it", "for", "on", "in", "a", "an", "absolutely",
    "really", "very", "just", "also", "from", "by", "at", "as", "be",
}


def detect_language_v1(text: str, script: str | None = None) -> str:
    """Language label for v1: en/hi/mr/bn/ta/te/kn/ml/ur/hinglish/mixed.

    ``mixed`` (P1-42) covers genuinely code-switched text: either two
    scripts with substantial shares, or balanced English + Hinglish
    token mass. Script-aware rules run first (deterministic, offline);
    langdetect is only the fallback for latin text.
    """
    shares = script_shares(text)
    if len(shares) >= 2:
        ranked = sorted(shares.values(), reverse=True)
        if ranked[0] <= 0.65 and ranked[1] >= 0.35:
            return "mixed"
    script = script or detect_script(text)
    if script in _SCRIPT_TO_LANGUAGE:
        if script == "devanagari":
            tokens = set(text.split())
            if tokens & _MARATHI_MARKERS:
                return "mr"
        return _SCRIPT_TO_LANGUAGE[script]
    if script == "latin":
        tokens = _latin_tokens(text)
        if tokens:
            hinglish_hits = sum(1 for t in tokens if t in _HINGLISH_MARKERS)
            # Roman Hindi is mostly function words; two distinct marker
            # types (or a dense hit rate) is enough to call it code-mixed.
            distinct = len({t for t in tokens if t in _HINGLISH_MARKERS})
            english_share = sum(1 for t in tokens if t in _ENGLISH_COMMON) / len(tokens)
            hinglish_density = hinglish_hits / len(tokens)
            if distinct >= 2 and english_share >= 0.25 and hinglish_density < 0.25:
                return "mixed"
            if distinct >= 2 and hinglish_density >= 0.08:
                return "hinglish"
        return _langdetect_fallback(text) or "en"
    detected = _langdetect_fallback(text)
    return detected or "en"


def normalize_rating(value: float | None, scale: str | None) -> float | None:
    """Normalize a rating onto 0-10. Out-of-range -> None (flagged later)."""
    if value is None:
        return None
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return None
    if scale == "5":
        normalized = numeric * 2
    elif scale == "100":
        normalized = numeric / 10
    else:  # "10" or unknown: treat as already 0-10
        normalized = numeric
    if 0 <= normalized <= 10:
        return round(normalized, 2)
    return None


_RELATIVE_RE = re.compile(
    r"^\s*(a|an|\d+)\s+(second|minute|hour|day|week|month|year)s?\s+ago\s*$", re.IGNORECASE
)
_UNIT_DELTAS = {
    "second": timedelta(seconds=1),
    "minute": timedelta(minutes=1),
    "hour": timedelta(hours=1),
    "day": timedelta(days=1),
    "week": timedelta(weeks=1),
    "month": timedelta(days=30),
    "year": timedelta(days=365),
}


def parse_timestamp(raw, fetched_at: datetime) -> tuple[datetime | None, str]:
    """Parse adapter timestamps. Returns (datetime, precision).

    precision: exact | day | approximate. Relative labels ("2 days
    ago") are *buckets*, hence approximate — burst statistics must not
    treat them as instants (plan §8.1).
    """
    if raw is None:
        return None, "approximate"
    if isinstance(raw, datetime):
        return raw, "exact"
    text = str(raw).strip()
    if not text:
        return None, "approximate"
    lowered = text.lower()
    if lowered in {"just now", "now", "today"}:
        return fetched_at, "approximate"
    if lowered == "yesterday":
        return fetched_at - timedelta(days=1), "approximate"
    match = _RELATIVE_RE.match(text)
    if match:
        amount = 1 if match.group(1) in {"a", "an"} else int(match.group(1))
        return fetched_at - amount * _UNIT_DELTAS[match.group(2).lower()], "approximate"
    # Date only -> day precision at UTC midnight.
    for fmt in ("%Y-%m-%d", "%d %b %Y", "%b %d, %Y", "%d %B %Y"):
        try:
            parsed = datetime.strptime(text, fmt).replace(tzinfo=timezone.utc)
            return parsed, "day"
        except ValueError:
            continue
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed, "exact"
    except ValueError:
        return None, "approximate"


def hash_author(author: str | None) -> str | None:
    if not author:
        return None
    salt = getattr(settings, "author_hash_salt", "")
    digest = hashlib.sha256(f"{salt}:{author.strip().lower()}".encode()).hexdigest()
    return digest


def normalize_row(row: dict, fetched_at: datetime | None = None) -> dict:
    """Apply v1 normalization to one collected review dict (in place copy)."""
    fetched_at = fetched_at or datetime.now(timezone.utc)
    out = dict(row)
    text = unicodedata.normalize("NFC", out.get("text") or "")
    out["text"] = re.sub(r"\s+", " ", text).strip()
    script = detect_script(out["text"])
    out["script"] = script
    if not out.get("language") or out["language"] == "en":
        # Recompute: adapters' default "en" must not mask Indic/Hinglish text.
        out["language"] = detect_language_v1(out["text"], script)
    scale = out.get("rating_scale") or PLATFORM_RATING_SCALES.get(out.get("platform", ""), "10")
    out["rating_scale"] = scale
    raw_rating = out.get("rating")
    out["rating"] = normalize_rating(raw_rating, scale)
    if raw_rating is not None and out["rating"] is None:
        # Let the quality gate (P1-40) count this instead of dropping silently.
        out["_rating_out_of_range"] = True
    posted_at, precision = parse_timestamp(out.get("posted_at"), fetched_at)
    out["posted_at"] = posted_at
    out["timestamp_precision"] = precision
    out["author_hash"] = hash_author(out.get("author"))
    out.pop("author", None)  # v2 rows never carry raw author names
    out.setdefault("verified", None)
    return out
