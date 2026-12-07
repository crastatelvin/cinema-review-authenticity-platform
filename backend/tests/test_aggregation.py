"""P1-21: aggregation v2 — bands, CI determinism, insufficient coverage."""

from datetime import datetime, timedelta, timezone

from app.engine.aggregation import aggregate_run

RELEASE = datetime(2023, 12, 1, tzinfo=timezone.utc)


def _review(platform, signals, author="a1", hour=0, rating=None, verified=None, language="en"):
    return {
        "platform": platform,
        "author_hash": author,
        "rating": rating,
        "verified": verified,
        "language": language,
        "posted_at": RELEASE + timedelta(hours=hour),
        "timestamp_precision": "exact",
        "release_relative_hours": float(hour),
        "signals": signals,
    }


def _clean(n=40, platform="tmdb"):
    return [
        _review(platform, {"S1": 0.1, "S2": 0.0, "S3": 0.0, "S5": 0.05}, author=f"u{i}")
        for i in range(n)
    ]


def _spammy(n=40, platform="bookmyshow"):
    return [
        _review(
            platform,
            {"S1": 0.9, "S2": 1.0, "S3": 1.0, "S5": 0.8},
            author=f"s{i}",
            rating=10.0,
            verified=False,
        )
        for i in range(n)
    ]


def test_spammy_platform_scores_higher_risk():
    result = aggregate_run(_clean() + _spammy(), bootstrap_iterations=100)
    assert result["status"] == "ok"
    tmdb = result["platforms"]["tmdb"]["risk"]
    bms = result["platforms"]["bookmyshow"]["risk"]
    assert bms > tmdb + 30
    assert result["platforms"]["bookmyshow"]["band"] in {"elevated", "high"}
    assert result["platforms"]["tmdb"]["band"] in {"low", "moderate"}
    assert result["ci_low"] is not None and result["ci_low"] <= result["risk_overall"] <= result["ci_high"]


def test_same_seed_is_deterministic():
    reviews = _clean() + _spammy()
    first = aggregate_run(reviews, seed=7, bootstrap_iterations=200)
    second = aggregate_run(reviews, seed=7, bootstrap_iterations=200)
    assert first["risk_overall"] == second["risk_overall"]
    assert first["ci_low"] == second["ci_low"]
    assert first["ci_high"] == second["ci_high"]


def test_insufficient_coverage_below_30_reviews():
    result = aggregate_run(_clean(n=10), bootstrap_iterations=50)
    assert result["status"] == "insufficient_coverage"
    assert result["risk_overall"] is None
    assert result["platforms"]["tmdb"]["status"] == "insufficient_coverage"


def test_missing_signals_renormalize_rather_than_zero():
    # Only S1 available, value 1.0: platform risk must reflect S1 fully
    # (renormalized), not be diluted to 30% of a fixed denominator.
    reviews = [
        _review("tmdb", {"S1": 1.0}, author=f"u{i}") for i in range(40)
    ]
    result = aggregate_run(reviews, bootstrap_iterations=50)
    assert result["platforms"]["tmdb"]["risk"] > 50


def test_no_scored_reviews_is_insufficient():
    reviews = [_review("tmdb", {}, author=f"u{i}") for i in range(40)]
    result = aggregate_run(reviews, bootstrap_iterations=10)
    assert result["status"] == "insufficient_coverage"
    assert result["n_scored"] == 0
