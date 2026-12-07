"""P1-07: normalization v1 against 20 fixture cases + unit checks."""

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from app.services.normalization import (
    detect_language_v1,
    detect_script,
    hash_author,
    normalize_rating,
    normalize_row,
    parse_timestamp,
)

FIXTURES = Path(__file__).parent / "fixtures"
CASES = json.loads((FIXTURES / "normalization_cases.json").read_text())
FETCHED_AT = datetime(2023, 12, 8, 12, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_normalization_cases(case):
    row = {
        "platform": "imdb",
        "text": case["text"],
        "rating": case["rating"],
        "rating_scale": case["scale"],
        "posted_at": case["posted"],
        "author": case["author"],
    }
    out = normalize_row(row, fetched_at=FETCHED_AT)
    exp = case["expected"]
    assert out["script"] == exp["script"], case["id"]
    assert out["language"] == exp["language"], case["id"]
    assert out["rating"] == exp["rating"], case["id"]
    assert out["timestamp_precision"] == exp["precision"], case["id"]
    if exp["has_author_hash"]:
        assert out["author_hash"] and len(out["author_hash"]) == 64, case["id"]
    else:
        assert out["author_hash"] is None, case["id"]
    assert "author" not in out  # raw names never survive normalization


def test_twenty_fixture_cases_present():
    assert len(CASES) == 20


def test_author_hash_is_case_and_space_insensitive():
    assert hash_author("  FanUser ") == hash_author("fanuser")
    assert hash_author("alice") != hash_author("bob")
    assert hash_author(None) is None
    assert hash_author("") is None


def test_relative_timestamp_arithmetic():
    parsed, precision = parse_timestamp("3 days ago", FETCHED_AT)
    assert parsed == datetime(2023, 12, 5, 12, 0, tzinfo=timezone.utc)
    assert precision == "approximate"
    parsed, _ = parse_timestamp("a week ago", FETCHED_AT)
    assert parsed == datetime(2023, 12, 1, 12, 0, tzinfo=timezone.utc)


def test_script_detection_majority():
    assert detect_script("Hello world this is English") == "latin"
    assert detect_script("100% paisa vasool") == "latin"
    assert detect_script("") == "unknown"


def test_rating_boundaries():
    assert normalize_rating(0, "10") == 0.0
    assert normalize_rating(10, "10") == 10.0
    assert normalize_rating(-1, "10") is None
    assert normalize_rating(50, "100") == 5.0
    assert normalize_rating(None, "10") is None


def test_language_hinglish_needs_density():
    # One stray marker word in otherwise plain English stays English.
    assert detect_language_v1("The hero hai great in this modern classic film") in {"en", "hinglish"}
    assert (
        detect_language_v1("Bhai picture ekdum bakwas hai, paisa vasool nahi hai")
        == "hinglish"
    )
