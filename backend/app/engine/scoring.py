"""Per-review risk scoring (P1-15, plan §10.1/§10.6).

Coverage-aware weighted mean: the denominator is the sum of weights
for signals that are *available* for this review. A missing signal
renormalizes the remaining weights — it never counts as 0.0 ("clean").
Calibration is the identity until annotated data exists (P2-04 fits
isotonic/Platt); weights are versioned and only change with a
benchmark run.
"""

from __future__ import annotations

from dataclasses import dataclass

WEIGHTS_VERSION = "w-priors-v1"

# Review-level signal priors (plan §10.6). Platform-level signals
# (S6/S8/S9/S10/S11/S12) enter at aggregation (P1-21), not here.
PRIOR_WEIGHTS: dict[str, float] = {
    "S1": 0.30,  # deception probability
    "S2": 0.15,  # duplicate membership
    "S3": 0.10,  # template reuse
    "S4": 0.15,  # temporal (individual pre-release component)
    "S5": 0.10,  # rating/text mismatch
    "S7": 0.07,  # author concentration (per-review component; P2-09)
}


@dataclass
class ReviewRisk:
    risk_raw: float | None  # None when no signal is available
    coverage: float  # available weight / total review-level weight
    available_signals: list[str]
    weights_version: str = WEIGHTS_VERSION


def calibrate_review(risk_raw: float) -> float:
    """Identity until P2-04 fits calibration on annotated data."""
    return max(0.0, min(1.0, risk_raw))


def score_review(
    signal_values: dict[str, float | None],
    weights: dict[str, float] | None = None,
) -> ReviewRisk:
    """Coverage-aware per-review risk from signal values.

    ``signal_values`` maps signal code -> value in [0, 1] (or None /
    absent when unavailable). Renormalization over available signals
    is the core semantic: missing data widens uncertainty (low
    coverage), it does not lower risk.
    """
    weights = weights or PRIOR_WEIGHTS
    total_weight = sum(weights.values())
    weighted_sum = 0.0
    available_weight = 0.0
    available: list[str] = []
    for code, weight in weights.items():
        value = signal_values.get(code)
        if value is None:
            continue
        clamped = max(0.0, min(1.0, float(value)))
        weighted_sum += weight * clamped
        available_weight += weight
        available.append(code)
    if available_weight == 0:
        return ReviewRisk(risk_raw=None, coverage=0.0, available_signals=[])
    risk_raw = calibrate_review(weighted_sum / available_weight)
    return ReviewRisk(
        risk_raw=risk_raw,
        coverage=available_weight / total_weight if total_weight else 0.0,
        available_signals=available,
    )
