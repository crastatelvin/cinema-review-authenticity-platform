"""Admin audit log API (P3-11). Session-authenticated, org-scoped."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.core.problems import problem
from app.db.models import AuditLog
from app.db.session import SessionLocal
from app.security import get_current_user
from app.services.org_service import primary_org_id, require_role_at_least, user_role

router = APIRouter(prefix="/api/v1/admin", tags=["v1-admin"])


@router.get("/audit")
def list_audit(
    org_id: int | None = Query(default=None),
    action: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    user=Depends(get_current_user),
):
    if user is None:
        return problem(401, "SESSION_REQUIRED", "Sign in to view the audit log.", instance="/api/v1/admin/audit")
    with SessionLocal() as db:
        target_org = org_id or primary_org_id(db, user.id)
        if target_org is None:
            return {"events": []}
        role = user_role(db, user.id, target_org)
        if not require_role_at_least(role, "admin"):
            return problem(403, "INSUFFICIENT_ROLE", "Audit log requires admin role in the organization.", instance="/api/v1/admin/audit")
        query = db.query(AuditLog).filter(AuditLog.org_id == target_org)
        if action:
            query = query.filter(AuditLog.action == action)
        rows = query.order_by(AuditLog.id.desc()).limit(limit).all()
        return {
            "events": [
                {
                    "id": r.id,
                    "org_id": r.org_id,
                    "actor_user_id": r.actor_user_id,
                    "actor_type": r.actor_type,
                    "action": r.action,
                    "target_type": r.target_type,
                    "target_id": r.target_id,
                    "metadata": r.metadata_,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in rows
            ]
        }
