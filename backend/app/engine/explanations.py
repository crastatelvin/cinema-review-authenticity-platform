"""Explanations (P1-23, plan §10/§13.3).

Per-review: top-3 reasons by risk contribution
(``weight * value / available_weight``), backed by stored flags where
they exist. Guarantee: any review with risk > 50 has at least one
evidence-bearing reason — if no flag crossed its threshold, a reason
is synthesized from the largest contributing signal (labelled by the
signal's canonical flag code). Run-level: a waterfall of mean signal
contributions across the run.
"""

from __future__ import annotations

from app.engine.scoring import PRIOR_WEIGHTS, score_review

SIGNAL_FLAG_CODES = {
    "S1": "deceptive_probability_high",
    "S2": "exact_duplicate",
    "S3": "template_phrase",
    "S4": "pre_release_review",
    "S5": "rating_text_mismatch",
    "S7": "author_concentration",
}

FLAG_LABELS = {
    "template_phrase": "PR template reuse",
    "rating_text_mismatch": "Rating contradicts review text",
    "exact_duplicate": "Exact duplicate text",
    "pre_release_review": "Posted before release",
    "deceptive_probability_high": "High deceptive-review probability",
    "author_concentration": "Author concentration anomaly",
}


def _label(code: str) -> str:
    return FLAG_LABELS.get(code, code.replace("_", " ").title())


def explain_review(
    signal_values: dict[str, float],
    signal_evidence: dict[str, dict] | None = None,
    flags: list[dict] | None = None,
) -> dict:
    """Top-3 reasons for one review from its signals (+ stored flags).

    ``flags`` items: {code, severity, weight, evidence}. Contributions
    are shares of the renormalized risk, so they sum to risk_raw.
    """
    signal_evidence = signal_evidence or {}
    flags = flags or []
    scored = score_review(signal_values)
    if scored.risk_raw is None:
        return {"risk": None, "reasons": []}
    available_weight = sum(PRIOR_WEIGHTS[c] for c in scored.available_signals)

    contributions = {
        code: PRIOR_WEIGHTS[code] * signal_values[code] / available_weight
        for code in scored.available_signals
        if signal_values.get(code) is not None
    }
    flag_by_code = {f["code"]: f for f in flags}

    reasons = []
    for code, contribution in sorted(contributions.items(), key=lambda kv: kv[1], reverse=True):
        if contribution <= 0:
            continue
        flag_code = SIGNAL_FLAG_CODES.get(code, code.lower())
        flag = flag_by_code.get(flag_code)
        reasons.append(
            {
                "code": flag_code,
                "label": _label(flag_code),
                "contribution": round(contribution, 4),
                "evidence": (flag or {}).get("evidence") or signal_evidence.get(code) or {},
            }
        )
        if len(reasons) == 3:
            break

    # Evidence guarantee (P1-23 accept): risk > 50 always carries a reason.
    if scored.risk_raw > 0.5 and not reasons:
        top_code = max(contributions, key=contributions.get) if contributions else None
        if top_code:
            flag_code = SIGNAL_FLAG_CODES.get(top_code, top_code.lower())
            reasons.append(
                {
                    "code": flag_code,
                    "label": _label(flag_code),
                    "contribution": round(contributions[top_code], 4),
                    "evidence": signal_evidence.get(top_code) or {},
                }
            )
    return {"risk": round(scored.risk_raw * 100, 2), "reasons": reasons}


def run_waterfall(signal_results) -> list[dict]:
    """Mean per-signal risk contributions across scored reviews.

    ``signal_results``: iterable of (signals, flags) pairs from
    engine.signals.compute_signals, or plain signal-value dicts.
    """
    totals: dict[str, float] = {}
    counts: dict[str, int] = {}
    n_scored = 0
    for item in signal_results:
        if isinstance(item, tuple):
            signals = item[0]
            values = {s.signal: s.value for s in signals}
        else:
            values = item
        scored = score_review(values)
        if scored.risk_raw is None:
            continue
        n_scored += 1
        available_weight = sum(PRIOR_WEIGHTS[c] for c in scored.available_signals)
        for code in scored.available_signals:
            totals[code] = totals.get(code, 0.0) + PRIOR_WEIGHTS[code] * values[code] / available_weight
            counts[code] = counts.get(code, 0) + 1
    waterfall = [
        {
            "signal": code,
            "mean_contribution": round(totals[code] / n_scored, 4) if n_scored else 0.0,
            "reviews_available": counts[code],
        }
        for code in totals
    ]
    waterfall.sort(key=lambda entry: entry["mean_contribution"], reverse=True)
    return waterfall
