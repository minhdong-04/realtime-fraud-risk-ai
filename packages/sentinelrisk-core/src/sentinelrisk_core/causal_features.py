"""Strictly causal sliding-window (5m/1h/24h/30d) tabular + Entity-Graph online feature builder."""

from __future__ import annotations

from collections import OrderedDict, defaultdict, deque
import math
from typing import Sequence

import numpy as np

CAUSAL_TABULAR_FEATURE_NAMES: tuple[str, ...] = (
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

ENTITY_GRAPH_FEATURE_NAMES: tuple[str, ...] = (
    "device_shared_accounts_24h",
    "device_txn_count_1h",
    "merchant_unique_accounts_1h",
    "merchant_amount_sum_1h_log",
)

CAUSAL_FEATURE_NAMES: tuple[str, ...] = CAUSAL_TABULAR_FEATURE_NAMES + ENTITY_GRAPH_FEATURE_NAMES

WIN_5M, WIN_1H, WIN_24H, WIN_30D = 300.0, 3600.0, 86400.0, 2_592_000.0


def _clean_optional_id(raw: object) -> str:
    """Normalize optional merchant/device IDs without turning None/NaN into literal strings."""
    if raw is None:
        return ""
    if isinstance(raw, float) and math.isnan(raw):
        return ""
    text = str(raw).strip()
    return "" if text.lower() in ("none", "nan") else text


class CausalOnlineFeatureBuilder:
    """Streaming O(1)-amortized causal tabular + Entity-Graph feature extractor with bounded LRU memory."""

    def __init__(
        self,
        default_avg_amount: float = 100_000.0,
        max_accounts: int = 100_000,
        max_seen_per_account: int = 2_048,
        include_graph: bool = True,
    ) -> None:
        self._default_avg = max(1.0, float(default_avg_amount))
        self._max_accounts = max(16, int(max_accounts))
        self._max_seen = max(16, int(max_seen_per_account))
        self._include_graph = bool(include_graph)
        self._lru: OrderedDict[str, None] = OrderedDict()
        self._q5: dict[str, deque[float]] = defaultdict(deque)
        self._q1: dict[str, deque[tuple[float, float, str]]] = defaultdict(deque)
        self._q24: dict[str, deque[float]] = defaultdict(deque)
        self._q30: dict[str, deque[tuple[float, float]]] = defaultdict(deque)
        self._sum_1h: dict[str, float] = defaultdict(float)
        self._sum_30d: dict[str, float] = defaultdict(float)
        self._merch_1h: dict[str, dict[str, int]] = defaultdict(dict)
        self._last_ts: dict[str, float] = {}
        self._seen_devs: dict[str, OrderedDict[str, None]] = defaultdict(OrderedDict)
        self._seen_merchs: dict[str, OrderedDict[str, None]] = defaultdict(OrderedDict)
        # Bounded Entity-Graph sliding windows (cross-account device & merchant links)
        self._dev_lru: OrderedDict[str, None] = OrderedDict()
        self._q24_dev: dict[str, deque[tuple[float, str]]] = defaultdict(deque)
        self._dev_acc_24h: dict[str, dict[str, int]] = defaultdict(dict)
        self._q1_dev: dict[str, deque[float]] = defaultdict(deque)
        self._merch_lru: OrderedDict[str, None] = OrderedDict()
        self._q1_merch: dict[str, deque[tuple[float, str, float]]] = defaultdict(deque)
        self._merch_acc_1h: dict[str, dict[str, int]] = defaultdict(dict)
        self._merch_sum_1h: dict[str, float] = defaultdict(float)

    @property
    def feature_names(self) -> tuple[str, ...]:
        """Return active ordered feature tuple (20 with entity graph, 16 tabular-only)."""
        return CAUSAL_FEATURE_NAMES if self._include_graph else CAUSAL_TABULAR_FEATURE_NAMES

    def _evict_lru(self, lru: OrderedDict[str, None], stores: tuple[dict, ...]) -> None:
        while len(lru) > self._max_accounts:
            victim, _ = lru.popitem(last=False)
            for store in stores:
                store.pop(victim, None)

    def _extract_graph_features(self, acc: str, ts: float, dev: str, merch: str) -> dict[str, float]:
        dev_shared_24h, dev_cnt_1h = 0.0, 0.0
        if dev:
            qd24, dac = self._q24_dev[dev], self._dev_acc_24h[dev]
            while qd24 and ts - qd24[0][0] > WIN_24H:
                _, old_acc = qd24.popleft()
                rem = dac.get(old_acc, 1) - 1
                if rem <= 0:
                    dac.pop(old_acc, None)
                else:
                    dac[old_acc] = rem
            dev_shared_24h = float(len(dac) - (1 if acc in dac else 0))

            qd1 = self._q1_dev[dev]
            while qd1 and ts - qd1[0] > WIN_1H:
                qd1.popleft()
            dev_cnt_1h = float(len(qd1))

        m_uniq_acc, m_amt_sum = 0.0, 0.0
        if merch:
            qm1, mac = self._q1_merch[merch], self._merch_acc_1h[merch]
            while qm1 and ts - qm1[0][0] > WIN_1H:
                _, old_acc, old_amt = qm1.popleft()
                self._merch_sum_1h[merch] = max(0.0, self._merch_sum_1h[merch] - old_amt)
                rem = mac.get(old_acc, 1) - 1
                if rem <= 0:
                    mac.pop(old_acc, None)
                else:
                    mac[old_acc] = rem
            m_uniq_acc = float(len(mac))
            m_amt_sum = max(0.0, self._merch_sum_1h[merch])

        return {
            "device_shared_accounts_24h": dev_shared_24h,
            "device_txn_count_1h": dev_cnt_1h,
            "merchant_unique_accounts_1h": m_uniq_acc,
            "merchant_amount_sum_1h_log": float(math.log1p(m_amt_sum)),
        }

    def _update_graph_state(self, acc: str, ts: float, amt: float, dev: str, merch: str) -> None:
        if dev:
            self._dev_lru[dev] = None
            self._dev_lru.move_to_end(dev)
            self._evict_lru(self._dev_lru, (self._q24_dev, self._dev_acc_24h, self._q1_dev))
            self._q24_dev[dev].append((ts, acc))
            self._dev_acc_24h[dev][acc] = self._dev_acc_24h[dev].get(acc, 0) + 1
            self._q1_dev[dev].append(ts)
        if merch:
            self._merch_lru[merch] = None
            self._merch_lru.move_to_end(merch)
            self._evict_lru(self._merch_lru, (self._q1_merch, self._merch_acc_1h, self._merch_sum_1h))
            self._q1_merch[merch].append((ts, acc, amt))
            self._merch_acc_1h[merch][acc] = self._merch_acc_1h[merch].get(acc, 0) + 1
            self._merch_sum_1h[merch] += amt

    def process(
        self,
        *,
        account_id: str,
        timestamp: float,
        amount: float,
        merchant_id: str = "",
        device_id: str = "",
    ) -> dict[str, float]:
        """Compute causal features using only history strictly prior to `timestamp`, then update state."""
        acc, ts, raw_amt = str(account_id), float(timestamp), float(amount)
        if not math.isfinite(ts):
            raise ValueError("timestamp must be a finite number")
        if not math.isfinite(raw_amt):
            raise ValueError("amount must be a finite number")
        if acc in self._last_ts and ts < self._last_ts[acc]:
            raise ValueError(f"Out-of-order timestamp for account {acc}: {ts} < {self._last_ts[acc]}")

        amt = max(0.0, raw_amt)
        merch, dev = _clean_optional_id(merchant_id), _clean_optional_id(device_id)

        self._lru[acc] = None
        self._lru.move_to_end(acc)
        self._evict_lru(
            self._lru,
            (
                self._q5, self._q1, self._q24, self._q30,
                self._sum_1h, self._sum_30d, self._merch_1h,
                self._last_ts, self._seen_devs, self._seen_merchs,
            ),
        )

        q5, q1, q24, q30, mc = self._q5[acc], self._q1[acc], self._q24[acc], self._q30[acc], self._merch_1h[acc]
        while q5 and ts - q5[0] > WIN_5M:
            q5.popleft()
        while q1 and ts - q1[0][0] > WIN_1H:
            _, old_amt, old_m = q1.popleft()
            self._sum_1h[acc] = max(0.0, self._sum_1h[acc] - old_amt)
            rem = mc.get(old_m, 1) - 1
            if rem <= 0:
                mc.pop(old_m, None)
            else:
                mc[old_m] = rem
        while q24 and ts - q24[0] > WIN_24H:
            q24.popleft()
        while q30 and ts - q30[0][0] > WIN_30D:
            _, old_amt = q30.popleft()
            self._sum_30d[acc] = max(0.0, self._sum_30d[acc] - old_amt)

        avg_30d = (max(0.0, self._sum_30d[acc]) / len(q30)) if q30 else self._default_avg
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
            "day_of_week": float((int(ts // 86400) + 3) % 7),  # 1970-01-01 was Thursday (3) -> Monday=0
            "new_device_flag": 1.0 if (not dev or dev not in self._seen_devs[acc]) else 0.0,
            "new_merchant_flag": 1.0 if (not merch or merch not in self._seen_merchs[acc]) else 0.0,
            "has_device_info": 1.0 if dev else 0.0,
        }
        if self._include_graph:
            features.update(self._extract_graph_features(acc, ts, dev, merch))

        q5.append(ts)
        q1.append((ts, amt, merch))
        q24.append(ts)
        q30.append((ts, amt))
        self._last_ts[acc] = ts
        self._sum_1h[acc] += amt
        self._sum_30d[acc] += amt
        if merch:
            mc[merch] = mc.get(merch, 0) + 1
            seen_m = self._seen_merchs[acc]
            seen_m[merch] = None
            seen_m.move_to_end(merch)
            if len(seen_m) > self._max_seen:
                seen_m.popitem(last=False)
        if dev:
            seen_d = self._seen_devs[acc]
            seen_d[dev] = None
            seen_d.move_to_end(dev)
            if len(seen_d) > self._max_seen:
                seen_d.popitem(last=False)
        if self._include_graph:
            self._update_graph_state(acc, ts, amt, dev, merch)
        return features

    def transform_batch(self, records: Sequence[dict[str, object]]) -> np.ndarray:
        """Transform a chronologically sorted sequence of transaction dicts into an (N, F) float32 matrix."""
        names = self.feature_names
        out = np.empty((len(records), len(names)), dtype=np.float32)
        for i, rec in enumerate(records):
            feats = self.process(
                account_id=str(rec["account_id"]),
                timestamp=float(rec["timestamp"]),  # type: ignore[arg-type]
                amount=float(rec["amount"]),  # type: ignore[arg-type]
                merchant_id=_clean_optional_id(rec.get("merchant_id")),
                device_id=_clean_optional_id(rec.get("device_id")),
            )
            out[i] = [feats[name] for name in names]
        return out
