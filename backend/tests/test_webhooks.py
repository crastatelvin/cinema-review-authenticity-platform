"""P3-16: signed webhooks — delivery, retries, replay, executor dispatch."""

import asyncio
import json

import httpx
from fastapi.testclient import TestClient

from app.db.models import Run, Title, WebhookDelivery
from app.main import app
from app.scrapers.base import NormalizedReview
from app.services import run_execution
from app.services.webhooks import attempt_delivery, create_endpoint, sign_payload, verify_signature


class _FakeResponse:
    def __init__(self, status):
        self.status_code = status


class _FakeClient:
    def __init__(self, status=200):
        self.status = status
        self.calls = []

    async def post(self, url, content=None, headers=None):
        self.calls.append((url, content, headers))
        return _FakeResponse(self.status)


def _sign_in(factory, monkeypatch, email):
    from app.api.routes import auth as auth_module
    from app.api.routes import webhooks as webhooks_module

    monkeypatch.setattr(auth_module, "SessionLocal", factory)
    monkeypatch.setattr(webhooks_module, "SessionLocal", factory)
    monkeypatch.setattr("app.db.session.SessionLocal", factory)
    client = TestClient(app, raise_server_exceptions=False)
    token = client.post("/api/v1/auth/magic-link", json={"email": email}).json()["dev_token"]
    assert client.post("/api/v1/auth/verify", json={"token": token}).status_code == 200
    return client


def test_signature_roundtrip():
    body = b'{"hello":"world"}'
    header = sign_payload("s3cret", body, timestamp=1700000000)
    assert verify_signature("s3cret", body, header, now=1700000100)
    assert not verify_signature("wrong", body, header, now=1700000100)
    assert not verify_signature("s3cret", b"tampered", header, now=1700000100)
    assert not verify_signature("s3cret", body, header, now=1700000000 + 10000)  # stale


def test_delivery_success_records_and_signs(factory):
    with factory() as db:
        from app.db.models import Org

        org = Org(name="WH Org", slug="wh-org")
        db.add(org)
        db.flush()
        endpoint, _secret = create_endpoint(db, org_id=org.id, url="https://hooks.example.com/cineverity", events=["run.completed"])
        delivery = WebhookDelivery(endpoint_id=endpoint.id, event_type="run.completed", payload={"run_id": 1})
        db.add(delivery)
        db.commit()
        client = _FakeClient(200)
        assert asyncio.run(attempt_delivery(db, delivery, client=client)) is True
        assert delivery.status == "delivered" and delivery.delivered_at is not None
        url, content, headers = client.calls[0]
        assert verify_signature(endpoint.secret, content, headers["X-Cineverity-Signature"])
        assert json.loads(content)["data"] == {"run_id": 1}


def test_delivery_retries_then_fails(factory):
    with factory() as db:
        from app.db.models import Org

        org = Org(name="WH Org 2", slug="wh-org-2")
        db.add(org)
        db.flush()
        endpoint, _secret = create_endpoint(db, org_id=org.id, url="https://hooks.example.com/x", events=["run.completed"])
        delivery = WebhookDelivery(endpoint_id=endpoint.id, event_type="run.completed", payload={})
        db.add(delivery)
        db.commit()
        client = _FakeClient(500)
        for _ in range(5):
            assert asyncio.run(attempt_delivery(db, delivery, client=client)) is False
        assert delivery.status == "failed"
        assert delivery.attempts == 5
        assert delivery.response_status == 500


def test_management_api_and_replay(factory, monkeypatch):
    client = _sign_in(factory, monkeypatch, "hooks@example.com")
    created = client.post("/api/v1/webhooks", json={"url": "https://hooks.example.com/a", "events": ["run.completed"]})
    assert created.status_code == 201
    endpoint_id = created.json()["id"]
    # Force a failed delivery in the DB, then replay with a working transport.
    with factory() as db:
        delivery = WebhookDelivery(
            endpoint_id=endpoint_id, event_type="run.completed", payload={"run_id": 9},
            status="failed", attempts=5,
        )
        db.add(delivery)
        db.commit()
        delivery_id = delivery.id

    import app.services.webhooks as webhooks_service

    async def fake_attempt(db, delivery, client=None):
        delivery.status = "delivered"
        delivery.attempts = 1
        db.commit()
        return True

    # Replay endpoint calls attempt_delivery from the routes module namespace.
    from app.api.routes import webhooks as webhooks_module

    monkeypatch.setattr(webhooks_module, "attempt_delivery", fake_attempt)
    replayed = client.post(f"/api/v1/webhooks/{endpoint_id}/replay")
    assert replayed.status_code == 200
    assert replayed.json()["delivered"] is True


class _Stub:
    platform = "tmdb"

    async def fetch_reviews(self, query):
        return [NormalizedReview(platform="tmdb", text="An ordinary review body with enough words in it.", source_url="https://example.com/1")]


class _NoRedis:
    def xadd(self, *a, **k):
        pass


def test_executor_dispatches_run_completed(factory, monkeypatch):
    monkeypatch.setattr(run_execution, "SessionLocal", factory)
    monkeypatch.setattr(run_execution, "_redis_client", lambda: _NoRedis())
    monkeypatch.setattr(run_execution, "_source_class", lambda key: _Stub if key == "tmdb" else None)
    monkeypatch.setattr("app.engine.signals.predict_fake_probability", lambda t: 0.1)
    monkeypatch.setattr("app.services.analysis_service.predict_fake_probability", lambda t: 0.1)
    dispatched: list = []
    monkeypatch.setattr(
        "app.services.webhooks.dispatch_event",
        lambda db, org_id, event_type, payload: dispatched.append((org_id, event_type, payload)) or [],
    )

    with factory() as db:
        from app.db.models import Org

        org = Org(name="Dispatch Org", slug="dispatch-org")
        db.add(org)
        db.flush()
        title = Title(name="Hook Film", original_language="en", year=2023)
        db.add(title)
        db.flush()
        run = Run(title_id=title.id, org_id=org.id, input_type="name", input_value="Hook Film", status="queued", seed=42)
        db.add(run)
        db.commit()
        run_id = run.id

    assert run_execution.execute_run(run_id) == "completed"
    assert dispatched and dispatched[0][1] == "run.completed"
    assert dispatched[0][2]["run_id"] == run_id
