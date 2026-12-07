"""Boot smoke tests (P0-04).

Importing ``app.main`` exercises every module-level import in the
application — scrapers, ML, agents, routers. If anything is broken
(e.g. the selectolax 1.x crash fixed in P0-01), this fails at import
time in CI instead of in production.
"""

from fastapi.testclient import TestClient

from app.main import app


def test_health_endpoint() -> None:
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_analyze_requires_api_key() -> None:
    client = TestClient(app, raise_server_exceptions=False)
    response = client.post("/api/analyze", json={"query": "Jawan"})
    assert response.status_code == 401
