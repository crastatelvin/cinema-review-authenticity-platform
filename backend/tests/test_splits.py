"""P2-16: leakage-safe splits (by title), temporal split, frozen hash."""

import json
from pathlib import Path

import pytest

from app.engine.splits import (
    assert_no_leakage,
    freeze_golden_set,
    split_by_title,
    temporal_split,
)

CORPUS = Path(__file__).parent / "corpus" / "synthetic_india.jsonl"


def _rows():
    return [json.loads(line) for line in CORPUS.read_text(encoding="utf-8").splitlines()]


def test_corpus_rows_have_title_keys():
    rows = _rows()
    assert all(r.get("title_key") for r in rows)
    assert len({r["title_key"] for r in rows}) >= 8


def test_split_by_title_is_disjoint_and_complete():
    rows = _rows()
    train, valid, test = split_by_title(rows, seed=42)
    assert_no_leakage(train, test)  # raises on overlap
    assert len(train) + len(valid) + len(test) == len(rows)
    assert valid and test
    # Deterministic for a fixed seed.
    again = split_by_title(rows, seed=42)
    assert [r["text"] for r in again[0]] == [r["text"] for r in train]


def test_assert_no_leakage_raises_on_overlap():
    with pytest.raises(AssertionError, match="leakage"):
        assert_no_leakage([{"title_key": "jawan"}], [{"title_key": "jawan"}])


def test_temporal_split_respects_cutoff():
    rows = _rows()
    train, test = temporal_split(rows, cutoff_hours=72)
    assert all(float(r["posted_offset_hours"]) < 72 for r in train)
    assert all(float(r["posted_offset_hours"]) >= 72 for r in test)
    assert len(train) + len(test) == len(rows)


def test_golden_set_freeze_hash_stable_and_sensitive():
    rows = _rows()[:100]
    frozen, digest = freeze_golden_set(rows)
    assert len(frozen) == 100 and len(digest) == 64
    _again, digest2 = freeze_golden_set(rows)
    assert digest == digest2
    mutated = [dict(r) for r in rows]
    mutated[0] = {**mutated[0], "text": mutated[0]["text"] + "!"}
    _frozen3, digest3 = freeze_golden_set(mutated)
    assert digest3 != digest
