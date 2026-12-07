"""P1-38: cancellation, heartbeats, stuck detection, transient retries."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.db.models import Run, RunEvent, Title
from app.main import app
from app.scrapers.base import NormalizedReview
from app.services import run_execution
from app.tasks.celery_app import is_transient_error

KEY = {"x-api-key": "dev-key"}
NOW = datetime.now(timezone.utc)


class _NoRedis:
    def xadd(self, *a, **k):
        pass


def _seed(factory, status="queued", stats=None, started_at=None):
    with factory() as db:
        title = Title(name="JobSem Film", original_language="en", year=2023)
        db.add(title)
        db.flush()
        run = Run(
            title_id=title.id,
            input_type="name",
            input_value="JobSem Film",
            status=status,
            seed=42,
            stats=stats,
            started_at=started_at,
        )
        db.add(run)
        db.commit()
        return run.id


def test_transient_error_classification():
    assert is_transient_error("OperationalError: connection refused")
    assert is_transient_error("Connection to redis failed")
    assert not is_transient_error("No reviews fetched from configured sources")
    assert not is_transient_error("")


def test_cancel_queued_run_via_api(factory, monkeypatch):
    from app.api.routes import runs as runs_module

    monkeypatch.setattr(runs_module, "SessionLocal", factory)
    run_id = _seed(factory, status="queued")
    client = TestClient(app, raise_server_exceptions=False)
    response = client.post(f"/api/v1/runs/{run_id}/cancel", headers=KEY)
    assert response.status_code == 202
    assert response.json()["status"] == "cancelled"
    with factory() as db:
        run = db.get(Run, run_id)
        assert run.status == "cancelled"
        assert run.stats["cancel_requested"] is True
    # Cancelling again is a conflict; unknown run is 404.
    assert client.post(f"/api/v1/runs/{run_id}/cancel", headers=KEY).status_code == 409
    assert client.post("/api/v1/runs/999999/cancel", headers=KEY).status_code == 404


def test_executor_honours_mid_run_cancellation(factory, monkeypatch):
    monkeypatch.setattr(run_execution, "SessionLocal", factory)
    monkeypatch.setattr(run_execution, "_redis_client", lambda: _NoRedis())
    monkeypatch.setattr("app.engine.signals.predict_fake_probability", lambda t: 0.1)
    monkeypatch.setattr("app.services.analysis_service.predict_fake_probability", lambda t: 0.1)

    class _CancellingSource:
        platform = "tmdb"

        async def fetch_reviews(self, query):
            # Simulate a user cancelling while fetch is in flight.
            with factory() as db:
                run = db.query(Run).order_by(Run.id.desc()).first()
                stats = dict(run.stats or {})
                stats["cancel_requested"] = True
                run.stats = stats
                db.commit()
            return [NormalizedReview(platform="tmdb", text="A review body with enough words to pass filters here.")]

    monkeypatch.setattr(run_execution, "_source_class", lambda key: _CancellingSource if key == "tmdb" else None)
    run_id = _seed(factory, status="queued")

    assert run_execution.execute_run(run_id) == "cancelled"
    with factory() as db:
        run = db.get(Run, run_id)
        assert run.status == "cancelled"
        events = (
            db.query(RunEvent).filter(RunEvent.run_id == run_id).order_by(RunEvent.seq).all()
        )
        assert events[-1].type == "run.cancelled"
        assert run.stats.get("heartbeat_at")  # heartbeat recorded before cancel


def test_stuck_detector_marks_silent_runs_failed(factory):
    stale_id = _seed(
        factory,
        status="running",
        stats={"heartbeat_at": (NOW - timedelta(minutes=90)).isoformat()},
        started_at=NOW - timedelta(minutes=120),
    )
    fresh_id = _seed(
        factory,
        status="running",
        stats={"heartbeat_at": NOW.isoformat()},
        started_at=NOW,
    )
    stuck = run_execution.detect_stuck_runs(timeout_minutes=30, session_factory=factory)
    assert stale_id in stuck
    assert fresh_id not in stuck
    with factory() as db:
        assert db.get(Run, stale_id).status == "failed"
        assert "stuck" in db.get(Run, stale_id).stats["error"]
        assert db.get(Run, fresh_id).status == "running"
