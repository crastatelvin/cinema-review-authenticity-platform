"""Temperature scaling calibration (P2-04).

Fits a single temperature T on the validation split by minimizing
negative log-likelihood, then applies sigmoid(logit(p)/T) at
inference (see engine/deception_predictor.apply_temperature).
"""

from __future__ import annotations

import math


def _nll(y_true, probs, temperature: float) -> float:
    total = 0.0
    for y, p in zip(y_true, probs):
        p = min(max(float(p), 1e-9), 1 - 1e-9)
        logit = math.log(p / (1 - p)) / temperature
        q = 1 / (1 + math.exp(-logit))
        q = min(max(q, 1e-9), 1 - 1e-9)
        total -= y * math.log(q) + (1 - y) * math.log(1 - q)
    return total / max(len(y_true), 1)


def fit_temperature(y_true: list[int], probs: list[float]) -> float:
    from scipy.optimize import minimize_scalar

    result = minimize_scalar(
        lambda t: _nll(y_true, probs, t), bounds=(0.05, 10.0), method="bounded"
    )
    return round(float(result.x), 4)


def apply_temperature(probability: float, temperature: float) -> float:
    if temperature == 1.0:
        return probability
    p = min(max(probability, 1e-9), 1 - 1e-9)
    logit = math.log(p / (1 - p)) / temperature
    return 1 / (1 + math.exp(-logit))


def reliability_bins(y_true, probs, bins: int = 10) -> list[dict]:
    """Per-bin predicted-vs-observed for the published reliability curve."""
    rows = []
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        idx = [i for i, p in enumerate(probs) if lo <= p < hi or (b == bins - 1 and p == hi)]
        if not idx:
            rows.append({"bin": b, "count": 0, "mean_predicted": None, "observed_freq": None})
            continue
        rows.append(
            {
                "bin": b,
                "count": len(idx),
                "mean_predicted": round(sum(probs[i] for i in idx) / len(idx), 4),
                "observed_freq": round(sum(y_true[i] for i in idx) / len(idx), 4),
            }
        )
    return rows
