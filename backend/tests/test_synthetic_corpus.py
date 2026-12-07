"""P1-44: synthetic corpus integrity + engine behavior + traps stay clean."""

import json
from collections import Counter
from pathlib import Path

import pytest

from app.engine.scoring import score_review
from app.engine.signals import compute_signals

CORPUS = Path(__file__).parent / "corpus" / "synthetic_india.jsonl"
TRAPS = Path(__file__).parent / "corpus" / "traps.jsonl"


def _load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _engine_rows(corpus_rows: list[dict]) -> list[dict]:
    return [
        {
            "platform": r.get("platform", "tmdb"),
            "text": r["text"],
            "rating": r.get("rating"),
            "rating_scale": "10",
            "author_hash": r.get("author_id"),
            "language": r.get("language", "en"),
            "script": "latin",
            "posted_at": None,
            "timestamp_precision": "approximate",
            "source_url": "https://example.com/corpus",
            "verified": None,
        }
        for r in corpus_rows
    ]


@pytest.fixture(autouse=True)
def _stub_fake(monkeypatch):
    monkeypatch.setattr("app.engine.signals.predict_fake_probability", lambda t: 0.1)


def test_corpus_integrity():
    rows = _load(CORPUS)
    assert len(rows) == 2000
    labels = Counter(r["label"] for r in rows)
    assert labels == {
        "organic": 1000,
        "template_spam": 400,
        "rating_mismatch": 200,
        "duplicate_campaign": 200,
        "pre_release_burst": 200,
    }
    assert {"en", "hinglish"} <= set(Counter(r["language"] for r in rows))
    assert all(len(r["text"]) >= 10 for r in rows)


def test_generator_is_deterministic():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "generate_corpus",
        Path(__file__).resolve().parents[1] / "scripts" / "generate_corpus.py",
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    first = module.generate(2000, 42)
    second = module.generate(2000, 42)
    assert first == second
    assert first[0]["text"] == _load(CORPUS)[0]["text"]


def test_engine_behavior_by_label():
    rows = _load(CORPUS)
    # Full corpus: duplicate campaigns only co-occur when all copies are
    # present (a subsample slice splits them apart and understates S2).
    sample = rows
    results = compute_signals(_engine_rows(sample))

    def signal_value(signals, code):
        return next((s.value for s in signals if s.signal == code), None)

    by_label: dict[str, list] = {}
    for row, (signals, _flags) in zip(sample, results):
        by_label.setdefault(row["label"], []).append(signals)

    template_hits = sum(1 for s in by_label["template_spam"] if (signal_value(s, "S3") or 0) >= 0.5)
    assert template_hits / len(by_label["template_spam"]) >= 0.9

    organic_fp = sum(1 for s in by_label["organic"] if (signal_value(s, "S3") or 0) >= 0.5)
    assert organic_fp / len(by_label["organic"]) <= 0.1

    dup_hits = sum(1 for s in by_label["duplicate_campaign"] if signal_value(s, "S2") == 1.0)
    assert dup_hits / len(by_label["duplicate_campaign"]) >= 0.9

    mismatch_hits = sum(
        1 for s in by_label["rating_mismatch"] if (signal_value(s, "S5") or 0) >= 0.3
    )
    assert mismatch_hits / len(by_label["rating_mismatch"]) >= 0.8


def test_traps_are_not_flagged_high_risk():
    traps = _load(TRAPS)
    assert len(traps) >= 10
    results = compute_signals(_engine_rows(traps))
    for trap, (signals, _flags) in zip(traps, results):
        scored = score_review({s.signal: s.value for s in signals})
        assert scored.risk_raw is None or scored.risk_raw <= 0.5, (
            f"trap {trap.get('trap')} scored {scored.risk_raw} — misclassification"
        )
