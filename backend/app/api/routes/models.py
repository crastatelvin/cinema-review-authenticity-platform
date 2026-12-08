"""Model registry API (P2-12): register, list, approve/rollback."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.core.problems import problem
from app.db.session import SessionLocal
from app.security import get_current_user
from app.services.model_registry import approve_version, list_models, register_version

router = APIRouter(prefix="/api/v1/models", tags=["v1-models"])


class RegisterIn(BaseModel):
    name: str
    task: str
    version: str
    artifact_uri: str | None = None
    metrics: dict | None = None
    card_md: str | None = None


class ApproveIn(BaseModel):
    version: str
    approved_by: str


def _render(row) -> dict:
    return {
        "id": row.id,
        "name": row.name,
        "task": row.task,
        "version": row.version,
        "artifact_uri": row.artifact_uri,
        "metrics": row.metrics,
        "status": row.status,
        "approved_by": row.approved_by,
        "approved_at": row.approved_at.isoformat() if row.approved_at else None,
    }


@router.post("", status_code=201)
def register(payload: RegisterIn):
    with SessionLocal() as db:
        row = register_version(
            db,
            name=payload.name,
            task=payload.task,
            version=payload.version,
            artifact_uri=payload.artifact_uri,
            metrics=payload.metrics,
            card_md=payload.card_md,
        )
        return _render(row)


@router.get("")
def list_registered(name: str | None = Query(default=None), task: str | None = Query(default=None)):
    with SessionLocal() as db:
        return [_render(row) for row in list_models(db, name=name, task=task)]


@router.post("/{name}/{task}/approve")
def approve(name: str, task: str, payload: ApproveIn, user=Depends(get_current_user)):
    with SessionLocal() as db:
        try:
            row = approve_version(db, name=name, task=task, version=payload.version, approved_by=payload.approved_by)
        except ValueError as exc:
            return problem(422, "APPROVAL_REJECTED", str(exc), instance=f"/api/v1/models/{name}/{task}/approve")
        if row is None:
            return problem(404, "MODEL_VERSION_NOT_FOUND", f"No {name}/{task}@{payload.version} registered.", instance=f"/api/v1/models/{name}/{task}/approve")
        from app.services.audit import record as audit_record

        audit_record(db, org_id=None, actor_user_id=(user.id if user else None), actor_type="session" if user else "api_key", action="model.approved", target_type="model_version", target_id=row.id, metadata={"name": name, "task": task, "version": payload.version})
        return _render(row)
