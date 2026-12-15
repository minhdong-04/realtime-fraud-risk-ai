---
title: 'SentinelRisk AI and sentinelrisk-core: Leakage-Free Causal Entity-Graph Feature Engineering, Calibrated Cost-Sensitive Risk Decisioning, and Drift Auditing for Real-Time Financial Fraud Detection'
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
date: 15 December 2026
bibliography: paper.bib
---

# Summary

Financial fraud detection research and open-source reference implementations frequently suffer from four systemic engineering failures that prevent laboratory models from generalizing to live payment rails: (1) **temporal and post-outcome data leakage** (random train/test shuffling across timestamps or inclusion of post-authorization balance columns), (2) **training--serving feature skew** between offline batch notebooks and online microservices, (3) **uncalibrated risk probabilities** (or additive anomaly blending) combined with static `0.50` thresholds that destroy expected financial savings under asymmetric transaction-dependent costs, and (4) **silent concept drift** missed by unlabeled score monitoring.

**SentinelRisk AI** (`v3.0.0`) and its standalone zero-web-framework Python package **`sentinelrisk-core`** (`v0.2.0`, published on PyPI) address these gaps as a reproducible, end-to-end open-source reference architecture. `sentinelrisk-core` provides strictly causal $O(1)$-amortized tabular and cross-account **Entity-Graph** sliding-window feature extraction, automated leakage assertions (`LeakageGuard`), logit-space Platt calibration (`PlattCalibrator`), cost-sensitive threshold optimization (`CostSensitiveThresholdOptimizer`), streaming concept-drift monitoring (`compute_psi`, `PageHinkleyDriftMonitor`), and a CI-ready auditing CLI (`sentinelrisk audit`). The full SentinelRisk AI platform integrates these primitives into a hardened FastAPI + PostgreSQL 15 + Redis 7 + Next.js 16 stack featuring conditional TreeSHAP explainability, an interactive Entity-Link fraud-ring investigation console, shadow model evaluation, and closed-loop analyst feedback retraining.

# Statement of Need & State of the Field

Academic fraud benchmarks commonly evaluate gradient-boosted decision trees [@chen2016xgboost; @ke2017lightgbm; @prokhorenkova2018catboost] or anomaly detectors [@liu2008isolation] on public benchmarks such as IEEE-CIS [@ieee_cis_2019], ULB Credit Card [@dalpozzolo2018credit], PaySim [@lopez2016paysim], Feedzai Bank Account Fraud (BAF) [@jesus2022baf], and IBM AML [@altman2023aml]. While strong domain-general Python libraries exist—notably **PyOD / PyOD 2** [@zhao2019pyod; @chen2025pyod2] for outlier detection and **River** [@montiel2021river] for online streaming ML—none provides a unified, zero-framework fraud-domain toolkit enforcing pre-authorization leakage invariants [@kapoor2023leakage], amortized $O(1)$ cross-account entity-graph windows (shared devices and counterparty fan-in), calibrated Bahnsen instance-dependent financial risk optimization [@bahnsen2016feature; @vanderschueren2022predict], and exact offline--online numerical parity with a database-backed serving stack. Earlier streaming reference frameworks such as SCARFF [@carcillo2018scarff] couple detection tightly to Apache Spark clusters, which erases sub-100~ms single-transaction authorization budgets.

Without programmatic leakage and calibration safeguards, three empirical hazards routinely invalidate published results:

