# SentinelRisk AI — Real-Time Leakage-Free Fraud & Transaction Risk Platform

[![CI/CD Pipeline](https://github.com/minhdong-04/realtime-fraud-risk-ai/actions/workflows/test.yml/badge.svg)](https://github.com/minhdong-04/realtime-fraud-risk-ai/actions/workflows/test.yml)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24865910.svg)](https://doi.org/10.5281/zenodo.24865910)
[![PyPI](https://img.shields.io/pypi/v/sentinelrisk-core.svg)](https://pypi.org/project/sentinelrisk-core/)
[![ORCID](https://img.shields.io/badge/ORCID-0009--0002--0608--8608-A6CE39?logo=orcid&logoColor=white)](https://orcid.org/0009-0002-0608-8608)
[![License: AGPL v3](https://img.shields.io/badge/License-AGPL_v3-blue.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](backend/requirements.txt)
[![Next.js 16.5](https://img.shields.io/badge/Next.js-16.5-000000?logo=next.js&logoColor=white)](frontend/package.json)

**TL;DR:**
- **What it is:** An open-source (`AGPL-3.0-only`) real-time financial fraud risk platform (`FastAPI + PostgreSQL + Redis + Kafka + Next.js 16.5`) and PyPI Python library (`pip install sentinelrisk-core`).
- **What it proves:** Strictly chronological, leakage-free benchmarking across **3.65M transactions (2 anonymized real-world datasets: ULB, IEEE-CIS + 1 synthetic simulator: PaySim)**, pairing calibrated `XGBoost + Platt` (`0.44 ms` p95 CPU model inference) with an auxiliary Isolation Forest zero-day novelty channel (`anomaly >= 0.85`), SHAP XAI, dynamic risk rules, and `N = 2,000` PostgreSQL 15 + Redis 7 Docker load benchmarks (`0.0%` errors; scaling from 1 worker `p95 829.92 / 2,158.19 ms` at `33.3 / 17.6 TPS` to **4 workers `p95 264.79 / 207.54 ms` at `145.5 / 143.1 TPS`**).
- **Honest scope:** Designed as an auditable reference platform and research benchmark—see [Limitations](#limitations--known-risks), [Model Card](MODEL_CARD.md), and [Data Licenses](#license-data-terms--commercial-use) before any commercial deployment.

> **Tóm tắt (Tiếng Việt):** **SentinelRisk AI (`v2.1.3`)** là nền tảng phát hiện gian lận tài chính thời gian thực mã nguồn mở (`AGPL-3.0-only`, lưu trữ học thuật qua [Zenodo Concept DOI `10.5281/zenodo.24865910`](https://doi.org/10.5281/zenodo.24865910)) kết hợp 16 đặc trưng nhân quả chống rò rỉ dữ liệu, kênh xác suất chính `XGBoost + Platt Calibration` đi kèm kênh phát hiện dị thường zero-day độc lập `Isolation Forest` (`anomaly >= 0.85`), giải thích `SHAP TreeExplainer`, Quy tắc rủi ro động, vòng lặp học lại từ phản hồi thẩm định, kiểm thử `Shadow Deployment (BR-08)`, gói Python [`sentinelrisk-core`](https://pypi.org/project/sentinelrisk-core/) trên PyPI và giao diện Next.js 16.5. Bộ benchmark tái lập trên **3,65 triệu giao dịch (2 bộ thực ẩn danh ULB, IEEE-CIS + 1 bộ mô phỏng PaySim)** kèm kết quả load test thực tế **`N = 2,000` giao dịch đồng thời trên Docker PostgreSQL 15 + Redis 7 (`0.0%` lỗi; tăng từ 1 worker `33.3 / 17.6 TPS` lên 4 workers `145.5 / 143.1 TPS`, p95 giảm còn `265 / 208 ms` ở 20 client đồng thời)**.

---

## Visual Tour (Next.js 16.5 HITL Workspace)

| Live Analyst Review Queue (`/analyst`) | Per-Transaction SHAP XAI & Audit Decision (`/analyst/[caseId]`) |
| :---: | :---: |
| ![Analyst Queue with Live WebSocket](assets/ui-analyst.png) | ![SHAP Top-10 Feature Attributions and HITL Decision Panel](assets/ui-shap.png) |

| Risk Manager Analytics & Percentage Breakdown (`/manager`) | Model Management: PSI Drift, P95 Latency & Shadow (`/ml-engineer`) |
| :---: | :---: |
| ![Risk Manager Analytics Dashboard](assets/ui-manager.png) | ![Model Management Telemetry and Registry](assets/ui-mlops.png) |

---

## System Architecture

```mermaid
flowchart LR
    Ingest["Transaction API / Kafka Stream / PaySim"] --> FS["Causal 16-Feature Store\n(Redis Sliding Windows + Bounded LRU Fallback)"]
    FS --> Risk["Risk Engine\nPrimary: XGBoost + Platt (alpha=1.0, calibrated)\nAux Novelty: Isolation Forest (>=0.85) + BR-01..12"]
    Risk --> SHAP["SHAP TreeExplainer\n(Top-10 Feature Attributions)"]
    Risk -. "BR-08 Shadow Eval" .-> Shadow["Challenger Candidate\n(v1.1.0-candidate)"]
    Risk --> DB[("PostgreSQL / Alembic\n10-Table Schema + Audit Trail")]
    SHAP --> DB
    DB --> WS["FastAPI REST + JWT WebSocket"]
    WS --> UI["Next.js 16.5 HITL Workspace\nAnalyst • Manager • ML Engineer"]
```

### Architecture Trade-offs & Scale-Out Path (Why Redis + Kafka, Not Spark)
- **Online Scoring Path:** SentinelRisk AI intentionally uses FastAPI + Redis + `aiokafka` instead of Spark Structured Streaming. Spark's micro-batch architecture typically adds `100–500 ms` latency and multi-GB JVM overhead, which would erase our `< 1 ms` CPU model inference and `< 100 ms` sequential single-stream API latency (`42–54 ms` p95; concurrent tail latency on 1 worker is reported transparently below).
- **Offline Benchmark & Training (`3.65M` rows):** At single-node scale (`< 10 GB` Parquet), vectorized Python/NumPy/XGBoost completes the full 7-model benchmark in `174.8 s` without JVM startup or shuffle overhead.
- **When to Scale Out (estimated threshold: roughly `> 50M` rows/day or `> 10k` TPS):** Add **PySpark** strictly for distributed offline feature backfill (`Window.partitionBy(entity).orderBy(ts)`) and **Apache Flink** for stateful online event-time streaming—sharing the 16-feature contract verified against training–serving skew in [`tests/ml/test_feature_parity.py`](tests/ml/test_feature_parity.py) (`ML-FP-06`).

---

## Scientific Benchmark & Data-Leakage Ablation

All model metrics below are reproduced by [`scripts/run_scientific_benchmark.py`](scripts/run_scientific_benchmark.py) and stored verbatim in [`backend/ml/artifacts/benchmark_results.json`](backend/ml/artifacts/benchmark_results.json) (strict chronological `60/20/20` splits, `C_FN = 100`, `C_FP = 1`, cost thresholds tuned strictly on the **validation** split and evaluated on held-out **test**). Hardware: `Intel Core i7-12700H` (14 cores / 20 threads, `15.7 GB` RAM, Python 3.12 CPU).

### 1. Fair Baselines on IEEE-CIS 16 Causal Online Features (`590,540` anonymized real-world txns; test `118,108`, fraud `3.44%`)

| Model (16 Causal Online Features) | PR-AUC (95% Bootstrap CI) | ROC-AUC (95% CI) | Brier | ECE ↓ | Expected Cost (Val-Opt vs `0.50` Default) | Model Inference p50 / p95 (CPU) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **XGBoost + Platt (Champion)** | **`0.1341`** `[0.1273, 0.1418]` | **`0.7754`** `[0.7676, 0.7829]` | `0.03149` | `0.00214` | `$103,489` (`-74.46%`) | `0.32 / 0.44 ms` |
| XGBoost (Raw) | `0.1341` `[0.1273, 0.1418]` | `0.7754` `[0.7676, 0.7829]` | `0.03148` | `0.00238` | `$103,493` (`-74.52%`) | `0.34 / 0.55 ms` |
| Random Forest | `0.1293` `[0.1231, 0.1362]` | `0.7735` `[0.7664, 0.7804]` | `0.03157` | **`0.00200`** | `$104,896` (`-74.18%`) | `18.81 / 31.49 ms` |
| Hybrid (`0.7` XGB+Platt + `0.3` IsoForest) | `0.1276` `[0.1212, 0.1350]` | `0.7494` `[0.7407, 0.7570]` | `0.04677` | `0.12277` | `$112,528` (`-72.21%`) | `7.62 / 9.06 ms` |
| HistGradientBoosting | `0.1257` `[0.1192, 0.1328]` | `0.7705` `[0.7636, 0.7770]` | `0.03166` | `0.00343` | `$102,018` (`-74.85%`) | `2.66 / 7.28 ms` |
| LightGBM | `0.1256` `[0.1196, 0.1330]` | `0.7727` `[0.7654, 0.7794]` | `0.03165` | `0.00317` | `$102,781` (`-74.69%`) | `0.75 / 0.91 ms` |
| Logistic Regression | `0.0735` `[0.0707, 0.0765]` | `0.7033` `[0.6960, 0.7119]` | `0.03698` | `0.00866` | `$115,996` (`-71.50%`) | `0.28 / 0.44 ms` |

- **Cost baseline & threshold discipline:** The `-74.46%` reduction compares validation-tuned threshold `0.01` (`$103,489`) against the default `0.50` probability threshold (`$405,130` on held-out test, close to the no-blocking baseline of `4,064 × $100 = $406,400` because few scores exceed `0.50` at `3.44%` base rate).
- **Why `XGBoost + Platt` is Champion:** Achieves the **highest PR-AUC (`0.1341`, tied with raw XGBoost)**, the **lowest ECE among gradient-boosted models (`0.00214`)**, and **sub-0.5 ms CPU p95 inference (`0.44 ms`, matching Logistic Regression while nearly doubling its PR-AUC from `0.0735`)**. By comparison, Random Forest reaches marginally lower overall ECE (`0.00200`) at **~72× higher p95 latency (`31.49 ms`)**, while `HistGradientBoosting` (`$102,018`) and `LightGBM` (`$102,781`) trade marginally lower raw expected cost (`-1.4%` / `-0.7%`) for lower PR-AUC, higher ECE, and `2×–16.5×` slower inference.

### 2. Latency & Throughput: Pure Model Inference vs. Real Docker Compose Load Test (`PostgreSQL 15 + Redis 7`)

Reproducible load benchmarks via [`scripts/run_api_load_benchmark.py`](scripts/run_api_load_benchmark.py), stored verbatim in [`backend/ml/artifacts/api_load_benchmark.json`](backend/ml/artifacts/api_load_benchmark.json) (1-worker run `2026-12-07 UTC`; 4-worker run `2026-12-08 UTC`; hardware: `Intel Core i7-12700H`, 20 logical cores, `15.7 GB` RAM, Windows 11 / Docker Desktop).

| Measurement Scope & Stack | Sample (`N`) | Concurrency | p50 | p95 | p99 | Throughput / Errors |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Pure Model Inference (CPU)** — `XGBoost + Platt` 1-row `ndarray` | `200` | `1` | `0.32 ms` | `0.44 ms` | — | — |
| **Sequential API (1 worker, SQLite + in-memory FS)** — `POST /internal/v1/score` | `100` | `1` | `37.01 ms` | `42.03 ms` | `47.29 ms` | `26.1 TPS` (`0%` err) |
| **Sequential API (1 worker, SQLite + in-memory FS)** — `POST /api/v1/transactions` | `100` | `1` | `47.99 ms` | `54.05 ms` | `70.29 ms` | `20.1 TPS` (`0%` err) |
| **Docker Compose (`Postgres 15 + Redis 7`, 1 worker, 512 MB cap)** — `POST /internal/v1/score` | `2,000` | `20` | `584.52 ms` | `829.92 ms` | `983.53 ms` | `33.3 TPS` (`0.0%` err) |
| **Docker Compose (`Postgres 15 + Redis 7`, 1 worker, 512 MB cap)** — `POST /api/v1/transactions` | `2,000` | `20` | `958.45 ms` | `2,158.19 ms` | `2,675.99 ms` | `17.6 TPS` (`0.0%` err) |
| **Docker Compose (`Postgres 15 + Redis 7`, 4 workers, 1.5 GB cap)** — `POST /internal/v1/score` | `2,000` | `20` | **`113.41 ms`** | **`264.79 ms`** | **`319.91 ms`** | **`145.5 TPS`** (`0.0%` err) |
| **Docker Compose (`Postgres 15 + Redis 7`, 4 workers, 1.5 GB cap)** — `POST /api/v1/transactions` | `2,000` | `20` | **`134.27 ms`** | **`207.54 ms`** | **`249.13 ms`** | **`143.1 TPS`** (`0.0%` err) |

- **Empirical multi-worker scaling (single run per config):** Raising `UVICORN_WORKERS=4` (`BACKEND_MEM_LIMIT=1536m`, `BACKEND_PIDS_LIMIT=256`, configurable in `docker-compose.yml`) bypassed single-process Python GIL queuing and delivered **4.4× throughput / −68.1% p95** on `/internal/v1/score` (`33.3 → 145.5 TPS`, `829.92 → 264.79 ms`) and **8.1× throughput / −90.4% p95** on `/api/v1/transactions` (`17.6 → 143.1 TPS`, `2,158.19 → 207.54 ms`) across `4,000/4,000` concurrent requests with **`0.0%` errors**. Offloading SHAP asynchronously or only to `MEDIUM`/`HIGH` cases offers further tail-latency headroom *(not yet benchmarked)*.
- Additional load scripts & assertions: [`tests/load/k6-peak.js`](tests/load/k6-peak.js), [`tests/load/locustfile.py`](tests/load/locustfile.py), and [`tests/load/test_performance_assertions.py`](tests/load/test_performance_assertions.py) (which asserts `< 100 ms` p95 on `N = 50` sequential in-process `RiskEngine.evaluate()` calls, not concurrent HTTP load).

### 3. Leakage Ablation & Cross-Dataset Generalization (`3.65M` txns: 2 Anonymized Real-World + 1 Synthetic)

| Dataset & Experimental Regime | Origin | Rows | Features | Leakage-Free? | Model | PR-AUC | ROC-AUC | Cost Reduction (vs `0.50`) | Model p95 |
| :--- | :---: | :---: | :---: | :---: | :--- | :---: | :---: | :---: | :---: |
| IEEE-CIS — Legacy 8 Online Features | Real (Anon.) | 590,540 | 8 | Yes (Temporal) | XGBoost | `0.1062` | `0.7082` | `-71.94%` | `1.04 ms` |
| **IEEE-CIS — 16 Causal Online Features** | **Real (Anon.)** | **590,540** | **16** | **Yes (Temporal)** | **XGBoost + Platt** | **`0.1341`** | **`0.7754`** | **`-74.46%`** | **`0.44 ms`** |
| IEEE-CIS — Random Stratified Split *(Leaky)* | Real (Anon.) | 590,540 | 16 | **No (Future Leak)** | XGBoost | `0.1647` | `0.7922` | `-75.88%` | — |
| IEEE-CIS — Offline Rich Features Ref. | Real (Anon.) | 590,540 | 71 | Yes (Temporal) | XGBoost | `0.4398` | `0.8731` | `-69.94%` | `1.50 ms` |
| ULB CreditCard (European Cards) | Real (Anon.) | 284,807 | 30 | Yes (Temporal) | XGBoost | `0.7813` | `0.9853` | `-32.09%` | `1.28 ms` |
| ULB CreditCard (European Cards) | Real (Anon.) | 284,807 | 30 | Yes (Temporal) | LightGBM | `0.6803` | `0.9235` | `-18.00%` | `3.06 ms` |
| **PaySim — Pre-Txn Causal Features** | **Synthetic Sim.** | **2,770,409** | **8** | **Yes (Temporal)** | **XGBoost** | **`0.9580`** | **`0.9994`** | **`-96.94%`** | **`0.49 ms`** |
| PaySim — Post-Balance Columns *(Leaky)* | Synthetic Sim. | 2,770,409 | 12 | **No (Outcome Leak)** | XGBoost | `1.0000` | `1.0000` | `-91.20%` | `0.39 ms` |

> **PaySim Synthetic Note:** PaySim (`2.77M` rows) is an agent-based mobile-money **simulator** with regular scripted fraud dynamics; its high `0.9580` PR-AUC demonstrates pre-vs-post-balance leakage mechanics and should **not** be interpreted as real-world banking accuracy.

| Precision-Recall Curves (IEEE-CIS Temporal Split) | Leakage, Feature Ablation & Latency Trade-off |
| :---: | :---: |
| ![IEEE-CIS Precision-Recall Curves](assets/benchmark-pr-curves.png) | ![Leakage Ablation and Latency Trade-off](assets/benchmark-ablation.png) |

#### Key Scientific Findings
1. **Quantified Data Leakage Trap:** Random stratified splitting on IEEE-CIS artificially inflates PR-AUC by `+22.8%` (`0.1341 → 0.1647`), while keeping post-transaction balance columns (`newbalanceOrig`/`newbalanceDest`) on synthetic PaySim yields an illusory `1.0000` PR-AUC / `1.0000` ROC-AUC vs `0.9580` under causal pre-transaction features.
2. **Causal Feature & Calibration Gain:** Expanding from 8 to 16 causal online features boosts IEEE-CIS PR-AUC by `+26.3%` (`0.1062 → 0.1341`). Platt scaling lowers ECE (`0.00238 → 0.00214`), and validation-tuned cost thresholding (`C_FN=100, C_FP=1`) reduces expected test cost by `74.5%` vs. the default `0.50` cutoff.
3. **Honest Hybrid Trade-off (Applied Directly in Production `RiskEngine`):** Linearly blending an uncalibrated Isolation Forest anomaly score (`β = 0.30`) degrades ECE (`0.00214 → 0.12277`) and PR-AUC (`0.1341 → 0.1276`). Accordingly, [`backend/ml/inference/risk_engine.py`](backend/ml/inference/risk_engine.py) defaults to pure calibrated scoring (`alpha = 1.0, beta = 0.0`) and runs Isolation Forest strictly as an **auxiliary zero-day novelty channel** (escalating `RiskLevel.HIGH` only when `anomaly_score >= 0.85`, verified in `UT-RE-12/13`).
4. **Online-vs-Offline Feature Trade-off:** Serving 16 causal online features reaches `0.44 ms` p95 CPU inference (`3.9×` random baseline PR-AUC) without offline 71-column batch joins (`PR-AUC 0.4398`, `1.50 ms` model p95).

---

## Limitations & Known Risks

- **Modest online-only PR-AUC (`0.1341` on IEEE-CIS):** Restricting serving to 16 strictly online features trades recall/precision (`4.62%` precision at `93.95%` recall for `th=0.01`) for low latency and zero offline joins; real production banks combine online velocity with richer identity/graph signals and human triage (`BR-01`).
- **Benchmark data realism:** PaySim (`2.77M` rows) is synthetic; ULB and IEEE-CIS are anonymized public datasets from prior years and have not been validated on live proprietary banking traffic or audited for demographic fairness.
- **Security audit scope:** Hardened via automated regression suites, Ruff, `gitleaks`, `pip-audit`, and `npm audit`, but **not** yet subjected to an independent third-party penetration test—see [`SECURITY.md`](SECURITY.md).
- **Model governance:** Full training details, intended/prohibited uses, and risks are documented in [`MODEL_CARD.md`](MODEL_CARD.md).

---

## 60-Second Quickstart

### Windows 1-Click Launcher
Double-click [`start.bat`](start.bat) (or run `start.bat 1` / `start.bat 2` / `start.bat 3`) to launch Local Mode (auto-generates `.env`, starts FastAPI + Next.js 16.5 standalone, opens `http://localhost:3000/login`), Docker Compose, or the Automated Test Suite. Interactive OpenAPI / Swagger docs are served at `http://localhost:8000/docs` in development mode.

### Option A — Local Development (No Kaggle Downloads Required)
Small pre-trained 16-feature research/demo artifacts are included in [`backend/ml/artifacts/`](backend/ml/artifacts/).

```bash
cp .env.example .env   # set JWT_SECRET, INTERNAL_API_KEY, DEMO_PASSWORD
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
python backend/scripts/seed_and_train.py
uvicorn backend.apps.api.main:app --reload --port 8000
# In a second terminal:
cd frontend && npm ci && npm run dev
```

### Option B — Hardened Docker Compose (Multi-Stage Non-Root)
```bash
cp .env.example .env   # fill required secrets (POSTGRES_PASSWORD, REDIS_PASSWORD, JWT_SECRET, ...)
docker compose up -d --build                      # core stack: postgres, redis, backend, frontend
docker compose --profile monitoring up -d         # optional: Prometheus + Grafana
docker compose --profile streaming up -d          # optional: Kafka + Scoring Worker
```

### Standalone Python Library (`sentinelrisk-core`)
Install the zero-framework library directly from **[PyPI](https://pypi.org/project/sentinelrisk-core/)** (source in [`packages/sentinelrisk-core/`](packages/sentinelrisk-core/README.md)):

```bash
pip install sentinelrisk-core
# Or editable from source: pip install -e ./packages/sentinelrisk-core
```

### Reproducing Benchmarks & Automated Quality Gates
```bash
# Run full test suite (152 PyTest checks incl. zero-skew parity ML-FP-06, novelty gate UT-RE-12/13, streaming E2E & <300 lines/file gate)
python -m pytest tests/ packages/sentinelrisk-core/tests -q

# Re-run full 3.65M-row scientific benchmark & charts (after placing Kaggle datasets in data/raw/)
python scripts/run_full_pipeline.py
python scripts/run_scientific_benchmark.py && python scripts/plot_scientific_benchmark.py
```

---

## Business Rules & Security Hardening

- **BR-01 (HITL Sovereignty):** AI never auto-locks accounts; all legal/blocking actions require authenticated Analyst review.
- **BR-02 / BR-03 & Dynamic Rule Engine:** `LOW (<30)`, `MEDIUM (30–69)`, `HIGH (≥70)`; plus UI-configurable allowlisted risk rules (`/api/v1/rules`, zero `eval()`, RBAC + immutable audit trail).
- **BR-04 / BR-05 (Case Integrity & Idempotency):** `HIGH` transactions auto-create cases; duplicate `transaction_id` returns HTTP `409 Conflict`.
- **BR-08 / BR-09 / BR-10 & Closed-Loop Active Learning:** Live Champion vs Shadow scoring comparison, one-click model rollback, immutable audit logs, and `/api/v1/models/retrain` to train calibrated candidates directly from verified Analyst labels (`fraud_labels`).
- **Security:** Constant-time `bcrypt`, strict RBAC (`ANALYST` / `MANAGER` / `ML_ENGINEER`), atomic Redis Lua rate limiting, JWT WebSocket (`Sec-WebSocket-Protocol`), CSV formula sanitization, non-root `--read-only` Docker containers, fail-closed production startup, and automated CI `gitleaks` / `pip-audit` / `npm audit` checks.

---

## Project Structure

```text
.
├── .github/
│   └── workflows/         # CI (Backend, Docker non-root smoke test, Frontend, gitleaks/audit) & PyPI OIDC
├── backend/
│   ├── apps/api/          # FastAPI routers (auth, transactions, cases, models, rules, analytics, ws, /docs)
│   ├── apps/worker/       # OutboxPublisher, FeatureConsumer & ScoringConsumer (aiokafka)
│   ├── domain/            # Zero-dependency entities, value objects, policies & repository interfaces
│   ├── ml/                # 16 causal features, XGBoost/IsoForest strategies, Platt, SHAP, demo artifacts
│   ├── infrastructure/    # SQLAlchemy ORM, Alembic (10-table DDL), Redis feature store, event bus
│   └── services/          # Transaction, Scoring, FraudCase, RuleEngine, FeedbackRetrain & Analytics services
├── frontend/              # Next.js 16.5 (App Router, standalone build, TypeScript, Tailwind, Recharts)
├── packages/
│   └── sentinelrisk-core/ # Published on PyPI (`pip install sentinelrisk-core`), OIDC + PEP 740 attested
├── notebooks/             # 01–07 experiment notebooks (ULB, IEEE-CIS, PaySim)
├── scripts/               # Reproducible pipeline, scientific benchmark & plotting scripts
├── tests/                 # 152 PyTest checks + tests/load/ (k6 & Locust load-test profiles)
├── assets/                # Verified UI screenshots & benchmark figures
├── .env.example           # Environment template (fail-closed secrets in staging/production)
├── CHANGELOG.md           # Version history (v2.0.0 -> v2.1.0 AGPL-3.0 -> v2.1.1 -> v2.1.2 -> v2.1.3)
├── CITATION.cff           # Machine-readable citation metadata (GitHub Cite & Zenodo DOI)
├── CONTRIBUTING.md        # Contribution workflow & Dual-License CLA/DCO terms
├── Dockerfile.backend     # Multi-stage non-root Python 3.12 runtime
├── LICENSE & NOTICE       # GNU AGPL-3.0-only license, copyright & dataset artifact notice
├── MODEL_CARD.md          # Champion v1.0.0 model card (data, metrics, bias & limitations)
├── SECURITY.md            # Private vulnerability disclosure policy & audit scope
├── docker-compose.yml     # Hardened multi-network compose with monitoring/streaming profiles
└── start.bat              # 1-click Windows launcher (Local, Docker Compose, Test Suite)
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
% To pin a specific version (e.g., v2.1.1 -> 10.5281/zenodo.24919123), use the version DOI on Zenodo.
@software{phan2026sentinelrisk,
  author    = {Phan, Võ Minh Đồng},
  title     = {SentinelRisk AI: Real-Time Fraud \& Transaction Risk Detection Platform},
  year      = {2026},
  publisher = {Zenodo},
  doi       = {10.5281/zenodo.24865910},
  url       = {https://github.com/minhdong-04/realtime-fraud-risk-ai}
}
```
