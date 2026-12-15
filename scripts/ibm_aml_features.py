"""Strict O(1) amortized causal tabular + real counterparty Entity-Graph extractor for IBM AML (5.08M rows)."""

from __future__ import annotations

from collections import deque
from pathlib import Path

import numpy as np
import pandas as pd

AML_TABULAR_FEATURES = [
    "src_txn_5m", "src_txn_1h", "src_txn_24h", "src_amt_sum_1h",
    "src_unique_dest_1h", "src_time_since_last", "src_avg_amt_hist", "src_amt_ratio",
    "amount_log", "is_self_transfer", "is_cross_bank", "payment_format_code",
    "hour_of_day", "day_of_week",
]
AML_GRAPH_FEATURES = [
    "dest_shared_senders_24h", "dest_txn_count_1h",
    "dest_unique_senders_1h", "dest_amt_sum_1h_log",
]
AML_ALL_FEATURES = AML_TABULAR_FEATURES + AML_GRAPH_FEATURES


def build_ibm_aml_causal_features(csv_path: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Load, chronologically sort, and extract 18 strictly causal features from IBM AML HI-Small."""
    df = pd.read_csv(
        csv_path,
        usecols=[
            "Timestamp", "From Bank", "Account", "To Bank", "Account.1",
            "Amount Paid", "Payment Currency", "Payment Format", "Is Laundering",
        ],
    )
    ts_dt = pd.to_datetime(df["Timestamp"], format="%Y/%m/%d %H:%M", utc=True)
    ts_sec = (ts_dt.astype("int64") // 10**9).to_numpy(np.int64)
    order = np.argsort(ts_sec, kind="mergesort")
    df = df.iloc[order].reset_index(drop=True)
    ts = ts_sec[order]

    src_key = df["From Bank"].astype(str) + ":" + df["Account"].astype(str)
    dst_key = df["To Bank"].astype(str) + ":" + df["Account.1"].astype(str)
    src_ids, _ = pd.factorize(src_key, sort=False)
    dst_ids, _ = pd.factorize(dst_key, sort=False)
    fmt_codes, _ = pd.factorize(df["Payment Format"].astype(str), sort=False)

    amts = np.maximum(df["Amount Paid"].to_numpy(np.float64), 0.0)
    is_usd = (df["Payment Currency"].to_numpy() == "US Dollar")
    is_self = (src_key.to_numpy() == dst_key.to_numpy()).astype(np.float32)
    is_cross_bank = (df["From Bank"].to_numpy() != df["To Bank"].to_numpy()).astype(np.float32)
    hours = ((ts % 86400) // 3600).astype(np.float32)
    dows = (((ts // 86400) + 3) % 7).astype(np.float32)
    y = df["Is Laundering"].to_numpy(np.int32)

    n = len(y)
    n_src, n_dst = int(src_ids.max()) + 1, int(dst_ids.max()) + 1
    X = np.zeros((n, len(AML_ALL_FEATURES)), dtype=np.float32)

    # Per-source O(1) deques & running sums
    s_5m: list[deque[int] | None] = [None] * n_src
    s_1h: list[deque[tuple[int, float, int]] | None] = [None] * n_src
    s_1h_sum = np.zeros(n_src, dtype=np.float64)
    s_1h_dst: list[dict[int, int] | None] = [None] * n_src
    s_24h: list[deque[int] | None] = [None] * n_src
    s_last = np.full(n_src, -1, dtype=np.int64)
    s_tot_sum = np.zeros(n_src, dtype=np.float64)
    s_tot_cnt = np.zeros(n_src, dtype=np.int32)

    # Per-destination (real counterparty entity-graph) O(1) deques & active-sender refcounts
    d_24h: list[deque[tuple[int, int]] | None] = [None] * n_dst
    d_24h_src: list[dict[int, int] | None] = [None] * n_dst
    d_1h: list[deque[tuple[int, float, int]] | None] = [None] * n_dst
    d_1h_sum = np.zeros(n_dst, dtype=np.float64)
    d_1h_src: list[dict[int, int] | None] = [None] * n_dst

    src_arr = src_ids.tolist()
    dst_arr = dst_ids.tolist()
    ts_arr = ts.tolist()
    amt_arr = amts.tolist()

    for i in range(n):
        t = ts_arr[i]
        u = src_arr[i]
        v = dst_arr[i]
        a = amt_arr[i]

        # 1. Source 5m / 1h / 24h windows (strictly < t)
        q5 = s_5m[u]
        if q5 is None:
            q5 = deque()
            s_5m[u] = q5
        c5 = t - 300
        while q5 and q5[0] < c5:
            q5.popleft()

        q1 = s_1h[u]
        m1 = s_1h_dst[u]
        if q1 is None:
            q1, m1 = deque(), {}
            s_1h[u], s_1h_dst[u] = q1, m1
        c1 = t - 3600
        while q1 and q1[0][0] < c1:
            _, oa, od = q1.popleft()
            s_1h_sum[u] -= oa
            cnt = m1[od] - 1
            if cnt <= 0:
                del m1[od]
            else:
                m1[od] = cnt
        if s_1h_sum[u] < 0.0:
            s_1h_sum[u] = 0.0

        q24 = s_24h[u]
        if q24 is None:
            q24 = deque()
            s_24h[u] = q24
        c24 = t - 86400
        while q24 and q24[0] < c24:
            q24.popleft()

        cnt_hist = int(s_tot_cnt[u])
        avg_hist = (s_tot_sum[u] / cnt_hist) if cnt_hist > 0 else 0.0
        dt_last = float(t - s_last[u]) if s_last[u] >= 0 else 86400.0

        # 2. Destination real entity-graph windows (strictly < t)
        dq24 = d_24h[v]
        dm24 = d_24h_src[v]
        if dq24 is None:
            dq24, dm24 = deque(), {}
            d_24h[v], d_24h_src[v] = dq24, dm24
        while dq24 and dq24[0][0] < c24:
            _, ou = dq24.popleft()
            cnt = dm24[ou] - 1
            if cnt <= 0:
                del dm24[ou]
            else:
                dm24[ou] = cnt

        dq1 = d_1h[v]
        dm1 = d_1h_src[v]
        if dq1 is None:
            dq1, dm1 = deque(), {}
            d_1h[v], d_1h_src[v] = dq1, dm1
        while dq1 and dq1[0][0] < c1:
            _, oa, ou = dq1.popleft()
            d_1h_sum[v] -= oa
            cnt = dm1[ou] - 1
            if cnt <= 0:
                del dm1[ou]
            else:
                dm1[ou] = cnt
        if d_1h_sum[v] < 0.0:
            d_1h_sum[v] = 0.0

        shared_24h = len(dm24) - (1 if u in dm24 else 0)
        X[i, 0] = len(q5)
        X[i, 1] = len(q1)
        X[i, 2] = len(q24)
        X[i, 3] = np.log1p(s_1h_sum[u])
        X[i, 4] = len(m1)
        X[i, 5] = np.log1p(max(dt_last, 0.0))
        X[i, 6] = np.log1p(avg_hist)
        X[i, 7] = min(a / max(avg_hist, 1.0), 100.0) if cnt_hist > 0 else 1.0
        X[i, 8] = np.log1p(a)
        X[i, 9] = is_self[i]
        X[i, 10] = is_cross_bank[i]
        X[i, 11] = fmt_codes[i]
        X[i, 12] = hours[i]
        X[i, 13] = dows[i]
        X[i, 14] = shared_24h
        X[i, 15] = len(dq1)
        X[i, 16] = len(dm1)
        X[i, 17] = np.log1p(d_1h_sum[v])

        # 3. Strictly POST-extraction causal state updates
        q5.append(t)
        q1.append((t, a, v))
        s_1h_sum[u] += a
        m1[v] = m1.get(v, 0) + 1
        q24.append(t)
        s_last[u] = t
        s_tot_sum[u] += a
        s_tot_cnt[u] += 1

        dq24.append((t, u))
        dm24[u] = dm24.get(u, 0) + 1
        dq1.append((t, a, u))
        d_1h_sum[v] += a
        dm1[u] = dm1.get(u, 0) + 1

    return X, y, amts, is_usd, ts
