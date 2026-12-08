"""Monitors + notification preferences API (P3-06/P3-17)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.core.problems import problem
from app.db.models import Monitor
from app.db.session import SessionLocal
from app.security import get_current_user
from app.services.monitors import create_monitor
from app.services.notifications import add_suppression, verify_unsubscribe
from app.services.org_service import primary_org_id

router = APIRouter(prefix="/api/v1", tags=["v1-monitors"])


class MonitorIn(BaseModel):
    query: str
    schedule_cron: str
    webhook_endpoint_id: int | None = None
    email_recipients: list[str] = []
    alert_threshold: float | None = None


def _render(row: Monitor) -> dict:
    return {
        "id": row.id,
        "org_id": row.org_id,
        "query": row.query,
        "schedule_cron": row.schedule_cron,
        "webhook_endpoint_id": row.webhook_endpoint_id,
        "email_recipients": row.email_recipients,
        "alert_threshold": row.alert_threshold,
        "active": row.active,
        "last_run_id": row.last_run_id,
        "next_run_at": row.next_run_at.isoformat() if row.next_run_at else None,
        "last_checked_at": row.last_checked_at.isoformat() if row.last_checked_at else None,
    }


@router.post("/monitors", status_code=201)
def create(payload: MonitorIn, user=Depends(get_current_user)):
    if user is None:
        return problem(401, "SESSION_REQUIRED", "Sign in to create monitors.", instance="/api/v1/monitors")
    with SessionLocal() as db:
        org_id = primary_org_id(db, user.id)
        if org_id is None:
            return problem(422, "NO_ORG", "User has no organization.", instance="/api/v1/monitors")
        try:
            row = create_monitor(
                db,
                org_id=org_id,
                user_id=user.id,
                query=payload.query,
                schedule_cron=payload.schedule_cron,
                webhook_endpoint_id=payload.webhook_endpoint_id,
                email_recipients=payload.email_recipients,
                alert_threshold=payload.alert_threshold,
            )
        except Exception as exc:
            return problem(422, "INVALID_SCHEDULE", str(exc), instance="/api/v1/monitors")
        return _render(row)


@router.get("/monitors")
def list_monitors(user=Depends(get_current_user)):
    if user is None:
        return problem(401, "SESSION_REQUIRED", "Sign in to list monitors.", instance="/api/v1/monitors")
    with SessionLocal() as db:
        org_id = primary_org_id(db, user.id)
        if org_id is None:
            return {"monitors": []}
        rows = db.query(Monitor).filter(Monitor.org_id == org_id).order_by(Monitor.id).all()
        return {"monitors": [_render(r) for r in rows]}


@router.delete("/monitors/{monitor_id}")
def deactivate(monitor_id: int, user=Depends(get_current_user)):
    if user is None:
        return problem(401, "SESSION_REQUIRED", "Sign in to manage monitors.", instance="/api/v1/monitors")
    with SessionLocal() as db:
        row = db.get(Monitor, monitor_id)
        if row is None or primary_org_id(db, user.id) != row.org_id:
            return problem(404, "MONITOR_NOT_FOUND", f"No monitor with id {monitor_id}.", instance=f"/api/v1/monitors/{monitor_id}")
        row.active = False
        db.commit()
        return _render(row)


@router.get("/notifications/unsubscribe")
def unsubscribe(email: str = Query(...), token: str = Query(...)):
    if not verify_unsubscribe(email, token):
        return problem(403, "INVALID_TOKEN", "Unsubscribe token does not verify.", instance="/api/v1/notifications/unsubscribe")
    with SessionLocal() as db:
        add_suppression(db, email)
    return {"unsubscribed": email.lower()}
