"""Replay/backfill (P2-19): rescore a run from stored reviews/signals.

Writes a NEW run_scores row (previous current demoted to superseded);
reviews, signals and original score rows are never mutated.
"""

from __future__ import annotations

from app.db.models import Review, ReviewFlag, ReviewSignal, Run, RunScore, Title
from app.engine.aggregation import aggregate_run
from app.services.run_execution import aggregation_context


def _load_agg_reviews(db, run_id: int) -> list[dict]:
    reviews = db.query(Review).filter(Review.run_id == run_id).order_by(Review.id).all()
    if not reviews:
        return []
    ids = [r.id for r in reviews]
    signals_by_review: dict[int, dict[str, float]] = {}
    for review_id, signal, value in (
        db.query(ReviewSignal.review_id, ReviewSignal.signal, ReviewSignal.value)
        .filter(ReviewSignal.review_id.in_(ids), ReviewSignal.available.is_(True))
        .all()
    ):
        signals_by_review.setdefault(review_id, {})[signal] = value
    agg = []
    for review in reviews:
        agg.append(
            {
                "platform": review.platform.value if hasattr(review.platform, "value") else str(review.platform),
                "author_hash": review.author_hash,
                "rating": review.rating,
                "verified": review.verified,
                "language": review.language,
                "posted_at": review.posted_at,
                "timestamp_precision": review.timestamp_precision,
                "release_relative_hours": review.release_relative_hours,
                "signals": signals_by_review.get(review.id, {}),
                "text": review.text,
            }
        )
    return agg


def replay_run(db, run_id: int, bootstrap_iterations: int = 1000) -> dict | None:
    """Rescore one run; returns the new score summary or None if unknown.

    Insufficient-coverage runs return a summary with risk_overall=None
    and write no score row (run_scores.risk_overall is NOT NULL).
    """
    run = db.get(Run, run_id)
    if run is None:
        return None
    title = db.get(Title, run.title_id) if run.title_id else None
    context = aggregation_context(db, run, title)
    agg_reviews = _load_agg_reviews(db, run_id)
    aggregation = aggregate_run(
        agg_reviews,
        expected_language=context["expected_language"],
        seed=run.seed or 42,
        bootstrap_iterations=bootstrap_iterations,
        expected_per_hour=context["expected_per_hour"],
        rating_baseline=context["rating_baseline"],
        rival_titles=context["rival_titles"],
    )
    result = {
        "run_id": run_id,
        "status": aggregation["status"],
        "risk_overall": aggregation["risk_overall"],
        "ci_low": aggregation["ci_low"],
        "ci_high": aggregation["ci_high"],
        "band": aggregation["band"],
        "replayed": False,
        "run_score_id": None,
    }
    if aggregation["risk_overall"] is None:
        return result
    db.query(RunScore).filter(RunScore.run_id == run_id).update({"is_current": False})
    score_row = RunScore(
        run_id=run_id,
        weights_version=aggregation["weights_version"],
        risk_overall=aggregation["risk_overall"],
        ci_low=aggregation["ci_low"],
        ci_high=aggregation["ci_high"],
        is_current=True,
    )
    db.add(score_row)
    db.commit()
    db.refresh(score_row)
    result["replayed"] = True
    result["run_score_id"] = score_row.id
    return result
