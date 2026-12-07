"""P2-04: temperature calibration + published reliability curve."""

import json
from pathlib import Path

from ml.training.calibrate import apply_temperature, fit_temperature, reliability_bins
from ml.training.train import expected_calibration_error

BACKEND = Path(__file__).resolve().parents[1]
MANIFEST = BACKEND / "artifacts" / "deception-tfidf-v1.manifest.json"
CARD = BACKEND.parent / "docs" / "model-cards" / "cineverity-deception-v1.md"


def test_fit_temperature_improves_nll_on_valid():
    # Overconfident probabilities: positives at 0.99, negatives at 0.01
    # but with some wrong extremes — softening (T>1) should win.
    y = [1, 1, 1, 0, 0, 0, 1, 0]
    probs = [0.99, 0.9, 0.6, 0.01, 0.1, 0.4, 0.05, 0.95]
    temperature = fit_temperature(y, probs)
    assert temperature > 1.0
    calibrated = [apply_temperature(p, temperature) for p in probs]
    assert expected_calibration_error(y, calibrated) <= expected_calibration_error(y, probs)


def test_apply_temperature_shrinks_toward_half_for_t_above_1():
    assert apply_temperature(0.9, 2.0) < 0.9
    assert apply_temperature(0.1, 2.0) > 0.1
    assert apply_temperature(0.3, 1.0) == 0.3


def test_reliability_bins_shape():
    bins = reliability_bins([0, 0, 1, 1], [0.05, 0.15, 0.85, 0.95])
    assert len(bins) == 10
    assert bins[0]["count"] == 1 and bins[0]["observed_freq"] == 0.0
    assert bins[9]["count"] == 1 and bins[9]["observed_freq"] == 1.0


def test_published_manifest_and_card():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    test_metrics = manifest["metrics"]["test"]
    assert test_metrics["ece_calibrated"] <= test_metrics["ece"]
    assert manifest["temperature"] != 1.0 or test_metrics["ece"] <= 0.08
    assert len(test_metrics["reliability"]) == 10
    card = CARD.read_text(encoding="utf-8")
    assert "Reliability curve" in card
    assert "temperature" in card.lower()
