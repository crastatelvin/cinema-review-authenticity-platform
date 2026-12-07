"""S9 language-mix anomaly v1 (P1-20, plan §9).

Compares the observed language distribution of a run's reviews with
the distribution expected for the title's original language, using
Jensen-Shannon divergence (bounded [0, 1] with log base 2).

The expected distribution is a documented v1 prior — expected-family
80%, English 15% (foreign-language titles: English 20%), remainder
spread over other observed languages. Cohort baselines computed from
data replace this prior in P1-36/P2-07. A divergence is only computed
with >= 20 reviews and a known title language.
"""

from __future__ import annotations

import math
from collections import Counter

MIN_ROWS_FOR_MIX = 20

_FAMILY = {
    "hi": {"hi", "hinglish"},
    "mr": {"mr", "hi", "hinglish"},
    "en": {"en"},
    "ta": {"ta"},
    "te": {"te"},
    "ml": {"ml"},
    "kn": {"kn"},
    "bn": {"bn"},
    "pa": {"pa"},
}


def _expected_distribution(expected_language: str, observed_languages: set[str]) -> dict[str, float]:
    family = _FAMILY.get(expected_language, {expected_language})
    dist: dict[str, float] = {}
    family_total = 0.80 if expected_language != "en" else 0.85
    family_members = sorted(family)
    for lang in family_members:
        dist[lang] = family_total / len(family_members)
    remaining = 1.0 - family_total
    if expected_language != "en" and "en" not in family:
        dist["en"] = 0.15
        remaining -= 0.15
    others = sorted(lang for lang in observed_languages if lang not in dist)
    if others and remaining > 0:
        for lang in others:
            dist[lang] = remaining / len(others)
    elif remaining > 0:
        # No other languages observed: fold remainder into the family.
        for lang in family_members:
            dist[lang] += remaining / len(family_members)
    return dist


def _js_divergence(p: dict[str, float], q: dict[str, float]) -> float:
    keys = set(p) | set(q)
    total = 0.0
    for key in keys:
        pk = p.get(key, 0.0)
        qk = q.get(key, 0.0)
        mk = 0.5 * (pk + qk)
        for value in (pk, qk):
            if value > 0:
                total += 0.5 * value * math.log2(value / mk)
    return max(0.0, min(1.0, total))


def language_mix_analysis(
    rows: list[dict],
    expected_language: str | None,
    expected_distribution: dict[str, float] | None = None,
) -> dict:
    counts = Counter((r.get("language") or "unknown") for r in rows)
    n = sum(counts.values())
    observed = {lang: round(c / n, 4) for lang, c in counts.items()} if n else {}
    base = {
        "available": False,
        "n": n,
        "expected_language": expected_language,
        "observed": observed,
        "expected_family_share": None,
        "js_divergence": None,
        "value": None,
    }
    if n < MIN_ROWS_FOR_MIX or not expected_language:
        return base

    family = _FAMILY.get(expected_language, {expected_language})
    family_share = sum(c for lang, c in counts.items() if lang in family) / n
    # Stored cohort prior (P1-36) wins over the built-in v1 prior.
    expected = expected_distribution or _expected_distribution(expected_language, set(counts))
    js = _js_divergence(observed, expected)
    return {
        **base,
        "available": True,
        "expected_family_share": round(family_share, 4),
        "expected_distribution": {k: round(v, 4) for k, v in expected.items()},
        "js_divergence": round(js, 4),
        "value": round(js, 4),
    }
