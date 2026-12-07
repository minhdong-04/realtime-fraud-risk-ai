# SentinelRisk AI — Real-Time Leakage-Free Fraud & Transaction Risk Platform

[![CI/CD Pipeline](https://github.com/minhdong-04/realtime-fraud-risk-ai/actions/workflows/test.yml/badge.svg)](https://github.com/minhdong-04/realtime-fraud-risk-ai/actions/workflows/test.yml)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24865910.svg)](https://doi.org/10.5281/zenodo.24865910)
[![PyPI](https://img.shields.io/pypi/v/sentinelrisk-core.svg)](https://pypi.org/project/sentinelrisk-core/)
[![ORCID](https://img.shields.io/badge/ORCID-0009--0002--0608--8608-A6CE39?logo=orcid&logoColor=white)](https://orcid.org/0009-0002-0608-8608)
[![License: AGPL v3](https://img.shields.io/badge/License-AGPL_v3-blue.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](backend/requirements.txt)
[![Next.js 16.5](https://img.shields.io/badge/Next.js-16.5-000000?logo=next.js&logoColor=white)](frontend/package.json)

**An open-source, leakage-free real-time financial fraud detection platform and reproducible ML benchmark.** Most public fraud-detection repositories stop at static notebooks that leak future information (random train/test splits or post-transaction balances) and omit calibration, serving latency, and analyst workflows. **SentinelRisk AI (`v2.1.1`)** delivers sub-millisecond causal online scoring, Platt probability calibration, cost-sensitive thresholding, per-transaction SHAP explanations, shadow deployments, and a Next.js 16.5 Human-in-the-Loop (HITL) workspace—empirically benchmarked across **3.65M real transactions** (ULB CreditCard, IEEE-CIS, PaySim).

> **Tóm tắt (Tiếng Việt):** **SentinelRisk AI (`v2.1.1`)** là nền tảng phát hiện gian lận tài chính thời gian thực mã nguồn mở (AGPL-3.0, lưu trữ học thuật qua [Zenodo DOI `10.5281/zenodo.24865910`](https://doi.org/10.5281/zenodo.24865910)) kết hợp **16 đặc trưng nhân quả chống rò rỉ dữ liệu**, mô hình lai **XGBoost + Platt Calibration + Isolation Forest**, giải thích **SHAP TreeExplainer**, **Quy tắc rủi ro động không cần sửa code**, **vòng lặp học lại từ phản hồi thẩm định**, kiểm thử **Shadow Deployment (BR-08)**, gói Python độc lập [`sentinelrisk-core`](packages/sentinelrisk-core/README.md) và giao diện **Next.js 16.5**. Dự án đi kèm bộ benchmark khoa học tái lập trên **3,65 triệu giao dịch thật** (ULB, IEEE-CIS, PaySim) chứng minh định lượng tác động của rò rỉ dữ liệu, hiệu chỉnh xác suất và độ trễ suy luận `< 1 ms`.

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
    FS --> Risk["Hybrid Risk Engine\nXGBoost + Platt Calibration\n+ Isolation Forest + BR-01..BR-12"]
    Risk --> SHAP["SHAP TreeExplainer\n(Top-10 Feature Attributions)"]
    Risk -. "BR-08 Shadow Eval" .-> Shadow["Challenger Candidate\n(v1.1.0-candidate)"]
    Risk --> DB[("PostgreSQL / Alembic\n10-Table Schema + Audit Trail")]
    SHAP --> DB
    DB --> WS["FastAPI REST + JWT WebSocket"]
    WS --> UI["Next.js 16.5 HITL Workspace\nAnalyst • Manager • ML Engineer"]
```

### Architecture Trade-offs & Scale-Out Path (Why Redis + Kafka, Not Spark)
- **Online Scoring (`< 1 ms`):** SentinelRisk AI intentionally uses **FastAPI + Redis + `aiokafka`** instead of **Spark Structured Streaming**. Spark's micro-batch execution adds `100–500 ms` latency and multi-GB JVM overhead, which would erase our verified **`0.44 ms` p95** single-transaction SLA.
- **Offline Benchmark & Training (`3.65M` rows):** At single-node scale (`< 10 GB` Parquet), vectorized Python/NumPy/XGBoost completes the entire 7-model benchmark in **`174.8 s`** without JVM startup or shuffle overhead.
- **When to Scale Out (`> 50M` rows/day or `> 10k` TPS):** Add **PySpark** strictly for distributed *offline* feature backfill (`Window.partitionBy(entity).orderBy(ts)`) and **Apache Flink** for *online* stateful event-time streaming—sharing the exact 16-feature contract in `sentinelrisk-core` to keep zero training–serving skew.

---

## Scientific Benchmark & Data-Leakage Ablation

All metrics below are reproduced by [`scripts/run_scientific_benchmark.py`](scripts/run_scientific_benchmark.py) and stored verbatim in [`backend/ml/artifacts/benchmark_results.json`](backend/ml/artifacts/benchmark_results.json) (evaluated on strict chronological `60/20/20` splits, `C_FN = 100`, `C_FP = 1`, single-transaction latency measured sequentially on CPU with warmup).

### 1. Fair Baselines on IEEE-CIS 16 Causal Online Features (`590,540` txns; held-out test `118,108` txns, fraud rate `3.44%`)

| Model (16 Causal Online Features) | PR-AUC (95% Bootstrap CI) | ROC-AUC (95% CI) | Brier | ECE ↓ | Expected Cost (Opt vs `0.50`) | Latency p50 / p95 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **XGBoost + Platt (Champion)** | **`0.1341`** `[0.1273, 0.1418]` | **`0.7754`** `[0.7676, 0.7829]` | `0.03149` | **`0.00214`** | **`$103,489`** (`-74.46%`) | **`0.32 / 0.44 ms`** |
| XGBoost (Raw) | `0.1341` `[0.1273, 0.1418]` | `0.7754` `[0.7676, 0.7829]` | `0.03148` | `0.00238` | `$103,493` (`-74.52%`) | `0.34 / 0.55 ms` |
| Random Forest | `0.1293` `[0.1231, 0.1362]` | `0.7735` `[0.7664, 0.7804]` | `0.03157` | `0.00200` | `$104,896` (`-74.18%`) | `18.81 / 31.49 ms` |
| Hybrid (`0.7` XGB+Platt + `0.3` IsoForest) | `0.1276` `[0.1212, 0.1350]` | `0.7494` `[0.7407, 0.7570]` | `0.04677` | `0.12277` | `$112,528` (`-72.21%`) | `7.62 / 9.06 ms` |
| HistGradientBoosting | `0.1257` `[0.1192, 0.1328]` | `0.7705` `[0.7636, 0.7770]` | `0.03166` | `0.00343` | `$102,018` (`-74.85%`) | `2.66 / 7.28 ms` |
| LightGBM | `0.1256` `[0.1196, 0.1330]` | `0.7727` `[0.7654, 0.7794]` | `0.03165` | `0.00317` | `$102,781` (`-74.69%`) | `0.75 / 0.91 ms` |
| Logistic Regression | `0.0735` `[0.0707, 0.0765]` | `0.7033` `[0.6960, 0.7119]` | `0.03698` | `0.00866` | `$115,996` (`-71.50%`) | `0.28 / 0.44 ms` |

### 2. Leakage Ablation, Offline-vs-Online Trade-off & Cross-Dataset Generalization (`3.65M` txns)

| Dataset & Experimental Regime | Rows | Features | Leakage-Free? | Model | PR-AUC | ROC-AUC | Cost Reduction | Latency p95 |
| :--- | :---: | :---: | :---: | :--- | :---: | :---: | :---: | :---: |
| IEEE-CIS — Legacy 8 Online Features | 590,540 | 8 | Yes (Temporal) | XGBoost | `0.1062` | `0.7082` | `-71.94%` | `1.04 ms` |
| **IEEE-CIS — 16 Causal Online Features** | 590,540 | 16 | **Yes (Temporal)** | **XGBoost + Platt** | **`0.1341`** | **`0.7754`** | **`-74.46%`** | **`0.44 ms`** |
| IEEE-CIS — Random Stratified Split *(Leaky)* | 590,540 | 16 | **No (Future Leak)** | XGBoost | `0.1647` | `0.7922` | `-75.88%` | — |
| IEEE-CIS — Offline Rich Features Ref. | 590,540 | 71 | Yes (Temporal) | XGBoost | `0.4398` | `0.8731` | `-69.94%` | `1.50 ms` |
| ULB CreditCard (European Cards) | 284,807 | 30 | Yes (Temporal) | XGBoost | `0.7813` | `0.9853` | `-32.09%` | `1.28 ms` |
| ULB CreditCard (European Cards) | 284,807 | 30 | Yes (Temporal) | LightGBM | `0.6803` | `0.9235` | `-18.00%` | `3.06 ms` |
| **PaySim — Pre-Txn Causal Features** | 2,770,409 | 8 | **Yes (Temporal)** | **XGBoost** | **`0.9580`** | **`0.9994`** | **`-96.94%`** | **`0.49 ms`** |
| PaySim — Post-Balance Columns *(Leaky)* | 2,770,409 | 12 | **No (Outcome Leak)** | XGBoost | `1.0000` | `1.0000` | `-91.20%` | `0.39 ms` |

| Precision-Recall Curves (IEEE-CIS Temporal Split) | Leakage, Feature Ablation & Latency Trade-off |
| :---: | :---: |
| ![IEEE-CIS Precision-Recall Curves](assets/benchmark-pr-curves.png) | ![Leakage Ablation and Latency Trade-off](assets/benchmark-ablation.png) |

#### Key Scientific Findings
1. **Quantified Data Leakage Trap:** Random stratified splitting on IEEE-CIS artificially inflates PR-AUC by **+22.8%** (`0.1341 → 0.1647`), while keeping post-transaction balance columns (`newbalanceOrig`/`newbalanceDest`) on PaySim yields an illusory **`1.0000` PR-AUC / `1.0000` ROC-AUC** vs `0.9580` under causal pre-transaction features.
2. **Causal Feature & Calibration Gain:** Expanding from 8 velocity features to **16 causal online features** boosts IEEE-CIS PR-AUC by **+26.3%** (`0.1062 → 0.1341`, ROC-AUC `+0.0672`). Adding Platt scaling reduces Expected Calibration Error (`0.00238 → 0.00214`), and cost-sensitive thresholding (`C_FN=100, C_FP=1`) cuts expected business cost by **74.5%** (`$405,130 → $103,489`).
3. **Honest Hybrid Trade-off:** Linearly blending an uncalibrated Isolation Forest anomaly score at `β = 0.30` degrades calibration (`ECE: 0.00214 → 0.12277`) and slightly lowers known-pattern PR-AUC (`0.1341 → 0.1276`), showing that unsupervised anomaly detectors should operate as an auxiliary zero-day novelty channel rather than a high-weight linear blend into calibrated probabilities.
4. **Online-vs-Offline Trade-off:** Serving 16 zero-latency causal Redis features achieves **`0.44 ms` p95** (3.9× random baseline PR-AUC) without requiring offline 71-column batch joins (`PR-AUC 0.4398`, `p95 1.50 ms`).

---

## 60-Second Quickstart

### Windows 1-Click Launcher
Double-click [`start.bat`](start.bat) (or run `start.bat 1` / `start.bat 2` / `start.bat 3`) to launch **Local Mode** (auto-generates local `.env`, installs/builds if needed, starts FastAPI + Next.js 16.5 standalone, opens `http://localhost:3000/login`, and cleanly stops both servers on keypress), **Docker Compose**, or the **Automated Test Suite**.

### Option A — Local Development (No Kaggle Downloads Required)
Small pre-trained 16-feature production artifacts are included in [`backend/ml/artifacts/`](backend/ml/artifacts/).

```bash
# 1. Configure environment secrets
cp .env.example .env
# Edit .env and set JWT_SECRET, INTERNAL_API_KEY, DEMO_PASSWORD

# 2. Backend: install, seed 3 RBAC demo accounts, and start FastAPI (:8000)
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
python backend/scripts/seed_and_train.py
uvicorn backend.apps.api.main:app --reload --port 8000

# 3. Frontend: start Next.js 16.5 workspace (:3000)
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
Need only the leakage-free ML primitives without the web stack? Install the zero-framework package directly from **[PyPI](https://pypi.org/project/sentinelrisk-core/)** (source in [`packages/sentinelrisk-core/`](packages/sentinelrisk-core/README.md)):

```bash
pip install sentinelrisk-core
# Or editable from source: pip install -e ./packages/sentinelrisk-core
```

### Reproducing Benchmarks & Automated Quality Gates
```bash
# Run full test suite (148 PyTest checks incl. sentinelrisk-core & <300 lines/file gate)
python -m pytest tests/ packages/sentinelrisk-core/tests -q

# Re-run full 3.65M-row scientific benchmark & charts (after placing Kaggle datasets in data/raw/)
python scripts/run_full_pipeline.py
python scripts/run_scientific_benchmark.py && python scripts/plot_scientific_benchmark.py
```

---

## Business Rules & Security Hardening

- **BR-01 (HITL Sovereignty):** AI never auto-locks accounts; all legal/blocking actions require authenticated Analyst review.
- **BR-02 / BR-03 & Dynamic Rule Engine:** `LOW (<30)`, `MEDIUM (30–69)`, `HIGH (≥70)`; plus UI-configurable allowlisted risk rules (`/api/v1/rules`, zero `eval()`, RBAC + immutable audit trail) evaluated live alongside the ML engine.
- **BR-04 / BR-05 (Case Integrity & Idempotency):** `HIGH` transactions auto-create cases; duplicate `transaction_id` returns HTTP `409 Conflict`.
- **BR-08 / BR-09 / BR-10 & Closed-Loop Active Learning:** Live Champion vs Shadow scoring comparison, one-click model rollback, immutable audit logs, and `/api/v1/models/retrain` to train calibrated `Candidate` models directly from verified Analyst labels (`fraud_labels`).
- **Security:** `bcrypt` password verification, strict RBAC (`ANALYST` / `MANAGER` / `ML_ENGINEER`), JWT-authenticated WebSocket (`/ws/fraud-cases`), `X-Frame-Options: DENY` + `nosniff` + `Cache-Control: no-store` headers, non-root Docker containers (`read_only`, `cap_drop: ALL`, `internal_net`), and fail-closed startup in `staging`/`production` without explicit secrets.

---

## Project Structure

```text
.
├── backend/
│   ├── apps/api/          # FastAPI routers (auth, transactions, cases, models, rules, analytics, ws)
│   ├── domain/            # Zero-dependency entities, value objects, policies & repository interfaces
│   ├── ml/                # 16 causal features, XGBoost/IsoForest strategies, Platt calibration, SHAP, artifacts
│   ├── infrastructure/    # SQLAlchemy ORM, Alembic (10-table DDL), Redis feature store, Kafka consumer
│   └── services/          # Transaction, Scoring, FraudCase, RuleEngine, FeedbackRetrain & Analytics services
├── frontend/              # Next.js 16.5 (App Router, standalone build, TypeScript, Tailwind, Recharts)
├── packages/
│   └── sentinelrisk-core/ # Standalone PyPI-ready Python library (CausalFeatures, LeakageGuard, Platt, CostOpt)
├── notebooks/             # 01–07 real-data experiment notebooks (ULB, IEEE-CIS, PaySim)
├── scripts/               # Reproducible pipeline, scientific benchmark & plotting scripts
├── tests/                 # 148 PyTest checks (unit, ML leakage contracts, RBAC, rules, retrain, standards)
├── assets/                # Verified UI screenshots & publication-grade benchmark figures
├── start.bat              # 1-click Windows launcher (Local, Docker Compose, Test Suite)
├── CITATION.cff           # Machine-readable citation metadata (GitHub Cite & Zenodo DOI)
├── Dockerfile.backend     # Multi-stage non-root Python 3.12 runtime
└── docker-compose.yml     # Hardened multi-network compose with optional monitoring/streaming profiles
```

---

## License & Commercial Use

Copyright (c) 2026 Phan Võ Minh Đồng.

- **Open-Source License:** Starting from **`v2.1.0`**, SentinelRisk AI and `sentinelrisk-core` are licensed under the **GNU Affero General Public License v3.0 (`AGPL-3.0-only`)** — see [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE). Any modification, redistribution, or **network/SaaS deployment** must preserve original copyright notices and disclose complete corresponding source code under `AGPL-3.0-only`.
- **Commercial / Proprietary Licensing:** If your organization wishes to embed or operate SentinelRisk AI in a **closed-source or proprietary commercial product** without AGPL-3.0 source-disclosure obligations, please contact the author via [GitHub](https://github.com/minhdong-04) or [ORCID](https://orcid.org/0009-0002-0608-8608) for a separate Commercial License.

---

## Author & Citation

- **Author:** Phan Võ Minh Đồng — ORCID: [0009-0002-0608-8608](https://orcid.org/0009-0002-0608-8608)
- **Archive DOI:** [10.5281/zenodo.24865910](https://doi.org/10.5281/zenodo.24865910)
- **Citation Metadata:** [`CITATION.cff`](CITATION.cff) (or click **Cite this repository** on GitHub)

```bibtex
@software{phan2026sentinelrisk,
  author  = {Phan, Võ Minh Đồng},
  title   = {SentinelRisk AI: Real-Time Fraud \& Transaction Risk Detection Platform},
  version = {2.1.1},
  year    = {2026},
  doi     = {10.5281/zenodo.24865910},
  url     = {https://github.com/minhdong-04/realtime-fraud-risk-ai}
}
```
