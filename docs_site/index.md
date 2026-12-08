# SentinelRisk AI (`v3.0.0`)

**SentinelRisk AI** is an open-source, leakage-free real-time financial fraud and transaction risk detection platform paired with the standalone PyPI package [`sentinelrisk-core`](https://pypi.org/project/sentinelrisk-core/) (`v0.2.0`).

## Core Capabilities

- **20-Feature Causal Tabular + Entity-Graph Pipeline**: 16 account-level sliding-window (`5m / 1h / 24h / 30d`) features + 4 strictly causal cross-account Entity-Graph features (`device_shared_accounts_24h`, `device_txn_count_1h`, `merchant_unique_accounts_1h`, `merchant_amount_sum_1h_log`) delivering **+14.6% relative PR-AUC** on IEEE-CIS (`0.1341 → 0.1537`, non-overlapping 95% bootstrap CI) with zero training–serving skew (`ML-FP-06`).
- **Calibrated Risk Engine + Auxiliary Zero-Day Gate**: Platt-calibrated XGBoost Champion as primary probability score + non-blended Isolation Forest novelty gate (`anomaly_score >= 0.85`), aligned with empirical ablation Finding 3.
- **Conditional SHAP Explainability**: Automatic TreeExplainer SHAP Top-10 on `MEDIUM`/`HIGH` alerts and on-demand computation for `LOW`-risk inspections, eliminating hot-path SHAP overhead.
- **Analyst Investigation Console (Next.js 16)**: Real-time WebSocket queue, SHAP Waterfall chart, visual **Entity-Link / Fraud-Ring Network Panel** (`/analyst/[caseId]`), Dynamic Rule Engine, Shadow Model evaluation, and closed-loop Active Learning retraining.
- **Concept-Drift & Leakage Auditing (`sentinelrisk-core 0.2.0`)**: `LeakageGuard`, `PlattCalibrator`, `CostSensitiveThresholdOptimizer`, `compute_psi`, `PageHinkleyDriftMonitor`, and `sentinelrisk audit` CI/CD CLI.

## Citation & Archival DOI

- Concept DOI (always resolves to latest release): [`10.5281/zenodo.24865910`](https://doi.org/10.5281/zenodo.24865910)
- Author: **Phan Võ Minh Đồng** ([ORCID 0009-0002-0608-8608](https://orcid.org/0009-0002-0608-8608))
- License: **GNU AGPL-3.0-only** (commercial license available separately; see `NOTICE` for dataset license separation).
