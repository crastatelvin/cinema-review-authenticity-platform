"""P3-11: audit log records sensitive actions; admin endpoint is org-scoped."""

from fastapi.testclient import TestClient

from app.db.models import AuditLog
from app.main import app


def _sign_in(factory, monkeypatch, email):
    from app.api.routes import admin as admin_module
    from app.api.routes import api_keys as keys_module
    from app.api.routes import auth as auth_module
    from app.api.routes import orgs as orgs_module

    for module in (auth_module, keys_module, orgs_module, admin_module):
        monkeypatch.setattr(module, "SessionLocal", factory)
    monkeypatch.setattr("app.db.session.SessionLocal", factory)
    client = TestClient(app, raise_server_exceptions=False)
    token = client.post("/api/v1/auth/magic-link", json={"email": email}).json()["dev_token"]
    assert client.post("/api/v1/auth/verify", json={"token": token}).status_code == 200
    return client


def test_audit_records_key_lifecycle(factory, monkeypatch):
    owner = _sign_in(factory, monkeypatch, "audit@example.com")
    created = owner.post(
        "/api/v1/api-keys",
        json={"name": "audit-key", "scopes": ["runs:read"], "quota_daily": 10},
    )
    assert created.status_code == 201
    key_id = created.json()["id"]
    assert owner.post(f"/api/v1/api-keys/{key_id}/revoke").status_code == 200

    events = owner.get("/api/v1/admin/audit").json()["events"]
    actions = {e["action"] for e in events}
    assert {"api_key.created", "api_key.revoked"} <= actions
    created_event = next(e for e in events if e["action"] == "api_key.created")
    assert created_event["target_id"] == str(key_id)
    assert created_event["metadata"]["name"] == "audit-key"

    with factory() as db:
        assert db.query(AuditLog).count() >= 2


def test_audit_requires_admin(factory, monkeypatch):
    owner = _sign_in(factory, monkeypatch, "boss2@example.com")
    org_id = owner.get("/api/v1/orgs").json()["orgs"][0]["org_id"]
    owner.post(f"/api/v1/orgs/{org_id}/members", json={"email": "member2@example.com", "role": "member"})
    member = _sign_in(factory, monkeypatch, "member2@example.com")
    denied = member.get("/api/v1/admin/audit")
    assert denied.status_code == 403
    # Owner (admin+) can read.
    assert owner.get("/api/v1/admin/audit").status_code == 200
