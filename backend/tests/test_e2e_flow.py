"""P1-27 E2E: title -> resolve -> run -> stream -> explore -> evidence -> export.

Network edges (TMDB search, Reddit) are stubbed; everything between —
routing, persistence, orchestration, signals, aggregation, SSE,
explorer API — is the real system against a migrated Postgres.
"""

import json
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.main import app
from app.scrapers.base import NormalizedReview
from app.services import title_resolution
from app.services import run_execution

KEY = {"x-api-key": "dev-key"}
FIXTURES = Path(__file__).parent / "fixtures"
ANIMAL = json.loads((FIXTURES / "tmdb_search_animal.json").read_text())


class _TmdbResponse:
    def raise_for_status(self):
        pass

    def json(self):
        return ANIMAL


class _TmdbClient:
    def __init__(self, *a, **k):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *e):
        return False

    async def get(self, url, params=None):
        return _TmdbResponse()


class _StubTmdb:
    platform = "tmdb"

    async def fetch_reviews(self, query):
        return [
            NormalizedReview(platform="tmdb", text="boring waste awful blockbuster of the year must watch show", rating=10.0, author="Fan1", source_url="https://example.com/stub"),
            NormalizedReview(platform="tmdb", text="A patient drama with honest performances throughout the runtime", author="Critic2", source_url="https://example.com/stub"),
            NormalizedReview(platform="tmdb", text="A patient drama with honest performances throughout the runtime", author="Critic3", source_url="https://example.com/stub"),
        ]


class _StubReddit:
    platform = "reddit"

    async def fetch_reviews(self, query):
        raise RuntimeError("upstream 503")


class _NoRedis:
    def xadd(self, *a, **k):
        pass


def test_full_flow(factory, monkeypatch):
    from app.api.routes import runs as runs_module

    monkeypatch.setattr(title_resolution.settings, "tmdb_api_key", "test-key")
    monkeypatch.setattr(title_resolution.httpx, "AsyncClient", _TmdbClient)
    monkeypatch.setattr(runs_module, "SessionLocal", factory)
    monkeypatch.setattr(run_execution, "SessionLocal", factory)
    monkeypatch.setattr(run_execution, "_redis_client", lambda: _NoRedis())
    monkeypatch.setattr(
        run_execution, "_source_class", lambda key: {"tmdb": _StubTmdb, "reddit": _StubReddit}.get(key)
    )
    monkeypatch.setattr("app.engine.signals.predict_fake_probability", lambda t: 0.3)
    monkeypatch.setattr("app.services.analysis_service.predict_fake_probability", lambda t: 0.3)
    monkeypatch.setattr(
        runs_module,
        "process_v2_run",
        SimpleNamespace(
            delay=lambda run_id: run_execution.execute_run(run_id),
            apply_async=lambda args, queue=None: run_execution.execute_run(args[0]),
        ),
    )

    client = TestClient(app, raise_server_exceptions=False)

    # 1. Resolve the title.
    resolved = client.post("/api/v1/titles/resolve", json={"input": "Animal"}, headers=KEY)
    assert resolved.status_code == 200
    top = resolved.json()["candidates"][0]
    assert (top["year"], top["original_language"]) == (2023, "hi")

    # 2. Create + execute the run (dispatch runs synchronously in-test).
    created = client.post(
        "/api/v1/runs",
        json={"query": "Animal", "selected_tmdb_id": top["tmdb_id"]},
        headers={**KEY, "Idempotency-Key": "e2e-1"},
    )
    assert created.status_code == 201
    run_id = created.json()["run_id"]

    # 3. Run completed with aggregation + coverage (reddit failed -> partial).
    run = client.get(f"/api/v1/runs/{run_id}", headers=KEY).json()
    assert run["status"] == "completed"
    assert run["coverage"]["status"] == "partial"
    assert run["stats"]["aggregation"]["n_reviews"] == 3
    assert any(s["stage"] == "fetch" and s["source_key"] == "reddit" and s["status"] == "failed" for s in run["stages"])

    # 4. Stream replays the event log ending in run.completed.
    events = client.get(f"/api/v1/runs/{run_id}/events", headers=KEY)
    assert events.status_code == 200
    assert "run.completed" in events.text

    # 5. Explore reviews: template/mismatch review carries reasons.
    listing = client.get(f"/api/v1/runs/{run_id}/reviews?limit=10", headers=KEY).json()
    assert listing["total_estimate"] == 3
    flagged = [item for item in listing["items"] if item["reasons"]]
    assert flagged, "expected at least one reasoned review"

    # 6. Evidence detail.
    detail = client.get(f"/api/v1/runs/{run_id}/reviews/{flagged[0]['review_id']}", headers=KEY).json()
    assert {s["signal"] for s in detail["signals"]} >= {"S1", "S2", "S3"}
    assert detail["reasons"]

    # 7. Export.
    exported = client.get(f"/api/v1/runs/{run_id}/export", headers=KEY)
    assert exported.status_code == 200
    assert "template_phrase" in exported.text
