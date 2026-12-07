"""Minimal v2 run execution (P1-04).

Runs the existing collection/analysis pipeline against a v2 ``runs``
row and records status + headline stats. Stage orchestration with
Redis Streams events replaces this function's internals in P1-05;
review-level persistence lands in P1-14. Kept deliberately thin so
POST /api/v1/runs is never a dead endpoint.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import structlog

from app.db.models import Run
from app.db.session import SessionLocal
from app.services.analysis_service import analyze_reviews, collect_reviews

logger = structlog.get_logger(__name__)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def execute_run(run_id: int) -> str:
    with SessionLocal() as db:
        run = db.get(Run, run_id)
        if run is None:
            logger.warning("run_not_found", run_id=run_id)
            return "missing"
        run.status = "running"
        run.started_at = _now()
        db.commit()
        try:
            rows, source_failures, provider_ratings = asyncio.run(collect_reviews(run.input_value))
            if not rows:
                raise ValueError(
                    "No reviews fetched from configured sources for the provided input. "
                    f"Source failures: {source_failures}"
                )
            analysis = analyze_reviews(rows)
            run.stats = {
                "reviews": len(rows),
                "authenticity_score": analysis.get("authenticity_score"),
                "source_failures": source_failures,
                **({"provider_ratings": provider_ratings} if provider_ratings else {}),
            }
            run.status = "completed"
            run.finished_at = _now()
            db.commit()
            return "completed"
        except Exception as exc:
            run.status = "failed"
            run.stats = {"error": str(exc)}
            run.finished_at = _now()
            db.commit()
            logger.warning("run_failed", run_id=run_id, error=str(exc))
            return "failed"
