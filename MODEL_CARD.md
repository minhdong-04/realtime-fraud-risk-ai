# Model Card — SentinelRisk AI Champion (`xgboost_hybrid v1.0.0`, 20-Feature Entity-Graph Edition)

## 1. Model Details
- **Model Name / Version:** `xgboost_hybrid` `v1.0.0` (Champion, retrained for `v3.0.0` on 20 causal features) + auxiliary `isolation_forest v1.0.0` novelty channel.
- **Architecture:** `XGBClassifier` binary fraud classifier paired with sigmoid **Platt Calibration** (`a = 1.107045`, `b = 0.377362`, fitted on held-out validation logits) as the primary calibrated risk score (`alpha = 1.0, beta = 0.0` in `RiskEngine`), alongside an auxiliary `isolation_forest v1.0.0` zero-day novelty gate (`anomaly_score >= 0.85` escalates `RiskLevel.HIGH` without distorting calibrated probabilities) and **Conditional SHAP TreeExplainer** Top-10 attributions (automatic on `MEDIUM`/`HIGH`, on-demand on `LOW` inspections).
- **Input Contract:** **20 strictly causal online features** defined identically in `backend/ml/features/feature_definitions.py` and `sentinelrisk_core.CAUSAL_FEATURE_NAMES`: 16 account-level tabular windows (`5m/1h/24h/30d`, amount transforms, UTC hour/day, device/merchant novelty) + **4 cross-account Causal Entity-Graph features** (`device_shared_accounts_24h`, `device_txn_count_1h`, `merchant_unique_accounts_1h`, `merchant_amount_sum_1h_log`), verified to zero training–serving skew (`ML-FP-06`).
- **Author & Maintainer:** Phan Võ Minh Đồng ([ORCID `0009-0002-0608-8608`](https://orcid.org/0009-0002-0608-8608)).
- **License & Artifact Restriction:** Source code is licensed under `AGPL-3.0-only` (with optional Commercial License for source code only). **Bundled `.joblib` model files in `backend/ml/artifacts/` are trained on IEEE-CIS Kaggle data and are strictly for academic research, benchmarking, and demonstration—not for commercial deployment.**

## 2. Training & Evaluation Data
- **Primary Training / Evaluation Dataset:** IEEE-CIS Fraud Detection (`590,540` anonymized real-world e-commerce transactions; strict chronological `60/20/20` split: `354,324` train / `118,108` validation / `118,108` held-out test; test fraud prevalence `3.44%`, `4,064` fraud cases).
- **Cross-Dataset Benchmarks (not mixed into Champion weights):**
  - ULB CreditCard (`284,807` anonymized real-world European card transactions, `0.17%` fraud, `DbCL v1.0`).
  - PaySim (`2,770,409` **synthetic agent-based mobile-money simulator** transactions, `CC BY-SA 4.0`).

## 3. Quantitative Performance (IEEE-CIS Held-Out Test, 20 Causal Tabular + Entity-Graph Features)

| Metric | Value | Notes |
| :--- | :---: | :--- |
| **PR-AUC** | `0.1537` (`95% CI [0.1455, 0.1614]`) | **`+14.6%`** vs 16-feature tabular baseline (`0.1341 [0.1272, 0.1418]`, non-overlapping 95% CI); statistically tied with LightGBM (`0.1546 [0.1463, 0.1636]`) |
| **ROC-AUC** | **`0.7784`** (`95% CI [0.7718, 0.7842]`) | Highest among all 7 benchmarked models on strict chronological future split |
| **Brier Score / ECE** | `0.03119` / `0.00216` | Well-calibrated (`XGBoost Raw` attains `0.00168` and `Random Forest` `0.00170` at ~94× slower p95 latency) |
| **Expected Business Cost** (`C_FN=100, C_FP=1`) | `$104,298` (`-73.88%` vs `0.50` default) | Threshold `0.01` selected strictly on **validation set** (`93.48%` recall, `4.66%` precision); default `0.50` cost is `$399,287` |
| **Pure Model Inference (CPU)** | **`0.77 ms` p50 / `0.89 ms` p95** | Fastest single-row CPU p95 among all 7 models (`1.7×` faster than LightGBM `1.49 ms`, `94×` faster than Random Forest `83.30 ms`) |
| **Chronological Concept Drift (M4–M6)** | Static `0.1616` (`ECE 0.00443`) vs Adaptive **`0.1668`** (`ECE 0.00285`) | Adaptive rolling refit + Platt recalibration gains **`+3.22%` mean PR-AUC** (`+6.1%` in M6) and cuts mean ECE by **`-35.7%`** (`-52.1%` in M6) |
| **Docker Compose Load Test (`Postgres 15 + Redis 7`, `N=2,000`, `c=20`, 4 workers `v3.0`)** | `/score` `130.3 / 224.9 / 339.5 ms` (`138.8 TPS`)<br>`/transactions` `160.1 / 258.4 / 388.8 ms` (`118.4 TPS`) | `0.0%` errors across `4,000` live requests with 20-feature cross-account Postgres Entity-Graph lookups, Conditional SHAP & `nthread=1` (`-15.1%` `/score` p95 vs v2.1 4-worker full-SHAP) |

**Why Selected as Champion:** `XGBoost + Platt` ties `LightGBM` (`0.1546`) within 95% bootstrap confidence intervals on PR-AUC (`0.1537`), achieves the **highest ROC-AUC (`0.7784`)**, delivers the **fastest single-transaction CPU latency (`0.89 ms` p95 vs `1.49 ms` for LightGBM and `83.30 ms` for Random Forest)**, maintains low calibration error (`ECE 0.00216`), and shares a single native `xgboost` runtime with `shap.TreeExplainer`. Platt scaling is retained as an explicit calibration safety layer for online/feedback-retrained candidate models (`v1.2.x-feedback`) even when the offline 20-feature raw XGBoost model already exhibits low ECE (`0.00168`).

## 4. Intended Use & Out-of-Scope Uses
- **Intended Use:** Research reference for leakage-free real-time fraud scoring, cross-account entity-graph feature engineering, probability calibration, drift monitoring, and Human-in-the-Loop (HITL) analyst workflows.
- **Out-of-Scope / Prohibited Use:**
  - **Autonomous account blocking:** Strictly prohibited by `BR-01`; all blocking or legal actions require verified human analyst review.
  - **Direct production banking deployment without retraining:** Bundled weights reflect 2019 anonymized IEEE-CIS patterns and non-commercial Kaggle terms.

## 5. Known Limitations & Risks
- **Modest online-only PR-AUC (`0.1537`):** Even with `+14.6%` Entity-Graph uplift over 16 tabular features, restricting inference to 20 strictly online features trades recall/precision (`4.66%` precision at `93.48%` recall for `th=0.01`) for sub-millisecond inference and zero offline 71-column joins (`PR-AUC 0.4398`). Real banks pair online velocity + entity graphs with KYC/device-fingerprint identity signals and human triage (`BR-01`).
- **Demographic fairness unmeasurable:** IEEE-CIS and ULB features are anonymized (`card1`, `V1..V28`), preventing demographic parity or subgroup bias auditing.
- **Silent concept drift:** As proven in `backend/ml/artifacts/drift_evaluation.json`, pure unlabeled score PSI can stay `< 0.008` (`HEALTHY`) while test PR-AUC decays `-9.8%` over 3 months; supervised error monitoring (`PageHinkleyDriftMonitor`) and scheduled/feedback retraining (`/api/v1/models/retrain`) are mandatory in live operations.
- **Hybrid linear blending warning:** Linearly blending uncalibrated Isolation Forest scores (`β = 0.30`) degrades PR-AUC (`0.1537 → 0.1461`) and inflates ECE (`0.00216 → 0.11914`). `RiskEngine` enforces this directly by keeping `alpha = 1.0, beta = 0.0` for the primary score and isolating Isolation Forest into an auxiliary zero-day novelty gate (`anomaly_score >= 0.85`).
- **Dataset licensing verification:** Bundled `.joblib` weights are trained solely on IEEE-CIS (not PaySim); upstream Kaggle/source terms (including PaySim `CC BY-SA 4.0` ShareAlike scope for derived benchmarks) should be verified directly at source with legal counsel before any commercial use.
