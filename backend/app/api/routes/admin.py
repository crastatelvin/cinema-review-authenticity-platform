"""Admin audit log API (P3-11). Session-authenticated, org-scoped."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.core.problems import problem
from app.db.models import AuditLog, Run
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


@router.get("/costs")
def cost_dashboard(
    org_id: int | None = Query(default=None),
    limit: int = Query(default=500, ge=1, le=5000),
    user=Depends(get_current_user),
):
    """Per-run cost dashboard data (P4-10): totals + outlier runs."""
    if user is None:
        return problem(401, "SESSION_REQUIRED", "Sign in to view costs.", instance="/api/v1/admin/costs")
    from app.services.cost import cost_alert_threshold, run_cost_usd

    with SessionLocal() as db:
        target_org = org_id or primary_org_id(db, user.id)
        if target_org is None:
            return {"org_id": None, "runs": 0, "total_cost_usd": 0.0, "outliers": []}
        role = user_role(db, user.id, target_org)
        if not require_role_at_least(role, "admin"):
            return problem(403, "INSUFFICIENT_ROLE", "Cost dashboard requires admin role in the organization.", instance="/api/v1/admin/costs")
        rows = (
            db.query(Run)
            .filter(Run.org_id == target_org)
            .order_by(Run.id.desc())
            .limit(limit)
            .all()
        )
        threshold = cost_alert_threshold()
        items = [
            {"run_id": r.id, "status": r.status, "cost_usd": round(run_cost_usd(r), 6),
             "created_at": r.created_at.isoformat() if r.created_at else None}
            for r in rows
        ]
        outliers = [i for i in items if i["cost_usd"] > threshold]
        total = round(sum(i["cost_usd"] for i in items), 6)
        return {
            "org_id": target_org,
            "runs": len(items),
            "total_cost_usd": total,
            "avg_cost_usd": round(total / len(items), 6) if items else 0.0,
            "threshold_usd": threshold,
            "outlier_count": len(outliers),
            "outliers": outliers,
            "runs_cost": items,
        }
