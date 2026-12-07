"""P1-37: permutation test + BH FDR; aggregation carries S8 p-values."""

from app.engine.aggregation import aggregate_run
from app.engine.statistics import benjamini_hochberg, permutation_test_high_risk_share
from tests.test_aggregation import _clean, _spammy


def test_separated_groups_are_significant():
    result = permutation_test_high_risk_share([90.0] * 40, [10.0] * 40, iterations=500)
    assert result["observed_diff"] == 1.0
    assert result["p_value"] < 0.01


def test_identical_distributions_are_not_significant():
    result = permutation_test_high_risk_share([50.0] * 40, [50.0] * 40, iterations=500)
    assert result["observed_diff"] == 0.0
    assert result["p_value"] > 0.2


def test_permutation_is_deterministic_with_seed():
    a = permutation_test_high_risk_share([70.0] * 20 + [10.0] * 20, [30.0] * 40, iterations=200, seed=3)
    b = permutation_test_high_risk_share([70.0] * 20 + [10.0] * 20, [30.0] * 40, iterations=200, seed=3)
    assert a == b


def test_benjamini_hochberg_monotonic_and_bounded():
    adjusted = benjamini_hochberg({"a": 0.001, "b": 0.01, "c": 0.04, "d": 0.5})
    assert adjusted["a"] <= adjusted["b"] <= adjusted["c"] <= adjusted["d"]
    assert all(0 < v <= 1 for v in adjusted.values())
    assert adjusted["d"] == 0.5  # largest p-value unchanged by BH
    assert adjusted["a"] >= 0.001
    assert benjamini_hochberg({}) == {}


def test_aggregation_reports_divergence_p_values():
    result = aggregate_run(_clean() + _spammy(), bootstrap_iterations=100)
    bms = result["platforms"]["bookmyshow"]["divergence_test"]
    tmdb = result["platforms"]["tmdb"]["divergence_test"]
    assert bms is not None and tmdb is not None
    assert bms["p_value"] < 0.05
    assert bms["observed_diff"] > 0.5
    assert "p_adj" in bms
