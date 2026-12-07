"""P1-36: baseline priors seeded, hierarchical fallback, wired into burst."""

from datetime import datetime, timedelta, timezone

from app.db.models import Baseline
from app.engine.baselines import expected_language_distribution, get_baseline, seed_baselines
from app.engine.language_mix import language_mix_analysis
from app.engine.temporal import temporal_analysis

RELEASE = datetime(2023, 12, 1, tzinfo=timezone.utc)


def test_seed_and_hierarchical_fallback(factory):
    with factory() as db:
        # Migration 0008 already seeded; seeding again is idempotent.
        before = db.query(Baseline).count()
        seed_baselines(db)
        assert db.query(Baseline).count() == before

        row = get_baseline(db, "language", "hi", "reviews_per_hour_mean")
        assert row is not None and row.value == 6.0
        assert row.source == "v1-prior-assumption"

        # Unknown language falls back to the global prior.
        fallback = get_baseline(db, "language", "xx", "reviews_per_hour_mean")
        assert fallback is not None and fallback.dimension == "global"

        # Unknown metric everywhere -> None (signal unavailable, not zero).
        assert get_baseline(db, "language", "hi", "no_such_metric") is None

        dist = expected_language_distribution(db, "hi")
        assert dist is not None and dist["hi"] == 0.55


def test_language_mix_uses_stored_distribution(factory):
    with factory() as db:
        dist = expected_language_distribution(db, "hi")
    rows = [{"language": "hi"}] * 60 + [{"language": "hinglish"}] * 25 + [{"language": "en"}] * 15
    with_dist = language_mix_analysis(rows, "hi", expected_distribution=dist)
    without = language_mix_analysis(rows, "hi")
    assert with_dist["available"] is True
    assert with_dist["value"] != without["value"] or dist is None


def test_burst_z_against_baseline_expectation():
    # Uniform 20/hour for 48h: within-run z ~0, but vs a 1/hour baseline
    # the same data is a massive burst — baselines change the verdict.
    rows = []
    for h in range(48):
        for i in range(20):
            rows.append(
                {
                    "posted_at": RELEASE + timedelta(hours=h, seconds=180 * i),
                    "timestamp_precision": "exact",
                    "release_relative_hours": float(h),
                }
            )
    within = temporal_analysis(rows)
    against = temporal_analysis(rows, expected_per_hour=1.0, baseline_source="language:hi@v0-priors")
    assert within["burst"]["z"] < 2
    assert against["burst"]["z"] > 10
    assert against["burst"]["baseline_source"] == "language:hi@v0-priors"
