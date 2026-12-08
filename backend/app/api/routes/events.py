"""Product analytics events (P3-20)."""

from __future__ import annotations

from collections import Counter

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.problems import problem
from app.db.models import ProductEvent
from app.db.session import SessionLocal
from app.security import get_current_user
from app.services.org_service import primary_org_id

router = APIRouter(prefix="/api/v1", tags=["v1-events"])


class EventIn(BaseModel):
    event_type: str
    metadata: dict | None = None


@router.post("/events", status_code=201)
def record_event(payload: EventIn, user=Depends(get_current_user)):
    if user is None:
        return problem(401, "SESSION_REQUIRED", "Sign in to record product events.", instance="/api/v1/events")
    with SessionLocal() as db:
        row = ProductEvent(
            org_id=primary_org_id(db, user.id),
            user_id=user.id,
            event_type=payload.event_type,
            metadata_=payload.metadata,
        )
        db.add(row)
        db.commit()
        return {"event_id": row.id, "event_type": row.event_type}


@router.get("/admin/funnel")
def funnel(user=Depends(get_current_user)):
    if user is None:
        return problem(401, "SESSION_REQUIRED", "Sign in to view the funnel.", instance="/api/v1/admin/funnel")
    with SessionLocal() as db:
        org_id = primary_org_id(db, user.id)
        query = db.query(ProductEvent)
        if org_id is not None:
            query = query.filter(ProductEvent.org_id == org_id)
        counts = Counter(row.event_type for row in query.all())
        return {"org_id": org_id, "counts": dict(counts)}
