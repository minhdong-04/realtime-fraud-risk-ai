---
title: 'SentinelRisk AI and sentinelrisk-core: Leakage-Free Causal Entity-Graph Feature Engineering, Probability Calibration, and Drift Auditing for Real-Time Financial Fraud Detection'
tags:
  - Python
  - fraud detection
  - machine learning
  - data leakage
  - probability calibration
  - concept drift
  - entity graph
  - explainable AI
authors:
  - name: Phan Võ Minh Đồng
    orcid: 0009-0002-0608-8608
    affiliation: 1
affiliations:
  - name: Independent Researcher / Software Engineer, Ho Chi Minh City, Vietnam
    index: 1
date: 08 December 2026
bibliography: paper.bib
---

# Summary

Financial fraud detection research and open-source reference implementations frequently suffer from three systemic engineering failures that prevent laboratory models from generalizing to live payment rails: (1) **temporal and post-outcome data leakage** (random train/test shuffling across timestamps or inclusion of post-authorization balance columns), (2) **training–serving feature skew** between offline batch notebooks and online microservices, and (3) **uncalibrated risk probabilities** combined with naive `0.50` classification thresholds that ignore extreme asymmetric costs ($C_{\text{FN}} \gg C_{\text{FP}}$).

**SentinelRisk AI** (`v3.0.0`) and its standalone zero-web-framework Python package **`sentinelrisk-core`** (`v0.2.0`, published on PyPI) address these gaps as a reproducible, end-to-end open-source reference architecture. `sentinelrisk-core` provides strictly causal $O(1)$-amortized tabular and cross-account **Entity-Graph** sliding-window feature extraction, automated leakage assertions (`LeakageGuard`), logit-space Platt calibration (`PlattCalibrator`), cost-sensitive threshold optimization (`CostSensitiveThresholdOptimizer`), streaming concept-drift monitoring (`compute_psi`, `PageHinkleyDriftMonitor`), and a CI-ready auditing CLI (`sentinelrisk audit`). The full SentinelRisk AI platform integrates these primitives into a hardened FastAPI + PostgreSQL 15 + Redis 7 + Next.js 16 stack featuring conditional TreeSHAP explainability, an interactive Entity-Link fraud-ring investigation console, shadow model evaluation, and closed-loop analyst feedback retraining.

# Statement of Need

Academic fraud benchmarks commonly evaluate gradient-boosted decision trees [@chen2016xgboost] or anomaly detectors [@liu2008isolation] on public benchmarks such as IEEE-CIS [@ieee_cis_2019], ULB Credit Card [@dalpozzolo2018credit], and the PaySim mobile-money simulator [@lopez2016paysim]. However, subtle leakage flaws routinely invalidate reported metrics:

1. **Temporal overlap:** Random stratified splitting on IEEE-CIS leaks future card and device histories into training folds, artificially inflating PR-AUC by **+31.5%** (`0.2021` vs. `0.1537` under strict chronological `60/20/20` splitting on identical 20-feature vectors).
2. **Post-outcome columns:** Including post-authorization balance fields (`newbalanceOrig`, `newbalanceDest`) on PaySim yields a trivial `PR-AUC = 1.0000`, masking true pre-authorization difficulty (`PR-AUC = 0.9580` when restricted to causal pre-transaction fields).
3. **Uncalibrated ensemble blending:** Linearly blending unsupervised Isolation Forest scores (`0.30` weight) into Platt-calibrated XGBoost probabilities (`0.70` weight) degrades IEEE-CIS PR-AUC (`0.1537` to `0.1461`) and inflates Expected Calibration Error (ECE) more than 50-fold (`0.0022` to `0.1191`).

Practitioners and researchers lack a lightweight, reproducible software package that enforces leakage invariants programmatically, guarantees numerical training–serving parity across both single-account behavioral windows and cross-account fraud-ring graph features, and verifies performance under real concurrent database-backed serving load.

# Software Architecture & Methodology

## Standalone Toolkit (`sentinelrisk-core v0.2.0`)

`sentinelrisk-core` depends solely on `numpy` and `scikit-learn`, cleanly decoupled from web and database frameworks:

- **`CausalOnlineFeatureBuilder`**: Maintains bounded-LRU per-account (`5m`, `1h`, `24h`, `30d`) and cross-account entity (`device_id` `24h`/`1h`, `merchant_id` `1h`) deques updated strictly *after* computing each transaction's feature vector, guaranteeing zero look-ahead. It emits **20 ordered causal features** (`16` single-account tabular features + `4` Causal Entity-Graph features: `device_shared_accounts_24h`, `device_txn_count_1h`, `merchant_unique_accounts_1h`, `merchant_amount_sum_1h_log`), with `include_graph=False` available for 16-feature compatibility.
- **`LeakageGuard` & `sentinelrisk audit` CLI**: Programmatically rejects overlapping chronological splits, banned post-outcome fields, and high-correlation proxy features (`|r| >= 0.85`). The `sentinelrisk audit` CLI audits CSV/Parquet files and exits with status code `2` on any leakage violation for direct CI/CD gating.
- **`PlattCalibrator` & `CostSensitiveThresholdOptimizer`**: Fits logit-space sigmoid calibration [@platt1999probabilistic] on held-out validation splits and searches thresholds minimizing expected asymmetric cost $C(\tau) = C_{\text{FN}} \cdot \text{FN}(\tau) + C_{\text{FP}} \cdot \text{FP}(\tau)$.
- **`compute_psi` & `PageHinkleyDriftMonitor`**: Combines quantile-binned Population Stability Index (PSI) with sequential Page-Hinkley change-point detection [@page1954continuous] for streaming prediction-error drift.

