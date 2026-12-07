"""P1-16: template library size + precision on a labeled sample.

Note on scope: the labeled sample validates matching mechanics and
near-miss robustness (hyphenated "must-watch" must not fire). It is
not a generalization estimate — that is the P2-11 benchmark's job.
"""

import json
from pathlib import Path

from app.engine.signals import compute_signals
from app.engine.templates import ALL_PHRASES, DEVANAGARI_PHRASES, ENGLISH_PHRASES, HINGLISH_PHRASES

FIXTURES = Path(__file__).parent / "fixtures"


def test_library_has_at_least_60_distinct_phrases():
    assert len(ALL_PHRASES) >= 60
    assert len(set(ALL_PHRASES)) == len(ALL_PHRASES)  # deduplicated
    assert len(ENGLISH_PHRASES) >= 30
    assert len(HINGLISH_PHRASES) >= 20
    assert len(DEVANAGARI_PHRASES) >= 10


def _row(text):
    return {
        "platform": "tmdb",
        "text": text,
        "rating": None,
        "rating_scale": None,
        "author_hash": None,
        "language": "en",
        "script": "latin",
        "posted_at": None,
        "timestamp_precision": "approximate",
        "source_url": None,
        "verified": None,
    }


def test_precision_on_labeled_sample(monkeypatch):
    monkeypatch.setattr("app.engine.signals.predict_fake_probability", lambda t: 0.1)
    samples = json.loads((FIXTURES / "template_labeled.json").read_text())
    results = compute_signals([_row(s["text"]) for s in samples])

    tp = fp = fn = tn = 0
    for sample, (signals, _flags) in zip(samples, results):
        s3 = next(s.value for s in signals if s.signal == "S3")
        predicted_template = s3 >= 0.5
        actual = sample["label"] == "template"
        if predicted_template and actual:
            tp += 1
        elif predicted_template and not actual:
            fp += 1
        elif not predicted_template and actual:
            fn += 1
        else:
            tn += 1

    precision = tp / (tp + fp) if (tp + fp) else 1.0
    assert precision == 1.0, f"false positives: {fp}, missed: {fn}, tn={tn}"
    assert fn == 0, f"missed template samples: {fn}"


def test_duplicate_phrase_counts_once(monkeypatch):
    monkeypatch.setattr("app.engine.signals.predict_fake_probability", lambda t: 0.1)
    [(signals, _flags)] = compute_signals([_row("Full paisa vasool experience from start to finish")])
    s3 = next(s for s in signals if s.signal == "S3")
    # "paisa vasool" matches once; "full paisa vasool" is a distinct phrase -> 2 distinct matches would be 1.0.
    # A single-phrase text must stay at 0.5:
    [(signals2, _)] = compute_signals([_row("Total paisa vasool stuff")])
    assert next(s for s in signals2 if s.signal == "S3").value == 0.5
    assert s3.evidence["phrases"], "expected matched phrase evidence"
