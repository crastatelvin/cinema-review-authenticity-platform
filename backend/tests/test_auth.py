"""P3-01: magic-link sessions end-to-end; legacy key compatibility."""

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.db.models import MagicLink
from app.main import app


def _client(factory, monkeypatch):
    from app.api.routes import auth as auth_module

    monkeypatch.setattr(auth_module, "SessionLocal", factory)
    monkeypatch.setattr("app.db.session.SessionLocal", factory)
    return TestClient(app, raise_server_exceptions=False)


def test_magic_link_full_flow(factory, monkeypatch):
    client = _client(factory, monkeypatch)
    sent = client.post("/api/v1/auth/magic-link", json={"email": "Fan@Example.com"})
    assert sent.status_code == 202
    token = sent.json()["dev_token"]  # development mode only

    assert client.get("/api/v1/auth/me").status_code == 401

    verified = client.post("/api/v1/auth/verify", json={"token": token})
    assert verified.status_code == 200
    assert verified.json()["email"] == "fan@example.com"
    assert "session=" in verified.headers.get("set-cookie", "")

    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200 and me.json()["email"] == "fan@example.com"

    # Token is single-use.
    assert client.post("/api/v1/auth/verify", json={"token": token}).status_code == 401

    # Logout revokes the session.
    assert client.post("/api/v1/auth/logout").status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401


def test_expired_magic_link_rejected(factory, monkeypatch):
    client = _client(factory, monkeypatch)
    token = client.post("/api/v1/auth/magic-link", json={"email": "old@example.com"}).json()["dev_token"]
    with factory() as db:
        row = db.query(MagicLink).filter(MagicLink.email == "old@example.com").one()
        row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.commit()
    assert client.post("/api/v1/auth/verify", json={"token": token}).status_code == 401


def test_legacy_api_key_still_accepted(factory, monkeypatch):
    from app.api.routes import runs as runs_module

    monkeypatch.setattr(runs_module, "SessionLocal", factory)
    _client(factory, monkeypatch)
    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/api/v1/runs/999999", headers={"x-api-key": "dev-key"})
    assert response.status_code == 404  # passed auth, run missing
    assert client.get("/api/v1/runs/999999").status_code == 401  # no credentials


def test_oidc_not_configured_is_explicit_501(factory, monkeypatch):
    client = _client(factory, monkeypatch)
    response = client.get("/api/v1/auth/oidc/login")
    assert response.status_code == 501
    assert response.json()["code"] == "OIDC_NOT_CONFIGURED"