1. **Temporal overlap:** Random stratified splitting on IEEE-CIS leaks future card and device histories into training folds, artificially inflating PR-AUC by **+31.5%** (`0.2021` vs. `0.1537` under strict chronological `60/20/20` splitting on identical 20-feature vectors).
2. **Post-outcome columns:** Including post-authorization balance fields (`newbalanceOrig`, `newbalanceDest`) on PaySim yields a trivial `PR-AUC = 1.0000`, masking true pre-authorization difficulty (`PR-AUC = 0.9580`).
3. **Uncalibrated imbalance remedies and anomaly blending:** Linearly blending unsupervised Isolation Forest scores (`0.30` weight) into Platt-calibrated XGBoost probabilities (`0.70` weight) inflates Expected Calibration Error (ECE) **55-fold** on IEEE-CIS (`0.00216` to `0.11914`), **96-fold** on Feedzai BAF (`0.00141` to `0.13481`), and **676-fold** on IBM AML (`0.00020` to `0.13518`), collapsing IEEE-CIS Bahnsen savings from **57.46%** to **19.12%** at `$5` and **-6.91% net loss** at `$10`. Similarly, uncalibrated `scale_pos_weight`, SMOTE [@chawla2002smote], undersampling [@dalpozzolo2015undersampling], and amount-weighted CS-XGBoost inflate ECE 62--159$\times$ and drive `$10` Bayes savings down to `-48.68%` to `+3.85%`.

# Software Architecture & Methodology

## Standalone Toolkit (`sentinelrisk-core v0.2.0`)

`sentinelrisk-core` depends solely on `numpy` and `scikit-learn`, cleanly decoupled from web and database frameworks:

- **`CausalOnlineFeatureBuilder`**: Maintains bounded-LRU per-account (`5m`, `1h`, `24h`, `30d`) and cross-account entity (`device_id` `24h`/`1h`, `merchant_id` `1h`) deques updated strictly *after* computing each transaction's feature vector, guaranteeing zero look-ahead. It emits **20 ordered causal features** (`16` single-account tabular features + `4` Causal Entity-Graph features), with `include_graph=False` available for 16-feature compatibility.
- **`LeakageGuard` & `sentinelrisk audit` CLI**: Programmatically rejects overlapping chronological splits, banned post-outcome fields, and high-correlation proxy features (`|r| >= 0.85`). The `sentinelrisk audit` CLI exits with status code `2` on any leakage violation for direct CI/CD gating.
- **`PlattCalibrator` & `CostSensitiveThresholdOptimizer`**: Fits logit-space sigmoid calibration [@platt1999probabilistic] on held-out validation splits and optimizes expected financial loss under asymmetric and Bahnsen instance-dependent cost matrices [@bahnsen2016feature].
- **`compute_psi` & `PageHinkleyDriftMonitor`**: Combines quantile-binned Population Stability Index (PSI) with sequential Page-Hinkley change-point detection [@page1954continuous] for streaming prediction-error drift.

## Full-Stack Risk Engine & Explainability

The SentinelRisk AI backend (`FastAPI`, `SQLAlchemy 2.0`, `Alembic`, `PostgreSQL 15`, `Redis 7`) consumes the exact 20-feature schema, verified to numerical parity (`rtol=1e-5, atol=1e-5`) against `CausalOnlineFeatureBuilder` in multi-account timezone test `ML-FP-06`. Informed by our ablation study, `RiskEngine` uses Platt-calibrated XGBoost as the sole primary probability score (`alpha=1.0, beta=0.0`) and runs Isolation Forest strictly as an auxiliary zero-day novelty gate (`anomaly_score >= 0.85`). To preserve explainability [@lundberg2017unified; @lundberg2020trees] without paying TreeSHAP overhead on benign traffic, **Conditional SHAP** computes Top-10 attributions automatically for `MEDIUM`/`HIGH` risk predictions and on-demand for `LOW`-risk inspections.

# Empirical Validation

All benchmarks are reproducible via repository scripts (`journal_experiments.json`, `cost_imbalance_ablation.json`, `extended_journal_experiments.json`, `drift_evaluation.json`, `api_load_benchmark.json`) spanning **9.72 million transactions across five public benchmarks**.

## Multi-Dataset Entity-Graph, Cost-Sensitive & Fairness Validation (9.72M Transactions)

