"""P2-19: replay writes new run_scores rows; originals never mutated."""

from fastapi.testclient import TestClient

from app.db.models import Review, Run, RunScore, Title
from app.main import app
from app.scrapers.base import NormalizedReview
from app.services import run_execution

KEY = {"x-api-key": "dev-key"}


class _Stub:
    platform = "tmdb"

    async def fetch_reviews(self, query):
        return [
            NormalizedReview(
                platform="tmdb",
                text=f"Replay verification review number {i} with enough words to store",
                source_url=f"https://example.com/{i}",
                author=f"user{i}",
            )
            for i in range(40)
        ]


class _NoRedis:
    def xadd(self, *a, **k):
        pass


def test_replay_appends_score_without_mutating(factory, monkeypatch):
    from app.api.routes import runs as runs_module

    monkeypatch.setattr(runs_module, "SessionLocal", factory)
    monkeypatch.setattr(run_execution, "SessionLocal", factory)
    monkeypatch.setattr(run_execution, "_redis_client", lambda: _NoRedis())
    monkeypatch.setattr(run_execution, "_source_class", lambda key: _Stub if key == "tmdb" else None)
    monkeypatch.setattr("app.engine.signals.predict_fake_probability", lambda t: 0.2)
    monkeypatch.setattr("app.services.analysis_service.predict_fake_probability", lambda t: 0.2)

    with factory() as db:
        title = Title(name="Replay Film", original_language="en", year=2023)
        db.add(title)
        db.flush()
        run = Run(title_id=title.id, input_type="name", input_value="Replay Film", status="queued", seed=42)
        db.add(run)
        db.commit()
        run_id = run.id

    assert run_execution.execute_run(run_id) == "completed"
    with factory() as db:
        original_scores = db.query(RunScore).filter(RunScore.run_id == run_id).all()
        assert len(original_scores) == 1 and original_scores[0].is_current is True
        original_risk = original_scores[0].risk_overall
        review_count_before = db.query(Review).filter(Review.run_id == run_id).count()

    client = TestClient(app, raise_server_exceptions=False)
    replayed = client.post(f"/api/v1/runs/{run_id}/replay", headers=KEY)
    assert replayed.status_code == 200
    body = replayed.json()
    assert body["replayed"] is True
    assert body["risk_overall"] == original_risk  # deterministic rescore

    with factory() as db:
        scores = (
            db.query(RunScore)
            .filter(RunScore.run_id == run_id)
            .order_by(RunScore.id)
            .all()
        )
        assert len(scores) == 2
        assert scores[0].is_current is False  # original preserved, superseded
        assert scores[0].risk_overall == original_risk  # untouched value
        assert scores[1].is_current is True
        assert db.query(Review).filter(Review.run_id == run_id).count() == review_count_before

    assert client.post("/api/v1/runs/999999/replay", headers=KEY).status_code == 404
