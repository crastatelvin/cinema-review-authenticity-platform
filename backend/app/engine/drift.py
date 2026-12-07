"""Drift monitoring (P2-15, plan §16.2 thresholds).

- Score-distribution PSI between two windows (expected vs actual):
  < 0.1 stable, 0.1-0.2 watch, > 0.2 ticket alert.
- Calibration drift: ECE on recently labeled reviews vs the
  calibration measured at training time; > 0.10 tickets.
"""

from __future__ import annotations

import math


def _quantile_bins(expected: list[float], actual: list[float], bins: int = 10) -> list[tuple[float, float]]:
    ordered = sorted(expected)
    edges = []
    for i in range(1, bins):
        idx = min(len(ordered) - 1, int(i * len(ordered) / bins))
        edges.append(ordered[idx])
    edges = sorted(set(edges))
    if len(edges) < 2:
        # Degenerate expected distribution (e.g. constant scores):
        # equal-width bins over the combined range instead.
        lo = min(min(expected), min(actual))
        hi = max(max(expected), max(actual))
        if hi == lo:
            return [(float("-inf"), float("inf"))]
        step = (hi - lo) / bins
        bounds = [lo + step * i for i in range(bins + 1)]
        bounds[0], bounds[-1] = float("-inf"), float("inf")
        return [(bounds[i], bounds[i + 1]) for i in range(bins)]
    bounds = [float("-inf"), *edges, float("inf")]
    return [(bounds[i], bounds[i + 1]) for i in range(len(bounds) - 1)]


def _shares(values: list[float], bins: list[tuple[float, float]]) -> list[float]:
    counts = [0] * len(bins)
    for v in values:
        for i, (lo, hi) in enumerate(bins):
            if lo <= v < hi or (i == len(bins) - 1 and v == hi):
                counts[i] += 1
                break
    total = len(values) or 1
    return [(c + 0.5) / (total + 0.5 * len(bins)) for c in counts]  # smoothing


def population_stability_index(expected: list[float], actual: list[float], bins: int = 10) -> float | None:
    if len(expected) < 20 or len(actual) < 20:
        return None
    bin_edges = _quantile_bins(expected, actual, bins)
    expected_shares = _shares(expected, bin_edges)
    actual_shares = _shares(actual, bin_edges)
    psi = 0.0
    for e_share, a_share in zip(expected_shares, actual_shares):
        psi += (a_share - e_share) * math.log(a_share / e_share)
    return round(psi, 4)


def drift_report(
    expected_scores: list[float],
    actual_scores: list[float],
    recent_calibration_ece: float | None = None,
) -> dict:
    psi = population_stability_index(expected_scores, actual_scores)
    alerts: list[dict] = []
    if psi is not None and psi > 0.2:
        alerts.append({"metric": "score_psi", "value": psi, "threshold": 0.2, "severity": "ticket"})
    if recent_calibration_ece is not None and recent_calibration_ece > 0.10:
        alerts.append(
            {"metric": "calibration_ece", "value": recent_calibration_ece, "threshold": 0.10, "severity": "ticket"}
        )
    return {"psi": psi, "alerts": alerts, "n_expected": len(expected_scores), "n_actual": len(actual_scores)}
