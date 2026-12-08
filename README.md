# SentinelRisk AI — Real-Time Leakage-Free Fraud & Transaction Risk Platform

[![CI/CD Pipeline](https://github.com/minhdong-04/realtime-fraud-risk-ai/actions/workflows/test.yml/badge.svg)](https://github.com/minhdong-04/realtime-fraud-risk-ai/actions/workflows/test.yml)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24865910.svg)](https://doi.org/10.5281/zenodo.24865910)
[![PyPI](https://img.shields.io/pypi/v/sentinelrisk-core.svg)](https://pypi.org/project/sentinelrisk-core/)
[![ORCID](https://img.shields.io/badge/ORCID-0009--0002--0608--8608-A6CE39?logo=orcid&logoColor=white)](https://orcid.org/0009-0002-0608-8608)
[![License: AGPL v3](https://img.shields.io/badge/License-AGPL_v3-blue.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](backend/requirements.txt)
[![Next.js 16.5](https://img.shields.io/badge/Next.js-16.5-000000?logo=next.js&logoColor=white)](frontend/package.json)

**TL;DR (`v3.0.0`):**
- **What it is:** An open-source (`AGPL-3.0-only`) real-time financial fraud risk platform (`FastAPI + PostgreSQL 15 + Redis 7 + Kafka + Next.js 16.5`), standalone PyPI toolkit & CLI (`pip install sentinelrisk-core` `v0.2.0`, `sentinelrisk audit`), Render cloud blueprint ([`render.yaml`](render.yaml)), MkDocs site ([`docs_site/`](docs_site/index.md)), and JOSS paper draft ([`paper/paper.md`](paper/paper.md)).
- **What it proves:** Strictly chronological, leakage-free benchmarking across **3.65M transactions (2 anonymized real-world datasets: ULB, IEEE-CIS + 1 synthetic simulator: PaySim)**. Expanding from `16` tabular features to **`20` Causal Tabular + Entity-Graph features** boosts IEEE-CIS PR-AUC by **`+14.6%`** (`0.1341 → 0.1537`, non-overlapping 95% bootstrap CI, `0.89 ms` single-txn p95); 6-month chronological drift evaluation proves silent concept drift (`-9.8%` static PR-AUC despite score PSI `< 0.008`) and **`-35.7%` ECE recovery** via adaptive refit; live Docker Compose 4-worker load tests (`N = 2,000`/endpoint, `c = 20`, `0.0%` errors) achieve **`p95 224.92 ms` at `138.8 TPS`** on `/internal/v1/score` (`-15.1%` p95 vs v2.1 4w) with live cross-account Entity-Graph lookups and **Conditional SHAP**.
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
- **Online Scoring Path:** SentinelRisk AI uses FastAPI + PostgreSQL 15 + Redis 7 + `aiokafka` instead of Spark Structured Streaming. Spark's micro-batch architecture typically adds `100–500 ms` latency and multi-GB JVM overhead, erasing our `< 1 ms` CPU model inference (`0.89 ms` p95) and `< 100 ms` sequential single-stream API latency (`42–54 ms` p95; concurrent tail latency on 1 and 4 workers is reported transparently below).
- **Offline Benchmark & Training (`3.65M` rows):** At single-node scale (`< 10 GB` Parquet), vectorized Python/NumPy/XGBoost runs the full 7-model 20-feature benchmark in `269.2 s` and the 6-month drift study in `33.1 s` without JVM startup or shuffle overhead.
- **When to Scale Out (estimated threshold: roughly `> 50M` rows/day or `> 10k` TPS):** Add **PySpark** strictly for distributed offline feature backfill (`Window.partitionBy(entity).orderBy(ts)`) and **Apache Flink** + Redis/ScyllaDB for stateful online event-time graph windows—sharing the exact 20-feature contract verified against training–serving skew in [`tests/ml/test_feature_parity.py`](tests/ml/test_feature_parity.py) (`ML-FP-06`).

---

## Scientific Benchmark, Causal Entity-Graph & Concept-Drift Proof

All model metrics are reproduced by [`scripts/run_scientific_benchmark.py`](scripts/run_scientific_benchmark.py) (`backend/ml/artifacts/benchmark_results.json`) and [`scripts/run_drift_evaluation.py`](scripts/run_drift_evaluation.py) (`backend/ml/artifacts/drift_evaluation.json`) under strict chronological `60/20/20` splits (`C_FN = 100`, `C_FP = 1`, thresholds tuned strictly on **validation**). Hardware: `Intel Core i7-12700H` (14 cores / 20 threads, `15.7 GB` RAM, Python 3.12 CPU).

### 1. Fair Baselines on IEEE-CIS 20 Causal Tabular + Entity-Graph Features (`590,540` real-world anon. txns; test `118,108`, fraud `3.44%`)

| Model (20 Causal Online Features) | PR-AUC (95% Bootstrap CI) | ROC-AUC (95% CI) | Brier | ECE ↓ | Expected Cost (Val-Opt vs `0.50` Default) | Model Inference p50 / p95 (CPU) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| LightGBM | **`0.1546`** `[0.1463, 0.1636]` | `0.7778` `[0.7721, 0.7835]` | `0.03117` | `0.00210` | **`$102,184`** (`-74.37%`) | `1.34 / 1.49 ms` |
| **XGBoost + Platt (Champion)** | `0.1537` `[0.1455, 0.1614]` | **`0.7784`** `[0.7718, 0.7842]` | `0.03119` | `0.00216` | `$104,298` (`-73.88%`) | **`0.77 / 0.89 ms`** |
| XGBoost (Raw) | `0.1537` `[0.1455, 0.1614]` | **`0.7784`** `[0.7718, 0.7842]` | **`0.03113`** | **`0.00168`** | `$102,936` (`-74.47%`) | `0.83 / 2.33 ms` |
| Random Forest | `0.1498` `[0.1413, 0.1583]` | `0.7760` `[0.7690, 0.7814]` | `0.03126` | `0.00170` | `$102,983` (`-74.63%`) | `47.94 / 83.30 ms` |
| HistGradientBoosting | `0.1467` `[0.1379, 0.1566]` | `0.7727` `[0.7665, 0.7783]` | `0.03132` | `0.00217` | `$102,242` (`-74.42%`) | `18.64 / 19.39 ms` |
| Hybrid (`0.7` XGB+Platt + `0.3` IsoForest) | `0.1461` `[0.1380, 0.1535]` | `0.7491` `[0.7397, 0.7558]` | `0.04557` | `0.11914` | `$110,295` (`-72.36%`) | `14.42 / 15.11 ms` |
| Logistic Regression | `0.0779` `[0.0747, 0.0809]` | `0.7132` `[0.7072, 0.7200]` | `0.03409` | `0.00467` | `$111,735` (`-72.52%`) | `0.63 / 1.18 ms` |

- **Why `XGBoost + Platt` is Champion:** Ties `LightGBM` within 95% bootstrap CI on PR-AUC (`0.1537 [0.1455, 0.1614]` vs `0.1546 [0.1463, 0.1636]`), achieves the **highest ROC-AUC (`0.7784`)** and **fastest single-transaction CPU p95 (`0.89 ms` — `1.7×` faster than LightGBM `1.49 ms` and `94×` faster than Random Forest `83.30 ms`)**, maintains low calibration error (`ECE 0.00216`), and uses one unified `xgboost` runtime with `shap.TreeExplainer`. Note that on this 20-feature split, raw XGBoost already attains low ECE (`0.00168`); Platt scaling is retained as a calibration safety guard for online/feedback-retrained models (`v1.2.x-feedback`).

### 2. Leakage Ablation, Entity-Graph Uplift & Cross-Dataset Generalization (`3.65M` txns)

| Dataset & Experimental Regime | Origin | Rows | Features | Leakage-Free? | Model | PR-AUC | ROC-AUC | Cost Reduction (vs `0.50`) | Model p95 |
| :--- | :---: | :---: | :---: | :---: | :--- | :---: | :---: | :---: | :---: |
| IEEE-CIS — Legacy 8 Core Features | Real (Anon.) | 590,540 | 8 | Yes (Temporal) | XGBoost | `0.1062` | `0.7082` | `-71.94%` | `0.92 ms` |
| IEEE-CIS — 16 Causal Tabular (`v2.1`) | Real (Anon.) | 590,540 | 16 | Yes (Temporal) | XGBoost + Platt | `0.1341` | `0.7754` | `-74.46%` | `0.91 ms` |
| **IEEE-CIS — 20 Causal Entity-Graph (`v3.0`)** | **Real (Anon.)** | **590,540** | **20** | **Yes (Temporal)** | **XGBoost + Platt** | **`0.1537`** | **`0.7784`** | **`-73.88%`** | **`0.89 ms`** |
| IEEE-CIS — 20-Feat Random Split *(Leaky)* | Real (Anon.) | 590,540 | 20 | **No (Future Leak)** | XGBoost | `0.2021` | `0.8022` | `-76.11%` | — |
| IEEE-CIS — Offline Rich Features Ref. | Real (Anon.) | 590,540 | 71 | Yes (Temporal) | XGBoost | `0.4398` | `0.8731` | `-69.94%` | `0.70 ms` |
| ULB CreditCard (European Cards) | Real (Anon.) | 284,807 | 30 | Yes (Temporal) | XGBoost | `0.7813` | `0.9853` | `-32.09%` | `0.81 ms` |
| ULB CreditCard (European Cards) | Real (Anon.) | 284,807 | 30 | Yes (Temporal) | LightGBM | `0.6803` | `0.9235` | `-18.00%` | `1.38 ms` |
| **PaySim — Pre-Txn Causal Features** | **Synthetic Sim.** | **2,770,409** | **8** | **Yes (Temporal)** | **XGBoost** | **`0.9580`** | **`0.9994`** | **`-96.94%`** | **`0.73 ms`** |
| PaySim — Post-Balance Columns *(Leaky)* | Synthetic Sim. | 2,770,409 | 12 | **No (Outcome Leak)** | XGBoost | `1.0000` | `1.0000` | `-91.20%` | `0.68 ms` |

> **PaySim Synthetic Note:** PaySim (`2.77M` rows) is an agent-based mobile-money **simulator** with scripted fraud dynamics; its `0.9580` PR-AUC demonstrates pre-vs-post-balance leakage mechanics and should **not** be interpreted as real-world banking accuracy.

| Precision-Recall Curves (IEEE-CIS 20-Feat Temporal) | Leakage, Entity-Graph Ablation & Latency Trade-off |
| :---: | :---: |
| ![IEEE-CIS Precision-Recall Curves](assets/benchmark-pr-curves.png) | ![Leakage and Causal Entity-Graph Ablation](assets/benchmark-ablation.png) |

### 3. Chronological Concept-Drift Evaluation (`590,540` IEEE-CIS Rows, 6 ~30-Day Slices)

Reproduced by [`scripts/run_drift_evaluation.py`](scripts/run_drift_evaluation.py) → [`backend/ml/artifacts/drift_evaluation.json`](backend/ml/artifacts/drift_evaluation.json):

| Eval Slice (~98.4K txns/mo) | Static Champion PR-AUC | Adaptive Rolling Refit PR-AUC | Static ECE | Adaptive ECE | Score PSI vs M3 | Page-Hinkley Alarms |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Month 4 | `0.1702` | `0.1702` (`+0.0000`) | `0.00355` | `0.00355` | `0.0072` (`HEALTHY`) | `1` |
| Month 5 | `0.1611` | **`0.1671`** (`+0.0060`) | `0.00420` | **`0.00236`** | `0.0016` (`HEALTHY`) | `0` |
| Month 6 | `0.1536` | **`0.1630`** (`+0.0094`) | `0.00553` | **`0.00265`** | `0.0008` (`HEALTHY`) | `0` |
| **Mean (Months 4–6)** | `0.1616` | **`0.1668` (`+3.22%`)** | `0.00443` | **`0.00285` (`-35.7%`)** | `< 0.008` | `1` |

> **Finding 4 (Silent Concept Drift):** Unlabeled score-distribution PSI stayed `< 0.008` (`HEALTHY`) across all 3 future months even while Static Champion PR-AUC decayed `-9.8%` (`0.1702 → 0.1536`) and ECE rose `+55.8%`. Supervised `PageHinkleyDriftMonitor` error tracking fired in Month 4, and adaptive rolling refit + Platt recalibration restored Month-6 PR-AUC by `+6.1%` and cut Month-6 calibration error by **`-52.1%`**.

### 4. End-to-End Docker Compose Load Benchmarks (`PostgreSQL 15 + Redis 7`)

Reproducible concurrent load benchmarks via [`scripts/run_api_load_benchmark.py`](scripts/run_api_load_benchmark.py) → [`backend/ml/artifacts/api_load_benchmark.json`](backend/ml/artifacts/api_load_benchmark.json) (single run per config on `Intel Core i7-12700H`, `15.7 GB` RAM, Windows 11 / Docker Desktop; `0.0%` errors across `12,000` live requests):

| Measurement Scope & Stack | Sample (`N`) | Concurrency | p50 | p95 | p99 | Throughput / Errors |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Pure Model Inference (CPU)** — 20-feat `XGBoost + Platt` 1-row | `200` | `1` | `0.77 ms` | `0.89 ms` | — | — |
| **Sequential API (1w, SQLite)** — `/internal/v1/score` / `/transactions` | `100` | `1` | `37.0 / 48.0 ms` | `42.0 / 54.1 ms` | `47.3 / 70.3 ms` | `26.1 / 20.1 TPS` (`0%`) |
| **`v2.1` Docker Compose (1 worker, 16-feat, full SHAP)** — `/score` | `2,000` | `20` | `584.52 ms` | `829.92 ms` | `983.53 ms` | `33.3 TPS` (`0.0%` err) |
| **`v2.1` Docker Compose (1 worker, 16-feat, full SHAP)** — `/transactions` | `2,000` | `20` | `958.45 ms` | `2,158.19 ms` | `2,675.99 ms` | `17.6 TPS` (`0.0%` err) |
| **`v2.1` Docker Compose (4 workers, 16-feat, full SHAP)** — `/score` | `2,000` | `20` | `113.41 ms` | `264.79 ms` | `319.91 ms` | `145.5 TPS` (`0.0%` err) |
| **`v2.1` Docker Compose (4 workers, 16-feat, full SHAP)** — `/transactions` | `2,000` | `20` | `134.27 ms` | `207.54 ms` | `249.13 ms` | `143.1 TPS` (`0.0%` err) |
| **`v3.0` Docker Compose (4w, 20-feat Graph + Cond. SHAP + `nthread=1`)** — `/score` | `2,000` | `20` | `130.32 ms` | **`224.92 ms`** | `339.50 ms` | **`138.8 TPS`** (`0.0%` err) |
| **`v3.0` Docker Compose (4w, 20-feat Graph + Cond. SHAP + `nthread=1`)** — `/transactions` | `2,000` | `20` | `160.09 ms` | `258.41 ms` | `388.82 ms` | **`118.4 TPS`** (`0.0%` err) |

- **Honest bottleneck diagnosis (`v3.0`):** Conditional SHAP (skipping TreeSHAP on benign `LOW`-risk hot-path scoring; computing automatically on `MEDIUM`/`HIGH`, `?explain=true`, and on-demand `GET` views) plus single-thread online inference (`nthread=1`) and indexed column projections reduced `/internal/v1/score` p95 from `264.79 → 224.92 ms` (`-15.1%`) **even while adding 2 live cross-account PostgreSQL Entity-Graph queries per transaction**. At `118–139 TPS` across 4 workers (`~30 ms`/request/worker), the remaining latency floor is synchronous PostgreSQL round-trips (account history, entity-graph lookups, rules, shadow scoring), not SHAP or XGBoost CPU.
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
- **Documentation & Paper:** Browse [`docs_site/`](docs_site/index.md) (`mkdocs serve` via [`mkdocs.yml`](mkdocs.yml)) and the JOSS manuscript draft in [`paper/paper.md`](paper/paper.md).

### Local Docker Compose & Automated Quality Gates

```bash
cp .env.example .env   # set POSTGRES_PASSWORD, REDIS_PASSWORD, JWT_SECRET, INTERNAL_API_KEY
docker compose up -d --build
# Scale to 4 workers:
UVICORN_WORKERS=4 BACKEND_MEM_LIMIT=1536m BACKEND_PIDS_LIMIT=256 docker compose up -d backend

# Run full automated test suite (157 PyTest checks: 20-feat multi-account parity ML-FP-06,
# Entity-Graph API, Conditional SHAP, novelty gate UT-RE-12/13, CLI/Drift, streaming E2E, <300 lines/file)
python -m pytest tests/ packages/sentinelrisk-core/tests -q
```

---

## Limitations & Known Risks

- **Modest online-only PR-AUC (`0.1537` on IEEE-CIS):** Even with `+14.6%` Entity-Graph uplift over 16 tabular features, restricting inference to 20 strictly online features trades recall/precision (`4.66%` precision at `93.48%` recall for `th=0.01`) for sub-millisecond inference and zero offline 71-column joins (`PR-AUC 0.4398`). Production banks pair online velocity + entity graphs with KYC/identity signals and human triage (`BR-01`).
- **Benchmark data realism:** PaySim (`2.77M` rows) is synthetic; ULB and IEEE-CIS are anonymized public datasets from prior years and have not been validated on live proprietary banking traffic or audited for demographic fairness.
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
├── paper/                 # JOSS manuscript (`paper.md` + `paper.bib`)
├── notebooks/             # 01–07 experiment notebooks (ULB, IEEE-CIS, PaySim)
├── scripts/               # Reproducible pipeline, 20-feat benchmark, drift study, load benchmark & plotting scripts
├── tests/                 # 157 PyTest checks + tests/load/ (k6 & Locust load-test profiles)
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
