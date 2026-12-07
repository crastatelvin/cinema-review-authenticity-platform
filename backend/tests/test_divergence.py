"""P1-19: divergence is a reported signal, never a score penalty."""

from app.engine.scoring import platform_divergences
from app.ml.aggregator import final_authenticity_score


def test_outlier_platform_diverges():
    risks = {"tmdb": 20.0, "reddit": 25.0, "bookmyshow": 90.0}
    divergences = platform_divergences(risks)
    # bookmyshow vs median(20, 25)=22.5 -> 67.5/50 = 1.35 -> clipped to 1.0
    assert divergences["bookmyshow"] == 1.0
    # tmdb vs median(25, 90)=57.5 -> 37.5/50 = 0.75
    assert divergences["tmdb"] == 0.75
    # reddit vs median(20, 90)=55 -> 30/50 = 0.6
    assert divergences["reddit"] == 0.6


def test_agreeing_platforms_have_zero_divergence():
    divergences = platform_divergences({"tmdb": 40.0, "reddit": 40.0, "imdb": 40.0})
    assert set(divergences.values()) == {0.0}


def test_single_platform_divergence_is_zero():
    assert platform_divergences({"tmdb": 80.0}) == {"tmdb": 0.0}
    assert platform_divergences({}) == {}


def test_legacy_aggregator_no_longer_penalizes_divergence():
    # Old behaviour: avg 0.5*100 - (0.9*10) = 41 for [0.95, 0.05].
    assert final_authenticity_score([0.95, 0.05]) == 50.0
    assert final_authenticity_score([0.5, 0.5]) == 50.0
    assert final_authenticity_score([]) == 0.0
