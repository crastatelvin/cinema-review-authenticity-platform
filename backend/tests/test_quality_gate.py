"""P1-40: quality gate quarantines/degrades with counted reasons."""

from datetime import datetime, timedelta, timezone

import pytest

from app.db.models import Run, Title
from app.engine.quality import validate_row
from app.scrapers.base import NormalizedReview
from app.services import run_execution

NOW = datetime(2023, 12, 8, 12, 0, tzinfo=timezone.utc)


def _row(**overrides):
    row = {
        "platform": "tmdb",
        "text": "A perfectly ordinary review body with enough words in it.",
        "source_url": "https://example.com/r/1",
        "rating": 8.0,
        "rating_scale": "10",
        "language": "en",
        "script": "latin",
        "posted_at": NOW - timedelta(days=1),
        "timestamp_precision": "exact",
    }
    row.update(overrides)
    return row


def test_ok_row_passes():
    assert validate_row(_row(), now=NOW) == {"status": "ok", "reasons": []}


def test_missing_fields_quarantined():
    assert validate_row(_row(text="  "), now=NOW)["reasons"] == ["missing_field"]
    assert validate_row(_row(source_url=None), now=NOW)["status"] == "quarantined"
    assert validate_row(_row(platform=""), now=NOW)["status"] == "quarantined"


def test_length_and_encoding_quarantined():
    assert validate_row(_row(text="ab"), now=NOW)["reasons"] == ["length"]
    assert validate_row(_row(text="x" * 20001), now=NOW)["reasons"] == ["length"]
    garbled = "fine text " + "\ufffd" * 50 + " more fine text here ok"
    assert validate_row(_row(text=garbled), now=NOW)["reasons"] == ["encoding"]


def test_out_of_range_rating_nulled_not_quarantined():
    row = _row(rating=42.0)
    outcome = validate_row(row, now=NOW)
    assert outcome["status"] == "degraded"
    assert outcome["reasons"] == ["rating_out_of_range"]
    assert row["rating"] is None


def test_future_timestamp_nulled():
    row = _row(posted_at=NOW + timedelta(days=30))
    outcome = validate_row(row, now=NOW)
    assert "timestamp_invalid" in outcome["reasons"]
    assert row["posted_at"] is None


def test_pii_redacted_in_place():
    row = _row(text="Contact me at fan@example.com or 9876543210 about this film https://spam.example/x")
    outcome = validate_row(row, now=NOW)
    assert "pii_redacted" in outcome["reasons"]
    assert "fan@example.com" not in row["text"]
    assert "9876543210" not in row["text"]
    assert "[redacted" in row["text"]


def test_script_mismatch_and_unknown_language():
    row = _row(language="ta", script="latin")
    outcome = validate_row(row, now=NOW)
    assert "script_mismatch" in outcome["reasons"]
    row = _row(language="klingon")
    outcome = validate_row(row, now=NOW)
    assert row["language"] == "unknown"
    assert "unknown_language" in outcome["reasons"]


class _MixedSource:
    platform = "tmdb"

    async def fetch_reviews(self, query):
        return [
            NormalizedReview(platform="tmdb", text="A good review that should survive the gate entirely intact ok", source_url="https://example.com/good"),
            NormalizedReview(platform="tmdb", text="", source_url="https://example.com/empty"),
            NormalizedReview(platform="tmdb", text="Reach me at leakage@example.com for tickets and offers galore here", rating=99.0, source_url="https://example.com/pii"),
        ]


class _NoRedis:
    def xadd(self, *a, **k):
        pass


def test_executor_quarantines_and_counts(factory, monkeypatch):
    monkeypatch.setattr(run_execution, "SessionLocal", factory)
    monkeypatch.setattr(run_execution, "_redis_client", lambda: _NoRedis())
    monkeypatch.setattr(run_execution, "_source_class", lambda key: _MixedSource if key == "tmdb" else None)
    monkeypatch.setattr("app.engine.signals.predict_fake_probability", lambda t: 0.1)
    monkeypatch.setattr("app.services.analysis_service.predict_fake_probability", lambda t: 0.1)

    with factory() as db:
        title = Title(name="Quality Film", original_language="en", year=2023)
        db.add(title)
        db.flush()
        run = Run(title_id=title.id, input_type="name", input_value="Quality Film", status="queued", seed=42)
        db.add(run)
        db.commit()
        run_id = run.id

    assert run_execution.execute_run(run_id) == "completed"
    with factory() as db:
        stats = db.get(Run, run_id).stats
    assert stats["reviews"] == 2  # empty-text row quarantined
    assert stats["quality"]["quarantined"] == {"missing_field": 1}
    assert stats["quality"]["degraded"].get("pii_redacted") == 1
    assert stats["quality"]["degraded"].get("rating_out_of_range") == 1
