# SentinelRisk AI — Real-Time Leakage-Free Fraud & Transaction Risk Platform

[![CI/CD Pipeline](https://github.com/minhdong-04/realtime-fraud-risk-ai/actions/workflows/test.yml/badge.svg)](https://github.com/minhdong-04/realtime-fraud-risk-ai/actions/workflows/test.yml)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24865910.svg)](https://doi.org/10.5281/zenodo.24865910)
[![PyPI](https://img.shields.io/pypi/v/sentinelrisk-core.svg)](https://pypi.org/project/sentinelrisk-core/)
[![ORCID](https://img.shields.io/badge/ORCID-0009--0002--0608--8608-A6CE39?logo=orcid&logoColor=white)](https://orcid.org/0009-0002-0608-8608)
[![License: AGPL v3](https://img.shields.io/badge/License-AGPL_v3-blue.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](backend/requirements.txt)
[![Next.js 16.5](https://img.shields.io/badge/Next.js-16.5-000000?logo=next.js&logoColor=white)](frontend/package.json)

**TL;DR (`v3.0.0`):**
- **What it is:** An open-source (`AGPL-3.0-only`) real-time financial fraud risk platform (`FastAPI + PostgreSQL 15 + Redis 7 + Kafka + Next.js 16.5`), standalone PyPI toolkit & CLI (`pip install sentinelrisk-core` `v0.2.0`, `sentinelrisk audit`), Render cloud blueprint ([`render.yaml`](render.yaml)), MkDocs site ([`docs_site/`](docs_site/index.md)), full Elsevier *Decision Support Systems* LaTeX manuscript ([`paper/manuscript_dss.tex`](paper/manuscript_dss.tex)), and JOSS software paper ([`paper/paper.md`](paper/paper.md)).
- **What it proves:** Strictly chronological, leakage-free benchmarking across **9,724,101 transactions spanning 5 public benchmarks (IEEE-CIS, ULB CreditCard, PaySim, Feedzai BAF NeurIPS 2022, and IBM AML NeurIPS 2023)**. Amortized $O(1)$ **Causal Entity-Graph** features lift deployed 20-feature IEEE-CIS PR-AUC by **`+14.6%`** (`0.1341 → 0.1537`, `p = 0.001`; `+16.5%` from shared-device edges in ablation; `0.33 ms` p95 pure single-row CPU scoring) and surge **IBM AML (5.08M)** PR-AUC by **`+84.2%`** (`0.2602 → 0.4793`, `p = 0.002`, `Precision@0.1% 71.8%`, `-30%` Bayes alert load); uncalibrated `scale_pos_weight`, SMOTE, amount-weighted CS-XGBoost, and Hybrid IF inflate ECE `55–676×` and drive `$10` Bahnsen Bayes savings into **`-48.68%` to `-6.91%` net loss** (while uncalibrated 1:4 undersampling drops `$10` savings to `+3.85%`); calibrated Bayes decisioning beats global thresholds by **`+0.56` to `+18.24 pp`** across all 8 cost/friction regimes (`+13.82` to `+18.24 pp` at `γ=0, C_a ≥ $5`); group-calibrated thresholds lift **Feedzai BAF (1M)** age fairness (`PE ratio`) from `0.3289 → 0.9468` (`6.09%` realized test FPR under temporal shift); 6-month drift testing proves silent decay (`PSI < 0.008`) caught by supervised Page-Hinkley (`δ=0.002, λ=50.0` on squared error, matching monthly refit at `-52.1%` M6 ECE); and live 4-worker Docker load (`N = 2,000`/endpoint, `c = 20`, `0.0%` errors) sustains **`138.8 TPS` (`p95 224.92 ms`)** end-to-end on `/internal/v1/score` and **`118.4 TPS` (`p95 258.41 ms`)** on `/api/v1/transactions`.
- **Honest scope:** Built as an auditable reference platform and research benchmark—see [Limitations](#limitations--known-risks), [Model Card](MODEL_CARD.md), and [Data Licenses](#license-data-terms--commercial-use) before any commercial deployment.

> **Tóm tắt (Tiếng Việt):** **SentinelRisk AI (`v3.0.0`)** là nền tảng phát hiện gian lận tài chính thời gian thực mã nguồn mở (`AGPL-3.0-only`, [Zenodo Concept DOI `10.5281/zenodo.24865910`](https://doi.org/10.5281/zenodo.24865910)) nâng cấp lên **20 đặc trưng nhân quả (16 đặc trưng cửa sổ tài khoản + 4 đặc trưng đồ thị thực thể Causal Entity-Graph)** tăng **`+14,6%` PR-AUC** trên IEEE-CIS (`0.1341 → 0.1537`, CI 95% không chồng lấn), kèm đồ thị mạng lưới vòng gian lận (`/analyst/[caseId]`), **Conditional SHAP**, giám sát trôi khái niệm (`PSI + Page-Hinkley`, phục hồi `-35,7%` ECE sau tái huấn luyện trượt), CLI kiểm định rò rỉ [`sentinelrisk audit`](packages/sentinelrisk-core/README.md) (`sentinelrisk-core 0.2.0` trên PyPI), bản triển khai đám mây [`render.yaml`](render.yaml), tài liệu MkDocs và bản thảo khoa học [`paper/paper.md`](paper/paper.md).

---

## Live Product Tour (`v3.0.0`)

![SentinelRisk AI v3.0.0 Interactive Product Tour: Login, Queue, TreeSHAP, Causal Entity-Graph Fraud Ring, Manager Analytics, MLOps](assets/demo-tour.gif)

| Causal Entity-Graph Fraud-Ring Panel (`/analyst/[caseId]`) | Per-Transaction TreeSHAP Waterfall & HITL Audit (`/analyst/[caseId]`) |
| :---: | :---: |
| ![Causal Entity-Graph Fraud-Ring Network Panel](assets/ui-entity-graph.png) | ![SHAP Top-10 Feature Attributions and HITL Decision Panel](assets/ui-shap.png) |

| Live Analyst Review Queue (`/analyst`) | Risk Manager Analytics (`/manager`) | Model Registry, Drift PSI & Shadow (`/ml-engineer`) |
| :---: | :---: | :---: |
| ![Analyst Queue with Live WebSocket](assets/ui-analyst.png) | ![Risk Manager Analytics Dashboard](assets/ui-manager.png) | ![Model Management Telemetry and Registry](assets/ui-mlops.png) |

---

## System Architecture

```mermaid
flowchart LR
    Ingest["Transaction API / Kafka Stream / PaySim"] --> FS["Causal 20-Feature Store\n16 Account Windows + 4 Cross-Account Entity-Graph\n(Indexed PostgreSQL + Redis + Bounded LRU)"]
    FS --> Risk["Risk Engine (nthread=1)\nPrimary: XGBoost + Platt (alpha=1.0, calibrated)\nAux Novelty: Isolation Forest (>=0.85) + Dynamic Rules"]
    Risk --> SHAP["Conditional SHAP TreeExplainer\n(Auto on MEDIUM/HIGH • On-Demand on LOW)"]
    Risk -. "BR-08 Shadow Eval" .-> Shadow["Challenger Candidate\n(v1.1.0-candidate)"]
    Risk --> DB[("PostgreSQL 15 / Alembic\n10-Table Schema + Entity Indexes + Audit Trail")]
    SHAP --> DB
    DB --> WS["FastAPI REST + Entity-Graph API + JWT WebSocket"]
    WS --> UI["Next.js 16.5 HITL Workspace\nQueue • SHAP • Entity Network • Manager • MLOps"]
```

### Architecture Trade-offs & Scale-Out Path (Why Redis + Kafka, Not Spark)
- **Online Scoring Path:** SentinelRisk AI uses FastAPI + PostgreSQL 15 + Redis 7 + `aiokafka` instead of Spark Structured Streaming. Spark's micro-batch architecture typically adds `100–500 ms` latency and multi-GB JVM overhead, erasing our `< 1 ms` CPU model inference (`0.33 ms` p95 single-row `n_jobs=1`) and `< 100 ms` sequential single-stream API latency (`42–54 ms` p95; concurrent tail latency on 1 and 4 workers is reported transparently below).
- **Offline Benchmark & Training (`9.72M` rows across 5 benchmarks):** At single-node scale (`< 10 GB` Parquet/CSV), vectorized Python/NumPy/XGBoost/LightGBM/CatBoost executes the full 9-model IEEE-CIS journal suite (`journal_experiments.json`), cost/imbalance ablation (`cost_imbalance_ablation.json`), and 6.08M-row BAF + IBM AML suite (`extended_journal_experiments.json`) reproducibly without JVM startup or shuffle overhead.
- **When to Scale Out (estimated threshold: roughly `> 50M` rows/day or `> 10k` TPS):** Add **PySpark** strictly for distributed offline feature backfill (`Window.partitionBy(entity).orderBy(ts)`) and **Apache Flink** + Redis/ScyllaDB for stateful online event-time graph windows—sharing the exact 20-feature contract verified against training–serving skew in [`tests/ml/test_feature_parity.py`](tests/ml/test_feature_parity.py) (`ML-FP-06`).

---

## Scientific Benchmark, Causal Entity-Graph & Concept-Drift Proof

All model metrics are reproduced by [`scripts/run_journal_experiments.py`](scripts/run_journal_experiments.py) (`journal_experiments.json`), [`scripts/run_cost_imbalance_ablation.py`](scripts/run_cost_imbalance_ablation.py) (`cost_imbalance_ablation.json`), [`scripts/run_extended_datasets.py`](scripts/run_extended_datasets.py) (`extended_journal_experiments.json`), and [`scripts/run_drift_evaluation.py`](scripts/run_drift_evaluation.py) (`drift_evaluation.json`) under strict chronological splits with `1,000`-draw paired stratified bootstrap tests. Hardware: `Intel Core i7-12700H` (14 cores / 20 threads, `15.7 GB` RAM, Python 3.12 CPU).

### 1. Fair 9-Model Benchmark on IEEE-CIS 20 Causal Online Features (`590,540` txns; test `118,108`, fraud `3.44%`, `$609.9k` exposure)

| Model (20 Causal Online Features) | PR-AUC (95% CI, `n=1000`) | ROC-AUC | Brier | ECE ↓ | Bahnsen Bayes Sav@`$5` (VDR%) | Model Inference p95 (CPU) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| LightGBM | **`0.1546`** `[0.1450, 0.1648]` | `0.7778` | `0.03117` | `0.00210` | `57.47%` (`77.09%`) | `1.19 ms` |
| CatBoost | `0.1544` `[0.1445, 0.1649]` | `0.7742` | `0.03118` | `0.00243` | **`57.72%`** (`77.08%`) | `0.75 ms` |
| **XGBoost + Platt (Champion)** | `0.1537` `[0.1444, 0.1634]` | **`0.7784`** | `0.03119` | `0.00216` | `57.46%` (**`78.04%`**) | **`0.33 ms`** |
| XGBoost (Raw) | `0.1537` `[0.1444, 0.1634]` | **`0.7784`** | **`0.03113`** | **`0.00168`** | `57.40%` (`77.44%`) | **`0.33 ms`** |
| Random Forest | `0.1498` `[0.1406, 0.1594]` | `0.7760` | `0.03126` | `0.00170` | `56.50%` (`77.39%`) | `10.38 ms` |
| HistGradientBoosting | `0.1467` `[0.1377, 0.1568]` | `0.7727` | `0.03132` | `0.00217` | `57.54%` (`77.24%`) | `13.86 ms` |
| Hybrid (`0.7` XGB+Platt + `0.3` IsoForest) | `0.1461` `[0.1370, 0.1556]` | `0.7491` | `0.04557` | `0.11914` | `19.12%` (`-6.91%` @`$10`) | `8.96 ms` |
| MLP (Neural Net, 64–32 ReLU) | `0.1017` `[0.0974, 0.1064]` | `0.7551` | `0.03512` | `0.01055` | `54.33%` (`73.69%`) | `0.92 ms` |
| Logistic Regression | `0.0779` `[0.0748, 0.0811]` | `0.7132` | `0.03409` | `0.00467` | `53.08%` (`74.99%`) | `0.90 ms` |

- **Why `XGBoost + Platt` is Champion:** Ties `LightGBM` (`p = 0.664`) and `CatBoost` (`p = 0.742`) on PR-AUC, decisively outperforms `MLP` (`+0.0520, p = 0.001`), achieves the **highest ROC-AUC (`0.7784`)**, **tightest 5-seed variance (`0.1531 ± 0.0010`)**, and **fastest single-transaction CPU p95 (`0.33 ms` — `2.3×` faster than CatBoost, `3.6×` faster than LightGBM)**.
- **Predict-then-Optimize vs. Cost-Sensitive Training & Resampling (`cost_imbalance_ablation.json`):** Uncalibrated `scale_pos_weight` (`ECE 0.34377`, `Sav@$10 -48.68%`), `SMOTE` (`ECE 0.15644`, `-24.26%`), `Amount-Weighted CS-XGBoost` (`ECE 0.25758`, `-19.46%`), and `Hybrid IF` (`ECE 0.11914`, `-6.91%`) all destroy calibration and cause net financial loss under Bayes Eq. (8), while uncalibrated `1:4 Undersampling` inflates ECE `62×` (`0.13358`) and compresses `$10` savings to `+3.85%`. After Platt recalibration, unweighted `XGBoost + Platt` achieves the highest PR-AUC (`0.1537, p = 0.001`) and outperforms `SMOTE + Platt` (`PR 0.1403`, `+1.78 pp` at `$10`), `scale_pos_weight + Platt` (`PR 0.1476`, `+1.43 pp`), and `CS-XGBoost + Platt` (`PR 0.0742`, `+7.99 pp`), while `Undersampling 1:4 + Platt` edges slightly ahead on `$10` savings (`44.57% vs 44.31%`) at the expense of `-5.5%` PR-AUC (`0.1452`).

### 2. Leakage Ablation, Causal Entity-Graph Uplift & 5-Dataset Generalization (`9,724,101` txns)

| Dataset & Experimental Regime | Origin | Rows | Features | Leakage-Free? | PR-AUC | ROC-AUC | ECE ↓ | Bahnsen Bayes Sav. (vs Naive `0.50`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| IEEE-CIS — 8 Core / 16 Causal Tabular | Real (Anon.) | 590,540 | 8 / 16 | Yes (Temporal) | `0.1062 / 0.1341` | `0.7082 / 0.7754` | `0.00214` | `57.14%` (16-feat, `$5`) |
| **IEEE-CIS — 18 Device-Graph / 20 Full Causal** | **Real (Anon.)** | **590,540** | **18 / 20** | **Yes (Temporal)** | **`0.1562 / 0.1537`** | **`0.7784`** | **`0.00216`** | **`57.46%`** (`0.90%` naive, `$5`) |
| IEEE-CIS — 20-Feat Random Split *(Leaky)* | Real (Anon.) | 590,540 | 20 | **No (Future Leak)** | `0.2021` (+31.5%) | `0.8022` | — | — |
| IEEE-CIS — 71 / 75 Offline Rich Ref. | Real (Anon.) | 590,540 | 71 / 75 | Yes (Temporal) | `0.4398 / 0.4415` | `0.8732` | `0.00541` | `66.89%` (`$5`) |
| ULB CreditCard (European Cards) | Real (Anon.) | 284,807 | 30 | Yes (Temporal) | `0.7813` | `0.9853` | `0.00025` | **`62.96%`** (`48.29%`, EUR `5`) |
| **PaySim — Pre-Txn Causal** *(vs Post-Bal Leak)* | Synthetic | 2,770,409 | 8 *(12)* | **Yes** *(No)* | **`0.9580`** *(1.0000)* | **`0.9994`** | `0.00173` | **`99.99%`** (`97.30%`, 50 SIM) |
| **Feedzai BAF (NeurIPS '22, M6–M7 + Fairness)** | Real-Calib. | 1,000,000 | 50 | Yes (M0–4/5/6–7) | **`0.1961`** (`R@5%FPR 58.5%`) | **`0.8944`** | **`0.00141`** | **`75.37%`** (Bayes; `PE 0.329 → 0.947`, 5%-FPR sav `64.55%→61.61%`) |
| **IBM AML HI-Small — 14 Tabular → 18 Real Graph** | Synth. Graph | 5,078,345 | 14 → **18** | **Yes (Temporal)** | `0.2602` → **`0.4793` (+84.2%)** | **`0.9855`** | **`0.00020`** | **`99.61%`** (both; `-30%` alerts, global `72.14%→83.85%`, `$25`) |

> **PaySim Synthetic Note:** PaySim (`2.77M` rows) is an agent-based mobile-money **simulator** with scripted fraud dynamics; its `0.9580` PR-AUC demonstrates pre-vs-post-balance leakage mechanics and should **not** be interpreted as real-world banking accuracy.

| Precision-Recall Curves (IEEE-CIS 20-Feat Temporal) | Leakage, Entity-Graph Ablation & Latency Trade-off |
| :---: | :---: |
| ![IEEE-CIS Precision-Recall Curves](assets/benchmark-pr-curves.png) | ![Leakage and Causal Entity-Graph Ablation](assets/benchmark-ablation.png) |

### 3. Chronological Concept-Drift Evaluation (`590,540` IEEE-CIS Rows, 6 ~30-Day Slices)

Reproduced by [`scripts/run_drift_evaluation.py`](scripts/run_drift_evaluation.py) → [`backend/ml/artifacts/drift_evaluation.json`](backend/ml/artifacts/drift_evaluation.json):

| Eval Slice (~98.4K txns/mo) | Static Champion PR-AUC | PH-Triggered / Monthly Refit PR-AUC | Static ECE | PH / Monthly ECE | Score PSI vs M3 | PH Alarms (Static / Active) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Month 4 | `0.1702` | `0.1702` (`+0.0000`) | `0.00355` | `0.00355` | `0.0072` (`HEALTHY`) | `2 / 2` *(refit M5)* |
| Month 5 | `0.1611` | **`0.1671`** (`+3.7%`) | `0.00420` | **`0.00236`** (`-43.8%`) | `0.0016` (`HEALTHY`) | `3 / 1` *(refit M6)* |
| Month 6 | `0.1536` | **`0.1630`** (`+6.1%`) | `0.00553` | **`0.00265`** (`-52.1%`) | `0.0008` (`HEALTHY`) | `2 / 3` |
| **Mean (Months 4–6)** | `0.1616` | **`0.1668` (`+3.22%`)** | `0.00443` | **`0.00285` (`-35.7%`)** | `< 0.008` | `7 / 6` *(2 refits)* |

> **Finding 4 (Silent Concept Drift):** Unlabeled score-distribution PSI stayed `< 0.008` (`HEALTHY`) across all 3 future months even while Static Champion PR-AUC decayed `-9.8%` (`0.1702 → 0.1536`) and ECE rose `+55.8%`. Supervised `PageHinkleyDriftMonitor` over streaming squared errors `(y_t - p_t)^2` (`δ = 0.002`, `λ = 50.0`, `α = 1.0`, Month-3 warm-up) detects localized intra-month error bursts in Month 4 (`2` alarms) and Month 5 (`1` alarm), executing 2 triggered expanding-window refits that match scheduled monthly retraining identically—restoring Month-6 PR-AUC by `+6.1%` and cutting Month-6 calibration error by **`-52.1%`**.

### 4. End-to-End Docker Compose Load Benchmarks (`PostgreSQL 15 + Redis 7`)

Reproducible concurrent load benchmarks via [`scripts/run_api_load_benchmark.py`](scripts/run_api_load_benchmark.py) → [`backend/ml/artifacts/api_load_benchmark.json`](backend/ml/artifacts/api_load_benchmark.json) (single run per config on `Intel Core i7-12700H`, `15.7 GB` RAM, Windows 11 / Docker Desktop; `0.0%` errors across `12,000` live requests):

| Measurement Scope & Stack | Sample (`N`) | Concurrency | p50 | p95 | p99 | Throughput / Errors |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Pure Model Inference (CPU)** — 20-feat `XGBoost + Platt` 1-row (`n_jobs=1`) | `200` | `1` | `0.20 ms` | `0.33 ms` | — | — |
| **Sequential API (1w, SQLite)** — `/internal/v1/score` / `/transactions` | `100` | `1` | `37.0 / 48.0 ms` | `42.0 / 54.1 ms` | `47.3 / 70.3 ms` | `26.1 / 20.1 TPS` (`0%`) |
| **`v2.1` Docker Compose (1 worker, 16-feat, full SHAP)** — `/score` | `2,000` | `20` | `584.52 ms` | `829.92 ms` | `983.53 ms` | `33.3 TPS` (`0.0%` err) |
| **`v2.1` Docker Compose (1 worker, 16-feat, full SHAP)** — `/transactions` | `2,000` | `20` | `958.45 ms` | `2,158.19 ms` | `2,675.99 ms` | `17.6 TPS` (`0.0%` err) |
| **`v2.1` Docker Compose (4 workers, 16-feat, full SHAP)** — `/score` | `2,000` | `20` | `113.41 ms` | `264.79 ms` | `319.91 ms` | `145.5 TPS` (`0.0%` err) |
| **`v2.1` Docker Compose (4 workers, 16-feat, full SHAP)** — `/transactions` | `2,000` | `20` | `134.27 ms` | `207.54 ms` | `249.13 ms` | `143.1 TPS` (`0.0%` err) |
| **`v3.0` Docker Compose (4w, 20-feat Graph + Cond. SHAP + `nthread=1`)** — `/score` | `2,000` | `20` | `130.32 ms` | **`224.92 ms`** | `339.50 ms` | **`138.8 TPS`** (`0.0%` err) |
| **`v3.0` Docker Compose (4w, 20-feat Graph + Cond. SHAP + `nthread=1`)** — `/transactions` | `2,000` | `20` | `160.09 ms` | `258.41 ms` | `388.82 ms` | **`118.4 TPS`** (`0.0%` err) |

- **Honest bottleneck diagnosis (`v3.0`):** Conditional SHAP (skipping TreeSHAP on benign `LOW`-risk hot-path scoring; computing automatically on `MEDIUM`/`HIGH`, `?explain=true`, and on-demand `GET` views) plus single-thread online inference (`nthread=1`) and indexed column projections reduced `/internal/v1/score` p95 from `264.79 → 224.92 ms` (`-15.1%`) **even while adding 2 live cross-account PostgreSQL Entity-Graph queries per transaction**. Conversely, on full write-path ingestion (`/api/v1/transactions`), those 2 extra synchronous PostgreSQL Entity-Graph lookups alongside transactional outbox and shadow writes reduce 4-worker throughput from `143.1 → 118.4 TPS` and add `50.9 ms` p95 (`207.54 → 258.41 ms`)—an explicit latency-for-accuracy trade-off for the `+14.6%` online PR-AUC lift while staying `6.7×` faster than the 1-worker baseline. Pure XGBoost scoring remains `0.33 ms` p95 in isolation; the remaining end-to-end latency floor is synchronous PostgreSQL I/O, not SHAP or XGBoost CPU.
- Additional load profiles: [`tests/load/k6-peak.js`](tests/load/k6-peak.js), [`tests/load/locustfile.py`](tests/load/locustfile.py), and [`tests/load/test_performance_assertions.py`](tests/load/test_performance_assertions.py) (which asserts `< 100 ms` p95 on `N = 50` sequential in-process `RiskEngine.evaluate()` calls, not concurrent HTTP load).

---

## Standalone Python Library & CLI (`sentinelrisk-core v0.2.0`)

Install from **[PyPI](https://pypi.org/project/sentinelrisk-core/)** (source in [`packages/sentinelrisk-core/`](packages/sentinelrisk-core/README.md)):

```bash
pip install sentinelrisk-core

# Drop directly into CI/CD pipelines to block temporal overlap, post-outcome leaks, and proxy columns (exit code 2 on FAIL):
sentinelrisk audit transactions.csv --time-col TransactionDT --target-col isFraud --proba-col pred_proba --json
```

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
```

---

## Quickstart, Cloud Deploy & Documentation

- **1-Click Windows Launcher:** Double-click [`start.bat`](start.bat) (`start.bat 1` Local, `start.bat 2` Docker Compose, `start.bat 3` Test Suite).
- **1-Click Cloud Deploy (Render):** Use [`render.yaml`](render.yaml) (provisions PostgreSQL, Redis, hardened FastAPI Docker service with auto-generated secrets, and Next.js 16.5 frontend).
- **Documentation & Papers:** Browse [`docs_site/`](docs_site/index.md) (`mkdocs serve` via [`mkdocs.yml`](mkdocs.yml)), the full Elsevier *Decision Support Systems* LaTeX manuscript ([`paper/manuscript_dss.tex`](paper/manuscript_dss.tex) + 7 vector figures in [`paper/figures/`](paper/figures/)), and the JOSS software paper ([`paper/paper.md`](paper/paper.md)).

### Local Docker Compose & Automated Quality Gates

```bash
cp .env.example .env   # set POSTGRES_PASSWORD, REDIS_PASSWORD, JWT_SECRET, INTERNAL_API_KEY
docker compose up -d --build
# Scale to 4 workers:
UVICORN_WORKERS=4 BACKEND_MEM_LIMIT=1536m BACKEND_PIDS_LIMIT=256 docker compose up -d backend

# Run full automated test suite (159 PyTest checks: 150 platform + 9 sentinelrisk-core,
# 20-feat multi-account parity ML-FP-06, Entity-Graph API, Conditional SHAP, CLI/Drift, <300 lines/file)
python -m pytest tests/ packages/sentinelrisk-core/tests -q
```

---

## Limitations & Known Risks

- **Modest online-only PR-AUC (`0.1537` on IEEE-CIS):** Even with `+14.6%` Entity-Graph uplift over 16 tabular features, restricting inference to 20 strictly online features trades recall/precision (`4.66%` precision at `93.48%` recall for `th=0.01`) for sub-millisecond inference and zero offline 71-column joins (`PR-AUC 0.4398`). Production banks pair online velocity + entity graphs with KYC/identity signals and human triage (`BR-01`).
- **Benchmark data realism & fairness:** PaySim (`2.77M`) and IBM AML (`5.08M`) are agent-based simulators; Feedzai BAF (`1.00M`) is privacy-preserving synthetic data calibrated to real bank applications (used for our age-based Predictive Equality fairness audit `PE 0.3289 → 0.9468`); ULB and IEEE-CIS are anonymized historical datasets and have not been validated on live proprietary banking traffic.
- **Security audit scope:** Hardened via automated regression suites, Ruff, `gitleaks`, `pip-audit`, and `npm audit`, but **not** yet subjected to an independent third-party penetration test—see [`SECURITY.md`](SECURITY.md).
- **Model governance:** Full training details, intended/prohibited uses, and risks are documented in [`MODEL_CARD.md`](MODEL_CARD.md).

---

## Project Structure

```text
.
├── .github/workflows/     # CI (Backend, Postgres+Redis, Docker non-root smoke, Frontend, gitleaks/audit) & PyPI OIDC
├── backend/
│   ├── apps/api/          # FastAPI routers (auth, transactions, fraud_cases, entity_graph, models, rules, analytics, ws)
│   ├── apps/worker/       # OutboxPublisher, FeatureConsumer & ScoringConsumer (aiokafka)
│   ├── domain/            # Zero-dependency entities, value objects, policies & repository interfaces
│   ├── ml/                # 20 causal tabular + entity-graph features, XGBoost/IsoForest, Platt, Conditional SHAP
│   ├── infrastructure/    # SQLAlchemy ORM, Alembic (0001..0003 incl. entity indexes), Redis feature store, event bus
│   └── services/          # Transaction, Scoring, FraudCase, RuleEngine, FeedbackRetrain & Analytics services
├── frontend/              # Next.js 16.5 (App Router, standalone build, TypeScript, EntityNetworkPanel SVG, Recharts)
├── packages/
│   └── sentinelrisk-core/ # Published on PyPI (`sentinelrisk-core 0.2.0`), `sentinelrisk audit` CLI, OIDC + PEP 740
├── docs_site/             # Public MkDocs documentation site (`mkdocs.yml`)
├── paper/                 # Elsevier DSS LaTeX manuscript (`manuscript_dss.tex`, 53 verified DOIs, 7 PDF/PNG figs) & JOSS (`paper.md`)
├── notebooks/             # 01–07 experiment notebooks (ULB, IEEE-CIS, PaySim)
├── scripts/               # Reproducible pipeline, 9-model/CS-SMOTE/BAF/IBM-AML suites, drift, load & plotting scripts
├── tests/                 # 159 PyTest checks (150 platform + 9 core) + tests/load/ (k6 & Locust load-test profiles)
├── assets/                # Live demo GIF (`demo-tour.gif`), UI screenshots & benchmark figures
├── render.yaml            # 1-click Render cloud deploy blueprint (zero hardcoded secrets)
├── CHANGELOG.md           # Version history (v2.0.0 -> v2.1.x -> v3.0.0)
├── CITATION.cff           # Machine-readable citation metadata (GitHub Cite & Zenodo DOI)
├── CONTRIBUTING.md        # Contribution workflow & Dual-License CLA/DCO terms
├── LICENSE & NOTICE       # GNU AGPL-3.0-only license, copyright & dataset artifact notice
├── MODEL_CARD.md          # Champion v1.0.0 20-feature model card
├── SECURITY.md            # Private vulnerability disclosure policy & audit scope
└── docker-compose.yml     # Hardened multi-network compose with monitoring/streaming profiles
```

---

## License, Data Terms & Commercial Use

Copyright (c) 2026 Phan Võ Minh Đồng.

- **Open-Source Software License:** Starting from **`v2.1.0`**, SentinelRisk AI and `sentinelrisk-core` are licensed under **GNU Affero General Public License v3.0 (`AGPL-3.0-only`)** — see [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE). Any modification, redistribution, or network/SaaS deployment must preserve copyright notices and disclose complete corresponding source code under `AGPL-3.0-only`.
- **Commercial / Proprietary Software License:** Commercial licensing applies **solely to the software source code** (see [`CONTRIBUTING.md`](CONTRIBUTING.md) for CLA terms). Contact the author via [GitHub](https://github.com/minhdong-04) or [ORCID](https://orcid.org/0009-0002-0608-8608) for inquiries; organizations should review commercial license terms with legal counsel.
- **Data Licenses & Bundled Pre-Trained Artifacts:** Raw third-party datasets are excluded from this repository and governed by their original upstream terms (always verify directly on Kaggle / original source pages with legal counsel before commercial use):
  - **IEEE-CIS Fraud Detection (Kaggle):** Kaggle competition rules (commonly limited to non-commercial / academic research—verify exact competition terms directly on Kaggle).
  - **ULB CreditCard Fraud:** Open Database License — Database Contents License (`DbCL v1.0`).
  - **PaySim Mobile Money Simulator:** Creative Commons Attribution-ShareAlike 4.0 (`CC BY-SA 4.0`—verify with legal counsel whether ShareAlike obligations apply to any derived benchmark/model artifacts).
  - **Feedzai Bank Account Fraud (BAF, NeurIPS 2022):** Kaggle / Feedzai open research terms (`CC BY-NC-ND 4.0`—verify directly on Kaggle before any non-academic use).
  - **IBM AML (`HI-Small_Trans.csv`, NeurIPS 2023):** Community Data License Agreement – Sharing v1.0 (`CDLA-Sharing-1.0`—verify directly on Kaggle).
  - **Important carve-out:** Pre-trained `.joblib` weights in [`backend/ml/artifacts/`](backend/ml/artifacts/) were trained **solely on IEEE-CIS** (not PaySim) and are provided **strictly for research, benchmarking, and demonstration**. Any commercial deployment must retrain models on its own properly licensed data.

---

## Author & Citation

- **Author:** Phan Võ Minh Đồng — ORCID: [0009-0002-0608-8608](https://orcid.org/0009-0002-0608-8608)
- **Zenodo Concept DOI (all versions — always resolves to latest):** [10.5281/zenodo.24865910](https://doi.org/10.5281/zenodo.24865910)
- **Citation Metadata:** [`CITATION.cff`](CITATION.cff) (or click **Cite this repository** on GitHub)

```bibtex
% Concept DOI representing all versions (resolves to the latest archived release).
% To pin a specific version, use the version DOI minted on Zenodo for that release.
@software{phan2026sentinelrisk,
  author    = {Phan, Võ Minh Đồng},
  title     = {SentinelRisk AI: Real-Time Fraud \& Transaction Risk Detection Platform},
  year      = {2026},
  publisher = {Zenodo},
  doi       = {10.5281/zenodo.24865910},
  url       = {https://github.com/minhdong-04/realtime-fraud-risk-ai}
}
```
