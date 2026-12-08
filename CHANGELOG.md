# Changelog

All notable changes to **SentinelRisk AI** are documented in this file.

## [3.0.0] — 2026-12-08

### Major Platform & Toolkit Upgrade (`sentinelrisk-core 0.2.0`)
- **20-Feature Causal Entity-Graph Pipeline (+14.6% relative PR-AUC):** Expanded the zero-skew feature schema from `16` account-level tabular windows to **`20` causal features** by adding 4 cross-account Entity-Graph features (`device_shared_accounts_24h`, `device_txn_count_1h`, `merchant_unique_accounts_1h`, `merchant_amount_sum_1h_log`) backed by composite PostgreSQL indexes (Alembic `0003_entity_graph_indexes`) and multi-account zero-skew parity verification (`ML-FP-06`). On strict chronological IEEE-CIS (`590,540` rows), Champion `XGBoost + Platt` improved from `PR-AUC 0.1341 [0.1272, 0.1418]` to **`0.1537 [0.1455, 0.1614]`** (non-overlapping 95% bootstrap CI, `ROC-AUC 0.7784`, `p95 0.89 ms`).
- **Entity Network / Fraud-Ring Investigation API & UI:** Added `GET /api/v1/fraud-cases/{case_id}/entity-graph` and the interactive SVG `EntityNetworkPanel` inside `/analyst/[caseId]`, highlighting shared devices, merchant bursts, connected peer accounts, and automatic `ring_risk_flag` fraud-ring warnings.
- **Conditional SHAP + `nthread=1` Load Scaling:** Skipped TreeSHAP on benign `LOW`-risk hot-path scoring while automatically computing SHAP on `MEDIUM`/`HIGH` alerts, `?explain=true` internal calls, and on-demand `GET /transactions/{id}` / `GET /fraud-cases/{id}` inspections; pinned online inference to `nthread=1` with lightweight SQL column projections. Real Docker Compose 4-worker load benchmark (`N = 2,000`/endpoint, `c = 20`, PostgreSQL 15 + Redis 7, `0.0%` errors) lowered `POST /internal/v1/score` p95 from `264.79 ms → 224.92 ms` (`-15.1%`) at `138.8 TPS` even while executing live cross-account Entity-Graph queries.
- **`sentinelrisk-core 0.2.0` CLI & Streaming Concept-Drift:** Added `sentinelrisk audit` CI/CD CLI (temporal overlap, post-outcome columns, proxy leakage, ECE, PSI; exit code `2` on violations), `compute_psi`, `evaluate_temporal_drift`, and `PageHinkleyDriftMonitor`, plus backwards-compatible `include_graph=False` 16-feature mode. Empirical 6-month chronological IEEE-CIS drift study (`drift_evaluation.json`) proved silent concept drift (`-9.8%` static PR-AUC decay despite score PSI `< 0.008`) and **+3.22% mean PR-AUC / -35.7% mean ECE** recovery (`-52.1%` ECE in Month 6) via adaptive rolling refit + Platt recalibration.
- **Product Walkthrough GIF, Cloud Blueprint, MkDocs & JOSS Paper:** Added live 6-screen walkthrough GIF (`assets/demo-tour.gif`), Entity-Graph UI screenshot (`assets/ui-entity-graph.png`), zero-hardcoded-secret Render blueprint (`render.yaml`), MkDocs site (`mkdocs.yml` + `docs_site/`), and JOSS manuscript (`paper/paper.md` + `paper/paper.bib`), verified across `157` PyTest checks.

## [2.1.3] — 2026-12-08

### RiskEngine Alignment, Empirical 4-Worker Scaling & Precision Polish
- **RiskEngine aligned with Finding 3:** Changed `RiskEngine` default weights to `alpha = 1.0, beta = 0.0` (preserving calibrated `XGBoost + Platt` probabilities at `ECE = 0.00214`) and isolated **Isolation Forest** as an independent zero-day novelty gate (`anomaly_score >= 0.85` escalates `RiskLevel.HIGH` in `RiskThresholdPolicy`), verified by new unit tests `UT-RE-12` and `UT-RE-13` (`152` PyTest checks total).
- **Real Docker Compose Load Benchmarks (`PostgreSQL 15 + Redis 7`, `N = 2,000`/endpoint, `c = 20`, `0.0%` errors):** Added configurable `UVICORN_WORKERS`, `BACKEND_MEM_LIMIT`, `BACKEND_PIDS_LIMIT`, and `RATE_LIMIT_MAX_REQUESTS`, fixed `tests/load/k6-peak.js` & `tests/load/locustfile.py`, and committed reproducible benchmark [`scripts/run_api_load_benchmark.py`](scripts/run_api_load_benchmark.py) + [`backend/ml/artifacts/api_load_benchmark.json`](backend/ml/artifacts/api_load_benchmark.json) proving **1-worker vs 4-worker** horizontal scaling (`33.3 → 145.5 TPS`, `p95 829.92 → 264.79 ms` on `/internal/v1/score`; `17.6 → 143.1 TPS`, `p95 2,158.19 → 207.54 ms` on `/api/v1/transactions`).
- **Scientific & Legal Precision:** Corrected Champion rationale (bolded `0.00200` ECE on Random Forest, noted ~72× slower latency and Logistic Regression `0.44 ms` tie), unified Mermaid architecture diagram, clarified sequential `< 100 ms` vs concurrent load scopes in `README.md`, strengthened upstream Kaggle / PaySim `CC BY-SA 4.0` ShareAlike legal verification notices in `NOTICE` and `MODEL_CARD.md`, and removed Dependabot bot-branch noise to keep a single `main` branch.

