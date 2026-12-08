"""Webhook management API (P3-16). Session-authenticated."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.problems import problem
from app.db.models import WebhookDelivery, WebhookEndpoint
from app.db.session import SessionLocal
from app.security import get_current_user
from app.services.org_service import primary_org_id, user_role
from app.services.webhooks import attempt_delivery, create_endpoint

router = APIRouter(prefix="/api/v1/webhooks", tags=["v1-webhooks"])
KNOWN_EVENTS = {"run.completed", "run.failed", "run.cancelled", "monitor.alert"}


class CreateIn(BaseModel):
    url: str
    events: list[str]


@router.post("", status_code=201)
def create(payload: CreateIn, user=Depends(get_current_user)):
    if user is None:
        return problem(401, "SESSION_REQUIRED", "Sign in to manage webhooks.", instance="/api/v1/webhooks")
    unknown = set(payload.events) - KNOWN_EVENTS
    if unknown:
        return problem(422, "INVALID_EVENT", f"Unknown events: {sorted(unknown)}", instance="/api/v1/webhooks")
    with SessionLocal() as db:
        org_id = primary_org_id(db, user.id)
        if org_id is None:
            return problem(422, "NO_ORG", "User has no organization.", instance="/api/v1/webhooks")
        row, secret = create_endpoint(db, org_id=org_id, url=payload.url, events=payload.events)
        from app.services.audit import record as audit_record

        audit_record(db, org_id=org_id, actor_user_id=user.id, actor_type="session", action="webhook.created", target_type="webhook", target_id=row.id, metadata={"url": row.url, "events": row.events})
        return {"id": row.id, "org_id": row.org_id, "url": row.url, "events": row.events, "secret": secret, "active": row.active}


@router.get("")
def list_endpoints(user=Depends(get_current_user)):
    if user is None:
        return problem(401, "SESSION_REQUIRED", "Sign in to list webhooks.", instance="/api/v1/webhooks")
    with SessionLocal() as db:
        org_id = primary_org_id(db, user.id)
        if org_id is None:
            return {"endpoints": []}
        rows = (
            db.query(WebhookEndpoint)
            .filter(WebhookEndpoint.org_id == org_id)
            .order_by(WebhookEndpoint.id)
            .all()
        )
        return {
            "endpoints": [
                {"id": r.id, "url": r.url, "events": r.events, "active": r.active} for r in rows
            ]
        }


@router.delete("/{endpoint_id}")
def disable(endpoint_id: int, user=Depends(get_current_user)):
    if user is None:
        return problem(401, "SESSION_REQUIRED", "Sign in to manage webhooks.", instance="/api/v1/webhooks")
    with SessionLocal() as db:
        row = db.get(WebhookEndpoint, endpoint_id)
        if row is None or user_role(db, user.id, row.org_id) is None:
            return problem(404, "ENDPOINT_NOT_FOUND", f"No webhook endpoint {endpoint_id}.", instance=f"/api/v1/webhooks/{endpoint_id}")
        row.active = False
        db.commit()
        from app.services.audit import record as audit_record

        audit_record(db, org_id=row.org_id, actor_user_id=user.id, actor_type="session", action="webhook.disabled", target_type="webhook", target_id=row.id)
        return {"id": row.id, "active": False}


@router.post("/{endpoint_id}/replay")
async def replay(endpoint_id: int, user=Depends(get_current_user)):
    """Redeliver the latest failed delivery for an endpoint (P3-16)."""
    if user is None:
        return problem(401, "SESSION_REQUIRED", "Sign in to replay webhooks.", instance="/api/v1/webhooks")
    with SessionLocal() as db:
        endpoint = db.get(WebhookEndpoint, endpoint_id)
        if endpoint is None or user_role(db, user.id, endpoint.org_id) is None:
            return problem(404, "ENDPOINT_NOT_FOUND", f"No webhook endpoint {endpoint_id}.", instance=f"/api/v1/webhooks/{endpoint_id}")
        delivery = (
            db.query(WebhookDelivery)
            .filter(WebhookDelivery.endpoint_id == endpoint_id, WebhookDelivery.status == "failed")
            .order_by(WebhookDelivery.id.desc())
            .first()
        )
        if delivery is None:
            return problem(404, "NO_FAILED_DELIVERY", "No failed delivery to replay.", instance=f"/api/v1/webhooks/{endpoint_id}/replay")
        delivery.status = "pending"
        delivery.attempts = 0
        db.commit()
        delivered = await attempt_delivery(db, delivery)
        return {"delivery_id": delivery.id, "delivered": delivered, "status": delivery.status}
