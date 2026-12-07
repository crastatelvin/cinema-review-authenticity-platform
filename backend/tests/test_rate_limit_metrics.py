"""P0-09: rate limiting returns 429; /metrics requires the API key."""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.api.routes import analyze as analyze_module
from app.core.limiter import limiter
from app.main import app

KEY = {"x-api-key": "dev-key"}


@pytest.fixture(autouse=True)
def _reset_limiter():
    limiter.reset()
    yield
    limiter.reset()


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(analyze_module, "create_job", lambda query: 1)
    monkeypatch.setattr(
        analyze_module,
        "run_analysis_job",
        SimpleNamespace(delay=lambda job_id: None),
    )
    return TestClient(app, raise_server_exceptions=False)


def test_metrics_requires_api_key(client):
    assert client.get("/metrics").status_code == 401
    response = client.get("/metrics", headers=KEY)
    assert response.status_code == 200
    assert b"http" in response.content.lower()


def test_analyze_rate_limit_returns_429(client):
    statuses = [
        client.post("/api/analyze", json={"query": "Jawan"}, headers=KEY).status_code
        for _ in range(21)
    ]
    assert statuses[:20] == [200] * 20
    assert statuses[20] == 429
