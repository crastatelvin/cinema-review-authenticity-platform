"""P1-18: S5 flags rating/text mismatch in EN, Hinglish and Devanagari."""

import pytest

from app.engine.sentiment_v1 import sentiment_v1
from app.engine.signals import compute_signals


def _row(text, rating, language):
    return {
        "platform": "bookmyshow",
        "text": text,
        "rating": rating,
        "rating_scale": "10",
        "author_hash": None,
        "language": language,
        "script": "latin",
        "posted_at": None,
        "timestamp_precision": "approximate",
        "source_url": None,
        "verified": None,
    }


@pytest.fixture(autouse=True)
def _stub_fake(monkeypatch):
    monkeypatch.setattr("app.engine.signals.predict_fake_probability", lambda t: 0.1)


def _flag_codes(row):
    [(_signals, flags)] = compute_signals([row])
    return {f.code for f in flags}


def test_hinglish_10_out_of_10_bakwas_flagged():
    codes = _flag_codes(_row("Bakwas film hai, ekdum bekar, paisa barbaad ho gaya", 10, "hinglish"))
    assert "rating_text_mismatch" in codes


def test_devanagari_10_out_of_10_bakwas_flagged():
    codes = _flag_codes(_row("यह फिल्म बकवास है, बिल्कुल बेकार और घटिया", 10, "hi"))
    assert "rating_text_mismatch" in codes


def test_english_negative_text_high_rating_flagged():
    codes = _flag_codes(_row("An awful boring waste of time from start to finish", 10, "en"))
    assert "rating_text_mismatch" in codes


def test_genuine_positive_reviews_not_flagged():
    assert "rating_text_mismatch" not in _flag_codes(
        _row("ekdum mast movie hai, zabardast performances all through", 10, "hinglish")
    )
    assert "rating_text_mismatch" not in _flag_codes(
        _row("An excellent masterpiece, loved every minute of this film", 9, "en")
    )
    assert "rating_text_mismatch" not in _flag_codes(
        _row("शानदार फिल्म है, बेहतरीन प्रदर्शन सबका", 9, "hi")
    )


def test_unrated_review_has_no_s5_signal():
    [(signals, _flags)] = compute_signals([_row("bakwas bekar faltu", None, "hinglish")])
    assert "S5" not in {s.signal for s in signals}


def test_low_rating_praise_also_flagged():
    # 1/10 with glowing text is the mirror-image mismatch.
    codes = _flag_codes(_row("ekdum mast zabardast kamaal ki film hai", 1, "hinglish"))
    assert "rating_text_mismatch" in codes


def test_sentiment_v1_lexicon_selection():
    assert sentiment_v1("bakwas bekar", "hinglish") == (-1.0, "hinglish-lexicon")
    score, name = sentiment_v1("शानदार बेहतरीन", "hi")
    assert score == 1.0 and name == "devanagari-lexicon"
    score, name = sentiment_v1("great amazing excellent", "en")
    assert score == 1.0 and name == "en-lexicon"
