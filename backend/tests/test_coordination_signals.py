"""P2-09: S7 author concentration, S10 verified ratio, S11 brigade."""

from app.engine.aggregation import aggregate_run
from app.engine.coordination import author_concentration, brigade_value
from app.engine.signals import compute_signals


def _row(text="A reasonable review body with enough words to matter here ok", author="a1", rating=None, verified=None, platform="tmdb"):
    return {
        "platform": platform,
        "text": text,
        "rating": rating,
        "rating_scale": "10",
        "author_hash": author,
        "language": "en",
        "script": "latin",
        "posted_at": None,
        "timestamp_precision": "approximate",
        "source_url": "https://example.com/x",
        "verified": verified,
    }


def test_author_concentration_detects_uv_intermediate(monkeypatch):
    monkeypatch.setattr("app.engine.signals.predict_fake_probability", lambda t: 0.1)
    rows = [_row(author="spam-lord", text=f"review number {i} with distinct enough wording included here") for i in range(5)]
    rows += [_row(author=f"user{i}", text=f"unique organic take number {i} about the film craft") for i in range(5)]
    results = compute_signals(rows)
    spam_signals, spam_flags = results[0]
    s7 = next(s for s in spam_signals if s.signal == "S7")
    assert s7.value == 0.8
    assert any(f.code == "author_concentration" for f in spam_flags)
    organic_signals, _ = results[-1]
    assert next(s for s in organic_signals if s.signal == "S7").value == 0.0

    concentrated = author_concentration([{"author_hash": "a"}] * 9 + [{"author_hash": "b"}])
    dispersed = author_concentration([{"author_hash": f"u{i}"} for i in range(20)])
    assert concentrated["value"] > dispersed["value"] + 0.5


def test_s10_verified_ratio_in_aggregation():
    reviews = []
    for i in range(40):
        reviews.append(
            {
                "platform": "bookmyshow",
                "author_hash": f"u{i}",
                "rating": 10.0,
                "verified": False,
                "language": "en",
                "posted_at": None,
                "timestamp_precision": "approximate",
                "release_relative_hours": None,
                "signals": {"S1": 0.3, "S2": 0.0, "S3": 0.0},
            }
        )
    result = aggregate_run(reviews, bootstrap_iterations=20)
    # All high ratings unverified -> S10 = (1-0) * 1.0 = 1.0
    assert result["platforms"]["bookmyshow"]["signals"]["S10"] == 1.0


def test_s11_brigade_value_detects_rival_attacks():
    rows = []
    for i in range(30):
        rows.append(
            _row(
                text="Absolute masterpiece, Leo is a boring flop and total garbage honestly",
                author=f"fan{i}",
                rating=10.0,
                platform="tmdb",
            )
        )
    for i in range(10):
        rows.append(_row(text="A measured take on the craft and the storytelling choices made", author=f"critic{i}", rating=7.0))
    value = brigade_value(rows, ["Leo"])
    assert value is not None and value > 0.5
    assert brigade_value(rows, []) is None
    assert brigade_value(rows[:5], ["Leo"]) is None  # too few rated rows


def test_aggregation_s11_present_with_rivals():
    reviews = []
    for i in range(40):
        reviews.append(
            {
                "platform": "tmdb",
                "author_hash": f"fan{i}",
                "rating": 10.0,
                "verified": None,
                "language": "en",
                "posted_at": None,
                "timestamp_precision": "approximate",
                "release_relative_hours": None,
                "signals": {"S1": 0.4, "S2": 0.0, "S3": 0.0},
                "text": "A masterpiece, Leo is a boring flop and total garbage honestly",
            }
        )
    result = aggregate_run(reviews, rival_titles=["Leo"], bootstrap_iterations=20)
    assert result["platforms"]["tmdb"]["signals"]["S11"] > 0.5
