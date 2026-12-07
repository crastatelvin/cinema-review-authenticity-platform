"""Sentiment predictor loading (P2-05): active artifact -> text score."""

from __future__ import annotations

import os
import threading

_cache: dict[tuple[str, float], object] = {}
_cache_lock = threading.Lock()


class SentimentPredictor:
    def __init__(self, pipeline, model_label: str) -> None:
        self._pipeline = pipeline
        self.model_label = model_label
        self._classes = list(pipeline.classes_)

    def __call__(self, text: str) -> float:
        proba = self._pipeline.predict_proba([text])[0]
        score = 0.0
        for cls, p in zip(self._classes, proba):
            if cls == "pos":
                score += float(p)
            elif cls == "neg":
                score -= float(p)
        return max(-1.0, min(1.0, score))


def load_sentiment_predictor(artifact_uri: str) -> SentimentPredictor | None:
    if not artifact_uri or not os.path.exists(artifact_uri):
        return None
    key = (artifact_uri, os.path.getmtime(artifact_uri))
    with _cache_lock:
        if key in _cache:
            return _cache[key]  # type: ignore[return-value]
    try:
        import joblib

        bundle = joblib.load(artifact_uri)
        predictor = SentimentPredictor(bundle["pipeline"], f"model:{os.path.basename(artifact_uri)}")
    except Exception:
        return None
    with _cache_lock:
        _cache[key] = predictor
    return predictor


def sentiment_predictor_for_model(model_row) -> SentimentPredictor | None:
    if model_row is None:
        return None
    return load_sentiment_predictor(model_row.artifact_uri or "")
