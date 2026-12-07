"""P3-03: scoped keys, quota 429, revocation, usage metering."""

from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.db.models import ApiKey, UsageEvent
from app.main import app
from app.services import title_resolution

URL_QUERY = "https://en.wikipedia.org/wiki/Jawan_(2023_film)"


def _sign_in(factory, monkeypatch, email):
    from app.api.routes import auth as auth_module

    monkeypatch.setattr(auth_module, "SessionLocal", factory)
    monkeypatch.setattr("app.db.session.SessionLocal", factory)
    client = TestClient(app, raise_server_exceptions=False)
    token = client.post("/api/v1/auth/magic-link", json={"email": email}).json()["dev_token"]
    assert client.post("/api/v1/auth/verify", json={"token": token}).status_code == 200
    return client


def _wire(factory, monkeypatch):
    from app.api.routes import api_keys as keys_module
    from app.api.routes import runs as runs_module

    monkeypatch.setattr(keys_module, "SessionLocal", factory)
    monkeypatch.setattr(runs_module, "SessionLocal", factory)
    monkeypatch.setattr(
        runs_module,
        "process_v2_run",
        SimpleNamespace(delay=lambda rid: None, apply_async=lambda args, queue=None: None),
    )
    monkeypatch.setattr(title_resolution.settings, "tmdb_api_key", "")


def test_scoped_key_flow_and_quota(factory, monkeypatch):
    _wire(factory, monkeypatch)
    owner = _sign_in(factory, monkeypatch, "keys@example.com")

    created = owner.post(
        "/api/v1/api-keys",
        json={"name": "ci", "scopes": ["runs:create", "runs:read"], "quota_daily": 2},
    )
    assert created.status_code == 201
    raw_key = created.json()["key"]
    assert raw_key.startswith("cv_live_")
    assert "key_hash" not in created.json()

    key_client = TestClient(app, raise_server_exceptions=False)
    headers = {"x-api-key": raw_key}
    run_resp = key_client.post("/api/v1/runs", json={"query": URL_QUERY}, headers=headers)
    assert run_resp.status_code == 201
    run_id = run_resp.json()["run_id"]

    got = key_client.get(f"/api/v1/runs/{run_id}", headers=headers)
    assert got.status_code == 200  # quota unit 2

    exhausted = key_client.get(f"/api/v1/runs/{run_id}", headers=headers)
    assert exhausted.status_code == 429
    assert exhausted.json()["code"] == "QUOTA_EXCEEDED"
    assert exhausted.headers.get("retry-after") is not None

    with factory() as db:
        events = db.query(UsageEvent).filter(UsageEvent.event_type == "api_request").all()
        assert len(events) == 2  # only successful, metered requests counted

    # Revoke, then the key is dead even under quota.
    key_id = created.json()["id"]
    assert owner.post(f"/api/v1/api-keys/{key_id}/revoke").status_code == 200
    assert key_client.get(f"/api/v1/runs/{run_id}", headers=headers).status_code == 401


def test_scope_enforcement(factory, monkeypatch):
    _wire(factory, monkeypatch)
    owner = _sign_in(factory, monkeypatch, "scopes@example.com")
    created = owner.post(
        "/api/v1/api-keys",
        json={"name": "reader", "scopes": ["runs:read"], "quota_daily": 100},
    )
    raw_key = created.json()["key"]
    key_client = TestClient(app, raise_server_exceptions=False)
    headers = {"x-api-key": raw_key}
    denied = key_client.post("/api/v1/runs", json={"query": URL_QUERY}, headers=headers)
    assert denied.status_code == 403
    assert denied.json()["code"] == "INSUFFICIENT_SCOPE"
    # Read-only key still reads (404 for missing run proves auth passed).
    assert key_client.get("/api/v1/runs/999999", headers=headers).status_code == 404


def test_list_keys_hides_secrets(factory, monkeypatch):
    _wire(factory, monkeypatch)
    owner = _sign_in(factory, monkeypatch, "list@example.com")
    owner.post("/api/v1/api-keys", json={"name": "k1", "scopes": ["runs:read"]})
    listing = owner.get("/api/v1/api-keys").json()["keys"]
    assert len(listing) == 1
    assert "key" not in listing[0] and "key_hash" not in listing[0]
    assert listing[0]["key_prefix"].startswith("cv_live_")
