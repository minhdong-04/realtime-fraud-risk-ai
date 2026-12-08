# Model Card — SentinelRisk AI Champion (`xgboost_hybrid v1.0.0`)

## 1. Model Details
- **Model Name / Version:** `xgboost_hybrid` `v1.0.0` (Champion) + auxiliary `isolation_forest v1.0.0` novelty channel.
- **Architecture:** `XGBClassifier` binary fraud classifier paired with sigmoid **Platt Calibration** (`a = 1.092032`, `b = 0.407762`, fitted on held-out validation logits) as the primary calibrated risk score (`alpha = 1.0, beta = 0.0` in `RiskEngine`), alongside an auxiliary `isolation_forest v1.0.0` zero-day novelty gate (`anomaly_score >= 0.85` escalates `RiskLevel.HIGH` without distorting calibrated probabilities) and per-transaction **SHAP TreeExplainer** Top-10 attributions.
- **Input Contract:** 16 strictly causal online features defined identically in `backend/ml/features/feature_definitions.py` and `sentinelrisk_core.CAUSAL_FEATURE_NAMES` (5m/1h/24h/30d sliding windows, amount transforms, UTC hour/day, device/merchant novelty).
- **Author & Maintainer:** Phan Võ Minh Đồng ([ORCID `0009-0002-0608-8608`](https://orcid.org/0009-0002-0608-8608)).
- **License & Artifact Restriction:** Source code is licensed under `AGPL-3.0-only` (with optional Commercial License for source code only). **Bundled `.joblib` model files in `backend/ml/artifacts/` are trained on IEEE-CIS Kaggle data and are strictly for academic research, benchmarking, and demonstration—not for commercial deployment.**

## 2. Training & Evaluation Data
- **Primary Training / Evaluation Dataset:** IEEE-CIS Fraud Detection (`590,540` anonymized real-world e-commerce transactions; strict chronological `60/20/20` split: `354,324` train / `118,108` validation / `118,108` held-out test; test fraud prevalence `3.44%`, `4,064` fraud cases).
- **Cross-Dataset Benchmarks (not mixed into Champion weights):**
  - ULB CreditCard (`284,807` anonymized real-world European card transactions, `0.17%` fraud, `DbCL v1.0`).
  - PaySim (`2,770,409` **synthetic agent-based mobile-money simulator** transactions, `CC BY-SA 4.0`).

## 3. Quantitative Performance (IEEE-CIS Held-Out Test, 16 Causal Features)

| Metric | Value | Notes |
| :--- | :---: | :--- |
| **PR-AUC** | `0.1341` (`95% CI [0.1273, 0.1418]`) | Highest among 7 models on identical 16 online features (`3.9×` random baseline `0.0344`) |
| **ROC-AUC** | `0.7754` (`95% CI [0.7676, 0.7829]`) | Chronological future split (zero temporal leakage) |
| **Brier Score / ECE** | `0.03149` / `0.00214` | Lowest ECE among gradient-boosted baselines (Random Forest achieves `0.00200` at ~72× slower p95 latency) |
| **Expected Business Cost** (`C_FN=100, C_FP=1`) | `$103,489` (`-74.46%` vs `0.50` default) | Threshold `0.01` selected strictly on **validation set**; default `0.50` cost is `$405,130` (near do-nothing `$406,400`) |
| **Pure Model Inference (CPU)** | `0.32 ms` p50 / `0.44 ms` p95 | Single-row CPU (`Intel Core i7-12700H`, `15.7 GB` RAM), `200` runs after warmup |
| **Docker Compose Load Test (`Postgres 15 + Redis 7`, `N=2,000`, `c=20`, 1 worker vs 4 workers)** | **1w:** `/score` `584.5/829.9/983.5 ms` (`33.3 TPS`), `/transactions` `958.5/2,158.2/2,676.0 ms` (`17.6 TPS`)<br>**4w:** `/score` `113.4/264.8/319.9 ms` (`145.5 TPS`), `/transactions` `134.3/207.5/249.1 ms` (`143.1 TPS`) | `0.0%` errors across both `4,000`-txn runs in [`api_load_benchmark.json`](backend/ml/artifacts/api_load_benchmark.json) (4 workers deliver `4.4×–8.1×` TPS and `-68% to -90%` p95 latency) |

**Why Selected as Champion:** Achieves the **highest PR-AUC (`0.1341`, tied with raw XGBoost)**, the **lowest ECE among gradient-boosted models (`0.00214`)**, and **sub-0.5 ms CPU p95 inference (`0.44 ms`, matching Logistic Regression while nearly doubling its PR-AUC from `0.0735`)**—whereas Random Forest attains `0.00200` ECE at ~72× slower latency (`31.49 ms`), and `HistGradientBoosting` (`$102,018`) / `LightGBM` (`$102,781`) trade marginally lower raw test cost (`-1.4%` / `-0.7%`) for lower PR-AUC, higher ECE, and `2×–16.5×` slower inference.

## 4. Intended Use & Out-of-Scope Uses
- **Intended Use:** Research reference for leakage-free real-time fraud scoring, probability calibration, cost-sensitive triage, and Human-in-the-Loop (HITL) analyst workflows.
- **Out-of-Scope / Prohibited Use:**
  - **Autonomous account blocking:** Strictly prohibited by `BR-01`; all blocking or legal actions require verified human analyst review.
  - **Direct production banking deployment without retraining:** Bundled weights reflect 2019 anonymized IEEE-CIS patterns and non-commercial Kaggle terms.

## 5. Known Limitations & Risks
- **Modest online-only PR-AUC (`0.1341`):** Deliberate trade-off of restricting inference to 16 online-only causal features (compared to `0.4398` PR-AUC with 71 offline enriched features). At threshold `0.01`, recall is `93.95%` but precision is `4.62%`, requiring operational triage tiers (`LOW`/`MEDIUM`/`HIGH`) and human review.
- **Demographic fairness unmeasurable:** IEEE-CIS and ULB features are anonymized (`card1`, `V1..V28`), preventing demographic parity or subgroup bias auditing.
- **Concept drift & adversarial adaptation:** Fraud tactics evolve continuously; PSI drift monitoring (`/api/v1/models/drift`) and closed-loop analyst retraining (`/api/v1/models/retrain`) are required in live operations.
- **Hybrid linear blending warning:** Linearly blending uncalibrated Isolation Forest scores (`β = 0.30`) degrades ECE (`0.00214 → 0.12277`). `RiskEngine` enforces this directly by keeping `alpha = 1.0, beta = 0.0` for the primary risk score and isolating Isolation Forest into an auxiliary zero-day novelty gate (`anomaly_score >= 0.85`).
- **Dataset licensing verification:** Bundled `.joblib` weights are trained solely on IEEE-CIS (not PaySim); upstream Kaggle/source terms (including PaySim `CC BY-SA 4.0` ShareAlike scope for derived benchmarks) should be verified directly at source with legal counsel before any commercial use.
