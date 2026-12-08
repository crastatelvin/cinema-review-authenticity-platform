"""P3-13: plan limits enforced on run creation; usage export; checkout stub."""

from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.db.models import Run, UsageEvent
from app.main import app
from app.services import title_resolution

URL_QUERY = "https://en.wikipedia.org/wiki/Jawan_(2023_film)"


def _sign_in(factory, monkeypatch, email):
    from app.api.routes import auth as auth_module
    from app.api.routes import billing as billing_module
    from app.api.routes import orgs as orgs_module
    from app.api.routes import runs as runs_module

    for module in (auth_module, billing_module, orgs_module, runs_module):
        monkeypatch.setattr(module, "SessionLocal", factory)
    monkeypatch.setattr("app.db.session.SessionLocal", factory)
    monkeypatch.setattr(
        runs_module,
        "process_v2_run",
        SimpleNamespace(delay=lambda rid: None, apply_async=lambda args, queue=None: None),
    )
    monkeypatch.setattr(title_resolution.settings, "tmdb_api_key", "")
    client = TestClient(app, raise_server_exceptions=False)
    token = client.post("/api/v1/auth/magic-link", json={"email": email}).json()["dev_token"]
    assert client.post("/api/v1/auth/verify", json={"token": token}).status_code == 200
    return client


def test_free_plan_limit_enforced(factory, monkeypatch):
    client = _sign_in(factory, monkeypatch, "free@example.com")
    org_id = client.get("/api/v1/orgs").json()["orgs"][0]["org_id"]
    # Seed 10 runs today (free limit) directly.
    with factory() as db:
        for _ in range(10):
            db.add(Run(org_id=org_id, input_type="url", input_value=URL_QUERY, status="completed", seed=42))
            db.flush()
        db.commit()

    blocked = client.post("/api/v1/runs", json={"query": URL_QUERY})
    assert blocked.status_code == 429
    assert blocked.json()["code"] == "PLAN_LIMIT_EXCEEDED"

    # Upgrade via ops endpoint, then creation works again.
    upgraded = client.post("/api/v1/billing/plan", json={"org_id": org_id, "plan": "pro"})
    assert upgraded.status_code == 200 and upgraded.json()["plan"] == "pro"
    assert client.post("/api/v1/runs", json={"query": URL_QUERY}).status_code == 201


def test_usage_export_and_checkout_stub(factory, monkeypatch):
    client = _sign_in(factory, monkeypatch, "usage@example.com")
    org_id = client.get("/api/v1/orgs").json()["orgs"][0]["org_id"]
    with factory() as db:
        db.add(UsageEvent(org_id=org_id, event_type="api_request", units=1))
        db.commit()

    exported = client.get("/api/v1/usage/export.csv")
    assert exported.status_code == 200
    assert "api_request" in exported.text

    checkout = client.post("/api/v1/billing/checkout", json={"plan": "pro"})
    assert checkout.status_code == 501
    assert checkout.json()["code"] == "STRIPE_NOT_CONFIGURED"
