"""P3-08/P3-14/P3-15: public reports, versioning, corrections workflow."""

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.db.models import Report, Run, Title
from app.main import app

KEY = {"x-api-key": "dev-key"}


def _sign_in(factory, monkeypatch, email):
    from app.api.routes import auth as auth_module
    from app.api.routes import orgs as orgs_module
    from app.api.routes import reports as reports_module

    monkeypatch.setattr(auth_module, "SessionLocal", factory)
    monkeypatch.setattr(reports_module, "SessionLocal", factory)
    monkeypatch.setattr(orgs_module, "SessionLocal", factory)
    monkeypatch.setattr("app.db.session.SessionLocal", factory)
    client = TestClient(app, raise_server_exceptions=False)
    token = client.post("/api/v1/auth/magic-link", json={"email": email}).json()["dev_token"]
    assert client.post("/api/v1/auth/verify", json={"token": token}).status_code == 200
    return client


def _seed_run(factory):
    with factory() as db:
        title = Title(name="Report Film", original_language="en", year=2023)
        db.add(title)
        db.flush()
        run = Run(
            title_id=title.id,
            input_type="name",
            input_value="Report Film",
            status="completed",
            seed=42,
            stats={
                "coverage": {"status": "partial"},
                "aggregation": {
                    "risk_overall": 61.0,
                    "band": "elevated",
                    "ci_low": 55.0,
                    "ci_high": 67.0,
                    "n_reviews": 120,
                    "platforms": {"tmdb": {"risk": 61.0, "band": "elevated", "n": 120}},
                },
                "waterfall": [{"signal": "S1", "mean_contribution": 0.2}],
            },
        )
        db.add(run)
        db.commit()
        return run.id


def test_report_lifecycle(factory, monkeypatch):
    client = _sign_in(factory, monkeypatch, "pub@example.com")
    org_id = client.get("/api/v1/orgs").json()["orgs"][0]["org_id"]
    run_id = _seed_run(factory)
    with factory() as db:
        run = db.get(Run, run_id)
        run.org_id = org_id
        db.commit()

    created = client.post("/api/v1/reports", json={"run_id": run_id})
    assert created.status_code == 201
    token = created.json()["token"]
    report_id = created.json()["id"]
    assert created.json()["snapshot"]["risk_overall"] == 61.0

    public = TestClient(app, raise_server_exceptions=False)
    view = public.get(f"/api/v1/public/reports/{token}")
    assert view.status_code == 200
    assert view.json()["snapshot"]["band"] == "elevated"
    assert view.json()["version"] == 1

    # Evidence is aggregate-only: no review text in the snapshot payload.
    assert "text" not in str(view.json()["snapshot"])

    # Correction filed publicly with the report token.
    filed = public.post(
        f"/api/v1/reports/{report_id}/corrections?token={token}",
        json={"requester_type": "distributor", "requester_contact": "legal@studio.example", "claim": "Source X was misattributed."},
    )
    assert filed.status_code == 201
    correction_id = filed.json()["correction_id"]

    listed = client.get("/api/v1/corrections").json()["corrections"]
    assert any(c["id"] == correction_id and c["status"] == "open" for c in listed)

    # Decide upheld + new version.
    decided = client.patch(
        f"/api/v1/corrections/{correction_id}",
        json={"status": "upheld", "decision": "Source corrected.", "new_version": True},
    )
    assert decided.status_code == 200
    assert decided.json()["report_version"] == 2
    assert decided.json()["decided_at"] is not None

    view2 = public.get(f"/api/v1/public/reports/{token}").json()
    assert view2["version"] == 2
    assert len(view2["changelog"]) == 2

    # Revoke kills the public link.
    assert client.post(f"/api/v1/reports/{report_id}/revoke").status_code == 200
    assert public.get(f"/api/v1/public/reports/{token}").status_code == 404


def test_expired_report_link_404(factory, monkeypatch):
    client = _sign_in(factory, monkeypatch, "exp@example.com")
    run_id = _seed_run(factory)
    created = client.post("/api/v1/reports", json={"run_id": run_id, "expires_days": 1})
    token = created.json()["token"]
    with factory() as db:
        row = db.query(Report).filter(Report.run_id == created.json()["run_id"]).one()
        row.expires_at = datetime.now(timezone.utc) - timedelta(days=1)
        db.commit()
    public = TestClient(app, raise_server_exceptions=False)
    assert public.get(f"/api/v1/public/reports/{token}").status_code == 404
