"""Scoped API keys + usage metering (P3-03)."""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from app.db.models import ApiKey, UsageEvent

ALL_SCOPES = {
    "runs:create",
    "runs:read",
    "reviews:read",
    "export:read",
    "models:read",
    "annotations:write",
    "orgs:read",
    "orgs:write",
}

KEY_PREFIX = "cv_live_"


def _hash_key(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def create_api_key(db, *, org_id: int, user_id: int | None, name: str, scopes: list[str], quota_daily: int = 1000, expires_days: int | None = None) -> tuple[ApiKey, str]:
    raw = KEY_PREFIX + secrets.token_urlsafe(32)
    row = ApiKey(
        org_id=org_id,
        user_id=user_id,
        name=name,
        key_prefix=raw[:16],
        key_hash=_hash_key(raw),
        scopes=scopes,
        quota_daily=quota_daily,
        expires_at=(datetime.now(timezone.utc) + timedelta(days=expires_days)) if expires_days else None,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row, raw


def find_api_key(db, raw_key: str) -> ApiKey | None:
    if not raw_key or not raw_key.startswith(KEY_PREFIX):
        return None
    row = db.query(ApiKey).filter(ApiKey.key_hash == _hash_key(raw_key)).one_or_none()
    if row is None or row.revoked_at is not None:
        return None
    if row.expires_at is not None and row.expires_at < datetime.now(timezone.utc):
        return None
    return row


def record_usage(db, key: ApiKey, event_type: str = "api_request", units: int = 1, run_id: int | None = None) -> UsageEvent:
    event = UsageEvent(org_id=key.org_id, api_key_id=key.id, event_type=event_type, units=units, run_id=run_id)
    db.add(event)
    key.last_used_at = datetime.now(timezone.utc)
    db.commit()
    return event


def quota_exceeded(db, key: ApiKey) -> bool:
    start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    used = (
        db.query(UsageEvent)
        .filter(UsageEvent.api_key_id == key.id, UsageEvent.created_at >= start)
        .count()
    )
    return used >= key.quota_daily


def revoke_key(db, key: ApiKey) -> None:
    key.revoked_at = datetime.now(timezone.utc)
    db.commit()
