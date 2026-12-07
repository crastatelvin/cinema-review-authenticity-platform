"""P1-23: top-3 reasons, evidence guarantee, run waterfall."""

import pytest
from fastapi.testclient import TestClient

from app.db.models import Movie, Platform, Review, ReviewFlag, ReviewSignal, Run
from app.engine.explanations import explain_review, run_waterfall
from app.main import app

KEY = {"x-api-key": "dev-key"}


def test_top3_reasons_ordered_by_contribution(monkeypatch):
    monkeypatch.setattr("app.engine.signals.predict_fake_probability", lambda t: 0.1)
    explained = explain_review(
        {"S1": 0.9, "S2": 1.0, "S3": 0.5, "S5": 0.2},
        {"S1": {"model": "m1"}, "S3": {"phrases": [{"phrase": "must watch"}]}},
        flags=[{"code": "template_phrase", "severity": "medium", "weight": 0.5, "evidence": {"phrases": [{"phrase": "must watch"}]}}],
    )
    reasons = explained["reasons"]
    assert len(reasons) == 3
    contributions = [r["contribution"] for r in reasons]
    assert contributions == sorted(contributions, reverse=True)
    template = next(r for r in reasons if r["code"] == "template_phrase")
    assert template["label"] == "PR template reuse"
    assert template["evidence"]


def test_risk_above_50_always_has_reason_evidence():
    # No flags at all: synthesized reason from the top signal must appear.
    explained = explain_review({"S1": 0.95}, {"S1": {"model": "interim"}}, flags=[])
    assert explained["risk"] > 50
    assert len(explained["reasons"]) >= 1
    assert explained["reasons"][0]["code"] == "deceptive_probability_high"
    assert explained["reasons"][0]["evidence"] == {"model": "interim"}


def test_low_risk_has_no_spurious_reasons():
    explained = explain_review({"S1": 0.0, "S3": 0.0}, {}, flags=[])
    assert explained["risk"] == 0.0
    assert explained["reasons"] == []


def test_waterfall_ranks_signals_by_mean_contribution():
    results = [
        ({"S1": 1.0, "S3": 0.0}, []),
        ({"S1": 0.5, "S3": 1.0}, []),
    ]
    # compute_signals-shaped pairs are also accepted as plain dicts:
    waterfall = run_waterfall([{"S1": 1.0, "S3": 0.0}, {"S1": 0.5, "S3": 1.0}])
    by_signal = {entry["signal"]: entry for entry in waterfall}
    assert by_signal["S1"]["reviews_available"] == 2
    assert by_signal["S1"]["mean_contribution"] > by_signal["S3"]["mean_contribution"]
    assert waterfall[0]["signal"] == "S1"


def test_api_reasons_guaranteed_for_high_risk(factory, monkeypatch):
    from app.api.routes import runs as runs_module

    monkeypatch.setattr(runs_module, "SessionLocal", factory)
    with factory() as db:
        movie = Movie(title="Explain Film")
        db.add(movie)
        db.flush()
        run = Run(input_type="name", input_value="Explain Film", status="completed", seed=42)
        db.add(run)
        db.flush()
        # High-risk signals but deliberately NO flag rows.
        review = Review(
            movie_id=movie.id, run_id=run.id, platform=Platform.tmdb, language="en",
            text="A review engineered to be high risk without any stored flags at all here.",
        )
        db.add(review)
        db.flush()
        db.add(ReviewSignal(review_id=review.id, signal="S1", value=0.95, confidence=0.5, available=True, evidence={"model": "interim"}))
        db.add(ReviewSignal(review_id=review.id, signal="S3", value=0.5, confidence=0.9, available=True, evidence={"phrases": [{"phrase": "must watch"}]}))
        db.commit()
        run_id, review_id = run.id, review.id

    client = TestClient(app, raise_server_exceptions=False)
    body = client.get(f"/api/v1/runs/{run_id}/reviews", headers=KEY).json()
    item = body["items"][0]
    assert item["risk"] > 50
    assert len(item["reasons"]) >= 1
    assert item["reasons"][0]["evidence"]

    detail = client.get(f"/api/v1/runs/{run_id}/reviews/{review_id}", headers=KEY).json()
    assert detail["flags"] == []
    assert len(detail["reasons"]) >= 1
