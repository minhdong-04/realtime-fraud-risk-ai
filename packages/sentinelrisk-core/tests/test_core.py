"""Unit tests for the standalone sentinelrisk-core PyPI package."""

import numpy as np
import pytest

from sentinelrisk_core import (
    CAUSAL_FEATURE_NAMES,
    CAUSAL_TABULAR_FEATURE_NAMES,
    ENTITY_GRAPH_FEATURE_NAMES,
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


def test_causal_builder_edge_cases_none_weekday_lru_and_order() -> None:
    """Verify None/NaN IDs, Monday=0 weekday parity, bounded LRU, and out-of-order rejection."""
    builder = CausalOnlineFeatureBuilder(default_avg_amount=100.0, max_accounts=16)
    # 1970-01-05 00:00:00 UTC was Monday (4 days * 86400s)
    monday_ts = 4 * 86400.0
    mat = builder.transform_batch([
        {"account_id": "A1", "timestamp": monday_ts, "amount": 50.0, "merchant_id": None, "device_id": None},
        {"account_id": "A1", "timestamp": monday_ts + 60.0, "amount": 75.0, "merchant_id": None, "device_id": None},
    ])
    day_idx = CAUSAL_FEATURE_NAMES.index("day_of_week")
    has_dev_idx = CAUSAL_FEATURE_NAMES.index("has_device_info")
    new_dev_idx = CAUSAL_FEATURE_NAMES.index("new_device_flag")
    assert mat[0, day_idx] == 0.0
    assert mat[0, has_dev_idx] == 0.0 and mat[1, has_dev_idx] == 0.0
    assert mat[1, new_dev_idx] == 1.0

    with pytest.raises(ValueError):
        builder.process(account_id="A1", timestamp=monday_ts - 10.0, amount=10.0)
    with pytest.raises(ValueError):
        builder.process(account_id="A1", timestamp=monday_ts + 120.0, amount=float("inf"))

    for i in range(40):
        builder.process(account_id=f"ACC-{i}", timestamp=monday_ts + 200.0 + i, amount=10.0)
    assert len(builder._lru) <= 16


def test_leakage_guard_and_calibration_reject_nan_and_single_class() -> None:
    """Ensure NaN cannot bypass LeakageGuard and single-class/zero-cost edge cases behave safely."""
    with pytest.raises(LeakageViolation):
        LeakageGuard.assert_chronological_splits([100.0, float("nan")], [1.0, 2.0])

    y = np.array([0, 0, 1, 1, 0, 1], dtype=np.int32)
    X_nan = np.column_stack([np.array([0.0, np.nan, 1.0, 1.0, 0.0, 1.0]), np.arange(6, dtype=float)])
    flagged = LeakageGuard.find_suspicious_proxy_features(X_nan, y, ["nan_proxy", "normal"])
    assert flagged and flagged[0][0] == "nan_proxy"

    with pytest.raises(ValueError):
        PlattCalibrator().fit(np.zeros(10, dtype=np.int32), np.linspace(0.1, 0.9, 10))
    opt = CostSensitiveThresholdOptimizer().fit(np.zeros(4, dtype=np.int32), np.zeros(4))
    assert opt.cost_reduction_pct(np.zeros(4, dtype=np.int32), np.zeros(4)) == 0.0
    # Zero baseline cost must report 0.0% reduction, never 100.0%
    assert opt.cost_reduction_pct(np.zeros(10, dtype=np.int32), np.zeros(10)) == 0.0


def test_sentinelrisk_core_edge_cases_and_safety() -> None:
    """Verify None->'', Monday=0 day_of_week, LRU cap, out-of-order guard, and NaN leakage guards."""
    builder = CausalOnlineFeatureBuilder(default_avg_amount=100.0, max_accounts=16)
    # 1970-01-05 00:00:00 UTC was Monday (0)
    monday_ts = 4 * 86400.0
    mat = builder.transform_batch([
        {"account_id": "A_NONE", "timestamp": monday_ts, "amount": 50.0, "device_id": None, "merchant_id": None},
        {"account_id": "A_NONE", "timestamp": monday_ts + 10.0, "amount": 50.0, "device_id": None, "merchant_id": None},
    ])
    idx = {name: i for i, name in enumerate(CAUSAL_FEATURE_NAMES)}
    assert mat[0, idx["day_of_week"]] == 0.0
    assert mat[0, idx["has_device_info"]] == 0.0
    assert mat[1, idx["new_device_flag"]] == 1.0
    assert mat[1, idx["new_merchant_flag"]] == 1.0

    with pytest.raises(ValueError):
        builder.process(account_id="A_NONE", timestamp=monday_ts - 1.0, amount=10.0)
    with pytest.raises(ValueError):
        builder.process(account_id="A_NONE", timestamp=monday_ts + 20.0, amount=float("inf"))

    for i in range(40):
        builder.process(account_id=f"ACC_{i}", timestamp=monday_ts + i, amount=10.0)
    assert len(builder._lru) <= 16

    with pytest.raises(LeakageViolation):
        LeakageGuard.assert_chronological_splits([100.0, float("nan")], [1.0, 2.0])

    y = np.array([0, 0, 1, 1, 0, 1], dtype=np.int32)
    X_nan = np.column_stack([np.array([0.0, 0.0, 1.0, 1.0, np.nan, 1.0]), np.arange(6, dtype=float)])
    flagged = LeakageGuard.find_suspicious_proxy_features(X_nan, y, ["leaky_nan", "seq"])
    assert flagged and flagged[0][0] == "leaky_nan"

    with pytest.raises(ValueError):
        PlattCalibrator().fit(np.zeros(10, dtype=np.int32), np.linspace(0.1, 0.9, 10))


def test_entity_graph_cross_account_and_include_graph_toggle() -> None:
    """Verify 4 causal entity-graph features track cross-account rings, expire cleanly, and toggle off to 16."""
    assert len(CAUSAL_TABULAR_FEATURE_NAMES) == 16
    assert len(ENTITY_GRAPH_FEATURE_NAMES) == 4
    assert len(CAUSAL_FEATURE_NAMES) == 20

    builder = CausalOnlineFeatureBuilder(default_avg_amount=100.0)
    t0 = 1_700_000_000.0
    f1 = builder.process(account_id="A1", timestamp=t0, amount=100.0, merchant_id="M1", device_id="D_RING")
    assert f1["device_shared_accounts_24h"] == 0.0
    assert f1["device_txn_count_1h"] == 0.0
    assert f1["merchant_unique_accounts_1h"] == 0.0

    # Different account on same device within 1h sees A1 as a shared account and merchant burst
    f2 = builder.process(account_id="A2", timestamp=t0 + 600.0, amount=300.0, merchant_id="M1", device_id="D_RING")
    assert f2["device_shared_accounts_24h"] == 1.0
    assert f2["device_txn_count_1h"] == 1.0
    assert f2["merchant_unique_accounts_1h"] == 1.0
    assert f2["merchant_amount_sum_1h_log"] == pytest.approx(np.log1p(100.0))

    # Third account sees 2 other accounts on D_RING and 2 unique accounts on M1
    f3 = builder.process(account_id="A3", timestamp=t0 + 1200.0, amount=200.0, merchant_id="M1", device_id="D_RING")
    assert f3["device_shared_accounts_24h"] == 2.0
    assert f3["device_txn_count_1h"] == 2.0
    assert f3["merchant_unique_accounts_1h"] == 2.0
    assert f3["merchant_amount_sum_1h_log"] == pytest.approx(np.log1p(400.0))

    # After 25h all 1h and 24h entity windows expire
    f4 = builder.process(account_id="A4", timestamp=t0 + 90_000.0, amount=50.0, merchant_id="M1", device_id="D_RING")
    assert f4["device_shared_accounts_24h"] == 0.0
    assert f4["device_txn_count_1h"] == 0.0
    assert f4["merchant_unique_accounts_1h"] == 0.0

    # Backwards-compatible 16-feature tabular mode
    tab = CausalOnlineFeatureBuilder(include_graph=False)
    mat16 = tab.transform_batch([{"account_id": "A1", "timestamp": t0, "amount": 50.0, "merchant_id": "M1", "device_id": "D1"}])
    assert mat16.shape == (1, 16)
    assert tab.feature_names == CAUSAL_TABULAR_FEATURE_NAMES
