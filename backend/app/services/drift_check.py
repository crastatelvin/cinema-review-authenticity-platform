"""DB-backed drift check over recent run scores (P2-15)."""

from __future__ import annotations

from app.db.models import Run, RunScore
from app.engine.drift import drift_report
from ml.training.train import expected_calibration_error


def check_score_drift(db, window: int = 20) -> dict:
    """Compare the latest window of run scores against the prior window."""
    scores = (
        db.query(RunScore.risk_overall)
        .filter(RunScore.is_current.is_(True))
        .order_by(RunScore.computed_at.desc(), RunScore.id.desc())
        .limit(window * 2)
        .all()
    )
    values = [float(row[0]) for row in scores if row[0] is not None]
    if len(values) < 40:
        return {"psi": None, "alerts": [], "n_expected": 0, "n_actual": 0, "status": "insufficient_history"}
    actual = values[:window]
    expected = values[window:]
    report = drift_report(expected, actual)
    report["status"] = "alert" if report["alerts"] else "ok"
    return report


def check_calibration_drift(db, limit: int = 500) -> dict:
    """ECE of S1 against human annotations (recent labeled reviews)."""
    from app.db.models import Annotation, ReviewSignal

    rows = (
        db.query(ReviewSignal.value, Annotation.label)
        .join(Annotation, Annotation.review_id == ReviewSignal.review_id)
        .filter(ReviewSignal.signal == "S1")
        .order_by(Annotation.created_at.desc())
        .limit(limit)
        .all()
    )
    if len(rows) < 30:
        return {"ece": None, "n": len(rows), "status": "insufficient_labels"}
    y_true = [1 if label == "deceptive" else 0 for _value, label in rows]
    probs = [float(value) for value, _label in rows]
    ece = expected_calibration_error(y_true, probs)
    return {
        "ece": ece,
        "n": len(rows),
        "status": "alert" if ece > 0.10 else "ok",
    }
