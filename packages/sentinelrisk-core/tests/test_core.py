"""Unit tests for the standalone sentinelrisk-core PyPI package."""

import numpy as np
import pytest

from sentinelrisk_core import (
    CAUSAL_FEATURE_NAMES,
    CausalOnlineFeatureBuilder,
    CostSensitiveThresholdOptimizer,
    LeakageGuard,
    LeakageViolation,
    PlattCalibrator,
    compute_brier_score,
    compute_ece,
)


def test_causal_online_feature_builder_no_lookahead() -> None:
    """Verify sliding windows only count strictly prior transactions."""
    builder = CausalOnlineFeatureBuilder(default_avg_amount=500.0)
    f1 = builder.process(account_id="A1", timestamp=1000.0, amount=1000.0, merchant_id="M1", device_id="D1")
    assert f1["txn_count_5m"] == 0.0 and f1["new_device_flag"] == 1.0 and f1["amount_ratio"] == pytest.approx(2.0)

    f2 = builder.process(account_id="A1", timestamp=1100.0, amount=2000.0, merchant_id="M1", device_id="D1")
    assert f2["txn_count_5m"] == 1.0 and f2["amount_sum_1h"] == 1000.0 and f2["new_device_flag"] == 0.0 and f2["new_merchant_flag"] == 0.0

    mat = builder.transform_batch([{"account_id": "A2", "timestamp": 5000.0, "amount": 250.5, "merchant_id": "M9"}])
    assert mat.shape == (1, len(CAUSAL_FEATURE_NAMES))


def test_leakage_guard_catches_temporal_and_post_outcome_leaks() -> None:
    """Reject overlapping timestamps, post-balance columns, and near-target proxies."""
    LeakageGuard.assert_chronological_splits([1, 2, 3], [4, 5], [6, 7])
    with pytest.raises(LeakageViolation):
        LeakageGuard.assert_chronological_splits([1, 2, 10], [4, 5], [6, 7])
    with pytest.raises(LeakageViolation):
        LeakageGuard.assert_no_post_outcome_columns(["amount", "newbalanceOrig"])

    y = np.array([0, 0, 1, 1, 0, 1], dtype=np.int32)
    X = np.column_stack([y.astype(float), np.array([1, 2, 3, 4, 5, 6], dtype=float)])
    flagged = LeakageGuard.find_suspicious_proxy_features(X, y, ["leaky_col", "normal_col"])
    assert flagged and flagged[0][0] == "leaky_col"


def test_calibration_and_cost_threshold_optimizer() -> None:
    """Confirm Platt calibration reduces ECE and cost-sensitive thresholding lowers expected cost."""
    rng = np.random.default_rng(7)
    y = rng.binomial(1, 0.05, size=500)
    raw = np.clip(np.where(y == 1, rng.uniform(0.35, 0.9, 500), rng.uniform(0.05, 0.45, 500)), 1e-4, 1 - 1e-4)
    cal = PlattCalibrator().fit(y, raw)
    cal_p = cal.predict_proba(raw)
    assert compute_brier_score(y, cal_p) < compute_brier_score(y, raw)
    assert compute_ece(y, cal_p) < compute_ece(y, raw)

    opt = CostSensitiveThresholdOptimizer(cost_fn=100.0, cost_fp=1.0).fit(y, cal_p)
    assert opt.optimal_threshold_ < 0.5
    assert opt.cost_reduction_pct(y, cal_p) > 0.0
