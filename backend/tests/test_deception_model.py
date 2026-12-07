"""P2-03: deception classifier v1 — held-out gates + predictor wiring."""

import json
from pathlib import Path

from app.db.models import Review, ReviewSignal, Run, Title
from app.engine.deception_predictor import load_predictor
from app.engine.signals import compute_signals
from app.scrapers.base import NormalizedReview
from app.services import model_registry, run_execution

BACKEND = Path(__file__).resolve().parents[1]
ARTIFACT = BACKEND / "artifacts" / "deception-tfidf-v1.joblib"
MANIFEST = BACKEND / "artifacts" / "deception-tfidf-v1.manifest.json"


def test_committed_artifact_meets_acceptance_gates():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    test_metrics = manifest["metrics"]["test"]
    assert test_metrics["auc"] >= 0.85
    assert test_metrics["ece"] <= 0.08
    assert ARTIFACT.exists() and ARTIFACT.stat().st_size > 0


def test_predictor_separates_template_from_organic():
    predictor = load_predictor(str(ARTIFACT))
    assert predictor is not None
    spam = predictor("Blockbuster of the year must watch full paisa vasool dhamaka guaranteed show")
    organic = predictor("The quiet drama unfolds slowly but the performances carry it home beautifully")
    assert spam > 0.5 > organic


def test_signals_use_predictor_with_artifact_evidence():
    predictor = load_predictor(str(ARTIFACT))
    rows = [
        {
            "platform": "tmdb",
            "text": "Blockbuster of the year must watch full paisa vasool dhamaka guaranteed show",
            "rating": 10.0,
            "rating_scale": "10",
            "author_hash": "x",
            "language": "hinglish",
            "script": "latin",
            "posted_at": None,
            "timestamp_precision": "approximate",
            "source_url": "https://example.com/1",
            "verified": None,
        }
    ]
    [(signals, _flags)] = compute_signals(rows, deception_predictor=predictor)
    s1 = next(s for s in signals if s.signal == "S1")
    assert s1.confidence == 0.8
    assert s1.evidence["model"].startswith("artifact:")
    assert s1.value > 0.5


class _Stub:
    platform = "tmdb"

    async def fetch_reviews(self, query):
        return [
            NormalizedReview(
                platform="tmdb",
                text="Blockbuster of the year must watch full paisa vasool dhamaka guaranteed show",
                rating=10.0,
                source_url="https://example.com/1",
            )
        ]


class _NoRedis:
    def xadd(self, *a, **k):
        pass


def test_executor_uses_approved_artifact(factory, monkeypatch):
    monkeypatch.setattr(run_execution, "SessionLocal", factory)
    monkeypatch.setattr(run_execution, "_redis_client", lambda: _NoRedis())
    monkeypatch.setattr(run_execution, "_source_class", lambda key: _Stub if key == "tmdb" else None)
    monkeypatch.setattr("app.services.analysis_service.predict_fake_probability", lambda t: 0.1)

    with factory() as db:
        model_registry.register_version(
            db, name="cineverity-deception", task="deception", version="v1", artifact_uri=str(ARTIFACT), card_md="# model card"
        )
        model_registry.approve_version(db, name="cineverity-deception", task="deception", version="v1", approved_by="test")
        title = Title(name="Model Film", original_language="en", year=2023)
        db.add(title)
        db.flush()
        run = Run(title_id=title.id, input_type="name", input_value="Model Film", status="queued", seed=42)
        db.add(run)
        db.commit()
        run_id = run.id

    assert run_execution.execute_run(run_id) == "completed"
    with factory() as db:
        run = db.get(Run, run_id)
        assert run.stats["model_versions"]["deception"] == "cineverity-deception@v1"
        review = db.query(Review).filter(Review.run_id == run_id).one()
        s1 = (
            db.query(ReviewSignal)
            .filter(ReviewSignal.review_id == review.id, ReviewSignal.signal == "S1")
            .one()
        )
        assert s1.evidence["model"].startswith("artifact:")
        assert s1.confidence == 0.8
