"""P4-03: run-terminal metrics and health shape."""

from fastapi.testclient import TestClient

from app.core.metrics import RUN_REVIEWS, RUN_TERMINAL, record_run_terminal
from app.main import app


def _value(metric, labels):
    return metric.labels(**labels)._value.get()


def test_record_run_terminal_increments():
    before = _value(RUN_TERMINAL, {"outcome": "completed"})
    record_run_terminal("completed", reviews=123)
    assert _value(RUN_TERMINAL, {"outcome": "completed"}) == before + 1
    assert RUN_REVIEWS._value.get() == 123


def test_health_ok(factory, monkeypatch):
    import app.db.session as session_module

    monkeypatch.setattr(session_module, "SessionLocal", factory)
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["checks"]["database"] == "ok"


def test_metrics_requires_auth_but_exposes_run_metric():
    client = TestClient(app, raise_server_exceptions=False)
    assert client.get("/metrics").status_code == 401
    ok = client.get("/metrics", headers={"x-api-key": "dev-key"})
    assert ok.status_code == 200
    assert "cineverity_run_terminal" in ok.text
