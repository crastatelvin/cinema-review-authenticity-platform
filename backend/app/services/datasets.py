"""Dataset snapshots (P3-09): versioned run exports with manifest hashes."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

from app.db.models import Dataset, DatasetItem, Review, ReviewSignal, Run


def _payloads_for_run(db, run_id: int) -> list[dict]:
    reviews = db.query(Review).filter(Review.run_id == run_id).order_by(Review.id).all()
    ids = [r.id for r in reviews]
    signals_by_review: dict[int, dict[str, float]] = {}
    if ids:
        for review_id, signal, value in (
            db.query(ReviewSignal.review_id, ReviewSignal.signal, ReviewSignal.value)
            .filter(ReviewSignal.review_id.in_(ids), ReviewSignal.available.is_(True))
            .all()
        ):
            signals_by_review.setdefault(review_id, {})[signal] = value
    payloads = []
    for review in reviews:
        payloads.append(
            {
                "review_id": review.id,
                "platform": review.platform.value if hasattr(review.platform, "value") else str(review.platform),
                "language": review.language,
                "script": review.script,
                "rating": review.rating,
                "verified": review.verified,
                "posted_at": review.posted_at.isoformat() if review.posted_at else None,
                "text": review.text,
                "signals": signals_by_review.get(review.id, {}),
            }
        )
    return payloads


def snapshot_hash(payloads: list[dict]) -> str:
    canonical = json.dumps(payloads, sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(canonical).hexdigest()


def create_snapshot(db, *, org_id: int | None, user_id: int | None, run_id: int, name: str, version: str = "v1", description: str | None = None) -> Dataset:
    run = db.get(Run, run_id)
    payloads = _payloads_for_run(db, run_id)
    manifest = {
        "source_run_id": run_id,
        "n_items": len(payloads),
        "sha256": snapshot_hash(payloads),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "input_value": run.input_value if run else None,
    }
    dataset = Dataset(
        org_id=org_id,
        name=name,
        version=version,
        description=description,
        manifest=manifest,
        created_by=user_id,
    )
    db.add(dataset)
    db.flush()
    for payload in payloads:
        db.add(DatasetItem(dataset_id=dataset.id, review_id=payload["review_id"], payload=payload))
    db.commit()
    db.refresh(dataset)
    return dataset


def dataset_items(db, dataset_id: int) -> list[dict]:
    rows = (
        db.query(DatasetItem)
        .filter(DatasetItem.dataset_id == dataset_id)
        .order_by(DatasetItem.id)
        .all()
    )
    return [r.payload for r in rows]
