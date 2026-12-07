"""P3-02: orgs, memberships, RBAC, run org stamping/visibility."""

from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.db.models import Run
from app.main import app

KEY = {"x-api-key": "dev-key"}


def _sign_in(factory, monkeypatch, email):
    from app.api.routes import auth as auth_module
    from app.api.routes import orgs as orgs_module

    monkeypatch.setattr(auth_module, "SessionLocal", factory)
    monkeypatch.setattr(orgs_module, "SessionLocal", factory)
    monkeypatch.setattr("app.db.session.SessionLocal", factory)
    client = TestClient(app, raise_server_exceptions=False)
    token = client.post("/api/v1/auth/magic-link", json={"email": email}).json()["dev_token"]
    assert client.post("/api/v1/auth/verify", json={"token": token}).status_code == 200
    return client


def test_personal_org_auto_created(factory, monkeypatch):
    client = _sign_in(factory, monkeypatch, "owner@example.com")
    orgs = client.get("/api/v1/orgs").json()["orgs"]
    assert len(orgs) == 1
    assert orgs[0]["role"] == "owner"


def test_rbac_invite_and_role_flow(factory, monkeypatch):
    owner = _sign_in(factory, monkeypatch, "boss@example.com")
    org_id = owner.get("/api/v1/orgs").json()["orgs"][0]["org_id"]

    # Owner invites a viewer.
    invited = owner.post(f"/api/v1/orgs/{org_id}/members", json={"email": "viewer@example.com", "role": "viewer"})
    assert invited.status_code == 201

    viewer = _sign_in(factory, monkeypatch, "viewer@example.com")
    assert viewer.get(f"/api/v1/orgs/{org_id}").status_code == 200  # can read
    forbidden = viewer.post(f"/api/v1/orgs/{org_id}/members", json={"email": "x@example.com", "role": "member"})
    assert forbidden.status_code == 403  # viewer cannot invite

    # Owner promotes viewer -> member -> still cannot invite (needs admin).
    viewer_user_id = viewer.get("/api/v1/auth/me").json()["user_id"]
    promoted = owner.patch(
        f"/api/v1/orgs/{org_id}/members/{viewer_user_id}", json={"role": "member"}
    )
    assert promoted.status_code == 200 and promoted.json()["role"] == "member"
    assert viewer.post(
        f"/api/v1/orgs/{org_id}/members", json={"email": "y@example.com"}
    ).status_code == 403

    # Promote to admin: inviting works now.
    owner.patch(f"/api/v1/orgs/{org_id}/members/{viewer_user_id}", json={"role": "admin"})
    assert viewer.post(
        f"/api/v1/orgs/{org_id}/members", json={"email": "y@example.com", "role": "member"}
    ).status_code == 201

    # Non-member gets 404 (existence not leaked).
    outsider = _sign_in(factory, monkeypatch, "outsider@example.com")
    assert outsider.get(f"/api/v1/orgs/{org_id}").status_code == 404


def test_last_owner_protections(factory, monkeypatch):
    owner = _sign_in(factory, monkeypatch, "solo@example.com")
    org_id = owner.get("/api/v1/orgs").json()["orgs"][0]["org_id"]
    me_id = owner.get("/api/v1/auth/me").json()["user_id"]
    demote = owner.patch(f"/api/v1/orgs/{org_id}/members/{me_id}", json={"role": "member"})
    assert demote.status_code == 422
    remove = owner.request("DELETE", f"/api/v1/orgs/{org_id}/members/{me_id}")
    assert remove.status_code == 422


def test_run_org_stamping_and_visibility(factory, monkeypatch):
    from app.api.routes import runs as runs_module
    from app.services import title_resolution

    monkeypatch.setattr(runs_module, "SessionLocal", factory)
    monkeypatch.setattr(
        runs_module,
        "process_v2_run",
        SimpleNamespace(delay=lambda rid: None, apply_async=lambda args, queue=None: None),
    )
    monkeypatch.setattr(title_resolution.settings, "tmdb_api_key", "")

    owner = _sign_in(factory, monkeypatch, "creator@example.com")
    org_id = owner.get("/api/v1/orgs").json()["orgs"][0]["org_id"]
    owner.post(f"/api/v1/orgs/{org_id}/members", json={"email": "teammate@example.com", "role": "member"})

    created = owner.post(
        "/api/v1/runs",
        json={"query": "https://en.wikipedia.org/wiki/Jawan_(2023_film)"},
    )
    assert created.status_code == 201
    run_id = created.json()["run_id"]
    with factory() as db:
        assert db.get(Run, run_id).org_id == org_id

    teammate = _sign_in(factory, monkeypatch, "teammate@example.com")
    assert teammate.get(f"/api/v1/runs/{run_id}").status_code == 200

    outsider = _sign_in(factory, monkeypatch, "stranger@example.com")
    assert outsider.get(f"/api/v1/runs/{run_id}").status_code == 404

    # Legacy API key keeps operator access.
    legacy = TestClient(app, raise_server_exceptions=False)
    assert legacy.get(f"/api/v1/runs/{run_id}", headers=KEY).status_code == 200
