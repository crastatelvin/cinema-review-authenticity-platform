"""P1-17: temporal metrics detect a synthetic release-window burst."""

from datetime import datetime, timedelta, timezone

from app.engine.temporal import temporal_analysis

RELEASE = datetime(2023, 12, 1, 0, 0, tzinfo=timezone.utc)


def _row(posted_at, rel_hours=None, precision="exact"):
    return {
        "posted_at": posted_at,
        "timestamp_precision": precision,
        "release_relative_hours": rel_hours,
    }


def _burst_fixture():
    rows = []
    # Baseline: 1 review/hour for 48 hours after release.
    for h in range(48):
        ts = RELEASE + timedelta(hours=h, minutes=30)
        rows.append(_row(ts, rel_hours=h + 0.5))
    # Burst: 200 reviews inside the release+2h hour (offsets 0..199s).
    for i in range(200):
        ts = RELEASE + timedelta(hours=2, seconds=i)
        rows.append(_row(ts, rel_hours=2 + i / 3600))
    # Pre-release: 15 reviews before release.
    for i in range(15):
        ts = RELEASE - timedelta(hours=1 + i)
        rows.append(_row(ts, rel_hours=-(1 + i)))
    return rows


def test_detects_synthetic_burst():
    result = temporal_analysis(_burst_fixture())
    assert result["available"] is True
    assert result["burst"]["peak_count"] >= 200
    assert result["burst"]["z"] > 10  # overwhelmingly non-uniform
    assert result["histogram"]["release_1_6h"] >= 200
    assert result["histogram"]["pre_release_24h"] == 15
    assert result["pre_release_share"] is not None
    assert result["pre_release_share"] > 0.05


def test_uniform_baseline_has_low_z():
    rows = [_row(RELEASE + timedelta(hours=h, minutes=15), rel_hours=float(h)) for h in range(48)]
    result = temporal_analysis(rows)
    assert result["burst"]["z"] is not None
    assert result["burst"]["z"] < 2.0


def test_approximate_timestamps_excluded_from_burst():
    rows = _burst_fixture()
    rows += [_row(RELEASE + timedelta(hours=3), precision="approximate") for _ in range(50)]
    result = temporal_analysis(rows)
    assert result["n_approximate_excluded"] == 50
    assert result["burst"]["peak_count"] >= 200  # unchanged by approximate rows


def test_insufficient_timestamps_unavailable():
    rows = [_row(RELEASE + timedelta(hours=h)) for h in range(5)]
    result = temporal_analysis(rows)
    assert result["available"] is False
    assert result["burst"]["z"] is None


def test_hour_entropy_low_for_agency_hours():
    # All reviews inside 10:00-18:00 IST -> low entropy.
    ist_rows = []
    for day in range(10):
        for hour_ist in range(10, 18):
            ts = datetime(2023, 12, 1 + day, hour_ist, 0, tzinfo=timezone.utc)
            ist_rows.append(_row(ts))
    result = temporal_analysis(ist_rows)
    assert result["hour_entropy"] is not None
    assert result["hour_entropy"] < 3.1  # max for 8 evenly used hours is 3.0 in IST buckets
