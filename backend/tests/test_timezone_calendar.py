"""P1-34: the three §8.1 timezone/release-calendar correctness tests."""

import re
from datetime import date, datetime, timezone
from pathlib import Path

from app.db.models import Run, Title, TitleRelease
from app.engine.temporal import temporal_analysis
from app.services.run_execution import _annotate_release_timing

MODELS = Path(__file__).resolve().parents[1] / "app" / "db" / "models.py"


def test_no_naive_datetime_columns_in_models():
    text = MODELS.read_text()
    naive = re.findall(r"mapped_column\(DateTime(?![\w(])", text)
    naive_paren = re.findall(r"DateTime\((?!timezone=True)", text)
    assert naive == []
    assert naive_paren == []


def test_ist_day_one_review_is_not_pre_release(factory):
    # §8.1 #1: 2023-12-01T02:00Z is 07:30 IST on release day — day-1,
    # not pre-release, for an IN theatrical release dated 2023-12-01.
    with factory() as db:
        title = Title(name="TZ Film", original_language="hi", year=2023)
        db.add(title)
        db.flush()
        db.add(TitleRelease(title_id=title.id, region="IN", language="hi", kind="theatrical", release_date=date(2023, 12, 1), confidence=1.0, source="tmdb"))
        run = Run(title_id=title.id, input_type="name", input_value="TZ Film", status="queued", seed=42)
        db.add(run)
        db.commit()
        rows = [
            {
                "posted_at": datetime(2023, 12, 1, 2, 0, tzinfo=timezone.utc),
                "timestamp_precision": "exact",
            }
        ]
        _annotate_release_timing(db, run, rows)
    assert rows[0]["release_relative_hours"] == 2.0
    assert rows[0]["release_relative_hours"] >= 0


def test_overseas_first_release_prevents_false_pre_release(factory):
    # §8.1 #3: AE releases a day before IN; a review after the AE
    # release but before IN is legitimate, not pre-release fraud.
    with factory() as db:
        title = Title(name="TZ Film 2", original_language="hi", year=2023)
        db.add(title)
        db.flush()
        db.add(TitleRelease(title_id=title.id, region="AE", language="hi", kind="theatrical", release_date=date(2023, 11, 30), confidence=1.0, source="tmdb"))
        db.add(TitleRelease(title_id=title.id, region="IN", language="hi", kind="theatrical", release_date=date(2023, 12, 1), confidence=1.0, source="tmdb"))
        run = Run(title_id=title.id, input_type="name", input_value="TZ Film 2", status="queued", seed=42)
        db.add(run)
        db.commit()
        rows = [
            {
                "posted_at": datetime(2023, 11, 30, 12, 0, tzinfo=timezone.utc),
                "timestamp_precision": "exact",
            }
        ]
        _annotate_release_timing(db, run, rows)
    assert rows[0]["release_relative_hours"] == 12.0
    assert rows[0]["release_relative_hours"] >= 0
    assert rows[0]["release_basis"].startswith("release:AE:")


def test_burst_z_is_timezone_invariant():
    # §8.1 #2: same instants analyzed in different timezones must give
    # the same burst z (bins are UTC); only hour-of-day entropy moves.
    base = datetime(2023, 12, 1, tzinfo=timezone.utc)
    rows = []
    for h in range(48):
        rows.append({"posted_at": base.replace(hour=h % 24) + _td(days=h // 24), "timestamp_precision": "exact", "release_relative_hours": float(h)})
    rows += [
        {"posted_at": base.replace(hour=2) , "timestamp_precision": "exact", "release_relative_hours": 2.0}
        for _ in range(50)
    ]
    kolkata = temporal_analysis(rows, analysis_timezone="Asia/Kolkata")
    new_york = temporal_analysis(rows, analysis_timezone="America/New_York")
    assert kolkata["burst"]["z"] == new_york["burst"]["z"]


def _td(days=0):
    from datetime import timedelta

    return timedelta(days=days)
