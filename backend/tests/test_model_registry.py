"""P2-12: registry lifecycle (register/approve/supersede/rollback) + run pinning."""

from fastapi.testclient import TestClient

from app.db.models import Run, Title
from app.main import app
from app.scrapers.base import NormalizedReview
from app.services import model_registry, run_execution

KEY = {"x-api-key": "dev-key"}


def test_registry_lifecycle_via_api(factory, monkeypatch):
    from app.api.routes import models as models_module

    monkeypatch.setattr(models_module, "SessionLocal", factory)
    client = TestClient(app, raise_server_exceptions=False)

    r1 = client.post("/api/v1/models", json={"name": "cineverity-deception", "task": "deception", "version": "v1", "artifact_uri": "s3://m/v1", "metrics": {"auc": 0.9}, "card_md": "# model card v1"}, headers=KEY)
    assert r1.status_code == 201 and r1.json()["status"] == "candidate"

    approved = client.post("/api/v1/models/cineverity-deception/deception/approve", json={"version": "v1", "approved_by": "lead"}, headers=KEY)
    assert approved.json()["status"] == "approved"

    client.post("/api/v1/models", json={"name": "cineverity-deception", "task": "deception", "version": "v2", "card_md": "# model card v2"}, headers=KEY)
    client.post("/api/v1/models/cineverity-deception/deception/approve", json={"version": "v2", "approved_by": "lead"}, headers=KEY)

    with factory() as db:
        active = model_registry.get_active_model(db, "cineverity-deception", "deception")
        assert active.version == "v2"
        v1 = db.query(model_registry.ModelVersion).filter_by(version="v1").one()
        assert v1.status == "superseded"

    # Rollback: re-approve v1.
    client.post("/api/v1/models/cineverity-deception/deception/approve", json={"version": "v1", "approved_by": "lead"}, headers=KEY)
    with factory() as db:
        assert model_registry.get_active_model(db, "cineverity-deception", "deception").version == "v1"

    missing = client.post("/api/v1/models/cineverity-deception/deception/approve", json={"version": "v9", "approved_by": "lead"}, headers=KEY)
    assert missing.status_code == 404


class _Stub:
    platform = "tmdb"

    async def fetch_reviews(self, query):
        return [NormalizedReview(platform="tmdb", text="An ordinary review body with enough words in it.", source_url="https://example.com/1")]


class _NoRedis:
    def xadd(self, *a, **k):
        pass


def test_run_pins_active_model_in_manifest(factory, monkeypatch):
    monkeypatch.setattr(run_execution, "SessionLocal", factory)
    monkeypatch.setattr(run_execution, "_redis_client", lambda: _NoRedis())
    monkeypatch.setattr(run_execution, "_source_class", lambda key: _Stub if key == "tmdb" else None)
    monkeypatch.setattr("app.engine.signals.predict_fake_probability", lambda t: 0.1)
    monkeypatch.setattr("app.services.analysis_service.predict_fake_probability", lambda t: 0.1)

    with factory() as db:
        row = model_registry.register_version(db, name="cineverity-deception", task="deception", version="v1", card_md="# model card")
        model_registry.approve_version(db, name="cineverity-deception", task="deception", version="v1", approved_by="lead")
        title = Title(name="Registry Film", original_language="en", year=2023)
        db.add(title)
        db.flush()
        run = Run(title_id=title.id, input_type="name", input_value="Registry Film", status="queued", seed=42)
        db.add(run)
        db.commit()
        run_id, model_id = run.id, row.id

    assert run_execution.execute_run(run_id) == "completed"
    with factory() as db:
        run = db.get(Run, run_id)
        assert run.model_version_id == model_id
        assert run.stats["model_versions"]["deception"] == "cineverity-deception@v1"
        assert run.stats["model_versions"]["weights"] == "w-priors-v1"
