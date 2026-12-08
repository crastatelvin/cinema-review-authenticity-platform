"""P3-18/P3-19: status endpoint shape; residency decision recorded."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import app

REPO = Path(__file__).resolve().parents[2]


def test_status_endpoint_shape(factory, monkeypatch):
    monkeypatch.setattr("app.db.session.SessionLocal", factory)
    # Status payload is cached (P4-02); reset so this test computes fresh.
    from app.api.routes import status as status_module

    status_module._STATUS_CACHE.update({"value": None, "at": 0.0})
    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/api/v1/status")
    assert response.status_code == 200
    body = response.json()
    assert set(body["components"]) == {"database", "redis", "worker"}
    assert body["components"]["database"] == "ok"
    assert body["status"] in {"ok", "degraded", "down"}


def test_residency_decision_recorded():
    adr = (REPO / "docs" / "decisions" / "0001-data-residency.md").read_text(encoding="utf-8")
    assert "DATA_RESIDENCY_REGION" in adr
    assert "DPDP" in adr
    assert "data_residency_region" in Settings.model_fields
