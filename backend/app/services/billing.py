"""Plans + quota enforcement (P3-13)."""

from __future__ import annotations

from datetime import datetime, timezone

from app.db.models import Run

PLANS: dict[str, dict] = {
    "free": {"label": "Free", "runs_per_day": 10},
    "pro": {"label": "Pro", "runs_per_day": 500},
    "team": {"label": "Team", "runs_per_day": 5000},
}


def plan_for_org(db, org_id: int | None) -> dict:
    if org_id is None:
        return {"name": "free", **PLANS["free"]}
    from app.db.models import Org

    org = db.get(Org, org_id)
    name = (org.plan if org and org.plan in PLANS else "free")
    return {"name": name, **PLANS[name]}


def runs_today(db, org_id: int) -> int:
    start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    return (
        db.query(Run)
        .filter(Run.org_id == org_id, Run.created_at >= start)
        .count()
    )


def plan_limit_exceeded(db, org_id: int | None) -> bool:
    if org_id is None:
        return False
    return runs_today(db, org_id) >= plan_for_org(db, org_id)["runs_per_day"]
