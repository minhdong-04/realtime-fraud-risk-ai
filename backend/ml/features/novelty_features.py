"""
{
    module : novelty_features.py
    desc   : Tính toán các đặc trưng mới xuất hiện (novelty features) như thiết bị mới hoặc merchant mới.
}
"""

from datetime import datetime, timezone
from uuid import NAMESPACE_DNS, UUID, uuid5
from backend.domain.entities.transaction import Transaction


def _norm_ts(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _prior_history(history: list[Transaction], current_time: datetime | None) -> list[Transaction]:
    if current_time is None:
        return history
    ref = _norm_ts(current_time)
    return [t for t in history if _norm_ts(t.created_at) < ref]


def _norm_id(val: UUID | str | None) -> UUID | None:
    """Chuẩn hóa UUID hoặc chuỗi ID (kể cả ID dạng PaySim) về cùng giá trị UUID để so sánh khớp."""
    if val is None:
        return None
    if isinstance(val, UUID):
        return val
    try:
        return UUID(val)
    except (ValueError, AttributeError):
        return uuid5(NAMESPACE_DNS, str(val))


def compute_new_device_flag(
    device_id: UUID | str | None,
    history: list[Transaction],
    current_time: datetime | None = None,
) -> int:
    """Kiểm tra thiết bị hiện tại có phải thiết bị mới (chưa từng dùng trong lịch sử trước đó)."""
    target = _norm_id(device_id)
    prior = _prior_history(history, current_time)
    if target is None or not prior:
        return 1

    # { loop-1: duyệt lịch sử trước thời điểm hiện tại xem thiết bị đã từng được sử dụng chưa }
    seen = any(_norm_id(t.device_id) == target for t in prior if t.device_id is not None)
    return 0 if seen else 1


def compute_new_merchant_flag(
    merchant_id: UUID | str | None,
    history: list[Transaction],
    current_time: datetime | None = None,
) -> int:
    """Kiểm tra merchant hiện tại có phải merchant mới đối với tài khoản."""
    target = _norm_id(merchant_id)
    prior = _prior_history(history, current_time)
    if target is None or not prior:
        return 1

    # { loop-2: duyệt lịch sử trước thời điểm hiện tại xem merchant đã từng giao dịch chưa }
    seen = any(_norm_id(t.merchant_id) == target for t in prior)
    return 0 if seen else 1
