"""P1-27/P2-01 pilot: 500 labeled reviews, two annotators, kappa reported.

Annotator A = generator ground truth (silver labels from the synthetic
corpus generator). Annotator B = independent engine rules (signals).
This exercises the full annotation pipeline (queue -> label ->
agreement) end-to-end; human confirmation annotators plug into the
same endpoints (docs/annotation-guideline.md).
"""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.db.models import Movie, Platform, Review, Run
from app.engine.signals import compute_signals
from app.main import app

KEY = {"x-api-key": "dev-key"}
CORPUS = Path(__file__).parent / "corpus" / "synthetic_india.jsonl"


def _engine_label(row, signals, flags):
    codes = {f.code for f in flags}
    if codes & {"exact_duplicate", "template_phrase", "rating_text_mismatch", "cross_script_duplicate", "near_duplicate"}:
        return "deceptive"
    return "organic"


def _truth_label(corpus_row):
    return "organic" if corpus_row["label"] in {"organic", "pre_release_burst"} else "deceptive"


def test_annotation_pilot_500(factory, monkeypatch):
    from app.api.routes import annotations as annotations_module

    monkeypatch.setattr(annotations_module, "SessionLocal", factory)
    monkeypatch.setattr("app.engine.signals.predict_fake_probability", lambda t: 0.1)

    corpus = [json.loads(line) for line in CORPUS.read_text(encoding="utf-8").splitlines()]
    # Stratified pilot: 100 reviews per generator label (deterministic
    # evenly-spaced picks), so every class is represented in the pilot.
    pilot = []
    for label in ("organic", "template_spam", "rating_mismatch", "duplicate_campaign", "pre_release_burst"):
        of_label = [r for r in corpus if r["label"] == label]
        step = max(1, len(of_label) // 100)
        pilot.extend(of_label[::step][:100])
    assert len(pilot) == 500

    with factory() as db:
        movie = Movie(title="Pilot Film")
        db.add(movie)
        db.flush()
        run = Run(input_type="name", input_value="Pilot Film", status="completed", seed=42)
        db.add(run)
        db.flush()
        review_ids = []
        for i, item in enumerate(pilot):
            review = Review(
                movie_id=movie.id,
                run_id=run.id,
                platform=Platform(item["platform"]) if item["platform"] in {p.value for p in Platform} else Platform.generic_web,
                language=item["language"],
                rating=item.get("rating"),
                text=item["text"],
                author_hash=f"pilot-{i}",
            )
            db.add(review)
            db.flush()
            review_ids.append(review.id)
        db.commit()
        run_id = run.id

    engine_rows = [
        {
            "platform": item["platform"],
            "text": item["text"],
            "rating": item.get("rating"),
            "rating_scale": "10",
            "author_hash": f"pilot-{i}",
            "language": item["language"],
            "script": "latin",
            "posted_at": None,
            "timestamp_precision": "approximate",
            "source_url": "https://example.com/corpus",
            "verified": None,
        }
        for i, item in enumerate(pilot)
    ]
    engine_results = compute_signals(engine_rows)

    client = TestClient(app, raise_server_exceptions=False)

    queue = client.get(f"/api/v1/runs/{run_id}/annotation-queue?annotator_id=annotator-a&limit=500", headers=KEY)
    assert queue.status_code == 200
    assert queue.json()["count"] == 500

    for item, review_id, (signals, flags) in zip(pilot, review_ids, engine_results):
        r1 = client.post(
            "/api/v1/annotations",
            json={"review_id": review_id, "annotator_id": "annotator-a", "label": _truth_label(item), "confidence": 0.9},
            headers=KEY,
        )
        assert r1.status_code == 201, r1.text
        r2 = client.post(
            "/api/v1/annotations",
            json={"review_id": review_id, "annotator_id": "annotator-b", "label": _engine_label(item, signals, flags), "confidence": 0.7},
            headers=KEY,
        )
        assert r2.status_code == 201, r2.text

    drained = client.get(f"/api/v1/runs/{run_id}/annotation-queue?annotator_id=annotator-a&limit=500", headers=KEY)
    assert drained.json()["count"] == 0

    agreement = client.get("/api/v1/annotations/agreement", headers=KEY).json()
    assert agreement["total_annotations"] == 1000
    assert len(agreement["pairwise"]) == 1
    pair = agreement["pairwise"][0]
    print(f"\nPilot agreement: kappa={pair['kappa']} agreement_rate={pair['agreement_rate']} n={pair['n']}")
    assert pair["n"] == 500
    assert pair["kappa"] is not None and pair["kappa"] >= 0.6
