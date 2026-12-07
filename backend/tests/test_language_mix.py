"""P1-20: S9 detects a synthetic language-mix spike."""

from app.engine.language_mix import language_mix_analysis


def _rows(spec: dict[str, int]) -> list[dict]:
    rows = []
    for lang, count in spec.items():
        rows.extend({"language": lang} for _ in range(count))
    return rows


def test_organic_hindi_mix_is_not_anomalous():
    # 60% Hindi + 25% Hinglish + 15% English: matches the v1 prior closely.
    result = language_mix_analysis(_rows({"hi": 60, "hinglish": 25, "en": 15}), "hi")
    assert result["available"] is True
    assert result["expected_family_share"] == 0.85
    assert result["value"] < 0.1


def test_formal_english_flood_on_hindi_film_spikes():
    organic = language_mix_analysis(_rows({"hi": 60, "hinglish": 25, "en": 15}), "hi")
    flooded = language_mix_analysis(_rows({"hi": 30, "hinglish": 5, "en": 65}), "hi")
    assert flooded["available"] is True
    assert flooded["expected_family_share"] == 0.35
    assert flooded["value"] > organic["value"] + 0.15


def test_wrong_language_spike_detected():
    result = language_mix_analysis(_rows({"hi": 20, "ta": 80}), "hi")
    assert result["value"] > 0.3


def test_unavailable_below_minimum_volume():
    result = language_mix_analysis(_rows({"hi": 10, "en": 5}), "hi")
    assert result["available"] is False
    assert result["value"] is None


def test_unavailable_without_expected_language():
    result = language_mix_analysis(_rows({"hi": 50}), None)
    assert result["available"] is False


def test_english_title_mix():
    result = language_mix_analysis(_rows({"en": 90, "hi": 10}), "en")
    assert result["available"] is True
    assert result["expected_family_share"] == 0.9
    assert result["value"] < 0.2
