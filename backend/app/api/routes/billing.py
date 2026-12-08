"""Billing-lite API (P3-13): plan limits, usage export, Stripe checkout stub."""

from __future__ import annotations

import csv
import io

import httpx
from fastapi import APIRouter, Depends
from fastapi.responses import Response
from pydantic import BaseModel

from app.core.config import settings
from app.core.problems import problem
from app.db.models import Org, UsageEvent
from app.db.session import SessionLocal
from app.security import get_current_user
from app.services.billing import PLANS, plan_for_org, runs_today
from app.services.org_service import primary_org_id, require_role_at_least, user_role

router = APIRouter(prefix="/api/v1", tags=["v1-billing"])

def _csv_safe(value):
    """Neutralise spreadsheet formula injection (P4-01)."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value




class CheckoutIn(BaseModel):
    plan: str


class SetPlanIn(BaseModel):
    org_id: int
    plan: str


@router.post("/billing/checkout")
async def checkout(payload: CheckoutIn, user=Depends(get_current_user)):
    if user is None:
        return problem(401, "SESSION_REQUIRED", "Sign in for billing.", instance="/api/v1/billing/checkout")
    if payload.plan not in PLANS:
        return problem(422, "INVALID_PLAN", f"Unknown plan {payload.plan!r}.", instance="/api/v1/billing/checkout")
    if not settings.stripe_secret_key:
        return problem(501, "STRIPE_NOT_CONFIGURED", "Stripe is not configured on this deployment; plans are managed by operators.", instance="/api/v1/billing/checkout")
    with SessionLocal() as db:
        org_id = primary_org_id(db, user.id)
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.post(
            "https://api.stripe.com/v1/checkout/sessions",
            data={
                "mode": "subscription",
                "line_items[0][quantity]": 1,
                "metadata[plan]": payload.plan,
                "metadata[org_id]": str(org_id or ""),
            },
            auth=(settings.stripe_secret_key, ""),
        )
        response.raise_for_status()
        data = response.json()
    return {"checkout_url": data.get("url"), "session_id": data.get("id")}


@router.post("/billing/plan")
def set_plan(payload: SetPlanIn, user=Depends(get_current_user)):
    if user is None:
        return problem(401, "SESSION_REQUIRED", "Sign in for billing.", instance="/api/v1/billing/plan")
    if payload.plan not in PLANS:
        return problem(422, "INVALID_PLAN", f"Unknown plan {payload.plan!r}.", instance="/api/v1/billing/plan")
    with SessionLocal() as db:
        org = db.get(Org, payload.org_id)
        if org is None or not require_role_at_least(user_role(db, user.id, payload.org_id), "owner"):
            return problem(403, "INSUFFICIENT_ROLE", "Only org owners can change the plan.", instance="/api/v1/billing/plan")
        org.plan = payload.plan
        db.commit()
        return {"org_id": org.id, "plan": org.plan}


@router.get("/usage/export.csv")
def usage_export(user=Depends(get_current_user)):
    if user is None:
        return problem(401, "SESSION_REQUIRED", "Sign in to export usage.", instance="/api/v1/usage/export.csv")
    with SessionLocal() as db:
        org_id = primary_org_id(db, user.id)
        if org_id is None:
            return Response(content="created_at,event_type,units,api_key_id\n", media_type="text/csv")
        rows = (
            db.query(UsageEvent)
            .filter(UsageEvent.org_id == org_id)
            .order_by(UsageEvent.id)
            .all()
        )
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(["created_at", "event_type", "units", "api_key_id"])
        for row in rows:
            writer.writerow(
                [_csv_safe(row.created_at.isoformat() if row.created_at else ""), _csv_safe(row.event_type), row.units, row.api_key_id or ""]
            )
        return Response(
            content=buffer.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=\"usage.csv\""},
        )
