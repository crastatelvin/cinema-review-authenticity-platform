"""P1-39: ETag/304, rate-limit headers, problem+json on 429."""

from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.db.models import Run
from app.main import app
from app.core.limiter import limiter

KEY = {"x-api-key": "dev-key"}


def test_etag_roundtrip_on_get_run(factory, monkeypatch):
    from app.api.routes import runs as runs_module

    monkeypatch.setattr(runs_module, "SessionLocal", factory)
    with factory() as db:
        run = Run(input_type="name", input_value="ETag Film", status="queued", seed=42)
        db.add(run)
        db.commit()
        run_id = run.id

    client = TestClient(app, raise_server_exceptions=False)
    first = client.get(f"/api/v1/runs/{run_id}", headers=KEY)
    assert first.status_code == 200
    etag = first.headers.get("etag")
    assert etag

    conditional = client.get(
        f"/api/v1/runs/{run_id}", headers={**KEY, "If-None-Match": etag}
    )
    assert conditional.status_code == 304
    assert conditional.text == ""

    stale = client.get(
        f"/api/v1/runs/{run_id}", headers={**KEY, "If-None-Match": '"deadbeef"'}
    )
    assert stale.status_code == 200


def test_etag_on_reviews_list(factory, monkeypatch):
    from app.api.routes import runs as runs_module

    monkeypatch.setattr(runs_module, "SessionLocal", factory)
    with factory() as db:
        run = Run(input_type="name", input_value="ETag Film 2", status="completed", seed=42)
        db.add(run)
        db.commit()
        run_id = run.id

    client = TestClient(app, raise_server_exceptions=False)
    first = client.get(f"/api/v1/runs/{run_id}/reviews", headers=KEY)
    assert first.status_code == 200
    etag = first.headers.get("etag")
    assert etag
    conditional = client.get(
        f"/api/v1/runs/{run_id}/reviews", headers={**KEY, "If-None-Match": etag}
    )
    assert conditional.status_code == 304


def test_rate_limit_headers_and_problem_json(monkeypatch):
    from app.api.routes import analyze as analyze_module

    monkeypatch.setattr(analyze_module, "create_job", lambda q: 1)
    monkeypatch.setattr(
        analyze_module, "run_analysis_job", SimpleNamespace(delay=lambda j: None)
    )
    limiter.reset()
    client = TestClient(app, raise_server_exceptions=False)

    first = client.post("/api/analyze", json={"query": "x"}, headers=KEY)
    assert first.status_code == 200
    assert first.headers.get("x-ratelimit-limit") is not None
    assert first.headers.get("x-ratelimit-remaining") is not None
    assert first.headers.get("x-ratelimit-reset") is not None

    last = None
    for _ in range(20):
        last = client.post("/api/analyze", json={"query": "x"}, headers=KEY)
    assert last.status_code == 429
    body = last.json()
    assert body["code"] == "RATE_LIMITED"
    assert body["retryable"] is True
    assert last.headers.get("retry-after") is not None
    assert last.headers["content-type"].startswith("application/problem+json")
