# sentinelrisk-core

Lightweight, zero-web-framework Python toolkit extracted from **[SentinelRisk AI](https://github.com/minhdong-04/realtime-fraud-risk-ai)** (DOI [`10.5281/zenodo.24865910`](https://doi.org/10.5281/zenodo.24865910)) for building **leakage-free** financial fraud and risk models.

## What's Included (`v0.2.0`)

- **`CausalOnlineFeatureBuilder`** — Streaming **20-feature** (`16` sliding-window tabular `5m / 1h / 24h / 30d` + `4` cross-account **Causal Entity-Graph** features: `device_shared_accounts_24h`, `device_txn_count_1h`, `merchant_unique_accounts_1h`, `merchant_amount_sum_1h_log`) with $O(1)$ amortized updates and bounded LRU memory. Pass `include_graph=False` for 16-feature tabular compatibility.
- **`LeakageGuard`** — Automated guard catching chronological split overlap, banned post-outcome columns (e.g., PaySim `newbalanceOrig`), and near-target proxy leakage.
- **`PlattCalibrator` & `compute_ece`** — Logit-space Platt probability calibration, Brier score, and Expected Calibration Error (ECE).
- **`CostSensitiveThresholdOptimizer`** — Asymmetric business-cost threshold optimization ($C_{\text{FN}}, C_{\text{FP}}$).
- **`compute_psi`, `evaluate_temporal_drift` & `PageHinkleyDriftMonitor`** — Population Stability Index (PSI) and streaming Page-Hinkley sequential change-point detection.
- **`sentinelrisk audit` CLI** — Zero-boilerplate dataset auditor checking temporal ordering, post-outcome leaks, proxy leaks, ECE, and temporal PSI (exit code `0` on PASS, `2` on FAIL for CI gates).

## Quickstart

```python
from sentinelrisk_core import (
    CausalOnlineFeatureBuilder,
    CostSensitiveThresholdOptimizer,
    LeakageGuard,
    PageHinkleyDriftMonitor,
    PlattCalibrator,
    compute_ece,
    compute_psi,
)

# 1. Extract strictly causal tabular + entity-graph features (20 features)
builder = CausalOnlineFeatureBuilder()
f1 = builder.process(account_id="ACC-1", timestamp=1000.0, amount=150_000.0, merchant_id="M1", device_id="D_RING")
f2 = builder.process(account_id="ACC-2", timestamp=1120.0, amount=12_000_000.0, merchant_id="M1", device_id="D_RING")
assert f2["device_shared_accounts_24h"] == 1.0  # Detects cross-account device ring without look-ahead

# 2. Enforce leakage-free temporal splits & pre-transaction columns
LeakageGuard.assert_chronological_splits(train_ts=[1, 2, 3], val_ts=[4, 5], test_ts=[6, 7])
LeakageGuard.assert_no_post_outcome_columns(["amount", "oldbalanceOrg", "txn_count_5m"])

# 3. Calibrate probabilities, optimize asymmetric business cost, and monitor drift
cal = PlattCalibrator().fit(y_val, raw_val_proba)
cal_proba = cal.predict_proba(raw_test_proba)
ece = compute_ece(y_test, cal_proba)
psi = compute_psi(cal.predict_proba(raw_val_proba), cal_proba)

opt = CostSensitiveThresholdOptimizer(cost_fn=100.0, cost_fp=1.0).fit(y_val, cal.predict_proba(raw_val_proba))
print(opt.optimal_threshold_, opt.cost_reduction_pct(y_test, cal_proba))
```

## CLI Usage

```bash
sentinelrisk audit transactions.csv --time-col TransactionDT --target-col isFraud --proba-col pred_proba --json
```

## License

Copyright (C) 2026 **Phan Võ Minh Đồng** ([ORCID 0009-0002-0608-8608](https://orcid.org/0009-0002-0608-8608)). Licensed under **GNU AGPL-3.0-only** (see [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE)). Proprietary or closed-source commercial deployment requires a separate Commercial License from the author.
