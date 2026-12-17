---
title: 'SentinelRisk AI and sentinelrisk-core: leakage-free causal entity-graph features, calibrated cost-sensitive risk decisioning, and drift auditing for real-time financial fraud detection'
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
  - name: Independent Researcher, Ho Chi Minh City, Vietnam
    index: 1
date: 18 December 2026
bibliography: paper.bib
---

# Summary

Financial fraud detection codebases and academic reference repositories often struggle to translate offline notebook accuracy into live payment protection because of four recurring engineering defects: temporal and post-outcome data leakage from random timestamp splits or post-settlement balance columns, training-to-serving feature skew between batch notebooks and low-latency microservices, uncalibrated risk scores paired with static `0.50` thresholds that erode dollar savings under asymmetric costs, and silent concept drift missed by unlabeled score monitoring.

SentinelRisk AI, version `3.0.0`, and its standalone zero-web-framework Python package `sentinelrisk-core`, version `0.2.0` on PyPI, provide a reproducible open-source reference architecture that resolves these gaps in one codebase. The `sentinelrisk-core` package implements strictly causal $O(1)$-amortized tabular and cross-account entity-graph sliding-window extractors, automated leakage assertions via `LeakageGuard`, logit-space Platt calibration via `PlattCalibrator`, cost-sensitive threshold optimization via `CostSensitiveThresholdOptimizer`, streaming concept-drift monitoring via `compute_psi` and `PageHinkleyDriftMonitor`, and a continuous-integration auditing command `sentinelrisk audit`. The full SentinelRisk AI platform integrates these primitives into a hardened FastAPI, PostgreSQL 15, Redis 7, and Next.js 16.5 stack with conditional TreeSHAP explainability, an interactive bipartite entity-link investigation console, shadow model evaluation, and closed-loop analyst feedback retraining.

# Statement of need and state of the field

Fraud detection studies commonly evaluate gradient-boosted decision trees [@chen2016xgboost; @ke2017lightgbm; @prokhorenkova2018catboost] or anomaly detectors [@liu2008isolation] on public benchmarks such as IEEE-CIS [@ieee_cis_2019], ULB Credit Card [@dalpozzolo2018credit], PaySim [@lopez2016paysim], Feedzai Bank Account Fraud [@jesus2022baf], and IBM AML [@altman2023aml]. Established domain-general Python toolkits exist, notably PyOD and PyOD 2 [@zhao2019pyod; @chen2025pyod2] for outlier detection and River [@montiel2021river] for online streaming learning, yet none provides a unified, zero-framework fraud-domain package that combines pre-authorization leakage invariants [@kapoor2023leakage], amortized $O(1)$ cross-account entity-graph windows, calibrated Bahnsen instance-dependent financial risk optimization [@bahnsen2016feature; @vanderschueren2022predict], and verified offline-to-online numerical parity with a database-backed serving stack. Earlier streaming reference frameworks such as SCARFF [@carcillo2018scarff] couple scoring tightly to Apache Spark clusters, whose micro-batch overhead conflicts with sub-100~ms single-transaction authorization budgets.

Without programmatic leakage and calibration safeguards, three empirical hazards routinely distort published results:

1. Temporal overlap: random stratified splitting on IEEE-CIS leaks future card and device histories into training folds, inflating PR-AUC by 31.5%, from `0.1537` under strict chronological 60/20/20 splitting to `0.2021` on identical 20-feature vectors.
2. Post-outcome columns: retaining post-authorization balances `newbalanceOrig` and `newbalanceDest` on PaySim yields a trivial PR-AUC of `1.0000`, obscuring true pre-authorization difficulty at `0.9580`.
3. Uncalibrated imbalance remedies and anomaly blending: linearly blending Isolation Forest scores at weight `0.30` into Platt-calibrated XGBoost probabilities at weight `0.70` inflates expected calibration error 55-fold on IEEE-CIS from `0.00216` to `0.11914`, 96-fold on Feedzai BAF from `0.00141` to `0.13481`, and 676-fold on IBM AML from `0.00020` to `0.13518`. On IEEE-CIS, this distortion drops Bahnsen Bayes savings from `57.46%` to `19.12%` at `$5` alert cost and to a `-6.91%` net loss at `$10`. Likewise, uncalibrated `scale_pos_weight`, SMOTE [@chawla2002smote], random undersampling [@dalpozzolo2015undersampling], and amount-weighted cost-sensitive XGBoost inflate calibration error 62 to 159 times and reduce `$10` Bayes savings to between `-48.68%` and `3.85%`.

