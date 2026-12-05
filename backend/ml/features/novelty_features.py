"""
{
    module : novelty_features.py
    desc   : Tính toán các đặc trưng mới xuất hiện (novelty features) như thiết bị mới hoặc merchant mới.
}
"""

from uuid import NAMESPACE_DNS, UUID, uuid5
from backend.domain.entities.transaction import Transaction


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
) -> int:
    """Kiểm tra thiết bị hiện tại có phải thiết bị mới (chưa từng dùng trong lịch sử)."""
    target = _norm_id(device_id)
    if target is None or not history:
        return 1

    # { loop-1: duyệt lịch sử xem thiết bị đã từng được sử dụng chưa }
    seen = any(_norm_id(t.device_id) == target for t in history if t.device_id is not None)
    return 0 if seen else 1


def compute_new_merchant_flag(
    merchant_id: UUID | str | None,
    history: list[Transaction],
) -> int:
    """Kiểm tra merchant hiện tại có phải merchant mới đối với tài khoản."""
    target = _norm_id(merchant_id)
    if target is None or not history:
        return 1

    # { loop-2: duyệt lịch sử xem merchant đã từng thực hiện giao dịch chưa }
    seen = any(_norm_id(t.merchant_id) == target for t in history)
    return 0 if seen else 1
