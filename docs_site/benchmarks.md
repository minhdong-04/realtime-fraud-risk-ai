# Benchmarks, Concept Drift & Production Load Tests

All experiments are 100% reproducible via `scripts/run_scientific_benchmark.py`, `scripts/run_drift_evaluation.py`, and `scripts/run_api_load_benchmark.py`. Raw outputs are versioned in `backend/ml/artifacts/`.

## 1. IEEE-CIS 20-Feature Causal Benchmarks (`590,540` Rows, Strict `60/20/20` Temporal Split)

Test set: `118,108` chronologically future transactions (`3.44%` fraud rate). Business cost uses asymmetric $C_{\text{FN}} = \$100, C_{\text{FP}} = \$1$.

| Model (20 Causal Tabular + Entity-Graph Features) | PR-AUC (95% Bootstrap CI) | ROC-AUC | ECE | Expected Cost | Single-Txn p95 |
|---|---:|---:|---:|---:|---:|
| Logistic Regression | `0.0779` `[0.0747, 0.0809]` | `0.7132` | `0.00467` | `$111,735` | `1.18 ms` |
| Random Forest | `0.1498` `[0.1413, 0.1583]` | `0.7760` | `0.00170` | `$102,983` | `83.30 ms` |
| HistGradientBoosting | `0.1467` `[0.1379, 0.1566]` | `0.7727` | `0.00217` | `$102,242` | `19.39 ms` |
| LightGBM | **`0.1546`** `[0.1463, 0.1636]` | `0.7778` | `0.00210` | **`$102,184`** | `1.49 ms` |
| XGBoost (Raw) | `0.1537` `[0.1455, 0.1614]` | **`0.7784`** | **`0.00168`** | `$102,936` | `2.33 ms` |
| **XGBoost + Platt (Champion)** | `0.1537` `[0.1455, 0.1614]` | **`0.7784`** | `0.00216` | `$104,298` | **`0.89 ms`** |
| Hybrid Blend (`0.7 XGB + 0.3 IsoForest`) | `0.1461` `[0.1380, 0.1535]` | `0.7491` | `0.11914` | `$110,295` | `15.11 ms` |

### Feature & Leakage Ablations

| Regime | Dataset | PR-AUC | ROC-AUC | Takeaway |
|---|---|---:|---:|---|
| 8 Core Online Features | IEEE-CIS (`590K`) | `0.1062` | `0.7082` | Minimal baseline |
| 16 Causal Tabular (`v2.1`) | IEEE-CIS (`590K`) | `0.1341` | `0.7754` | `+26.3%` PR-AUC over 8 Core |
| **20 Causal Tabular + Entity-Graph (`v3.0`)** | IEEE-CIS (`590K`) | **`0.1537`** | **`0.7784`** | **`+14.6%` PR-AUC over 16-feat (non-overlapping 95% CI)** |
| 20 Causal Random Split (Leaky) | IEEE-CIS (`590K`) | `0.2021` | `0.8022` | Random split inflates PR-AUC by `+31.5%` |
| 71 Offline Rich Features (Reference) | IEEE-CIS (`590K`) | `0.4398` | `0.8731` | Offline upper bound with Vesta/identity enrichment |
| Temporal 30 PCA + Amt + Time (XGBoost) | ULB CreditCard (`284K`) | `0.7813` | `0.9853` | Real-world European card benchmark |
| Pre-Txn Causal 8-Feat (Leakage-Free) | PaySim (`2.77M`, synthetic) | `0.9580` | `0.9994` | Clean pre-authorization synthetic benchmark |
| Post-Balance 12-Feat (Leaky) | PaySim (`2.77M`, synthetic) | `1.0000` | `1.0000` | Trivial leakage from `newbalanceOrig` / `newbalanceDest` |

## 2. Chronological Concept-Drift Evaluation (`drift_evaluation.json`)

Six equal chronological slices (~30 days each) across `590,540` IEEE-CIS rows:

| Evaluation Month | Static PR-AUC | Adaptive Refit PR-AUC | Static ECE | Adaptive Refit ECE | Score PSI vs M3 | Page-Hinkley Alarms |
|---|---:|---:|---:|---:|---:|---:|
| Month 4 | `0.1702` | `0.1702` (`+0.0000`) | `0.00355` | `0.00355` | `0.0072` (`HEALTHY`) | `1` |
| Month 5 | `0.1611` | **`0.1671`** (`+0.0060`) | `0.00420` | **`0.00236`** | `0.0016` (`HEALTHY`) | `0` |
| Month 6 | `0.1536` | **`0.1630`** (`+0.0094`) | `0.00553` | **`0.00265`** | `0.0008` (`HEALTHY`) | `0` |
| **Mean (M4–M6)** | `0.1616` | **`0.1668` (`+3.22%`)** | `0.00443` | **`0.00285` (`-35.7%`)** | `< 0.008` | `1` |

**Key Insight:** Pure unlabeled score PSI stayed `< 0.008` (`HEALTHY`) even while Static Champion PR-AUC decayed `-9.8%` and ECE rose `+55.8%` from Month 4 to Month 6. Supervised Page-Hinkley error tracking fired an alarm in Month 4, and periodic adaptive rolling refit + Platt recalibration cut Month-6 calibration error by `52.1%`.

## 3. End-to-End Docker Compose Load Benchmarks (`api_load_benchmark.json`)

Measured on live `FastAPI + PostgreSQL 15 + Redis 7` containers (`N = 2,000` requests/endpoint, `c = 20` concurrent HTTP keep-alive clients, `0.0%` errors across all runs, i7-12700H / 15.7 GB RAM):

| Configuration | Endpoint | p50 | p95 | p99 | Throughput | Errors |
|---|---|---:|---:|---:|---:|---:|
| `v2.1` 1 worker (16-feat, full SHAP) | `POST /internal/v1/score` | `584.52 ms` | `829.92 ms` | `983.53 ms` | `33.3 TPS` | `0.0%` |
| `v2.1` 1 worker (16-feat, full SHAP) | `POST /api/v1/transactions` | `958.45 ms` | `2,158.19 ms` | `2,675.99 ms` | `17.6 TPS` | `0.0%` |
| `v2.1` 4 workers (16-feat, full SHAP) | `POST /internal/v1/score` | `113.41 ms` | `264.79 ms` | `319.91 ms` | `145.5 TPS` | `0.0%` |
| `v2.1` 4 workers (16-feat, full SHAP) | `POST /api/v1/transactions` | `134.27 ms` | `207.54 ms` | `249.13 ms` | `143.1 TPS` | `0.0%` |
| **`v3.0` 4 workers (20-feat Graph + Conditional SHAP + `nthread=1`)** | `POST /internal/v1/score` | `130.32 ms` | **`224.92 ms`** | `339.50 ms` | `138.8 TPS` | `0.0%` |
| **`v3.0` 4 workers (20-feat Graph + Conditional SHAP + `nthread=1`)** | `POST /api/v1/transactions` | `160.09 ms` | `258.41 ms` | `388.82 ms` | `118.4 TPS` | `0.0%` |