# Software architecture and methodology

## Standalone toolkit

`sentinelrisk-core` depends solely on `numpy` and `scikit-learn`, remaining decoupled from web servers and databases:

- `CausalOnlineFeatureBuilder` maintains bounded least-recently-used account windows over 5 minutes, 1 hour, 24 hours, and 30 days alongside cross-account entity deques over device and counterparty identifiers. State updates strictly after extracting each feature vector, preventing look-ahead leakage across 20 ordered causal features, with `include_graph=False` retained for 16-feature compatibility.
- `LeakageGuard` and the `sentinelrisk audit` CLI reject overlapping chronological splits, banned post-outcome columns, and high-correlation proxy columns above `|r| = 0.85`, exiting with status code `2` on failure for direct CI/CD gating.
- `PlattCalibrator` and `CostSensitiveThresholdOptimizer` fit logit-space sigmoid calibration [@platt1999probabilistic] on held-out validation splits and minimize expected financial loss under asymmetric and Bahnsen instance-dependent cost matrices [@bahnsen2016feature].
- `compute_psi` and `PageHinkleyDriftMonitor` pair quantile-binned population stability index with sequential Page-Hinkley change-point detection [@page1954continuous] over streaming prediction errors.

## Full-stack risk engine and explainability

The SentinelRisk AI backend, built on FastAPI, SQLAlchemy 2.0, Alembic, PostgreSQL 15, and Redis 7, consumes the identical 20-feature contract verified to numerical parity within `rtol=1e-5` and `atol=1e-5` against `CausalOnlineFeatureBuilder` in multi-account timezone test `ML-FP-06`. Guided by our calibration audit, `RiskEngine` sets the primary probability strictly to Platt-calibrated XGBoost with `alpha=1.0` and `beta=0.0`, while isolating Isolation Forest into an auxiliary zero-day novelty gate triggered at `anomaly_score >= 0.85`. Conditional TreeSHAP [@lundberg2017unified; @lundberg2020trees] computes top-10 attributions automatically for medium-risk and high-risk predictions and on demand for low-risk inspections, avoiding CPU contention on benign traffic.

# Empirical validation

All benchmarks are reproducible via repository scripts producing `journal_experiments.json`, `cost_imbalance_ablation.json`, `extended_journal_experiments.json`, `drift_evaluation.json`, and `api_load_benchmark.json` across 9,724,101 transactions from five public benchmarks.

## Multi-dataset entity-graph, cost-sensitive, and fairness validation

