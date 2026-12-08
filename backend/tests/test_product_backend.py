"""P3-04/P3-05/P3-20 backend: runs list, comparisons, plan preview, events."""

from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.db.models import ProductEvent, Run
from app.main import app
from app.services import title_resolution

KEY = {"x-api-key": "dev-key"}
URL_QUERY = "https://en.wikipedia.org/wiki/Jawan_(2023_film)"


def _sign_in(factory, monkeypatch, email):
    from app.api.routes import auth as auth_module
    from app.api.routes import events as events_module
    from app.api.routes import runs as runs_module

    monkeypatch.setattr(auth_module, "SessionLocal", factory)
    monkeypatch.setattr(events_module, "SessionLocal", factory)
    monkeypatch.setattr(runs_module, "SessionLocal", factory)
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


def test_runs_list_scoped_to_org(factory, monkeypatch):
    client = _sign_in(factory, monkeypatch, "dash@example.com")
    org_id = client.get("/api/v1/orgs").json()["orgs"][0]["org_id"] if client.get("/api/v1/orgs").status_code == 200 else None
    # orgs module patch needed for /orgs call above; fall back to direct DB read
    from app.db.models import Org

    with factory() as db:
        org_id = db.query(Org).first().id
        for i in range(3):
            db.add(Run(org_id=org_id, input_type="url", input_value=URL_QUERY, status="completed", seed=42, stats={"aggregation": {"risk_overall": 40.0 + i}}))
        db.commit()
    listing = client.get("/api/v1/runs?limit=2").json()
    assert listing["total"] == 3
    assert len(listing["runs"]) == 2
    page2 = client.get(f"/api/v1/runs?limit=2&offset=2").json()
    assert len(page2["runs"]) == 1


def test_comparisons_delta(factory, monkeypatch):
    _sign_in(factory, monkeypatch, "cmp@example.com")
    with factory() as db:
        from app.db.models import Org

        org_id = db.query(Org).first().id
        ids = []
        for risk in (40.0, 65.0):
            run = Run(
                org_id=org_id, input_type="url", input_value=URL_QUERY, status="completed", seed=42,
                stats={"aggregation": {"risk_overall": risk, "band": "elevated", "platforms": {"tmdb": {"risk": risk}}}},
            )
            db.add(run)
            db.flush()
            ids.append(run.id)
        db.commit()
    from app.api.routes import runs as runs_module

    monkeypatch.setattr(runs_module, "SessionLocal", factory)
    client = TestClient(app, raise_server_exceptions=False)
    response = client.post("/api/v1/comparisons", json={"run_ids": ids}, headers=KEY)
    assert response.status_code == 200
    comps = response.json()["comparisons"]
    assert comps[0]["delta_vs_first"] == 0.0
    assert comps[1]["delta_vs_first"] == 25.0


def test_titles_plan_preview(factory, monkeypatch):
    monkeypatch.setattr(title_resolution.settings, "tmdb_api_key", "")
    client = TestClient(app, raise_server_exceptions=False)
    planned = client.post("/api/v1/titles/plan", json={"input": URL_QUERY}, headers=KEY)
    assert planned.status_code == 200
    body = planned.json()
    assert body["input_type"] == "url"
    assert any(s["key"] == "generic_web" for s in body["sources"])


def test_first_run_created_event_recorded(factory, monkeypatch):
    client = _sign_in(factory, monkeypatch, "first@example.com")
    created = client.post("/api/v1/runs", json={"query": URL_QUERY})
    assert created.status_code == 201
    with factory() as db:
        types = {e.event_type for e in db.query(ProductEvent).all()}
    assert {"run_created", "first_run_created"} <= types
    funnel = client.get("/api/v1/admin/funnel").json()
    assert funnel["counts"].get("run_created", 0) >= 1
