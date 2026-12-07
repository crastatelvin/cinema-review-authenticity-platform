"""P1-06: coverage model — blocked sources show failed, run still completes."""

import os
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.models import Run, Title
from app.main import app
from app.scrapers.base import NormalizedReview
from app.services import analysis_service, run_execution

TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://postgres:postgres@localhost:5432/cineverity_test",
)
KEY = {"x-api-key": "dev-key"}




def _seed(factory, language: str) -> int:
    with factory() as db:
        title = Title(name="Coverage Film", original_language=language, year=2023)
        db.add(title)
        db.flush()
        run = Run(title_id=title.id, input_type="name", input_value="Coverage Film", status="queued", seed=42)
        db.add(run)
        db.commit()
        return run.id


class _Good:
    platform = "tmdb"

    async def fetch_reviews(self, query):
        return [NormalizedReview(platform=self.platform, text="An ordinary review with enough words in it.", source_url="https://example.com/stub")]


class _Broken:
    platform = "reddit"

    async def fetch_reviews(self, query):
        raise RuntimeError("blocked by upstream")


@pytest.fixture
def wired(factory, monkeypatch):
    monkeypatch.setattr(run_execution, "SessionLocal", factory)
    monkeypatch.setattr(analysis_service, "predict_fake_probability", lambda text: 0.1)

    class _NoRedis:
        def xadd(self, *args, **kwargs):
            pass

    monkeypatch.setattr(run_execution, "_redis_client", lambda: _NoRedis())
    return factory


def _coverage_of(factory, run_id):
    with factory() as db:
        return db.get(Run, run_id).stats["coverage"]


def test_partial_coverage_when_source_blocked(wired, monkeypatch):
    monkeypatch.setattr(
        run_execution, "_source_class", lambda key: {"tmdb": _Good, "reddit": _Broken}.get(key)
    )
    run_id = _seed(wired, "hi")  # Indian title: planner adds disabled partner/corpus sources
    assert run_execution.execute_run(run_id) == "completed"  # blocked source does not fail the run
    coverage = _coverage_of(wired, run_id)
    assert coverage["status"] == "partial"
    assert coverage["reviews"] == 1
    assert [f["platform"] for f in coverage["failed"]] == ["reddit"]
    skipped_keys = {s["key"] for s in coverage["skipped"]}
    assert {"bookmyshow", "imdb", "youtube"} <= skipped_keys
    assert coverage["coverage_ratio"] < 1.0


def test_ok_coverage_when_everything_succeeds(wired, monkeypatch):
    monkeypatch.setattr(run_execution, "_source_class", lambda key: _Good)
    run_id = _seed(wired, "en")  # English title: API sources only, all stubbed good
    assert run_execution.execute_run(run_id) == "completed"
    coverage = _coverage_of(wired, run_id)
    assert coverage["status"] == "ok"
    assert coverage["coverage_ratio"] == 1.0
    assert coverage["failed"] == [] and coverage["skipped"] == []


def test_failed_coverage_when_no_reviews(wired, monkeypatch):
    monkeypatch.setattr(run_execution, "_source_class", lambda key: _Broken)
    run_id = _seed(wired, "en")
    assert run_execution.execute_run(run_id) == "failed"
    coverage = _coverage_of(wired, run_id)
    assert coverage["status"] == "failed"
    assert coverage["reviews"] == 0


def test_blocked_source_gets_blocked_status(wired, monkeypatch):
    import httpx

    from app.db.models import RunStage

    class _Forbidden:
        platform = "reddit"

        async def fetch_reviews(self, query):
            request = httpx.Request("GET", "https://www.reddit.com/")
            response = httpx.Response(403, request=request)
            raise httpx.HTTPStatusError("403 Forbidden", request=request, response=response)

    monkeypatch.setattr(
        run_execution, "_source_class", lambda key: {"tmdb": _Good, "reddit": _Forbidden}.get(key)
    )
    run_id = _seed(wired, "hi")
    assert run_execution.execute_run(run_id) == "completed"
    coverage = _coverage_of(wired, run_id)
    failed = {f["platform"]: f for f in coverage["failed"]}
    assert failed["reddit"]["status"] == "blocked"
    # Partner/corpus sources surface as not_authorized in skipped.
    skipped = {s["key"]: s for s in coverage["skipped"]}
    assert skipped["bookmyshow"]["status"] == "not_authorized"
    with wired() as db:
        stage = (
            db.query(RunStage)
            .filter(RunStage.run_id == run_id, RunStage.source_key == "reddit")
            .one()
        )
        assert stage.status == "blocked"


def test_coverage_exposed_on_get_run(wired, monkeypatch):
    from app.api.routes import runs as runs_module

    monkeypatch.setattr(
        run_execution, "_source_class", lambda key: {"tmdb": _Good, "reddit": _Broken}.get(key)
    )
    monkeypatch.setattr(runs_module, "SessionLocal", wired)
    run_id = _seed(wired, "hi")
    assert run_execution.execute_run(run_id) == "completed"
    response = TestClient(app, raise_server_exceptions=False).get(f"/api/v1/runs/{run_id}", headers=KEY)
    assert response.status_code == 200
    assert response.json()["coverage"]["status"] == "partial"
