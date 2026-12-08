"""
{
    module : feature_vector.py
    desc   : Trích xuất 20 đặc trưng online nhất quán (16 bảng + 4 đồ thị thực thể) và đóng gói mảng numpy cho ML inference.
}
"""

from datetime import datetime, timezone
import math
from typing import Any, Mapping
from uuid import UUID
import numpy as np

from backend.domain.entities.transaction import Transaction
from backend.ml.features.behavioural_features import compute_amount_ratio, compute_avg_amount_30d
from backend.ml.features.feature_definitions import FEATURE_NAMES
from backend.ml.features.graph_features import (
    compute_device_shared_accounts_24h,
    compute_device_txn_count_1h,
    compute_merchant_amount_sum_1h_log,
    compute_merchant_unique_accounts_1h,
)
from backend.ml.features.novelty_features import compute_new_device_flag, compute_new_merchant_flag
from backend.ml.features.velocity_features import (
    compute_amount_sum_1h,
    compute_time_since_last_txn,
    compute_txn_count_1h,
    compute_txn_count_24h,
    compute_txn_count_5m,
    compute_unique_merchants_1h,
)


def extract_online_features(
    amount: float,
    created_at: datetime | None,
    device_id: UUID | str | None,
    merchant_id: UUID | str | None,
    history: list[Transaction],
    account_id: UUID | str | None = None,
    device_history: list[Any] | None = None,
    merchant_history: list[Any] | None = None,
) -> dict[str, float]:
    """Trích xuất đầy đủ 20 đặc trưng nhân quả (16 bảng + 4 đồ thị thực thể) theo đúng schema FEATURE_NAMES."""
    ts = created_at or datetime.now(timezone.utc)
    ts = ts.replace(tzinfo=timezone.utc) if ts.tzinfo is None else ts.astimezone(timezone.utc)

    raw_amt = float(amount)
    safe_amt = max(0.0, raw_amt) if math.isfinite(raw_amt) else 0.0
    avg_30d = compute_avg_amount_30d(history, current_time=ts)
    cents = safe_amt - math.floor(safe_amt)
    dev_hist = device_history if device_history is not None else history
    merch_hist = merchant_history if merchant_history is not None else history

    return {
        "txn_count_5m": float(compute_txn_count_5m(history, ts)),
        "txn_count_1h": float(compute_txn_count_1h(history, ts)),
        "txn_count_24h": float(compute_txn_count_24h(history, ts)),
        "amount_sum_1h": float(compute_amount_sum_1h(history, ts)),
        "unique_merchants_1h": float(compute_unique_merchants_1h(history, ts)),
        "time_since_last_txn": float(compute_time_since_last_txn(history, ts)),
        "avg_amount_30d": float(avg_30d),
        "amount_ratio": float(compute_amount_ratio(safe_amt, avg_30d)),
        "amount_log": float(math.log1p(safe_amt)),
        "amount_cents": float(round(cents, 4)),
        "is_round_amount": 1.0 if abs(cents) < 1e-6 else 0.0,
        "hour_of_day": float(ts.hour),
        "day_of_week": float(ts.weekday()),
        "new_device_flag": float(compute_new_device_flag(device_id, history, current_time=ts)),
        "new_merchant_flag": float(compute_new_merchant_flag(merchant_id, history, current_time=ts)),
        "has_device_info": 1.0 if device_id else 0.0,
        "device_shared_accounts_24h": compute_device_shared_accounts_24h(account_id, device_id, dev_hist, ts),
        "device_txn_count_1h": compute_device_txn_count_1h(device_id, dev_hist, ts),
        "merchant_unique_accounts_1h": compute_merchant_unique_accounts_1h(merchant_id, merch_hist, ts),
        "merchant_amount_sum_1h_log": compute_merchant_amount_sum_1h_log(merchant_id, merch_hist, ts),
    }


def build_feature_vector(features: Mapping[str, float]) -> np.ndarray:
    """Chuyển đổi dictionary đặc trưng thành mảng numpy shape (1, len(FEATURE_NAMES)) đúng thứ tự."""
    # { loop-1: duyệt qua FEATURE_NAMES để giữ thứ tự chuẩn }
    values = [float(features.get(name, 0.0)) for name in FEATURE_NAMES]
    return np.array([values], dtype=np.float64)
