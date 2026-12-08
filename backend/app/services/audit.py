"""Audit logging (P3-11): sensitive actions recorded with actor + target."""

from __future__ import annotations


def record(db, *, org_id, actor_user_id, actor_type, action, target_type=None, target_id=None, metadata=None) -> None:
    """Best-effort audit write in the caller's transaction (commits)."""
    from app.db.models import AuditLog

    try:
        db.add(
            AuditLog(
                org_id=org_id,
                actor_user_id=actor_user_id,
                actor_type=actor_type,
                action=action,
                target_type=target_type,
                target_id=str(target_id) if target_id is not None else None,
                metadata_=metadata,
            )
        )
        db.commit()
    except Exception:
        db.rollback()
