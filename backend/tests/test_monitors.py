"""P3-06/P3-17: monitors schedule runs, alert via webhook+email, unsubscribe works."""

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.db.models import EmailDelivery, Monitor, Run
from app.main import app
from app.scrapers.base import NormalizedReview
from app.services import monitors as monitors_service
from app.services import run_execution
from app.services.notifications import unsubscribe_token

NOW = datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc)


def _sign_in(factory, monkeypatch, email, module_names=("auth", "monitors")):
    import importlib

    for name in module_names:
        module = importlib.import_module(f"app.api.routes.{name}")
        monkeypatch.setattr(module, "SessionLocal", factory)
    monkeypatch.setattr("app.db.session.SessionLocal", factory)
    client = TestClient(app, raise_server_exceptions=False)
    token = client.post("/api/v1/auth/magic-link", json={"email": email}).json()["dev_token"]
    assert client.post("/api/v1/auth/verify", json={"token": token}).status_code == 200
    return client


def test_monitor_crud_and_schedule(factory, monkeypatch):
    client = _sign_in(factory, monkeypatch, "watcher@example.com")
    created = client.post(
        "/api/v1/monitors",
        json={
            "query": "Jawan",
            "schedule_cron": "0 9 * * 1",
            "email_recipients": ["watcher@example.com"],
            "alert_threshold": 50.0,
        },
    )
    assert created.status_code == 201
    body = created.json()
    assert body["next_run_at"] is not None
    assert body["active"] is True

    bad = client.post("/api/v1/monitors", json={"query": "X", "schedule_cron": "not-a-cron"})
    assert bad.status_code == 422

    listing = client.get("/api/v1/monitors").json()["monitors"]
    assert len(listing) == 1

    removed = client.request("DELETE", f"/api/v1/monitors/{body['id']}")
    assert removed.json()["active"] is False


def test_run_due_monitors_creates_runs(factory, monkeypatch):
    client = _sign_in(factory, monkeypatch, "due@example.com")
    created = client.post(
        "/api/v1/monitors",
        json={"query": "Jawan", "schedule_cron": "0 9 * * *"},
    ).json()
    with factory() as db:
        monitor = db.get(Monitor, created["id"])
        monitor.next_run_at = NOW - timedelta(minutes=5)  # force due vs injected now
        db.commit()

    dispatched: list[int] = []
    with factory() as db:
        run_ids = monitors_service.run_due_monitors(db, now=NOW, dispatch=dispatched.append)
        assert run_ids == dispatched and len(run_ids) == 1
        run = db.get(Run, run_ids[0])
        assert run.stats["monitor_id"] == created["id"]
        monitor = db.get(Monitor, created["id"])
        assert monitor.last_run_id == run.id
        assert monitor.next_run_at > NOW


class _Stub:
    platform = "tmdb"

    async def fetch_reviews(self, query):
        return [
            NormalizedReview(
                platform="tmdb",
                text="boring waste awful blockbuster of the year must watch show",
                rating=10.0,
                source_url="https://example.com/1",
            )
            for _ in range(35)
        ]


class _NoRedis:
    def xadd(self, *a, **k):
        pass


def test_monitor_alert_fires_email_and_webhook(factory, monkeypatch, tmp_path):
    monkeypatch.setattr(run_execution, "SessionLocal", factory)
    monkeypatch.setattr(run_execution, "_redis_client", lambda: _NoRedis())
    monkeypatch.setattr(run_execution, "_source_class", lambda key: _Stub if key == "tmdb" else None)
    monkeypatch.setattr("app.engine.signals.predict_fake_probability", lambda t: 0.1)
    monkeypatch.setattr("app.services.analysis_service.predict_fake_probability", lambda t: 0.1)
    monkeypatch.setattr("app.core.config.settings.email_outbox_path", str(tmp_path / "outbox.txt"))
    dispatched: list = []
    monkeypatch.setattr(
        "app.services.webhooks.dispatch_event",
        lambda db, org_id, event_type, payload: dispatched.append((event_type, payload)) or [],
    )

    with factory() as db:
        from app.db.models import Org, Title

        org = Org(name="Alert Org", slug="alert-org")
        db.add(org)
        db.flush()
        title = Title(name="Alert Film", original_language="en", year=2023)
        db.add(title)
        db.flush()
        monitor = Monitor(
            org_id=org.id,
            query="Alert Film",
            schedule_cron="0 9 * * *",
            email_recipients=["fan@example.com"],
            alert_threshold=0.0,  # always alert on completion
            active=True,
        )
        db.add(monitor)
        db.flush()
        run = Run(
            org_id=org.id,
            title_id=title.id,
            input_type="name",
            input_value="Alert Film",
            status="queued",
            seed=42,
            stats={"monitor_id": monitor.id},
        )
        db.add(run)
        db.commit()
        run_id = run.id

    assert run_execution.execute_run(run_id) == "completed"
    assert any(event == "monitor.alert" for event, _payload in dispatched)
    with factory() as db:
        deliveries = db.query(EmailDelivery).all()
        assert len(deliveries) == 1
        assert deliveries[0].recipient == "fan@example.com"
        assert deliveries[0].status == "delivered"
    assert "fan@example.com" in (tmp_path / "outbox.txt").read_text(encoding="utf-8")


def test_unsubscribe_suppresses_future_email(factory, monkeypatch):
    client = _sign_in(factory, monkeypatch, "sub@example.com")
    token = unsubscribe_token("fan@example.com")
    response = client.get(f"/api/v1/notifications/unsubscribe?email=fan@example.com&token={token}")
    assert response.status_code == 200
    assert response.json()["unsubscribed"] == "fan@example.com"
    bad = client.get("/api/v1/notifications/unsubscribe?email=fan@example.com&token=wrong")
    assert bad.status_code == 403

    with factory() as db:
        from app.services.notifications import send_email

        row = send_email(db, "fan@example.com", "Subject", "Body")
        assert row.status == "suppressed"
