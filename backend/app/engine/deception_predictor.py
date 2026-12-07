"""Deception predictor loading (P2-03).

Resolves the active approved deception model (registry, P2-12) to a
callable ``text -> probability``. Falls back to the interim toxicity
proxy in signals.py when no approved artifact is available — the
executor never fails a run over model loading.
"""

from __future__ import annotations

import math
import os
import threading

_cache: dict[tuple[str, float], object] = {}
_cache_lock = threading.Lock()


def apply_temperature(probability: float, temperature: float) -> float:
    if temperature == 1.0:
        return probability
    p = min(max(probability, 1e-9), 1 - 1e-9)
    logit = math.log(p / (1 - p)) / temperature
    return 1 / (1 + math.exp(-logit))


class ArtifactPredictor:
    def __init__(self, pipeline, temperature: float, model_label: str) -> None:
        self._pipeline = pipeline
        self._temperature = temperature
        self.model_label = model_label

    def __call__(self, text: str) -> float:
        prob = float(self._pipeline.predict_proba([text])[0][1])
        return apply_temperature(prob, self._temperature)


def load_predictor(artifact_uri: str) -> ArtifactPredictor | None:
    if not artifact_uri or not os.path.exists(artifact_uri):
        return None
    key = (artifact_uri, os.path.getmtime(artifact_uri))
    with _cache_lock:
        if key in _cache:
            return _cache[key]  # type: ignore[return-value]
    try:
        import joblib

        bundle = joblib.load(artifact_uri)
        predictor = ArtifactPredictor(
            bundle["pipeline"],
            float(bundle.get("temperature", 1.0)),
            f"artifact:{os.path.basename(artifact_uri)}",
        )
    except Exception:
        return None
    with _cache_lock:
        _cache[key] = predictor
    return predictor


def predictor_for_model(model_row) -> ArtifactPredictor | None:
    if model_row is None:
        return None
    return load_predictor(model_row.artifact_uri or "")