- **IEEE-CIS (590,540 rows, strict chronological 60/20/20, `1,000`-draw paired bootstrap):** Expanding from `8` core features (`PR-AUC 0.1062`) to `16` causal tabular features (`0.1341 [0.1267, 0.1420]`) and **`20` causal tabular + entity-graph features (`0.1537 [0.1444, 0.1634]`)** yields a **+14.6% relative PR-AUC gain** (paired $p = 0.001$; **+16.5%** / `0.1562` for shared-device graph features alone, $p = 0.001$). Across 9 baselines (including `CatBoost 0.1544`, `LightGBM 0.1546`, `MLP 0.1017`, `Random Forest 0.1498`), `XGBoost + Platt` ties top GBDTs on PR-AUC ($p > 0.66$), beats `MLP` (`+0.0520, p = 0.001`), achieves the highest ROC-AUC (`0.7784`), lowest 5-seed variance (`0.1531 ± 0.0010`), and fastest CPU inference (`p95 = 0.33 ms`). Under Bahnsen Bayes thresholding ($C_a = \$5$), it achieves **57.46% net financial savings** (`VDR = 78.04%`), outperforming a validation-tuned global threshold (`43.64%`) by **+13.82 pp** and recalibrated amount-weighted CS-XGBoost (`36.32%` vs. `44.31%` at `$10`) by **+7.99 pp**.
- **IBM AML HI-Small (5,078,345 rows, real counterparty graph):** Adding our four $O(1)$ causal counterparty fan-in features surges PR-AUC by **+84.2%** (`0.2602` to `0.4793`, paired $p = 0.002$), cuts ECE by `41.2%` (`0.00034` to `0.00020`), lifts `Precision@0.1%` from `45.91%` to **`71.77%`**, and delivers **99.61%** real-USD Bayes savings (`C_a = $25`) vs. `83.85%` global and `27.18%` naive `0.50`.
- **Feedzai BAF (1,000,000 rows, Months 0--7 fairness & drift), ULB CreditCard (284,807 rows) & PaySim (2,770,409 rows):** On BAF, `XGBoost + Platt` leads `Recall@5%FPR` (`58.48%` vs. `47.26%` MLP, $p = 0.002$), cuts ECE to `0.00141`, and validation group-calibrated thresholds elevate age-based Predictive Equality (`age >= 50` vs. `< 50`) nearly threefold (`0.3289` to **`0.9468`**). Real-amount Bayes savings reach **75.37%** on BAF, **62.96%** on ULB CreditCard (EUR), and **99.99%** on leakage-free PaySim.

## Chronological Concept-Drift & Docker Compose Load Benchmarks

Across six ~30-day IEEE-CIS slices, a static Champion decays monotonically from Month 4 (`PR-AUC 0.1702`, `ECE 0.00355`) to Month 6 (`PR-AUC 0.1536`, `ECE 0.00553`) while unlabeled score PSI stays `< 0.008` (`HEALTHY`). Supervised `PageHinkleyDriftMonitor` detects the shift in Month 4; rolling-window adaptive refit lifts Month 4--6 mean PR-AUC by **+3.22%** (**+6.1%** in Month 6) and cuts mean ECE by **35.7%** (**-52.1%** in Month 6). Under live Docker Compose load (`N = 2,000` requests/endpoint, `20` concurrent clients, `0.0%` errors), four Uvicorn workers with 20-feature Entity-Graph lookups, Conditional SHAP, and `nthread=1` sustain **`138.8 TPS` (`p50 130.32 ms`, `p95 224.92 ms`)** on `/internal/v1/score` and **`118.4 TPS` (`p50 160.09 ms`, `p95 258.41 ms`)** on `/api/v1/transactions`.

# Acknowledgements

The author thanks the maintainers of the IEEE-CIS, ULB Credit Card, PaySim, Feedzai BAF, and IBM AML public fraud datasets, and the open-source communities behind XGBoost, LightGBM, CatBoost, scikit-learn, SHAP, FastAPI, and Next.js.

# References
