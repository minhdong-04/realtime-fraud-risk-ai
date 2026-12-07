"""
{
    module : behavioural_features.py
    desc   : Tính toán các đặc trưng hành vi (behavioural features) của tài khoản.
}
"""

from datetime import datetime, timedelta, timezone
from backend.domain.entities.transaction import Transaction


def _norm_ts(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def compute_avg_amount_30d(
    history: list[Transaction],
    default_avg: float = 100_000.0,
    current_time: datetime | None = None,
) -> float:
    """
    {
        func   : compute_avg_amount_30d
        desc   : Tính số tiền giao dịch trung bình trong cửa sổ 30 ngày trước thời điểm hiện tại
        input  : history (list[Transaction]) — lịch sử giao dịch của tài khoản
                 default_avg (float) — giá trị mặc định khi lịch sử trống
                 current_time (datetime | None) — mốc thời gian hiện tại để chống look-ahead
        output : (float) — số tiền trung bình
        loop   : 1 loop — cộng tổng số tiền các giao dịch hợp lệ
    }
    """
    if current_time is not None:
        ref = _norm_ts(current_time)
        start = ref - timedelta(days=30)
        window = [t for t in history if start <= _norm_ts(t.created_at) < ref]
    else:
        window = history

    if not window:
        return default_avg

    # { loop-1: tính tổng số tiền giao dịch trong cửa sổ 30 ngày }
    total_amount = sum(t.amount for t in window)
    return float(total_amount / len(window))

def compute_amount_ratio(
    current_amount: float,
    avg_amount: float,
    epsilon: float = 1.0,
) -> float:
    """
    {
        func   : compute_amount_ratio
        desc   : Tính tỷ lệ số tiền giao dịch hiện tại so với trung bình lịch sử (chống chia cho 0)
        input  : current_amount (float) — số tiền giao dịch hiện tại
                 avg_amount (float) — số tiền trung bình lịch sử
                 epsilon (float) — số cộng an toàn cho mẫu số khi avg_amount = 0
        output : (float) — tỷ lệ số tiền
        loop   : 0 loops
    }
    """
    safe_denom = avg_amount if avg_amount > 0 else epsilon
    return float(current_amount / safe_denom)
