# Causal Entity-Graph (20 Online Features)

In `v3.0.0`, SentinelRisk AI expands its leakage-free online feature vector from **16 single-account sliding-window features** to **20 features** by adding **4 strictly causal cross-account Entity-Graph features** computed over indexed `device_id` (24h/1h) and `merchant_id` (1h) windows strictly prior to the incoming transaction timestamp ($t' < t$).

## Feature Schema

### 16 Account-Level Causal Tabular Features (`CAUSAL_TABULAR_FEATURE_NAMES`)

| # | Feature | Window / Semantics |
|---:|---|---|
| 1–3 | `txn_count_5m`, `txn_count_1h`, `txn_count_24h` | Strictly prior transaction counts per account |
| 4 | `amount_sum_1h` | Rolling 1-hour spend per account |
| 5 | `unique_merchants_1h` | Distinct merchants visited in the prior 1 hour |
| 6 | `time_since_last_txn` | Seconds since previous transaction (`-1.0` if cold-start) |
| 7–8 | `avg_amount_30d`, `amount_ratio` | 30-day rolling average amount & current ratio |
| 9–11 | `amount_log`, `amount_cents`, `is_round_amount` | Log amount & decimal/round-amount indicators |
| 12–13 | `hour_of_day`, `day_of_week` | UTC hour (`0..23`) and ISO weekday (`Monday=0`) |
| 14–16 | `new_device_flag`, `new_merchant_flag`, `has_device_info` | Bounded-LRU novelty flags & device metadata presence |

### 4 Cross-Account Causal Entity-Graph Features (`ENTITY_GRAPH_FEATURE_NAMES`)

| # | Feature | Fraud Ring Signal |
|---:|---|---|
| 17 | `device_shared_accounts_24h` | Count of **other** distinct accounts observed on the same `device_id` in `[t-24h, t)` |
| 18 | `device_txn_count_1h` | Total transactions across all accounts on the same `device_id` in `[t-1h, t)` |
| 19 | `merchant_unique_accounts_1h` | Distinct accounts transacting at the same `merchant_id` in `[t-1h, t)` |
| 20 | `merchant_amount_sum_1h_log` | $\log(1 + \sum \text{amount})$ flowing into the same `merchant_id` in `[t-1h, t)` |

## Zero Training–Serving Skew Guarantee

Both `sentinelrisk_core.CausalOnlineFeatureBuilder` (offline batch / streaming SDK) and `backend.ml.features.feature_vector.extract_online_features` (online FastAPI + PostgreSQL serving) are locked to identical numerical output (`rtol=1e-5, atol=1e-5`) by the multi-account parity test `ML-FP-06` in `tests/ml/test_feature_parity.py`.

## Entity Network Investigation API & UI

Analysts inspecting any flagged case at `/analyst/[caseId]` view the live subgraph returned by `GET /api/v1/fraud-cases/{case_id}/entity-graph`, highlighting focal account, shared device hub, merchant burst hub, connected peer accounts, and automatic fraud-ring risk flags (`ring_risk_flag`).
