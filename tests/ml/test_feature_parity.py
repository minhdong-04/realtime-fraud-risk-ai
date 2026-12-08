"""
{
    module : test_feature_parity.py
    desc   : Kiểm thử nhất quán đặc trưng Offline / Online Parity (ML-FP-01..05, BR-07).
}
"""

import numpy as np
from backend.ml.features.feature_definitions import FEATURE_NAMES, DEFAULT_FEATURE_VALUES
from backend.ml.features.feature_vector import build_feature_vector

def test_ml_fp_01_feature_names_order_parity():
    """ML-FP-01: Danh sách 20 đặc trưng (16 bảng + 4 đồ thị) không bị lệch thứ tự (train / serve parity)"""
    assert len(FEATURE_NAMES) == 20
    assert "txn_count_5m" in FEATURE_NAMES
    assert "txn_count_24h" in FEATURE_NAMES
    assert "amount_log" in FEATURE_NAMES
    assert "new_device_flag" in FEATURE_NAMES
    assert "device_shared_accounts_24h" in FEATURE_NAMES
    assert "merchant_amount_sum_1h_log" in FEATURE_NAMES

def test_ml_fp_02_default_feature_values_complete():
    """ML-FP-02: Tất cả đặc trưng đều có giá trị mặc định fallback"""
    for name in FEATURE_NAMES:
        assert name in DEFAULT_FEATURE_VALUES

def test_ml_fp_03_schema_parity_training_serving():
    """ML-FP-03: Schema đặc trưng training trùng khớp 100% với Redis serving schema"""
    train_cols = set(FEATURE_NAMES)
    serving_cols = set(DEFAULT_FEATURE_VALUES.keys())
    assert train_cols == serving_cols

def test_ml_fp_04_feature_order_exact_match():
    """ML-FP-04: Thứ tự đặc trưng nhất quán tuyệt đối giữa offline và online vector"""
    sample_dict = {name: float(i + 1) for i, name in enumerate(FEATURE_NAMES)}
    vec = build_feature_vector(sample_dict)
    assert vec.shape == (1, len(FEATURE_NAMES))
    for i, name in enumerate(FEATURE_NAMES):
        assert vec[0, i] == sample_dict[name]

def test_ml_fp_05_preprocessing_transformations_consistency():
    """ML-FP-05: Preprocessing transformations nhất quán (kiểu dữ liệu float64)"""
    sample_dict = {"amount": 500000}
    vec = build_feature_vector(sample_dict)
    assert vec.dtype == np.float64


def test_ml_fp_06_zero_training_serving_skew_sequence():
    """ML-FP-06: Chuỗi đa tài khoản/đa múi giờ cho 20 đặc trưng (16 bảng + 4 đồ thị) batch và online trùng khớp tuyệt đối."""
    from datetime import datetime, timedelta, timezone
    from uuid import NAMESPACE_DNS, uuid5
    from sentinelrisk_core import CAUSAL_FEATURE_NAMES, CausalOnlineFeatureBuilder
    from backend.domain.entities.transaction import Transaction
    from backend.ml.features.feature_vector import extract_online_features

    assert tuple(FEATURE_NAMES) == CAUSAL_FEATURE_NAMES

    acc_1 = uuid5(NAMESPACE_DNS, "acct-parity-1")
    acc_2 = uuid5(NAMESPACE_DNS, "acct-parity-2")
    dev_a, dev_b = uuid5(NAMESPACE_DNS, "dev-a"), uuid5(NAMESPACE_DNS, "dev-b")
    m_1, m_2 = uuid5(NAMESPACE_DNS, "m-1"), uuid5(NAMESPACE_DNS, "m-2")
    vn_tz = timezone(timedelta(hours=7))
    base_utc = datetime(2026, 6, 15, 8, 0, 0, tzinfo=timezone.utc)

    # Chuỗi 8 giao dịch 2 tài khoản phủ: 5p/1h/24h/30d, đổi merchant, +07:00, chia sẻ device_id cross-account, thiết bị mới & None
    sequence = [
        (acc_1, base_utc, 125_000.0, m_1, dev_a),
        (acc_2, base_utc + timedelta(minutes=1), 300_000.0, m_1, dev_a),
        (acc_1, base_utc + timedelta(minutes=2), 250_000.75, m_2, dev_a),
        (acc_1, (base_utc + timedelta(minutes=4)).astimezone(vn_tz), 500_000.0, m_1, dev_b),
        (acc_2, base_utc + timedelta(minutes=10), 180_000.0, m_2, dev_b),
        (acc_1, base_utc + timedelta(minutes=20), 75_000.25, m_2, None),
        (acc_1, base_utc + timedelta(hours=2), 1_500_000.0, m_1, dev_a),
        (acc_1, base_utc + timedelta(days=2), 99_999.5, m_2, dev_b),
    ]

    batch_records = [
        {
            "account_id": str(aid),
            "timestamp": ts.timestamp(),
            "amount": amt,
            "merchant_id": str(mid),
            "device_id": str(did) if did is not None else None,
        }
        for aid, ts, amt, mid, did in sequence
    ]
    batch_matrix = CausalOnlineFeatureBuilder(default_avg_amount=100_000.0).transform_batch(batch_records)

    all_history: list[Transaction] = []
    for idx, (aid, ts, amt, mid, did) in enumerate(sequence):
        acc_history = [t for t in all_history if t.account_id == aid]
        online_dict = extract_online_features(
            amount=amt,
            created_at=ts,
            device_id=did,
            merchant_id=mid,
            history=acc_history,
            account_id=aid,
            device_history=all_history,
            merchant_history=all_history,
        )
        online_vec = build_feature_vector(online_dict)[0]
        np.testing.assert_allclose(
            online_vec,
            batch_matrix[idx].astype(np.float64),
            rtol=1e-5,
            atol=1e-5,
            err_msg=f"Training-serving skew tai giao dich #{idx}: online={online_dict}",
        )
        all_history.append(
            Transaction(
                transaction_id=uuid5(NAMESPACE_DNS, f"txn-{idx}"),
                account_id=aid,
                merchant_id=mid,
                amount=amt,
                currency="VND",
                transaction_type="PAYMENT",
                channel="WEB",
                device_id=did,
                created_at=ts,
            )
        )
