"""
{
    module : feature_definitions.py
    desc   : Định nghĩa danh sách 16 đặc trưng online nhân quả — Single Source of Truth cho offline training và online serving.
}
"""

FEATURE_NAMES = [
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
]

DEFAULT_FEATURE_VALUES = {
    "txn_count_5m": 0.0,
    "txn_count_1h": 0.0,
    "txn_count_24h": 0.0,
    "amount_sum_1h": 0.0,
    "unique_merchants_1h": 0.0,
    "time_since_last_txn": -1.0,
    "avg_amount_30d": 100_000.0,
    "amount_ratio": 1.0,
    "amount_log": 0.0,
    "amount_cents": 0.0,
    "is_round_amount": 1.0,
    "hour_of_day": 12.0,
    "day_of_week": 0.0,
    "new_device_flag": 0.0,
    "new_merchant_flag": 0.0,
    "has_device_info": 0.0,
}

FEATURE_LABELS = {
    "txn_count_5m": "Số giao dịch trong 5 phút qua",
    "txn_count_1h": "Số giao dịch trong 1 giờ qua",
    "txn_count_24h": "Số giao dịch trong 24 giờ qua",
    "amount_sum_1h": "Tổng số tiền giao dịch trong 1 giờ",
    "unique_merchants_1h": "Số merchant khác nhau trong 1 giờ",
    "time_since_last_txn": "Thời gian kể từ giao dịch gần nhất (giây)",
    "avg_amount_30d": "Số tiền trung bình 30 ngày của tài khoản",
    "amount_ratio": "Tỷ lệ số tiền hiện tại so với TB 30 ngày",
    "amount_log": "Log quy mô số tiền giao dịch (log1p)",
    "amount_cents": "Phần lẻ thập phân của số tiền",
    "is_round_amount": "Cờ số tiền chẵn nguyên",
    "hour_of_day": "Giờ thực hiện giao dịch trong ngày (0-23h)",
    "day_of_week": "Ngày trong tuần (0-6)",
    "new_device_flag": "Cờ thiết bị mới chưa từng ghi nhận",
    "new_merchant_flag": "Cờ merchant mới đối với tài khoản",
    "has_device_info": "Cờ có thông tin định danh thiết bị",
}
