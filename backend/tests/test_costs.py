"""P4-10: per-run cost estimation, dashboard gating, outlier list."""

from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.core.config import settings
from app.db.models import Org, Run
from app.main import app
from app.services.cost import estimate_run_cost, run_cost_usd


def test_estimate_and_recorded_cost(monkeypatch):
    monkeypatch.setattr(settings, "run_cost_per_review_usd", 0.002)
    assert estimate_run_cost(1000) == 2.0
    assert estimate_run_cost(0) == 0.0
    run = SimpleNamespace(stats={"cost_usd": 3.5})
    assert run_cost_usd(run) == 3.5
    legacy = SimpleNamespace(stats={"reviews": 500})
    assert run_cost_usd(legacy) == 1.0
    assert run_cost_usd(SimpleNamespace(stats=None)) == 0.0


def test_cost_dashboard_requires_admin_and_flags_outliers(factory, monkeypatch):
    from app.api.routes import admin as admin_module
    from app.api.routes import auth as auth_module

    monkeypatch.setattr(auth_module, "SessionLocal", factory)
    monkeypatch.setattr(admin_module, "SessionLocal", factory)
    monkeypatch.setattr("app.db.session.SessionLocal", factory)
    monkeypatch.setattr(settings, "run_cost_per_review_usd", 0.01)
    monkeypatch.setattr(settings, "run_cost_alert_threshold_usd", 10.0)

    client = TestClient(app, raise_server_exceptions=False)
    token = client.post("/api/v1/auth/magic-link", json={"email": "cost@example.com"}).json()["dev_token"]
    assert client.post("/api/v1/auth/verify", json={"token": token}).status_code == 200

    with factory() as db:
        org_id = db.query(Org).first().id
        # 2000 reviews * $0.01 = $20 -> outlier over $10 threshold
        db.add(Run(org_id=org_id, input_type="name", input_value="Jawan", status="completed", seed=42, stats={"cost_usd": 20.0}))
        db.add(Run(org_id=org_id, input_type="name", input_value="Animal", status="completed", seed=42, stats={"cost_usd": 1.0}))
        db.commit()

    body = client.get("/api/v1/admin/costs").json()
    assert body["runs"] == 2
    assert body["total_cost_usd"] == 21.0
    assert body["outlier_count"] == 1
    assert body["outliers"][0]["cost_usd"] == 20.0

    anon = TestClient(app, raise_server_exceptions=False).get("/api/v1/admin/costs")
    assert anon.status_code == 401
