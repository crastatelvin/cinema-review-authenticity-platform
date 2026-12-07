"""Fixture files under tests/fixtures/ are loadable and well-formed (P0-16)."""

import json
from pathlib import Path

from app.ml.duplicate import duplicate_fraction

FIXTURES = Path(__file__).parent / "fixtures"


def test_sample_reviews_fixture():
    rows = json.loads((FIXTURES / "sample_reviews.json").read_text())
    assert {row["platform"] for row in rows} == {"tmdb", "reddit"}
    # Two of the three texts are identical after normalization.
    assert duplicate_fraction([row["text"] for row in rows]) == 2 / 3


def test_omdb_fixture_shape():
    payload = json.loads((FIXTURES / "omdb_jawan.json").read_text())
    assert payload["Response"] == "True"
    assert all(isinstance(r["Value"], str) for r in payload["Ratings"])
