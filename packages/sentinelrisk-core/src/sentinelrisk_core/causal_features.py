"""Strictly causal sliding-window (5m/1h/24h/30d) online feature builder for fraud risk scoring."""

from __future__ import annotations

from collections import defaultdict, deque
import math
from typing import Sequence

import numpy as np

CAUSAL_FEATURE_NAMES: tuple[str, ...] = (
    "txn_count_5m",
    "txn_count_1h",
    "txn_count_24h",
    "amount_sum_1h",
    "unique_merchants_1h",
    "time_since_last_txn",
    "avg_amount_30d",
    "amount_ratio",
    "amount_log",
    "amount_cents",
    "is_round_amount",
    "hour_of_day",
    "day_of_week",
    "new_device_flag",
    "new_merchant_flag",
    "has_device_info",
)

WIN_5M, WIN_1H, WIN_24H, WIN_30D = 300.0, 3600.0, 86400.0, 2_592_000.0


class CausalOnlineFeatureBuilder:
    """Streaming O(1)-amortized causal feature extractor guaranteed free of look-ahead leakage."""

    def __init__(self, default_avg_amount: float = 100_000.0) -> None:
        self._default_avg = max(1.0, float(default_avg_amount))
        self._q5: dict[str, deque[float]] = defaultdict(deque)
        self._q1: dict[str, deque[tuple[float, float, str]]] = defaultdict(deque)
        self._q24: dict[str, deque[float]] = defaultdict(deque)
        self._q30: dict[str, deque[tuple[float, float]]] = defaultdict(deque)
        self._sum_1h: dict[str, float] = defaultdict(float)
        self._sum_30d: dict[str, float] = defaultdict(float)
        self._merch_1h: dict[str, dict[str, int]] = defaultdict(dict)
        self._last_ts: dict[str, float] = {}
        self._seen_devs: dict[str, set[str]] = defaultdict(set)
        self._seen_merchs: dict[str, set[str]] = defaultdict(set)

    def process(
        self,
        *,
        account_id: str,
        timestamp: float,
        amount: float,
        merchant_id: str = "",
        device_id: str = "",
    ) -> dict[str, float]:
        """Compute 16 causal features using only history strictly prior to `timestamp`, then update state."""
        acc, ts, amt = str(account_id), float(timestamp), max(0.0, float(amount))
        merch, dev = str(merchant_id or ""), str(device_id or "")

        q5, q1, q24, q30, mc = self._q5[acc], self._q1[acc], self._q24[acc], self._q30[acc], self._merch_1h[acc]
        while q5 and ts - q5[0] > WIN_5M:
            q5.popleft()
        while q1 and ts - q1[0][0] > WIN_1H:
            _, old_amt, old_m = q1.popleft()
            self._sum_1h[acc] -= old_amt
            rem = mc.get(old_m, 1) - 1
            if rem <= 0:
                mc.pop(old_m, None)
            else:
                mc[old_m] = rem
        while q24 and ts - q24[0] > WIN_24H:
            q24.popleft()
        while q30 and ts - q30[0][0] > WIN_30D:
            _, old_amt = q30.popleft()
            self._sum_30d[acc] -= old_amt

        avg_30d = (self._sum_30d[acc] / len(q30)) if q30 else self._default_avg
        safe_avg = avg_30d if avg_30d > 0.0 else 1.0
        dt_since = (ts - self._last_ts[acc]) if acc in self._last_ts else -1.0
        cents = round(amt - math.floor(amt), 4)

        features = {
            "txn_count_5m": float(len(q5)),
            "txn_count_1h": float(len(q1)),
            "txn_count_24h": float(len(q24)),
            "amount_sum_1h": max(0.0, float(self._sum_1h[acc])),
            "unique_merchants_1h": float(len(mc)),
            "time_since_last_txn": float(dt_since),
            "avg_amount_30d": float(avg_30d),
            "amount_ratio": float(amt / safe_avg),
            "amount_log": float(math.log1p(amt)),
            "amount_cents": float(cents),
            "is_round_amount": 1.0 if abs(cents) < 1e-6 else 0.0,
            "hour_of_day": float(int(ts // 3600) % 24),
            "day_of_week": float(int(ts // 86400) % 7),
            "new_device_flag": 1.0 if (not dev or dev not in self._seen_devs[acc]) else 0.0,
            "new_merchant_flag": 1.0 if (not merch or merch not in self._seen_merchs[acc]) else 0.0,
            "has_device_info": 1.0 if dev else 0.0,
        }

        q5.append(ts)
        q1.append((ts, amt, merch))
        q24.append(ts)
        q30.append((ts, amt))
        self._last_ts[acc] = ts
        self._sum_1h[acc] += amt
        self._sum_30d[acc] += amt
        if merch:
            mc[merch] = mc.get(merch, 0) + 1
            self._seen_merchs[acc].add(merch)
        if dev:
            self._seen_devs[acc].add(dev)
        return features

    def transform_batch(self, records: Sequence[dict[str, object]]) -> np.ndarray:
        """Transform a chronologically sorted sequence of transaction dicts into an (N, 16) float32 matrix."""
        out = np.empty((len(records), len(CAUSAL_FEATURE_NAMES)), dtype=np.float32)
        for i, rec in enumerate(records):
            feats = self.process(
                account_id=str(rec["account_id"]),
                timestamp=float(rec["timestamp"]),  # type: ignore[arg-type]
                amount=float(rec["amount"]),  # type: ignore[arg-type]
                merchant_id=str(rec.get("merchant_id", "")),
                device_id=str(rec.get("device_id", "")),
            )
            out[i] = [feats[name] for name in CAUSAL_FEATURE_NAMES]
        return out
