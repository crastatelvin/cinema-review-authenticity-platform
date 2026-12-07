"""Aggregation v2 (P1-21, plan §10.2-§10.5).

per-review risk (engine.scoring) -> per-platform risk (review mean
blended with available platform signals, renormalized) -> overall
risk (count x reliability weighted), with a cluster-bootstrap
confidence interval (resampling authors, plan §10.8) and band labels.

Platform signals in v1: S4 burst/pre-release (from temporal metrics),
S8 divergence (from preliminary platform risks), S9 language mix,
S10 verified-ratio. S6/S11/S12 arrive in P2 and enter renormalized
when available. Below 30 scored reviews (or < 50% weight coverage)
the overall verdict is ``insufficient_coverage`` with no point
estimate — a number would be false precision.
"""

from __future__ import annotations

import random
import statistics
from collections import defaultdict

from app.engine.coordination import brigade_value
from app.engine.coordination_graph import coordination_value
from app.engine.language_mix import language_mix_analysis
from app.engine.rating_shape import s6_value
from app.engine.scoring import PRIOR_WEIGHTS, platform_divergences, score_review
from app.engine.statistics import benjamini_hochberg, permutation_test_high_risk_share
from app.engine.temporal import temporal_analysis

WEIGHTS_VERSION = "w-priors-v1"
MIN_REVIEWS_FOR_POINT_ESTIMATE = 30
MIN_COVERAGE_FOR_POINT_ESTIMATE = 0.5

REVIEW_ANCHOR_WEIGHT = 0.50
PLATFORM_SIGNAL_WEIGHTS: dict[str, float] = {
    "S4": 0.15,
    "S6": 0.08,
    "S8": 0.10,
    "S9": 0.03,
    "S10": 0.02,
    "S11": 0.10,
    "S12": 0.10,
}
# Source reliability priors for overall weighting (q_p multiplier).
SOURCE_RELIABILITY: dict[str, float] = {
    "tmdb": 1.0,
    "reddit": 1.0,
    "youtube": 1.0,
    "imdb": 0.6,
    "bookmyshow": 0.9,
    "times_of_india": 0.8,
    "koimoi": 0.8,
    "bollywood_hungama": 0.8,
    "generic_web": 0.7,
}


def band_for(risk: float) -> str:
    if risk < 25:
        return "low"
    if risk < 45:
        return "moderate"
    if risk < 65:
        return "elevated"
    return "high"


def _s4_value(rows: list[dict], expected_per_hour: float | None = None) -> tuple[float | None, dict]:
    temporal = temporal_analysis(rows, expected_per_hour=expected_per_hour)
    if not temporal["available"] and temporal["pre_release_share"] is None:
        return None, {}
    parts: list[float] = []
    z = temporal["burst"]["z"]
    if z is not None:
        parts.append(max(0.0, min(1.0, z / 10)))
    share = temporal["pre_release_share"]
    if share is not None:
        parts.append(max(0.0, min(1.0, share * 4)))
    if not parts:
        return None, {}
    return sum(parts) / len(parts), {
        "burst_z": z,
        "pre_release_share": share,
    }


def _s10_value(rows: list[dict]) -> float | None:
    rated = [r for r in rows if r.get("rating") is not None]
    if not rated or all(r.get("verified") is None for r in rated):
        return None
    high = [r for r in rated if float(r["rating"]) >= 8]
    if not high:
        return 0.0
    verified_share = sum(1 for r in high if r.get("verified")) / len(high)
    return round((1 - verified_share) * (len(high) / len(rated)), 4)


def _platform_signal_values(
    platform_rows: dict[str, list[dict]],
    prelim_risks: dict[str, float],
    expected_language: str | None,
    expected_per_hour: float | None = None,
    rating_baseline: dict | None = None,
    rival_titles: list[str] | None = None,
) -> dict[str, dict[str, float | None]]:
    divergences = platform_divergences(prelim_risks)
    values: dict[str, dict[str, float | None]] = {}
    for platform, rows in platform_rows.items():
        s4, _s4_evidence = _s4_value(rows, expected_per_hour=expected_per_hour)
        mix = language_mix_analysis(rows, expected_language)
        values[platform] = {
            "S4": s4,
            "S6": s6_value(rows, rating_baseline),
            "S8": divergences.get(platform),
            "S9": mix["value"] if mix["available"] else None,
            "S10": _s10_value(rows),
            "S11": brigade_value(rows, rival_titles or []),
            "S12": coordination_value(rows),
        }
    return values


