"""Temporal coordination metrics (P1-17, plan §9 S4).

Platform-level statistics over review timestamps:
- pre-release share (reviews before the release instant)
- burst z-score of 1-hour bins vs their mean (cohort baseline curve
  replaces the uniform expectation in P1-36)
- release-relative histogram with fixed buckets
- hour-of-day entropy in analysis timezone (default Asia/Kolkata)
- inter-arrival gap coefficient of variation (regular spacing is
  automation-like)

Approximate timestamps ("2 days ago") are excluded from burst math
and counted separately — buckets are not instants (plan §8.1).
"""

from __future__ import annotations

import math
from collections import Counter
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

MIN_TIMESTAMPS_FOR_BURST = 10

HISTOGRAM_BUCKETS: tuple[tuple[str, float, float], ...] = (
    ("before_release_24h_plus", float("-inf"), -24),
    ("pre_release_24h", -24, 0),
    ("release_hour_0_1h", 0, 1),
    ("release_1_6h", 1, 6),
    ("release_6_24h", 6, 24),
    ("day_1_3", 24, 72),
    ("day_3_7", 72, 168),
    ("after_7d", 168, float("inf")),
)


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _hour_entropy(timestamps: list[datetime], tz_name: str) -> float | None:
    if not timestamps:
        return None
    tz = ZoneInfo(tz_name)
    counts = Counter(ts.astimezone(tz).hour for ts in timestamps)
    total = len(timestamps)
    entropy = 0.0
    for count in counts.values():
        p = count / total
        entropy -= p * math.log2(p)
    return round(entropy, 4)


def temporal_analysis(
    rows: list[dict],
    analysis_timezone: str = "Asia/Kolkata",
    expected_per_hour: float | None = None,
    baseline_source: str | None = None,
) -> dict:
    """Compute S4 platform metrics from normalized review rows."""
    timed = [r for r in rows if r.get("posted_at") is not None]
    precise = [
        _aware(r["posted_at"])
        for r in timed
        if r.get("timestamp_precision") in {"exact", "day", None}
    ]
    approximate_excluded = len(timed) - len(precise)
    rel_hours = [r["release_relative_hours"] for r in rows if r.get("release_relative_hours") is not None]

    histogram = {label: 0 for label, _lo, _hi in HISTOGRAM_BUCKETS}
    for rel in rel_hours:
        for label, lo, hi in HISTOGRAM_BUCKETS:
            if lo <= rel < hi:
                histogram[label] += 1
                break

    pre_release_share = (
        round(sum(1 for rel in rel_hours if rel < 0) / len(rel_hours), 4) if rel_hours else None
    )

    burst = {"z": None, "peak_count": None, "mean_per_hour": None, "peak_hour_start": None}
    gap_cv = None
    if len(precise) >= MIN_TIMESTAMPS_FOR_BURST:
        precise_sorted = sorted(precise)
        hours = [int(ts.timestamp() // 3600) for ts in precise_sorted]
        counts = Counter(hours)
        all_hours = range(hours[0], hours[-1] + 1)
        per_hour = [counts.get(h, 0) for h in all_hours]
        mean_per_hour = sum(per_hour) / len(per_hour) if per_hour else 0.0
        peak = max(per_hour) if per_hour else 0
        peak_hour = hours[0] + per_hour.index(peak) if per_hour else hours[0]
        # With a cohort baseline (P1-36) the expected rate replaces the
        # within-run mean — otherwise a uniformly-boosted run would
        # normalize its own manipulation away.
        expected = expected_per_hour if expected_per_hour else mean_per_hour
        z = (peak - expected) / math.sqrt(expected) if expected > 0 else 0.0
        burst = {
            "z": round(z, 3),
            "peak_count": peak,
            "mean_per_hour": round(mean_per_hour, 3),
            "expected_per_hour": round(expected, 3),
            "baseline_source": baseline_source if expected_per_hour else "within-run mean",
            "peak_hour_start": datetime.fromtimestamp(peak_hour * 3600, tz=timezone.utc).isoformat(),
        }
        gaps = [
            (precise_sorted[i] - precise_sorted[i - 1]).total_seconds()
            for i in range(1, len(precise_sorted))
        ]
        if len(gaps) >= 2:
            mean_gap = sum(gaps) / len(gaps)
            if mean_gap > 0:
                variance = sum((g - mean_gap) ** 2 for g in gaps) / len(gaps)
                gap_cv = round(math.sqrt(variance) / mean_gap, 4)

    return {
        "available": len(precise) >= MIN_TIMESTAMPS_FOR_BURST,
        "n_timestamps": len(precise),
        "n_approximate_excluded": approximate_excluded,
        "pre_release_share": pre_release_share,
        "burst": burst,
        "histogram": histogram,
        "hour_entropy": _hour_entropy(precise, analysis_timezone),
        "gap_cv": gap_cv,
    }
