"""S6 rating-distribution shape (P2-07, plan §9).

Metrics over a platform's normalized (0-10) ratings: mid-range share
(4-6), extreme share (<=2 or >=9), Shannon entropy over 10 bins, and
the bimodality coefficient. The anomaly value compares mid/extreme
shares against the cohort baseline (language x genre computed
priors, P1-36/P2-07); without a baseline the signal is unavailable.
"""

from __future__ import annotations

import math
from collections import Counter


def rating_shape(ratings: list[float]) -> dict:
    n = len(ratings)
    if n == 0:
        return {"n": 0, "mid_share": None, "extreme_share": None, "entropy": None, "bimodality": None}
    mid = sum(1 for r in ratings if 4 <= r <= 6) / n
    extreme = sum(1 for r in ratings if r <= 2 or r >= 9) / n
    bins = Counter(min(9, max(0, int(r))) for r in ratings)
    entropy = 0.0
    for count in bins.values():
        p = count / n
        entropy -= p * math.log2(p)
    # Bimodality coefficient (skewness^2 + 1) / kurtosis-style denominator.
    mean = sum(ratings) / n
    m2 = sum((r - mean) ** 2 for r in ratings) / n
    if m2 == 0:
        bimodality = 0.0
    else:
        m3 = sum((r - mean) ** 3 for r in ratings) / n
        m4 = sum((r - mean) ** 4 for r in ratings) / n
        skew = m3 / (m2 ** 1.5)
        kurt = m4 / (m2 ** 2)
        bimodality = (skew * skew + 1) / kurt if kurt else 0.0
    return {
        "n": n,
        "mid_share": round(mid, 4),
        "extreme_share": round(extreme, 4),
        "entropy": round(entropy, 4),
        "bimodality": round(bimodality, 4),
    }


def s6_value(rows: list[dict], baseline: dict | None) -> float | None:
    """Deviation from cohort baseline shape; None without baseline/data."""
    if not baseline:
        return None
    ratings = [float(r["rating"]) for r in rows if r.get("rating") is not None]
    if len(ratings) < 20:
        return None
    shape = rating_shape(ratings)
    deviations = []
    if baseline.get("mid_share") is not None:
        deviations.append(abs(shape["mid_share"] - baseline["mid_share"]) / 0.25)
    if baseline.get("extreme_share") is not None:
        deviations.append(abs(shape["extreme_share"] - baseline["extreme_share"]) / 0.25)
    if not deviations:
        return None
    return round(max(0.0, min(1.0, sum(deviations) / len(deviations))), 4)
