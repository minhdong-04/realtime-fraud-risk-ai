# `sentinelrisk-core` SDK & CLI (`v0.2.0`)

`sentinelrisk-core` is published independently on PyPI ([`pypi.org/project/sentinelrisk-core`](https://pypi.org/project/sentinelrisk-core/)) with minimal dependencies (`numpy`, `scikit-learn`) and zero web-framework coupling.

## Python API

```python
from sentinelrisk_core import (
    CAUSAL_FEATURE_NAMES,
    CausalOnlineFeatureBuilder,
    CostSensitiveThresholdOptimizer,
    LeakageGuard,
    PageHinkleyDriftMonitor,
    PlattCalibrator,
    compute_ece,
    compute_psi,
    evaluate_temporal_drift,
)
```

- **`CausalOnlineFeatureBuilder(include_graph=True)`**: Extracts 20 strictly causal tabular + entity-graph features in $O(1)$ amortized time with bounded LRU state (`include_graph=False` reverts to 16 tabular features).
- **`LeakageGuard`**: Enforces strict chronological splits (`assert_chronological_splits`), blocks post-outcome columns (`assert_no_post_outcome_columns`), and flags proxy features (`find_suspicious_proxy_features`).
- **`PlattCalibrator` & `CostSensitiveThresholdOptimizer`**: Logit-space probability calibration (`compute_ece`, `compute_brier_score`) and asymmetric cost-optimal thresholding ($C_{\text{FN}}, C_{\text{FP}}$).
- **`compute_psi`, `evaluate_temporal_drift`, `PageHinkleyDriftMonitor`**: Quantile-binned Population Stability Index and streaming sequential change-point detection.

## `sentinelrisk audit` CLI

Drop `sentinelrisk audit` directly into CI/CD pipelines or pre-training scripts:

```bash
sentinelrisk audit dataset.csv \
  --time-col TransactionDT \
  --target-col isFraud \
  --proba-col predicted_proba \
  --proxy-threshold 0.85 \
  --json
```

Exit codes:
- `0` (`PASS`): Chronological splits valid, zero banned post-outcome columns, zero proxy leaks above threshold.
- `2` (`FAIL`): One or more leakage or temporal-ordering violations detected.