## [2.1.2] — 2026-12-07

### Scientific Accuracy, Legal Clarity & Governance
- **Dataset accuracy:** Clarified `3.65M` benchmark composition across `README.md` as **2 anonymized real-world datasets (ULB CreditCard, IEEE-CIS) + 1 synthetic simulator (PaySim)**, with an explicit note on PaySim's synthetic dynamics.
- **Data licenses & Dual-License carve-out:** Added explicit `Data Licenses & Pre-Trained Artifacts` terms in `README.md` and `NOTICE` separating source-code Commercial Licensing from bundled `.joblib` demo/research artifacts (trained on IEEE-CIS Kaggle data).
- **Separated latency metrics:** Distinguished pure CPU model inference (`0.32 / 0.44 ms` p50/p95) from measured end-to-end FastAPI API latency (`47.99 / 54.05 / 70.29 ms` at `20.1 TPS` single-worker on `Intel Core i7-12700H`, `15.7 GB` RAM) and linked `tests/load/` (`k6`, `Locust`).
- **Expected Cost & Champion rationale:** Documented validation-set threshold tuning, default `0.50` baseline (`$405,130` vs no-blocking `$406,400`), and selection criteria for `XGBoost + Platt` over `HistGradientBoosting` / `LightGBM`.
- **Governance & transparency:** Added [`SECURITY.md`](SECURITY.md), [`CONTRIBUTING.md`](CONTRIBUTING.md) (with CLA/DCO terms), [`CHANGELOG.md`](CHANGELOG.md), [`MODEL_CARD.md`](MODEL_CARD.md), honest `Limitations`, 3-line TL;DR, and Concept-DOI BibTeX cleanup.

### Engineering & Security Verification
- **Zero Training–Serving Skew test (`ML-FP-06`):** Added multi-transaction numerical parity test in `tests/ml/test_feature_parity.py` asserting exact 16-feature agreement (`rtol=1e-5`) between `sentinelrisk_core.CausalOnlineFeatureBuilder` and `backend/ml/features/feature_vector.py`, plus fixed UTC normalization and empty-merchant counting edge cases.
- **Streaming E2E test:** Added in-process `Outbox → OutboxPublisher → FeatureConsumer → ScoringConsumer → FraudCase` E2E test in `tests/unit/worker/test_consumers.py`.
- **CI Security & Supply Chain:** Added `.github/dependabot.yml`, `gitleaks` secret scanning, `pip-audit`, and `npm audit --audit-level=high` (`npm audit fix` resolved 2 frontend advisories → `0 vulnerabilities`); bound PyPI OIDC publishing to dedicated GitHub Environment `pypi` with `Required reviewers`.

## [2.1.1] — 2026-12-07

### Security, ML & Operations Hardening
- Fixed `BR-03` transaction self-contamination, `/internal/v1/score` PostgreSQL FK integrity, `BR-08` Shadow prediction isolation, `/login` rate-limit anti-spoofing with atomic Redis Lua `INCR+EXPIRE`, CSV formula injection sanitization, thread-safe WebSocket broadcasting (`Sec-WebSocket-Protocol`), `compute_psi()` open bounds, persisted Platt `(a, b)` sidecar JSON + path-traversal validation, `FOR UPDATE` row locking, and `BR-10` audit logging.
- Hardened `sentinelrisk-core 0.1.1` (bounded LRU, out-of-order rejection, `NaN`/single-class guards, Monday=0 `day_of_week`) and published to **[PyPI](https://pypi.org/project/sentinelrisk-core/)** via OIDC Trusted Publishing + PEP 740 attestations.
- Upgraded CI to Node 24-native `actions/*@v7` (`0` warnings) and added `Docker Multi-Stage Build & Container Smoke Test` job (`node:22-alpine`, non-root `--read-only`).
- Archived on Zenodo (`10.5281/zenodo.24919123`).

## [2.1.0] — 2026-12-07

### Major Feature & License Release
- **License transition:** Switched SentinelRisk AI and `sentinelrisk-core` from `MIT` to **`AGPL-3.0-only`** with copyright attribution in `NOTICE`.
- Added no-code **Dynamic Rule Engine** (`/api/v1/rules`, Alembic `0002_business_rules`), **Closed-Loop Active Learning** (`/api/v1/models/retrain`), standalone `sentinelrisk-core 0.1.0` package, `3.65M`-row scientific benchmark (`scripts/run_scientific_benchmark.py`), Next.js 16.5 HITL workspace, and `start.bat` 1-click Windows launcher.
- Archived on Zenodo (`10.5281/zenodo.24915944`).

## [2.0.0] — 2026-12-05

- Initial public release (`MIT` license, superseded by `v2.1.x`). Archived on Zenodo (`10.5281/zenodo.24865911`).
