"""Human annotation API (P2-01).

POST /api/v1/annotations                 upsert one annotator's label
GET  /api/v1/runs/{id}/annotation-queue  reviews still needing labels
GET  /api/v1/annotations/agreement       pairwise Cohen's kappa report
"""

from __future__ import annotations

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.core.problems import problem
from app.db.models import Annotation, Review, Run
from app.db.session import SessionLocal
from app.engine.annotation import LABELS, cohen_kappa

router = APIRouter(prefix="/api/v1", tags=["v1-annotations"])
GUIDELINE_VERSION = "v1"


class AnnotationIn(BaseModel):
    review_id: int
    annotator_id: str
    label: str
    confidence: float | None = None
    notes: str | None = None
    guideline_version: str = GUIDELINE_VERSION


@router.post("/annotations", status_code=201)
def create_annotation(payload: AnnotationIn):
    if payload.label not in LABELS:
        return problem(422, "INVALID_LABEL", f"label must be one of {list(LABELS)}", instance="/api/v1/annotations")
    with SessionLocal() as db:
        if db.get(Review, payload.review_id) is None:
            return problem(404, "REVIEW_NOT_FOUND", f"No review with id {payload.review_id}.", instance="/api/v1/annotations")
        row = (
            db.query(Annotation)
            .filter(Annotation.review_id == payload.review_id, Annotation.annotator_id == payload.annotator_id)
            .one_or_none()
        )
        if row is None:
            row = Annotation(
                review_id=payload.review_id,
                annotator_id=payload.annotator_id,
                label=payload.label,
                confidence=payload.confidence,
                notes=payload.notes,
                guideline_version=payload.guideline_version,
            )
            db.add(row)
        else:
            row.label = payload.label
            row.confidence = payload.confidence
            row.notes = payload.notes
            row.guideline_version = payload.guideline_version
        db.commit()
        db.refresh(row)
        return {
            "annotation_id": row.id,
            "review_id": row.review_id,
            "annotator_id": row.annotator_id,
            "label": row.label,
            "guideline_version": row.guideline_version,
        }


@router.get("/runs/{run_id}/annotation-queue")
def annotation_queue(run_id: int, annotator_id: str | None = Query(default=None), limit: int = Query(default=100, ge=1, le=500)):
    with SessionLocal() as db:
        if db.get(Run, run_id) is None:
            return problem(404, "RUN_NOT_FOUND", f"No run with id {run_id}.", instance=f"/api/v1/runs/{run_id}/annotation-queue")
        query = db.query(Review).filter(Review.run_id == run_id)
        if annotator_id:
            labelled = (
                db.query(Annotation.review_id)
                .filter(Annotation.annotator_id == annotator_id)
                .subquery()
            )
            query = query.filter(Review.id.notin_(labelled))
        reviews = query.order_by(Review.id).limit(limit).all()
        return {
            "run_id": run_id,
            "annotator_id": annotator_id,
            "count": len(reviews),
            "items": [
                {
                    "review_id": r.id,
                    "platform": r.platform.value if hasattr(r.platform, "value") else str(r.platform),
                    "language": r.language,
                    "rating": r.rating,
                    "text": r.text,
                }
                for r in reviews
            ],
        }


@router.get("/annotations/agreement")
def annotation_agreement(guideline_version: str | None = Query(default=None)):
    with SessionLocal() as db:
        query = db.query(Annotation)
        if guideline_version:
            query = query.filter(Annotation.guideline_version == guideline_version)
        rows = query.all()
    by_review: dict[int, dict[str, str]] = {}
    distribution: dict[str, int] = {}
    for row in rows:
        by_review.setdefault(row.review_id, {})[row.annotator_id] = row.label
        distribution[row.label] = distribution.get(row.label, 0) + 1

    annotators = sorted({a for labels in by_review.values() for a in labels})
    pairwise = []
    for i, a in enumerate(annotators):
        for b in annotators[i + 1:]:
            pairs = [
                (labels[a], labels[b])
                for labels in by_review.values()
                if a in labels and b in labels
            ]
            if pairs:
                pairwise.append(
                    {
                        "annotator_a": a,
                        "annotator_b": b,
                        "n": len(pairs),
                        "kappa": cohen_kappa(pairs),
                        "agreement_rate": round(sum(1 for x, y in pairs if x == y) / len(pairs), 4),
                    }
                )
    return {
        "total_annotations": len(rows),
        "reviews_labelled": len(by_review),
        "label_distribution": distribution,
        "pairwise": pairwise,
    }
