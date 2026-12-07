"""P2-05: sentiment model gates, predictor behavior, S5 wiring."""

import json
from pathlib import Path

from app.engine.sentiment_predictor import load_sentiment_predictor
from app.engine.signals import compute_signals

BACKEND = Path(__file__).resolve().parents[1]
ARTIFACT = BACKEND / "artifacts" / "sentiment-tfidf-v1.joblib"
MANIFEST = BACKEND / "artifacts" / "sentiment-tfidf-v1.manifest.json"


def test_manifest_meets_f1_gate():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    test_metrics = manifest["metrics"]["test"]
    assert test_metrics["f1_macro"] >= 0.80
    assert test_metrics["f1_per_language"]["en"] >= 0.80
    assert test_metrics["f1_per_language"]["hinglish"] >= 0.80


def test_predictor_scores_polarity():
    predictor = load_sentiment_predictor(str(ARTIFACT))
    assert predictor is not None
    positive = predictor("ekdum mast zabardast film hai, kamaal ka interval block tha")
    negative = predictor("bakwas bekar faltu film hai, boring waste of time bilkul")
    assert positive > 0.3
    assert negative < -0.3


def test_signals_s5_uses_predictor_evidence():
    predictor = load_sentiment_predictor(str(ARTIFACT))
    rows = [
        {
            "platform": "bookmyshow",
            "text": "bakwas bekar faltu film hai, boring waste of time bilkul yeh",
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
    [(signals, flags)] = compute_signals(rows, sentiment_predictor=predictor)
    s5 = next(s for s in signals if s.signal == "S5")
    assert s5.evidence["lexicon"].startswith("model:")
    assert any(f.code == "rating_text_mismatch" for f in flags)


def test_signals_fall_back_to_lexicon_without_predictor(monkeypatch):
    monkeypatch.setattr("app.engine.signals.predict_fake_probability", lambda t: 0.1)
    rows = [
        {
            "platform": "bookmyshow",
            "text": "bakwas bekar faltu film hai",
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
    [(signals, _flags)] = compute_signals(rows)
    s5 = next(s for s in signals if s.signal == "S5")
    assert s5.evidence["lexicon"] == "hinglish-lexicon"
