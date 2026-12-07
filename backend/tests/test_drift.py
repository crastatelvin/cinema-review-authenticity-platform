"""P2-15: PSI drift + calibration drift trip on synthetic shifts."""

from datetime import datetime, timedelta, timezone

from app.db.models import Annotation, Movie, Platform, Review, ReviewSignal, Run, RunScore
from app.engine.drift import drift_report, population_stability_index
from app.services.drift_check import check_calibration_drift, check_score_drift

NOW = datetime.now(timezone.utc)


def test_psi_stable_for_same_distribution():
    expected = [float(i % 50) for i in range(200)]
    actual = [float((i * 7) % 50) for i in range(200)]
    psi = population_stability_index(expected, actual)
    assert psi is not None and psi < 0.1


def test_psi_trips_on_shifted_distribution():
    expected = [10.0] * 100 + [20.0] * 100
    actual = [80.0] * 100 + [90.0] * 100
    report = drift_report(expected, actual)
    assert report["psi"] > 0.2
    assert any(a["metric"] == "score_psi" for a in report["alerts"])


def test_psi_unavailable_with_little_data():
    assert population_stability_index([1.0] * 5, [2.0] * 5) is None


def _seed_runs(factory, scores):
    ids = []
    with factory() as db:
        for i, score in enumerate(scores):
            run = Run(input_type="name", input_value=f"Drift {i}", status="completed", seed=42)
            db.add(run)
            db.flush()
            db.add(
                RunScore(
                    run_id=run.id,
                    weights_version="w-priors-v1",
                    risk_overall=score,
                    is_current=True,
                )
            )
            ids.append(run.id)
        db.commit()
    return ids


def test_score_drift_check_alerts_on_shift(factory):
    _seed_runs(factory, [15.0] * 20 + [85.0] * 20)  # older low, newer high
    with factory() as db:
        report = check_score_drift(db, window=20)
    assert report["status"] == "alert"
    assert report["psi"] > 0.2


def test_calibration_drift_detects_miscalibration(factory):
    with factory() as db:
        movie = Movie(title="Calib Film")
        db.add(movie)
        db.flush()
        run = Run(input_type="name", input_value="Calib Film", status="completed", seed=42)
        db.add(run)
        db.flush()
        for i in range(40):
            review = Review(
                movie_id=movie.id,
                run_id=run.id,
                platform=Platform.tmdb,
                language="en",
                text=f"calibration review {i} with enough words to store properly",
            )
            db.add(review)
            db.flush()
            # S1 says 0.95 (deceptive) but humans say organic -> miscalibrated.
            db.add(ReviewSignal(review_id=review.id, signal="S1", value=0.95, confidence=0.8, available=True))
            db.add(
                Annotation(
                    review_id=review.id,
                    annotator_id="human-1",
                    label="organic",
                    guideline_version="v1",
                )
            )
        db.commit()
    with factory() as db:
        report = check_calibration_drift(db)
    assert report["status"] == "alert"
    assert report["ece"] > 0.10
