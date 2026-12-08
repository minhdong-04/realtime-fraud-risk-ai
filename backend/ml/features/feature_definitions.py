"""
{
    module : feature_definitions.py
    desc   : Định nghĩa danh sách 20 đặc trưng online nhân quả (16 bảng + 4 đồ thị thực thể) — Single Source of Truth.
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
    "device_shared_accounts_24h",
    "device_txn_count_1h",
    "merchant_unique_accounts_1h",
    "merchant_amount_sum_1h_log",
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
    "device_shared_accounts_24h": 0.0,
    "device_txn_count_1h": 0.0,
    "merchant_unique_accounts_1h": 0.0,
    "merchant_amount_sum_1h_log": 0.0,
}

FEATURE_LABELS = {
    "txn_count_5m": "Số giao dịch trong 5 phút qua",
    "txn_count_1h": "Số giao dịch trong 1 giờ qua",
    "txn_count_24h": "Số giao dịch trong 24 giờ qua",
    "amount_sum_1h": "Tổng tiền giao dịch trong 1 giờ qua",
    "unique_merchants_1h": "Số merchant khác nhau trong 1 giờ qua",
    "time_since_last_txn": "Thời gian từ giao dịch gần nhất (giây)",
    "avg_amount_30d": "Số tiền trung bình 30 ngày của tài khoản",
    "amount_ratio": "Số tiền so với trung bình 30 ngày",
    "amount_log": "Quy mô số tiền (thang log)",
    "amount_cents": "Phần lẻ của số tiền",
    "is_round_amount": "Giao dịch số tiền chẵn nguyên",
    "hour_of_day": "Giờ giao dịch trong ngày (0-23h)",
    "day_of_week": "Ngày giao dịch trong tuần (0-6)",
    "new_device_flag": "Thiết bị lần đầu giao dịch với tài khoản này",
    "new_merchant_flag": "Merchant lần đầu giao dịch với tài khoản này",
    "has_device_info": "Giao dịch có thông tin định danh thiết bị",
    "device_shared_accounts_24h": "Số tài khoản khác dùng chung thiết bị trong 24h",
    "device_txn_count_1h": "Tổng số giao dịch từ cùng thiết bị trong 1h",
    "merchant_unique_accounts_1h": "Số tài khoản độc lập đổ về cùng merchant trong 1h",
    "merchant_amount_sum_1h_log": "Tổng dòng tiền đổ vào cùng merchant trong 1h (log)",
}
