"""Webhook delivery service (P3-16, contract §6.5).

Signing: ``X-Cineverity-Signature: t=<unix>,v1=<hmac_sha256(secret,
t + "." + body)>`` plus ``X-Cineverity-Delivery: <id>`` for receiver
idempotency. Retries: 5 attempts, exponential backoff (Celery task).
The DB row is the record; Celery is the mover.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
from datetime import datetime, timedelta, timezone

import httpx

from app.db.models import WebhookDelivery, WebhookEndpoint

MAX_ATTEMPTS = 5


def sign_payload(secret: str, body: bytes, timestamp: int | None = None) -> str:
    ts = timestamp if timestamp is not None else int(time.time())
    signature = hmac.new(secret.encode(), f"{ts}.".encode() + body, hashlib.sha256).hexdigest()
    return f"t={ts},v1={signature}"


def verify_signature(secret: str, body: bytes, header: str, tolerance_seconds: int = 300, now: int | None = None) -> bool:
    try:
        parts = dict(part.split("=", 1) for part in header.split(","))
        ts = int(parts["t"])
        expected = sign_payload(secret, body, ts)
        if now is not None and abs(now - ts) > tolerance_seconds:
            return False
        return hmac.compare_digest(expected, header)
    except Exception:
        return False


def create_endpoint(db, *, org_id: int, url: str, events: list[str]) -> tuple[WebhookEndpoint, str]:
    secret = secrets.token_urlsafe(32)
    row = WebhookEndpoint(org_id=org_id, url=url, secret=secret, events=events, active=True)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row, secret


def enqueue_event(db, org_id: int | None, event_type: str, payload: dict) -> list[WebhookDelivery]:
    """Create delivery rows for every active endpoint subscribed."""
    if org_id is None:
        return []
    endpoints = (
        db.query(WebhookEndpoint)
        .filter(WebhookEndpoint.org_id == org_id, WebhookEndpoint.active.is_(True))
        .all()
    )
    deliveries = []
    for endpoint in endpoints:
        if event_type not in (endpoint.events or []):
            continue
        delivery = WebhookDelivery(
            endpoint_id=endpoint.id, event_type=event_type, payload=payload, status="pending"
        )
        db.add(delivery)
        deliveries.append(delivery)
    db.commit()
    for delivery in deliveries:
        db.refresh(delivery)
    return deliveries


async def attempt_delivery(db, delivery: WebhookDelivery, client: httpx.AsyncClient | None = None) -> bool:
    """One delivery attempt. Returns True when delivered (2xx)."""
    endpoint = db.get(WebhookEndpoint, delivery.endpoint_id)
    if endpoint is None:
        delivery.status = "failed"
        delivery.last_error = "endpoint missing"
        db.commit()
        return False
    body = json.dumps({"id": delivery.id, "type": delivery.event_type, "data": delivery.payload}).encode()
    headers = {
        "Content-Type": "application/json",
        "X-Cineverity-Signature": sign_payload(endpoint.secret, body),
        "X-Cineverity-Delivery": str(delivery.id),
    }
    delivery.attempts += 1
    try:
        if client is None:
            async with httpx.AsyncClient(timeout=10.0) as owned:
                response = await owned.post(endpoint.url, content=body, headers=headers)
        else:
            response = await client.post(endpoint.url, content=body, headers=headers)
        delivery.response_status = response.status_code
        if 200 <= response.status_code < 300:
            delivery.status = "delivered"
            delivery.delivered_at = datetime.now(timezone.utc)
            delivery.next_retry_at = None
            delivery.last_error = None
            db.commit()
            return True
        delivery.last_error = f"HTTP {response.status_code}"
    except Exception as exc:
        delivery.last_error = f"{type(exc).__name__}: {exc}"
    if delivery.attempts >= MAX_ATTEMPTS:
        delivery.status = "failed"
        delivery.next_retry_at = None
    else:
        delivery.status = "pending"
        delivery.next_retry_at = datetime.now(timezone.utc) + timedelta(seconds=60 * (2 ** (delivery.attempts - 1)))
    db.commit()
    return False


def dispatch_event(db, org_id: int | None, event_type: str, payload: dict) -> list[int]:
    """Enqueue + schedule deliveries via Celery (best-effort)."""
    deliveries = enqueue_event(db, org_id, event_type, payload)
    for delivery in deliveries:
        try:
            from app.tasks.celery_app import deliver_webhook

            deliver_webhook.delay(delivery.id)
        except Exception:
            pass  # sweeper/replay endpoint can redeliver later
    return [d.id for d in deliveries]