- IEEE-CIS across 590,540 rows with strict chronological 60/20/20 splitting and 1,000-draw paired bootstrap: expanding from 8 core features at PR-AUC `0.1062` to 16 causal tabular features at `0.1341` and 20 causal tabular plus entity-graph features at `0.1537` yields a 14.6% relative PR-AUC gain, $p = 0.001$, with leave-one-group-out ablation isolating a 16.5% gain to `0.1562` for shared-device graph features alone, $p = 0.001$. Across nine baselines including CatBoost at `0.1544`, LightGBM at `0.1546`, MLP at `0.1017`, and random forest at `0.1498`, Platt-calibrated XGBoost ties top tree baselines on PR-AUC with $p > 0.66$, beats MLP by `0.0520` at $p = 0.001$, achieves peak ROC-AUC at `0.7784`, lowest five-seed variance at `0.1531 ± 0.0010`, and fastest pure single-row CPU scoring latency at `0.33 ms` p95. Under Bahnsen Bayes thresholding across eight cost and friction regimes, it beats validation-tuned global thresholds by 0.56 to 18.24 percentage points, reaching `57.46%` financial savings and `78.04%` value detection rate at `$5` alert cost versus `43.64%` global, and beats recalibrated amount-weighted XGBoost at `$10` by 7.99 percentage points; recalibrated 1:4 undersampling reaches `44.57%` versus `44.31%` at `$10` at the expense of a 5.5% drop in PR-AUC to `0.1452`.
- IBM AML HI-Small across 5,078,345 transfers with real account-to-account identifiers: adding four $O(1)$ causal counterparty fan-in features lifts PR-AUC by 84.2% from `0.2602` to `0.4793`, paired $p = 0.002$, cuts ECE by 41.2% from `0.00034` to `0.00020`, raises precision at the top 0.1% of alerts from `45.91%` to `71.77%`, cuts `$25` Bayes alert workload by 30% from `6.15%` to `4.32%`, and raises validation-tuned global-threshold savings by 11.71 percentage points from `72.14%` to `83.85%`, while both calibrated models round to `99.61%` Bayes savings on USD transfers averaging `$297,189` versus `27.18%` for naive `0.50` thresholding.
- Feedzai BAF across 1,000,000 applications, ULB CreditCard across 284,807 transactions, and PaySim across 2,770,409 records: on Feedzai BAF, Platt-calibrated XGBoost leads recall at 5% FPR at `58.48%` versus `47.26%` for MLP, $p = 0.002$, lowers ECE to `0.00141`, and validation group-calibrated thresholds lift age-based predictive equality nearly threefold from `0.3289` to `0.9468` while holding realized test FPR at `6.09%` under temporal shift and trading 2.94 percentage points of realized 5%-FPR `$10` savings from `64.55%` to `61.61%`. Real-amount Bayes savings reach `75.37%` on Feedzai BAF, `62.96%` on ULB CreditCard in EUR, and `99.99%` on leakage-free PaySim.

## Chronological concept-drift and Docker Compose load benchmarks

Across six monthly IEEE-CIS slices, a static champion decays monotonically from Month 4 at PR-AUC `0.1702` and ECE `0.00355` to Month 6 at PR-AUC `0.1536` and ECE `0.00553` while unlabeled score PSI stays below `0.008`. Supervised `PageHinkleyDriftMonitor` over streaming squared prediction errors with $\delta = 0.002$ and $\lambda = 50.0$ emits two alarms in Month 4 and one in Month 5, triggering two expanding-window refits that match scheduled monthly retraining exactly, raising mean Months 4 through 6 PR-AUC by 3.22%, including 6.1% in Month 6, while cutting mean ECE by 35.7% and Month-6 ECE by 52.1%. Under live Docker Compose load across 2,000 requests per endpoint with 20 concurrent clients and zero errors, four Uvicorn workers with 20-feature PostgreSQL entity-graph lookups, conditional SHAP, and `nthread=1` sustain `138.8 TPS` at `130.32 ms` p50 and `224.92 ms` p95 end-to-end latency on `/internal/v1/score`, and `118.4 TPS` at `160.09 ms` p50 and `258.41 ms` p95 on `/api/v1/transactions`, reflecting a `50.9 ms` p95 synchronous PostgreSQL write-path overhead compared with `143.1 TPS` and `207.54 ms` p95 on the four-worker 16-feature stack.

# Acknowledgements

The author thanks the maintainers of the IEEE-CIS, ULB Credit Card, PaySim, Feedzai BAF, and IBM AML public datasets, along with the open-source communities behind XGBoost, LightGBM, CatBoost, scikit-learn, SHAP, FastAPI, and Next.js.

# References
