"""P1-15: coverage-aware renormalization (missing != 0)."""

import pytest

from app.engine.scoring import PRIOR_WEIGHTS, calibrate_review, score_review


def test_full_coverage_weighted_mean():
    risk = score_review({"S1": 1.0, "S2": 0.0, "S3": 0.0, "S4": 0.0, "S5": 0.0, "S7": 0.0})
    # Only S1 (weight .30 of .87 total review-level weight) contributes.
    assert risk.risk_raw == pytest.approx(0.30 / 0.87)
    assert risk.coverage == pytest.approx(1.0)


def test_missing_signal_renormalizes_not_zero():
    # Without S1, an S3-only review scores 1.0 on available weight,
    # NOT 0.10 as a naive fixed-denominator mean would give.
    risk = score_review({"S3": 1.0})
    assert risk.risk_raw == pytest.approx(1.0)
    assert risk.coverage == pytest.approx(0.10 / 0.87)
    assert risk.available_signals == ["S3"]


def test_missing_equals_none_not_present():
    with_none = score_review({"S1": None, "S3": 1.0})
    absent = score_review({"S3": 1.0})
    assert with_none.risk_raw == absent.risk_raw
    assert with_none.available_signals == absent.available_signals


def test_no_signals_available():
    risk = score_review({})
    assert risk.risk_raw is None
    assert risk.coverage == 0.0
    assert risk.available_signals == []


def test_values_clamped_to_unit_range():
    risk = score_review({"S1": 5.0, "S3": -2.0})
    assert risk.risk_raw == pytest.approx(0.30 / 0.40)  # S1 clamped to 1
    assert calibrate_review(2.0) == 1.0
    assert calibrate_review(-1.0) == 0.0


def test_partial_coverage_reported_honestly():
    risk = score_review({"S1": 0.5, "S2": 0.5, "S3": 0.5})
    assert risk.coverage == pytest.approx((0.30 + 0.15 + 0.10) / 0.87)
    assert risk.risk_raw == pytest.approx(0.5)


def test_weights_version_pinned():
    assert PRIOR_WEIGHTS["S1"] == 0.30
    assert score_review({"S1": 0.5}).weights_version == "w-priors-v1"