## Full-Stack Risk Engine & Explainability

The SentinelRisk AI backend (`FastAPI`, `SQLAlchemy 2.0`, `Alembic`, `PostgreSQL 15`, `Redis 7`) consumes the exact 20-feature schema, verified to numerical parity (`rtol=1e-5, atol=1e-5`) against `CausalOnlineFeatureBuilder` in multi-account timezone test `ML-FP-06`. Informed by our ablation study, `RiskEngine` uses Platt-calibrated XGBoost as the sole primary probability score (`alpha=1.0, beta=0.0`) and runs Isolation Forest strictly as an auxiliary zero-day novelty gate (`anomaly_score >= 0.85`). To preserve explainability [@lundberg2017unified] without paying TreeSHAP overhead on benign traffic, **Conditional SHAP** computes Top-10 attributions automatically for `MEDIUM`/`HIGH` risk predictions and on-demand for `LOW`-risk inspections. Analysts investigate flagged cases in a Next.js 16 console combining SHAP waterfalls, a live Entity-Link network graph (`GET /api/v1/fraud-cases/{id}/entity-graph`), dynamic business rules, shadow model comparison, and human-in-the-loop retraining.

# Empirical Validation

All benchmarks are reproducible via scripts included in the repository (`benchmark_results.json`, `drift_evaluation.json`, `api_load_benchmark.json`).

## Causal Entity-Graph Ablation (IEEE-CIS, 590,540 Rows)

Under a strict chronological `60/20/20` split (`118,108` test rows, `3.44%` fraud rate, `120`-draw stratified bootstrap 95% CIs, $C_{\text{FN}} = \$100, C_{\text{FP}} = \$1$):

- **Feature progression:** Expanding from `8` core features (`PR-AUC 0.1062`) to `16` causal tabular features (`0.1341 [0.1272, 0.1418]`) and **`20` causal tabular + entity-graph features (`0.1537 [0.1455, 0.1614]`)** yields a **+14.6% relative PR-AUC gain** over the 16-feature baseline with strictly non-overlapping 95% confidence intervals and sub-millisecond single-transaction inference (`p95 = 0.89 ms`).
- **Model comparison (20 features):** `XGBoost + Platt` (`PR-AUC 0.1537`, `ROC-AUC 0.7784`, `ECE 0.0022`, `p95 0.89 ms`) ties `LightGBM` (`0.1546 [0.1463, 0.1636]`, `p95 1.49 ms`) within 95% bootstrap confidence intervals while achieving the highest ROC-AUC and lowest single-transaction latency (`94x` faster than `Random Forest` at `83.30 ms`). Across additional benchmarks, temporal evaluation achieves `PR-AUC 0.7813` (`ROC-AUC 0.9853`) on ULB CreditCard (`284,807` rows) and `PR-AUC 0.9580` (`ROC-AUC 0.9994`) on leakage-free PaySim (`2.77M` rows).

## Chronological Concept-Drift Evaluation

Evaluating `590,540` IEEE-CIS rows across six chronological ~30-day slices demonstrates silent concept drift: a static Champion trained on Months 1–3 decays monotonically from Month 4 (`PR-AUC 0.1702`, `ECE 0.00355`) to Month 6 (`PR-AUC 0.1536`, `ECE 0.00553`), while unlabeled score PSI remains `< 0.008` (`HEALTHY`). Supervised `PageHinkleyDriftMonitor` tracking detects the error shift in Month 4, and rolling-window adaptive refit with Platt recalibration improves mean Month 4–6 PR-AUC by **+3.22%** (`0.1616` to `0.1668`; **+6.1%** in Month 6) while reducing mean ECE by **35.7%** (`0.00443` to `0.00285`; **-52.1%** in Month 6).

## End-to-End Docker Compose Load Benchmark

Under live concurrent load (`N = 2,000` requests per endpoint, `20` concurrent HTTP keep-alive clients, non-root read-only FastAPI + PostgreSQL 15 + Redis 7 containers, `0.0%` error rate), scaling from 1 to 4 Uvicorn workers with 20-feature Entity-Graph lookups, Conditional SHAP, and single-thread model inference (`nthread=1`) lowers `POST /internal/v1/score` p95 latency from `829.92 ms` (`33.3 TPS`) to **`224.92 ms` (`138.8 TPS`)** — a `15.1%` p95 reduction even relative to the 16-feature 4-worker full-SHAP baseline (`264.79 ms`) — and sustains `118.4 TPS` (`p95 258.41 ms`) on the full `POST /api/v1/transactions` write + shadow-inference pipeline.

# Acknowledgements

The author thanks the maintainers of the IEEE-CIS, ULB Credit Card, and PaySim public fraud datasets, and the open-source communities behind XGBoost, scikit-learn, SHAP, FastAPI, and Next.js.

# References
