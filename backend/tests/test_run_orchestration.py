"""P1-05: staged orchestration, per-stage rows, replayable events."""

import os

import psycopg
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.models import Run, RunEvent, RunStage, Title
from app.main import app
from app.scrapers.base import NormalizedReview
from app.services import analysis_service, run_execution

TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://postgres:postgres@localhost:5432/cineverity_test",
)
KEY = {"x-api-key": "dev-key"}


@pytest.fixture(scope="module")
def factory():
    from alembic import command
    from alembic.config import Config
    from pathlib import Path

    admin_url = TEST_DB_URL.rsplit("/", 1)[0] + "/postgres"
    db_name = TEST_DB_URL.rsplit("/", 1)[1]
    with psycopg.connect(admin_url.replace("postgresql+psycopg", "postgresql"), autocommit=True) as conn:
        conn.execute(f'DROP DATABASE IF EXISTS "{db_name}" WITH (FORCE)')
        conn.execute(f'CREATE DATABASE "{db_name}"')
    cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", TEST_DB_URL)
    command.upgrade(cfg, "head")
    engine = create_engine(TEST_DB_URL)
    yield sessionmaker(bind=engine)
    engine.dispose()


class _GoodSource:
    platform = "tmdb"

    async def fetch_reviews(self, query):
        return [NormalizedReview(platform="tmdb", text="Solid performances and a tight screenplay overall.")]


class _BrokenSource:
    platform = "reddit"

    async def fetch_reviews(self, query):
        raise RuntimeError("upstream 503")


class _FakeRedis:
    def __init__(self):
        self.calls = []

    def xadd(self, name, fields, maxlen=None, approximate=None):
        self.calls.append((name, fields))


@pytest.fixture
def seeded_run(factory, monkeypatch):
    fake_redis = _FakeRedis()
    monkeypatch.setattr(run_execution, "SessionLocal", factory)
    monkeypatch.setattr(run_execution, "_redis_client", lambda: fake_redis)
    monkeypatch.setattr(analysis_service, "predict_fake_probability", lambda text: 0.1)

    def fake_source_class(key):
        return {"tmdb": _GoodSource, "reddit": _BrokenSource}.get(key)

    monkeypatch.setattr(run_execution, "_source_class", fake_source_class)

    with factory() as db:
        title = Title(name="Jawan", original_language="hi", year=2023)
        db.add(title)
        db.flush()
        run = Run(title_id=title.id, input_type="name", input_value="Jawan", status="queued", seed=42)
        db.add(run)
        db.commit()
        run_id = run.id
    return run_id, fake_redis


def test_staged_execution_records_stages_and_events(factory, seeded_run):
    run_id, fake_redis = seeded_run
    assert run_execution.execute_run(run_id) == "completed"

    with factory() as db:
        run = db.get(Run, run_id)
        assert run.status == "completed"
        assert run.stats["reviews"] == 1

        stages = {
            (s.stage, s.source_key): s
            for s in db.query(RunStage).filter(RunStage.run_id == run_id).all()
        }
        for expected in ("resolve", "plan", "fetch", "normalize", "dedupe", "score", "aggregate", "explain", "persist"):
            assert stages[(expected, None)].status == "completed", expected
        assert stages[("cluster", None)].status == "skipped"  # P2-06
        assert stages[("calibrate", None)].status == "skipped"  # P1-15/P2-04
        assert stages[("fetch", "tmdb")].status == "completed"
        assert stages[("fetch", "reddit")].status == "failed"  # isolation: run still completed
        assert stages[("fetch", "youtube")].status == "skipped"  # adapter pending P1-10

        events = (
            db.query(RunEvent)
            .filter(RunEvent.run_id == run_id)
            .order_by(RunEvent.seq)
            .all()
        )
        assert [e.seq for e in events] == list(range(1, len(events) + 1))
        assert events[-1].type == "run.completed"

    assert fake_redis.calls, "expected Redis stream mirror writes"
    assert all(name == f"run:{run_id}:events" for name, _fields in fake_redis.calls)


def test_sse_replays_events_with_last_event_id(factory, seeded_run, monkeypatch):
    from app.api.routes import runs as runs_module

    run_id, _ = seeded_run
    assert run_execution.execute_run(run_id) == "completed"
    monkeypatch.setattr(runs_module, "SessionLocal", factory)

    client = TestClient(app, raise_server_exceptions=False)
    full = client.get(f"/api/v1/runs/{run_id}/events", headers=KEY)
    assert full.status_code == 200
    assert "run.completed" in full.text
    total = full.text.count("\nid:") + (1 if full.text.startswith("id:") else 0)

    resume_from = total - 1  # last-but-one seq: only the final event replays
    resumed = client.get(
        f"/api/v1/runs/{run_id}/events", headers={**KEY, "Last-Event-ID": str(resume_from)}
    )
    assert resumed.status_code == 200
    assert "run.completed" in resumed.text
    assert resumed.text.count("\nid:") + (1 if resumed.text.startswith("id:") else 0) == 1
