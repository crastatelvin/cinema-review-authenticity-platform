"""P1-43: cross-script duplicates cluster via canonical transliteration."""

import pytest

from app.engine.signals import compute_signals
from app.engine.transliteration import canonical_form

ROMAN = "Full paisa vasool film hai, interval block ekdum mast tha"
DEVANAGARI = "फुल पैसा वसूल फिल्म है, इंटरवल ब्लॉक एकदम मस्त था"
UNRELATED = "A quiet drama about a lighthouse keeper and his daughter in Norway"


def _row(text):
    return {
        "platform": "tmdb",
        "text": text,
        "rating": None,
        "author_hash": None,
        "language": "en",
        "script": "latin",
        "posted_at": None,
        "timestamp_precision": "approximate",
        "source_url": "https://example.com/x",
        "verified": None,
    }


@pytest.fixture(autouse=True)
def _stub_fake(monkeypatch):
    monkeypatch.setattr("app.engine.signals.predict_fake_probability", lambda t: 0.1)


def test_canonical_form_folds_scripts_together():
    assert canonical_form(DEVANAGARI) == canonical_form(ROMAN)
    assert canonical_form(ROMAN) == "full paisa vasool film hai interval block ekdum mast tha"


def test_cross_script_pair_clusters_in_s2():
    results = compute_signals([_row(ROMAN), _row(DEVANAGARI), _row(UNRELATED)])
    for signals, flags in results[:2]:
        s2 = next(s for s in signals if s.signal == "S2")
        assert s2.value == 1.0
        assert s2.evidence["method"] == "transliteration"
        assert any(f.code == "cross_script_duplicate" for f in flags)
    s2_third = next(s for s in results[2][0] if s.signal == "S2")
    assert s2_third.value == 0.0


def test_exact_duplicates_still_classified_exact():
    results = compute_signals([_row(ROMAN), _row(ROMAN)])
    s2 = next(s for s in results[0][0] if s.signal == "S2")
    assert s2.value == 1.0
    assert s2.evidence["method"] == "exact"
    assert any(f.code == "exact_duplicate" for f in results[0][1])
