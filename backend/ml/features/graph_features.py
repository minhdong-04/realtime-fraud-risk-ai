"""
{
    module : graph_features.py
    desc   : Trích xuất 4 đặc trưng đồ thị thực thể nhân quả (Causal Entity-Graph: device-sharing & merchant burst).
}
"""

from datetime import datetime, timedelta, timezone
import math
from typing import Any
from uuid import UUID


def _norm_ts(dt: datetime | None) -> datetime:
    if dt is None:
        return datetime.now(timezone.utc)
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _clean_id(val: UUID | str | None) -> str:
    if val is None:
        return ""
    text = str(val).strip()
    return "" if text.lower() in ("none", "nan") else text


def compute_device_shared_accounts_24h(
    account_id: UUID | str | None,
    device_id: UUID | str | None,
    device_history: list[Any],
    current_ts: datetime,
) -> float:
    """Đếm số tài khoản KHÁC đã dùng chung device_id trong cửa sổ 24h trước current_ts."""
    dev = _clean_id(device_id)
    if not dev or not device_history:
        return 0.0
    acc = _clean_id(account_id)
    ref = _norm_ts(current_ts)
    cutoff = ref - timedelta(hours=24)
    others = {
        _clean_id(getattr(t, "account_id", None))
        for t in device_history
        if _clean_id(getattr(t, "device_id", None)) == dev
        and cutoff <= _norm_ts(getattr(t, "created_at", None)) < ref
        and _clean_id(getattr(t, "account_id", None)) not in ("", acc)
    }
    return float(len(others))


def compute_device_txn_count_1h(
    device_id: UUID | str | None,
    device_history: list[Any],
    current_ts: datetime,
) -> float:
    """Đếm tổng số giao dịch qua cùng device_id (mọi tài khoản) trong 1h trước current_ts."""
    dev = _clean_id(device_id)
    if not dev or not device_history:
        return 0.0
    ref = _norm_ts(current_ts)
    cutoff = ref - timedelta(hours=1)
    return float(
        sum(
            1
            for t in device_history
            if _clean_id(getattr(t, "device_id", None)) == dev
            and cutoff <= _norm_ts(getattr(t, "created_at", None)) < ref
        )
    )


def compute_merchant_unique_accounts_1h(
    merchant_id: UUID | str | None,
    merchant_history: list[Any],
    current_ts: datetime,
) -> float:
    """Đếm số tài khoản độc lập giao dịch tại cùng merchant_id trong 1h trước current_ts."""
    merch = _clean_id(merchant_id)
    if not merch or not merchant_history:
        return 0.0
    ref = _norm_ts(current_ts)
    cutoff = ref - timedelta(hours=1)
    accounts = {
        _clean_id(getattr(t, "account_id", None))
        for t in merchant_history
        if _clean_id(getattr(t, "merchant_id", None)) == merch
        and cutoff <= _norm_ts(getattr(t, "created_at", None)) < ref
        and _clean_id(getattr(t, "account_id", None)) != ""
    }
    return float(len(accounts))


def compute_merchant_amount_sum_1h_log(
    merchant_id: UUID | str | None,
    merchant_history: list[Any],
    current_ts: datetime,
) -> float:
    """Tính log1p(tổng tiền đổ vào cùng merchant_id) trong 1h trước current_ts."""
    merch = _clean_id(merchant_id)
    if not merch or not merchant_history:
        return 0.0
    ref = _norm_ts(current_ts)
    cutoff = ref - timedelta(hours=1)
    total = sum(
        max(0.0, float(getattr(t, "amount", 0.0)))
        for t in merchant_history
        if _clean_id(getattr(t, "merchant_id", None)) == merch
        and cutoff <= _norm_ts(getattr(t, "created_at", None)) < ref
    )
    return float(math.log1p(max(0.0, total)))
