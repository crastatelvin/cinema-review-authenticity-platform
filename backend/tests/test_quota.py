"""P1-45: quota budgets degrade gracefully to rate_limited, run completes."""

import asyncio
from datetime import date

import pytest

from app.db.models import Run, RunStage, Title
from app.scrapers import api_sources
from app.scrapers.api_sources import TMDBSource
from app.scrapers.base import NormalizedReview
from app.services import quota as quota_module
from app.services import run_execution
from app.services.quota import QuotaExhausted, QuotaTracker, reset_tracker_for_tests


@pytest.fixture(autouse=True)
def _reset_quota_tracker():
    reset_tracker_for_tests(_MemoryStore())
    yield
    reset_tracker_for_tests(_MemoryStore())


class _MemoryStore:
    def __init__(self):
        self.values = {}

    def incr(self, key, amount):
        self.values[key] = self.values.get(key, 0) + amount
        return self.values[key]

    def get(self, key):
        return self.values.get(key)


def test_tracker_enforces_daily_budget():
    tracker = QuotaTracker(store=_MemoryStore(), budgets={"tmdb": 3})
    today = date(2026, 12, 7)
    assert tracker.try_acquire("tmdb", today=today)
    assert tracker.try_acquire("tmdb", today=today)
    assert tracker.try_acquire("tmdb", today=today)
    assert not tracker.try_acquire("tmdb", today=today)
    # Next day resets.
    assert tracker.try_acquire("tmdb", today=date(2026, 12, 8))
    # Unknown sources are unconstrained.
    assert tracker.try_acquire("unknown-source", today=today)


def test_tmdb_adapter_raises_quota_exhausted(monkeypatch):
    reset_tracker_for_tests(_MemoryStore())
    quota_module.get_tracker().budgets["tmdb"] = 0
    monkeypatch.setattr(api_sources.settings, "tmdb_api_key", "test-key")
    source = TMDBSource()
    with pytest.raises(QuotaExhausted):
        asyncio.run(source.fetch_reviews("Jawan"))


class _Good:
    platform = "reddit"

    async def fetch_reviews(self, query):
        return [NormalizedReview(platform="reddit", text="An ordinary review with enough words in it.", source_url="https://example.com/r")]


class _NoRedis:
    def xadd(self, *a, **k):
        pass


def test_executor_marks_rate_limited_and_completes(factory, monkeypatch):
    reset_tracker_for_tests(_MemoryStore())
    quota_module.get_tracker().budgets["tmdb"] = 0  # exhausted before the run
    monkeypatch.setattr(api_sources.settings, "tmdb_api_key", "test-key")
    monkeypatch.setattr(run_execution, "SessionLocal", factory)
    monkeypatch.setattr(run_execution, "_redis_client", lambda: _NoRedis())
    monkeypatch.setattr("app.engine.signals.predict_fake_probability", lambda t: 0.1)
    monkeypatch.setattr("app.services.analysis_service.predict_fake_probability", lambda t: 0.1)
    monkeypatch.setattr(
        run_execution,
        "_source_class",
        lambda key: {"tmdb": TMDBSource, "reddit": _Good}.get(key),
    )

    with factory() as db:
        title = Title(name="Quota Film", original_language="en", year=2023)
        db.add(title)
        db.commit()
        run = Run(title_id=title.id, input_type="name", input_value="Quota Film", status="queued", seed=42)
        db.add(run)
        db.commit()
        run_id = run.id

    assert run_execution.execute_run(run_id) == "completed"
    with factory() as db:
        stage = (
            db.query(RunStage)
            .filter(RunStage.run_id == run_id, RunStage.source_key == "tmdb")
            .one()
        )
        assert stage.status == "rate_limited"
        coverage = db.get(Run, run_id).stats["coverage"]
        assert coverage["status"] == "partial"
        assert coverage["failed"][0]["status"] == "rate_limited"
