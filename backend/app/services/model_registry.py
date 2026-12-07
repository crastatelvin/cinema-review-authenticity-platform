"""Model registry service (P2-12): register, approve (supersede), rollback."""

from __future__ import annotations

from datetime import datetime, timezone

from app.db.models import ModelVersion


def register_version(db, *, name: str, task: str, version: str, artifact_uri: str | None = None, metrics: dict | None = None, card_md: str | None = None) -> ModelVersion:
    existing = (
        db.query(ModelVersion)
        .filter(ModelVersion.name == name, ModelVersion.task == task, ModelVersion.version == version)
        .one_or_none()
    )
    if existing is not None:
        return existing
    row = ModelVersion(
        name=name,
        task=task,
        version=version,
        artifact_uri=artifact_uri,
        metrics=metrics,
        card_md=card_md,
        status="candidate",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def approve_version(db, *, name: str, task: str, version: str, approved_by: str) -> ModelVersion | None:
    """Approve a version, superseding the previously approved one.

    Approving an older version is the rollback path (P2-12).
    """
    if not approved_by or not approved_by.strip():
        raise ValueError("approval requires an identified approver (approved_by)")
    target = (
        db.query(ModelVersion)
        .filter(ModelVersion.name == name, ModelVersion.task == task, ModelVersion.version == version)
        .one_or_none()
    )
    if target is None:
        return None
    if not (target.card_md or "").strip():
        raise ValueError("model card (card_md) is required before approval")
    previous = (
        db.query(ModelVersion)
        .filter(
            ModelVersion.name == name,
            ModelVersion.task == task,
            ModelVersion.status == "approved",
            ModelVersion.id != target.id,
        )
        .all()
    )
    for row in previous:
        row.status = "superseded"
    target.status = "approved"
    target.approved_by = approved_by
    target.approved_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(target)
    return target


def get_active_model(db, name: str, task: str) -> ModelVersion | None:
    return (
        db.query(ModelVersion)
        .filter(ModelVersion.name == name, ModelVersion.task == task, ModelVersion.status == "approved")
        .order_by(ModelVersion.approved_at.desc())
        .first()
    )


def list_models(db, name: str | None = None, task: str | None = None) -> list[ModelVersion]:
    query = db.query(ModelVersion)
    if name:
        query = query.filter(ModelVersion.name == name)
    if task:
        query = query.filter(ModelVersion.task == task)
    return query.order_by(ModelVersion.name, ModelVersion.task, ModelVersion.created_at).all()
