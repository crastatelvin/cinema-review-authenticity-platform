"""Scoped API key management (P3-03). Session-authenticated."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.problems import problem
from app.db.models import ApiKey
from app.db.session import SessionLocal
from app.security import get_current_user
from app.services.api_keys import ALL_SCOPES, create_api_key, revoke_key
from app.services.org_service import primary_org_id, require_role_at_least, user_role

router = APIRouter(prefix="/api/v1/api-keys", tags=["v1-api-keys"])


class CreateKeyIn(BaseModel):
    name: str
    scopes: list[str]
    quota_daily: int = 1000


def _render(row: ApiKey) -> dict:
    return {
        "id": row.id,
        "org_id": row.org_id,
        "name": row.name,
        "key_prefix": row.key_prefix,
        "scopes": row.scopes,
        "quota_daily": row.quota_daily,
        "last_used_at": row.last_used_at.isoformat() if row.last_used_at else None,
        "revoked": row.revoked_at is not None,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


@router.post("", status_code=201)
def create_key(payload: CreateKeyIn, user=Depends(get_current_user)):
    if user is None:
        return problem(401, "SESSION_REQUIRED", "Sign in to manage API keys.", instance="/api/v1/api-keys")
    unknown = set(payload.scopes) - ALL_SCOPES
    if unknown:
        return problem(422, "INVALID_SCOPE", f"Unknown scopes: {sorted(unknown)}", instance="/api/v1/api-keys")
    with SessionLocal() as db:
        org_id = primary_org_id(db, user.id)
        if org_id is None:
            return problem(422, "NO_ORG", "User has no organization.", instance="/api/v1/api-keys")
        row, raw = create_api_key(
            db, org_id=org_id, user_id=user.id, name=payload.name, scopes=payload.scopes, quota_daily=payload.quota_daily
        )
        from app.services.audit import record as audit_record

        audit_record(db, org_id=org_id, actor_user_id=user.id, actor_type="session", action="api_key.created", target_type="api_key", target_id=row.id, metadata={"name": row.name, "scopes": row.scopes})
        body = _render(row)
        body["key"] = raw  # shown exactly once
        return body


@router.get("")
def list_keys(user=Depends(get_current_user)):
    if user is None:
        return problem(401, "SESSION_REQUIRED", "Sign in to list API keys.", instance="/api/v1/api-keys")
    with SessionLocal() as db:
        org_id = primary_org_id(db, user.id)
        if org_id is None:
            return {"keys": []}
        rows = db.query(ApiKey).filter(ApiKey.org_id == org_id).order_by(ApiKey.id).all()
        return {"keys": [_render(r) for r in rows]}


@router.post("/{key_id}/revoke")
def revoke(key_id: int, user=Depends(get_current_user)):
    if user is None:
        return problem(401, "SESSION_REQUIRED", "Sign in to revoke API keys.", instance="/api/v1/api-keys")
    with SessionLocal() as db:
        row = db.get(ApiKey, key_id)
        if row is None or user_role(db, user.id, row.org_id) is None:
            return problem(404, "KEY_NOT_FOUND", f"No API key with id {key_id}.", instance=f"/api/v1/api-keys/{key_id}/revoke")
        if not require_role_at_least(user_role(db, user.id, row.org_id), "admin"):
            return problem(403, "INSUFFICIENT_ROLE", "Revoking keys requires admin role.", instance=f"/api/v1/api-keys/{key_id}/revoke")
        revoke_key(db, row)
        from app.services.audit import record as audit_record

        audit_record(db, org_id=row.org_id, actor_user_id=user.id, actor_type="session", action="api_key.revoked", target_type="api_key", target_id=row.id)
        return _render(row)
