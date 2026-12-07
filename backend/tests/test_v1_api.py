"""P1-04: /api/v1/titles/resolve and /api/v1/runs (incl. idempotency).

Integration tests against a real Postgres (pgvector). Set
TEST_DATABASE_URL to override; defaults to a local cineverity_test DB.
CI provides the service (see .github/workflows/ci.yml).
"""

import json
import os
from pathlib import Path
from types import SimpleNamespace

import psycopg
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.db.models import Base
from app.main import app
from app.services import title_resolution

TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://postgres:postgres@localhost:5432/cineverity_test",
)
KEY = {"x-api-key": "dev-key"}
FIXTURES = Path(__file__).parent / "fixtures"
ANIMAL = json.loads((FIXTURES / "tmdb_search_animal.json").read_text())


class _FakeResponse:
    def raise_for_status(self):
        pass

    def json(self):
        return ANIMAL


class _FakeClient:
    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def get(self, url, params=None):
        return _FakeResponse()


@pytest.fixture(scope="module")
def test_session_factory():
    # Build the schema with real migrations (create_all cannot sort the
    # clusters<->reviews FK cycle; migrations create in safe order).
    from alembic import command
    from alembic.config import Config

    admin_url = TEST_DB_URL.rsplit("/", 1)[0] + "/postgres"
    db_name = TEST_DB_URL.rsplit("/", 1)[1]
    with psycopg.connect(admin_url.replace("postgresql+psycopg", "postgresql"), autocommit=True) as conn:
        conn.execute(f'DROP DATABASE IF EXISTS "{db_name}" WITH (FORCE)')
        conn.execute(f'CREATE DATABASE "{db_name}"')
    cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", TEST_DB_URL)
    command.upgrade(cfg, "head")
    engine = create_engine(TEST_DB_URL)
    factory = sessionmaker(bind=engine)
    yield factory
    engine.dispose()


@pytest.fixture
def client(test_session_factory, monkeypatch):
    from app.api.routes import runs as runs_module

    monkeypatch.setattr(title_resolution.settings, "tmdb_api_key", "test-key")
    monkeypatch.setattr(title_resolution.httpx, "AsyncClient", _FakeClient)
    monkeypatch.setattr(runs_module, "SessionLocal", test_session_factory)
    dispatched = []
    monkeypatch.setattr(
        runs_module,
        "process_v2_run",
        SimpleNamespace(delay=lambda run_id: dispatched.append(run_id)),
    )
    test_client = TestClient(app, raise_server_exceptions=False)
    test_client.dispatched = dispatched  # type: ignore[attr-defined]
    return test_client


def test_openapi_schema_includes_v1_routes():
    schema = app.openapi()
    assert "/api/v1/titles/resolve" in schema["paths"]
    assert "/api/v1/runs" in schema["paths"]
    assert "/api/v1/runs/{run_id}" in schema["paths"]


def test_resolve_endpoint_returns_candidates(client):
    response = client.post("/api/v1/titles/resolve", json={"input": "Animal"}, headers=KEY)
    assert response.status_code == 200
    body = response.json()
    assert body["input_type"] == "name"
    assert body["candidates"][0]["year"] == 2023
    assert body["candidates"][0]["original_language"] == "hi"


def test_create_run_and_idempotent_replay(client):
    headers = {**KEY, "Idempotency-Key": "run-key-1"}
    first = client.post("/api/v1/runs", json={"query": "Animal"}, headers=headers)
    assert first.status_code == 201
    run_id = first.json()["run_id"]
    assert client.dispatched == [run_id]

    replay = client.post("/api/v1/runs", json={"query": "Animal"}, headers=headers)
    assert replay.status_code == 201
    assert replay.json()["run_id"] == run_id
    assert replay.headers.get("idempotent-replay") == "true"
    assert client.dispatched == [run_id]  # not dispatched twice


def test_idempotency_key_reuse_with_different_body_conflicts(client):
    headers = {**KEY, "Idempotency-Key": "run-key-2"}
    assert client.post("/api/v1/runs", json={"query": "Animal"}, headers=headers).status_code == 201
    conflict = client.post("/api/v1/runs", json={"query": "Different"}, headers=headers)
    assert conflict.status_code == 409
    assert conflict.json()["code"] == "IDEMPOTENCY_KEY_REUSED"


def test_unknown_title_returns_problem_json(client, monkeypatch):
    # TMDB returns no candidates for this query in the fake client only
    # for "Animal??" — instead disable the key so candidates are empty.
    monkeypatch.setattr(title_resolution.settings, "tmdb_api_key", "")
    from app.core.limiter import limiter

    limiter.reset()
    response = client.post("/api/v1/runs", json={"query": "zzqqunknown"}, headers=KEY)
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "TITLE_NOT_RESOLVED"
    assert response.headers["content-type"].startswith("application/problem+json")


def test_get_run_roundtrip(client):
    created = client.post("/api/v1/runs", json={"query": "Animal"}, headers=KEY)
    run_id = created.json()["run_id"]
    fetched = client.get(f"/api/v1/runs/{run_id}", headers=KEY)
    assert fetched.status_code == 200
    assert fetched.json()["status"] == "queued"
    assert client.get("/api/v1/runs/999999", headers=KEY).status_code == 404
