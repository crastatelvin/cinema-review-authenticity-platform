"""Data quality gate (P1-40, plan §8.2).

Every collected row is validated before persistence. Outcomes:
- ``quarantined``: row excluded from the run, reason counted.
- ``degraded``: row kept with the offending field nulled/redacted,
  reason counted.
- ``ok``: untouched.

Quarantine counts surface in the normalize stage row and run stats —
a run that silently shrinks is not acceptable.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

SUPPORTED_LANGUAGES = {
    "en", "hi", "hinglish", "ta", "te", "ml", "bn", "mr", "kn", "pa", "ur", "mixed", "unknown",
}
_LANGUAGE_SCRIPTS = {
    "hi": "devanagari",
    "mr": "devanagari",
    "bn": "bengali",
    "ta": "tamil",
    "te": "telugu",
    "ml": "malayalam",
    "kn": "kannada",
    "ur": "arabic",
    "en": "latin",
    "hinglish": "latin",
}

_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
_PHONE_RE = re.compile(r"\b[6-9]\d{9}\b")
_URL_RE = re.compile(r"https?://\S+")


def redact_pii(text: str) -> tuple[str, bool]:
    redacted = _EMAIL_RE.sub("[redacted-email]", text)
    redacted = _PHONE_RE.sub("[redacted-phone]", redacted)
    redacted = _URL_RE.sub("[redacted-url]", redacted)
    return redacted, redacted != text


def validate_row(row: dict, now: datetime | None = None) -> dict:
    """Validate (and where safe, repair) one normalized row in place.

    Returns {"status": ok|quarantined|degraded, "reasons": [...]}.
    Repairs: out-of-range rating/timestamp nulled, PII redacted.
    """
    now = now or datetime.now(timezone.utc)
    reasons: list[str] = []

    text = row.get("text") or ""
    if not row.get("platform") or not str(text).strip() or not row.get("source_url"):
        return {"status": "quarantined", "reasons": ["missing_field"]}

    if len(text) < 3 or len(text) > 20000:
        reasons.append("length")
        return {"status": "quarantined", "reasons": reasons}

    if text.count("\ufffd") / max(len(text), 1) > 0.05:
        reasons.append("encoding")
        return {"status": "quarantined", "reasons": reasons}

    rating = row.get("rating")
    if rating is not None and not (0 <= float(rating) <= 10):
        row["rating"] = None
        reasons.append("rating_out_of_range")
    elif row.pop("_rating_out_of_range", False):
        reasons.append("rating_out_of_range")

    posted_at = row.get("posted_at")
    if posted_at is not None:
        aware = posted_at if posted_at.tzinfo else posted_at.replace(tzinfo=timezone.utc)
        if aware > now + timedelta(days=1) or aware.year < 1990:
            row["posted_at"] = None
            row["timestamp_precision"] = "approximate"
            reasons.append("timestamp_invalid")

    language = row.get("language") or "unknown"
    if language not in SUPPORTED_LANGUAGES:
        row["language"] = "unknown"
        reasons.append("unknown_language")

    script = row.get("script")
    expected_script = _LANGUAGE_SCRIPTS.get(row.get("language") or "")
    if script and script != "unknown" and expected_script and script != expected_script:
        reasons.append("script_mismatch")

    redacted, changed = redact_pii(text)
    if changed:
        row["text"] = redacted
        reasons.append("pii_redacted")

    return {"status": "degraded" if reasons else "ok", "reasons": reasons}