def _blend_platform_risk(review_mean: float | None, signal_values: dict[str, float | None]) -> tuple[float | None, float]:
    """Renormalized blend of review mean (anchor) and platform signals."""
    weighted = 0.0
    available_weight = 0.0
    if review_mean is not None:
        weighted += REVIEW_ANCHOR_WEIGHT * review_mean
        available_weight += REVIEW_ANCHOR_WEIGHT
    for code, weight in PLATFORM_SIGNAL_WEIGHTS.items():
        value = signal_values.get(code)
        if value is None:
            continue
        weighted += weight * (value * 100)
        available_weight += weight
    total_possible = REVIEW_ANCHOR_WEIGHT + sum(PLATFORM_SIGNAL_WEIGHTS.values())
    coverage = available_weight / total_possible if total_possible else 0.0
    if available_weight == 0:
        return None, 0.0
    return weighted / available_weight, coverage


def aggregate_run(
    reviews: list[dict],
    expected_language: str | None = None,
    seed: int = 42,
    bootstrap_iterations: int = 1000,
    expected_per_hour: float | None = None,
    rating_baseline: dict | None = None,
    rival_titles: list[str] | None = None,
) -> dict:
    """Aggregate normalized reviews (with attached ``signals`` dicts).

    Each review dict: platform, author_hash, rating, verified,
    language, posted_at, timestamp_precision, release_relative_hours,
    signals {code: value}.
    """
    by_platform: dict[str, list[dict]] = defaultdict(list)
    for review in reviews:
        by_platform[review.get("platform") or "generic_web"].append(review)

    # Per-review risks.
    review_risks: dict[int, float | None] = {}
    for idx, review in enumerate(reviews):
        scored = score_review(review.get("signals") or {})
        review_risks[idx] = scored.risk_raw * 100 if scored.risk_raw is not None else None

    platform_row_indices: dict[str, list[int]] = defaultdict(list)
    for idx, review in enumerate(reviews):
        platform_row_indices[review.get("platform") or "generic_web"].append(idx)

    prelim_risks: dict[str, float] = {}
    platform_review_means: dict[str, float | None] = {}
    for platform, indices in platform_row_indices.items():
        scored = [review_risks[i] for i in indices if review_risks[i] is not None]
        mean = statistics.fmean(scored) if scored else None
        platform_review_means[platform] = mean
        if mean is not None:
            prelim_risks[platform] = mean

    signal_values = _platform_signal_values(
        by_platform,
        prelim_risks,
        expected_language,
        expected_per_hour=expected_per_hour,
        rating_baseline=rating_baseline,
        rival_titles=rival_titles,
    )

    # S8 significance (P1-37): permutation test per platform vs the rest,
    # BH-adjusted across platforms when several are compared.
    divergence_tests: dict[str, dict] = {}
    if len(platform_row_indices) > 1:
        all_scored = {
            p: [review_risks[i] for i in idxs if review_risks[i] is not None]
            for p, idxs in platform_row_indices.items()
        }
        for platform, values in all_scored.items():
            rest = [v for p2, vs in all_scored.items() if p2 != platform for v in vs]
            divergence_tests[platform] = permutation_test_high_risk_share(
                values, rest, seed=seed, iterations=min(bootstrap_iterations, 2000)
            )
        adjusted = benjamini_hochberg(
            {p: t["p_value"] for p, t in divergence_tests.items() if t["p_value"] is not None}
        )
        for platform, p_adj in adjusted.items():
            divergence_tests[platform]["p_adj"] = p_adj

    platforms: dict[str, dict] = {}
    for platform, indices in platform_row_indices.items():
        risk, coverage = _blend_platform_risk(platform_review_means[platform], signal_values[platform])
        n_scored = sum(1 for i in indices if review_risks[i] is not None)
        platforms[platform] = {
            "risk": round(risk, 2) if risk is not None else None,
            "band": band_for(risk) if risk is not None else None,
            "n": len(indices),
            "n_scored": n_scored,
            "coverage": round(coverage, 4),
            "status": "insufficient_coverage" if n_scored < MIN_REVIEWS_FOR_POINT_ESTIMATE else "scored",
            "signals": signal_values[platform],
            "divergence_test": divergence_tests.get(platform),
        }

    def overall_from_means(means: dict[str, float | None]) -> float | None:
        numerator = 0.0
        denominator = 0.0
        for platform, mean in means.items():
            if mean is None:
                continue
            blended, _cov = _blend_platform_risk(mean, signal_values[platform])
            if blended is None:
                continue
            reliability = SOURCE_RELIABILITY.get(platform, 0.8)
            q = len(platform_row_indices[platform]) * reliability
            numerator += q * blended
            denominator += q
        return numerator / denominator if denominator else None

    total_scored = sum(1 for v in review_risks.values() if v is not None)
    scored_platforms = [p for p, d in platforms.items() if d["n_scored"] >= MIN_REVIEWS_FOR_POINT_ESTIMATE]
    result: dict = {
        "status": "insufficient_coverage",
        "risk_overall": None,
        "band": None,
        "ci_low": None,
        "ci_high": None,
        "n_reviews": len(reviews),
        "n_scored": total_scored,
        "platforms": platforms,
        "weights_version": WEIGHTS_VERSION,
        "bootstrap": {"iterations": bootstrap_iterations, "seed": seed},
    }
    if total_scored < MIN_REVIEWS_FOR_POINT_ESTIMATE or not scored_platforms:
        return result

    overall = overall_from_means(platform_review_means)
    if overall is None:
        return result
    # Coverage gate at overall level: mean platform coverage >= 0.5.
    mean_coverage = statistics.fmean(platforms[p]["coverage"] for p in scored_platforms)
    if mean_coverage < MIN_COVERAGE_FOR_POINT_ESTIMATE:
        return result

    # Cluster bootstrap over authors (plan §10.8): resample author
    # clusters with replacement per platform; platform signals fixed.
    rng = random.Random(seed)
    author_clusters: dict[str, dict[str, list[int]]] = {}
    for platform, indices in platform_row_indices.items():
        clusters: dict[str, list[int]] = defaultdict(list)
        for i in indices:
            if review_risks[i] is None:
                continue
            key = reviews[i].get("author_hash") or f"__row_{i}"
            clusters[key].append(i)
        author_clusters[platform] = dict(clusters)

    boot_overalls: list[float] = []
    boot_platform: dict[str, list[float]] = defaultdict(list)
    for _ in range(bootstrap_iterations):
        means: dict[str, float | None] = {}
        for platform, clusters in author_clusters.items():
            if not clusters:
                means[platform] = None
                continue
            keys = list(clusters)
            sampled = [rng.choice(keys) for _ in keys]
            values = [review_risks[i] for k in sampled for i in clusters[k]]
            values = [v for v in values if v is not None]
            means[platform] = statistics.fmean(values) if values else None
        value = overall_from_means(means)
        if value is not None:
            boot_overalls.append(value)
        for platform, mean in means.items():
            if mean is None:
                continue
            blended, _ = _blend_platform_risk(mean, signal_values[platform])
            if blended is not None:
                boot_platform[platform].append(blended)

    def _ci(values: list[float]) -> tuple[float | None, float | None]:
        if len(values) < 20:
            return None, None
        ordered = sorted(values)
        lo = ordered[int(0.025 * len(ordered))]
        hi = ordered[min(len(ordered) - 1, int(0.975 * len(ordered)))]
        return round(lo, 2), round(hi, 2)

    ci_low, ci_high = _ci(boot_overalls)
    for platform, values in boot_platform.items():
        lo, hi = _ci(values)
        platforms[platform]["ci_low"] = lo
        platforms[platform]["ci_high"] = hi

    result.update(
        {
            "status": "ok",
            "risk_overall": round(overall, 2),
            "band": band_for(overall),
            "ci_low": ci_low,
            "ci_high": ci_high,
        }
    )
    return result
