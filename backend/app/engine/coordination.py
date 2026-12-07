"""Coordination signals (P2-09): S7 author concentration, S11 brigade.

S7: Herfindahl index over author_hash shares — a handful of authors
producing much of the volume is concentration evidence. Per-review
component (signals.py) flags repeat authors within a run.

S11: reviews that praise this title (high rating) while negatively
mentioning a rival title — star-fan brigades and release-date clashes.
Rival names come from titles released within ±60 days (executor).
"""

from __future__ import annotations

from collections import Counter

from app.engine.sentiment_v1 import sentiment_v1


def author_concentration(rows: list[dict]) -> dict:
    hashes = [r.get("author_hash") for r in rows if r.get("author_hash")]
    n = len(hashes)
    if n == 0:
        return {"available": False, "value": None, "herfindahl": None, "top_author_share": None}
    counts = Counter(hashes)
    herfindahl = sum((c / n) ** 2 for c in counts.values())
    top_share = max(counts.values()) / n
    # v1 normalization: HHI 0.05 (dispersed) -> 0.0; 0.5+ (dominated) -> 1.0.
    value = max(0.0, min(1.0, (herfindahl - 0.05) / 0.45))
    return {
        "available": True,
        "value": round(value, 4),
        "herfindahl": round(herfindahl, 4),
        "top_author_share": round(top_share, 4),
        "distinct_authors": len(counts),
    }


def author_repeat_value(author_counts: Counter, author_hash: str | None) -> float:
    """Per-review S7 component from within-run author frequency."""
    if not author_hash:
        return 0.0
    count = author_counts.get(author_hash, 0)
    if count >= 4:
        return 0.8
    if count >= 3:
        return 0.5
    return 0.0


def brigade_value(rows: list[dict], rival_titles: list[str]) -> float | None:
    """Share of high-rating reviews that negatively mention a rival."""
    if not rival_titles:
        return None
    rivals = [t.lower() for t in rival_titles if t and t.strip()]
    if not rivals:
        return None
    rated = [r for r in rows if r.get("rating") is not None]
    if len(rated) < 20:
        return None
    hits = 0
    for row in rated:
        if float(row["rating"]) < 8:
            continue
        text = row.get("text") or ""
        lowered = text.lower()
        if not any(rival in lowered for rival in rivals):
            continue
        sentiment, _src = sentiment_v1(text, row.get("language"))
        # Rival-negative reviews often read globally positive about the
        # own title; the negative lexicon around the rival is what the
        # count captures via overall negative words present.
        negative_words = sum(
            1
            for w in ("worst", "boring", "overrated", "flop", "bakwas", "bekar", "trash", "garbage")
            if w in lowered
        )
        if sentiment < -0.2 or negative_words >= 1:
            hits += 1
    return round(hits / len(rated), 4) if rated else None
