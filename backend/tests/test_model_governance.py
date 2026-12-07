"""P2-18: governance — approval requires approver + model card; unapproved never runs."""

import pytest
from fastapi.testclient import TestClient

from app.db.models import Review, ReviewSignal, Run, Title
from app.main import app
from app.scrapers.base import NormalizedReview
from app.services import model_registry, run_execution

KEY = {"x-api-key": "dev-key"}


def test_approve_requires_approver_and_card(factory):
    with factory() as db:
        model_registry.register_version(db, name="gov-model", task="deception", version="v1", card_md="# card")
        with pytest.raises(ValueError, match="approver"):
            model_registry.approve_version(db, name="gov-model", task="deception", version="v1", approved_by="  ")
        model_registry.register_version(db, name="gov-model", task="deception", version="v2")  # no card
        with pytest.raises(ValueError, match="model card"):
            model_registry.approve_version(db, name="gov-model", task="deception", version="v2", approved_by="lead")


def test_approve_api_rejects_missing_card(factory, monkeypatch):
    from app.api.routes import models as models_module

    monkeypatch.setattr(models_module, "SessionLocal", factory)
    client = TestClient(app, raise_server_exceptions=False)
    client.post("/api/v1/models", json={"name": "gov-api", "task": "deception", "version": "v1"}, headers=KEY)
    response = client.post(
        "/api/v1/models/gov-api/deception/approve",
        json={"version": "v1", "approved_by": "lead"},
        headers=KEY,
    )
    assert response.status_code == 422
    assert response.json()["code"] == "APPROVAL_REJECTED"


class _Stub:
    platform = "tmdb"

    async def fetch_reviews(self, query):
        return [NormalizedReview(platform="tmdb", text="An ordinary review body with enough words in it.", source_url="https://example.com/1")]


class _NoRedis:
    def xadd(self, *a, **k):
        pass


def test_unapproved_candidate_is_never_used(factory, monkeypatch):
    monkeypatch.setattr(run_execution, "SessionLocal", factory)
    monkeypatch.setattr(run_execution, "_redis_client", lambda: _NoRedis())
    monkeypatch.setattr(run_execution, "_source_class", lambda key: _Stub if key == "tmdb" else None)
    monkeypatch.setattr("app.engine.signals.predict_fake_probability", lambda t: 0.42)

    with factory() as db:
        # Registered but deliberately NOT approved.
        model_registry.register_version(
            db, name="cineverity-deception", task="deception", version="v9",
            artifact_uri="/nonexistent/model.joblib", card_md="# card",
        )
        title = Title(name="Gov Film", original_language="en", year=2023)
        db.add(title)
        db.flush()
        run = Run(title_id=title.id, input_type="name", input_value="Gov Film", status="queued", seed=42)
        db.add(run)
        db.commit()
        run_id = run.id

    assert run_execution.execute_run(run_id) == "completed"
    with factory() as db:
        run = db.get(Run, run_id)
        assert run.model_version_id is None
        assert run.stats["model_versions"]["deception"].startswith("interim-v1")
        review = db.query(Review).filter(Review.run_id == run_id).one()
        s1 = (
            db.query(ReviewSignal)
            .filter(ReviewSignal.review_id == review.id, ReviewSignal.signal == "S1")
            .one()
        )
        assert s1.evidence["model"] == "martin-ha/toxic-comment-model (interim)"
        assert s1.value == 0.42
