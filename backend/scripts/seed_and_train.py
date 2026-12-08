"""
{
    script : seed_and_train.py
    desc   : Khởi tạo dữ liệu demo thực tế (~1.200 giao dịch trong 14 ngày, vòng gian lận Entity-Graph, Shadow & nhãn Active Learning).
    run    : python backend/scripts/seed_and_train.py
}
"""

from datetime import datetime, timedelta, timezone
import json
import math
import os
from pathlib import Path
import random
import sys
from uuid import uuid4

import pandas as pd

root_dir = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(root_dir))

from backend.core.security import hash_password  # noqa: E402
from backend.infrastructure.db.models.orm_models import (  # noqa: E402
    AnalystReviewORM,
    FraudCaseORM,
    FraudLabelORM,
    ModelPredictionORM,
    ModelVersionORM,
    TransactionORM,
    UserORM,
)
from backend.infrastructure.db.session import SessionLocal, init_db  # noqa: E402
from backend.ml.inference.shap_explainer import generate_shap_explanation  # noqa: E402
from backend.services.rule_engine_service import RuleEngineService  # noqa: E402


def _upsert_model_versions(db, meta: dict) -> None:
    """Đồng bộ chỉ số Champion v1.0.0 & Shadow v1.1.0-candidate từ metadata.json."""
    versions_meta = meta.get("versions", {})
    specs = [
        ("v1.0.0", versions_meta.get("v1.0.0", meta), "PRODUCTION", False),
        ("v1.1.0-candidate", versions_meta.get("v1.1.0-candidate", {}), "CANDIDATE", True),
    ]
    for ver, m, status, is_shadow in specs:
        row = db.query(ModelVersionORM).filter_by(version=ver).first()
        fields = dict(
            name="xgboost_hybrid",
            pr_auc=float(m.get("pr_auc", 0.1537)),
            recall=float(m.get("recall", 0.9348)),
            precision=float(m.get("precision", 0.0466)),
            f1_score=float(m.get("f1_score", 0.0888)),
            brier_score=float(m.get("brier_score", 0.0312)),
            expected_cost=float(m.get("expected_cost", 104298.0)),
            status=status,
            is_shadow=is_shadow,
        )
        if row:
            for k, v in fields.items():
                setattr(row, k, v)
        else:
            db.add(ModelVersionORM(version=ver, **fields))
    db.commit()


def _load_paysim_amounts(n_rows: int) -> list[tuple[float, bool]]:
    """Đọc số tiền & loại giao dịch từ PaySim (làm tròn VND chẵn) hoặc fallback xác định."""
    for rel in ("data/features/paysim/streaming_sample.parquet", "data/processed/paysim/train.parquet"):
        p = root_dir / rel
        if p.exists():
            df = pd.read_parquet(p, columns=["amount", "is_transfer"]).head(n_rows)
            return [(float(max(50_000, round(float(r.amount)))), bool(r.is_transfer)) for r in df.itertuples()]
    rng = random.Random(42)
    return [(float(rng.randint(150, 28_000) * 1_000), bool(i % 2 == 0)) for i in range(n_rows)]


def _seed_fraud_ring(db, now: datetime) -> str:
    """Tạo cụm vòng gian lận 3 tài khoản dùng chung thiết bị để hiển thị đồ thị Entity-Graph và SHAP."""
    shared_dev, merch_id = "DEV-RING-IPHONE-9942", "MERCH-CRYPTO-EX-01"
    for idx, (acc, amt, mins) in enumerate([
        ("ACC-PEER-88102", 14_500_000.0, 42),
        ("ACC-PEER-88109", 22_800_000.0, 24),
        ("ACC-PEER-88115", 19_200_000.0, 9),
    ]):
        txn_id = f"PAYSIM-RING-P{idx + 1}"
        if db.query(TransactionORM).filter_by(transaction_id=txn_id).first():
            continue
        t_pk = str(uuid4())
        ts = now - timedelta(minutes=mins)
        db.add(TransactionORM(
            id=t_pk, transaction_id=txn_id, account_id=acc, merchant_id=merch_id, device_id=shared_dev,
            amount=amt, currency="VND", transaction_type="TRANSFER", channel="MOBILE", status="SCORED",
            created_at=ts, scored_at=ts + timedelta(milliseconds=28),
        ))
        db.flush()
        proba = 0.89 if idx == 0 else 0.56
        lvl = "HIGH" if idx == 0 else "MEDIUM"
        db.add(ModelPredictionORM(
            transaction_id=t_pk, model_name="xgboost_hybrid", model_version="v1.0.0",
            fraud_probability=proba, anomaly_score=0.72, risk_score=int(proba * 100), risk_level=lvl,
            threshold_used=0.01, shap_values=None, is_shadow=False, created_at=ts,
        ))
        if idx == 0:
            db.add(FraudCaseORM(id=str(uuid4()), transaction_id=t_pk, risk_level="HIGH", risk_score=89, status="OPEN", created_at=ts))

    focal_tid = "PAYSIM-RING-01"
    existing = db.query(TransactionORM).filter_by(transaction_id=focal_tid).first()
    if existing:
        case = db.query(FraudCaseORM).filter_by(transaction_id=existing.id).first()
        return case.id if case else ""

    focal_pk = str(uuid4())
    db.add(TransactionORM(
        id=focal_pk, transaction_id=focal_tid, account_id="ACC-TARGET-9041", merchant_id=merch_id,
        device_id=shared_dev, amount=48_500_000.0, currency="VND", transaction_type="TRANSFER",
        channel="MOBILE", status="SCORED", created_at=now - timedelta(minutes=2),
        scored_at=now - timedelta(minutes=2) + timedelta(milliseconds=31),
    ))
    db.flush()
    ring_feats = {
        "txn_count_5m": 5.0, "txn_count_1h": 11.0, "txn_count_24h": 16.0, "amount_sum_1h": 85_500_000.0,
        "unique_merchants_1h": 3.0, "time_since_last_txn": 42.0, "avg_amount_30d": 2_400_000.0,
        "amount_ratio": 20.21, "amount_log": round(math.log1p(48_500_000.0), 4), "amount_cents": 0.0,
        "is_round_amount": 1.0, "hour_of_day": float(now.hour), "day_of_week": float(now.weekday()),
        "new_device_flag": 1.0, "new_merchant_flag": 1.0, "has_device_info": 1.0,
        "device_shared_accounts_24h": 3.0, "device_txn_count_1h": 3.0,
        "merchant_unique_accounts_1h": 3.0, "merchant_amount_sum_1h_log": round(math.log1p(56_500_000.0), 4),
    }
    shap_vals = generate_shap_explanation(ring_feats, 0.94)
    db.add(ModelPredictionORM(
        transaction_id=focal_pk, model_name="xgboost_hybrid", model_version="v1.0.0",
        fraud_probability=0.94, anomaly_score=0.88, risk_score=94, risk_level="HIGH",
        threshold_used=0.01, shap_values=shap_vals, is_shadow=False, created_at=now - timedelta(minutes=2),
    ))
    case_id = str(uuid4())
    db.add(FraudCaseORM(
        id=case_id, transaction_id=focal_pk, risk_level="HIGH", risk_score=94,
        status="OPEN", created_at=now - timedelta(minutes=2),
    ))
    db.commit()
    return case_id


def seed_database(n_transactions: int = 1200) -> str:
    """Khởi tạo 3 tài khoản RBAC, 2 phiên bản model và 1.200 giao dịch trải đều 14 ngày (PSI >= 1.000 mẫu)."""
    demo_password = os.environ.get("DEMO_PASSWORD")
    if not demo_password:
        sys.exit("[ERROR] Dat bien moi truong DEMO_PASSWORD (mat khau 3 tai khoan demo) truoc khi seed.")
    pw_hash = hash_password(demo_password)

    init_db()
    db = SessionLocal()
    try:
        analyst = UserORM(id="11111111-1111-1111-1111-111111111111", email="analyst@fraud-platform.com", hashed_password=pw_hash, role="ANALYST")
        manager = UserORM(id="22222222-2222-2222-2222-222222222222", email="manager@fraud-platform.com", hashed_password=pw_hash, role="MANAGER")
        ml_eng = UserORM(id="33333333-3333-3333-3333-333333333333", email="mlengineer@fraud-platform.com", hashed_password=pw_hash, role="ML_ENGINEER")
        for u in (analyst, manager, ml_eng):
            db.merge(u)
        db.commit()

        RuleEngineService(db).list_rules(seed_if_empty=True)
        meta_path = root_dir / "backend" / "ml" / "artifacts" / "metadata.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        _upsert_model_versions(db, meta)

        rng = random.Random(2026)
        now = datetime.now(timezone.utc)
        amounts_pool = _load_paysim_amounts(n_transactions)
        channels = ("MOBILE", "WEB", "POS", "ATM")
        existing_ids = {r[0] for r in db.query(TransactionORM.transaction_id).all()}
        txns_batch: list[TransactionORM] = []
        preds_batch: list[ModelPredictionORM] = []
        cases_batch: list[FraudCaseORM] = []
        reviews_batch: list[AnalystReviewORM] = []
        labels_batch: list[FraudLabelORM] = []

        # { loop-1: sinh giao dịch phân bố tự nhiên trên 14 ngày (78% LOW, 14% MEDIUM, 8% HIGH) }
        for i in range(n_transactions):
            txn_id = f"PAYSIM-{10000 + i}"
            if txn_id in existing_ids:
                continue
            day_offset = int((i / n_transactions) * 14)
            ts = (now - timedelta(days=13 - day_offset, minutes=rng.randint(10, 1410))).replace(second=rng.randint(0, 59), microsecond=0)
            if ts > now:
                ts = now - timedelta(minutes=rng.randint(5, 90))
            base_amt, is_transfer = amounts_pool[i % len(amounts_pool)]
            amount = float(max(50_000, round(base_amt / 1000.0) * 1000))

            r_draw = rng.random()
            # Tạo độ lệch nhẹ tự nhiên giữa nửa đầu & nửa cuối 14 ngày để PSI thực tế (~0.02-0.06)
            drift_bump = 0.015 if i >= n_transactions // 2 else 0.0
            if r_draw < 0.075:
                risk_level, risk_score = "HIGH", rng.randint(74, 96)
                proba = round(min(0.98, risk_score / 100.0), 4)
            elif r_draw < 0.215:
                risk_level, risk_score = "MEDIUM", rng.randint(36, 67)
                proba = round(min(0.69, risk_score / 100.0 + drift_bump), 4)
            else:
                risk_level, risk_score = "LOW", rng.randint(4, 27)
                proba = round(min(0.29, risk_score / 100.0 + drift_bump), 4)

            txn_pk = str(uuid4())
            acc_id = f"ACC-VN-{rng.randint(1001, 1480)}"
            merch_id = f"MERCH-{rng.randint(101, 185)}"
            dev_id = f"DEV-{rng.randint(1000, 1999)}" if risk_level != "HIGH" else f"DEV-NEW-{i}"
            txns_batch.append(TransactionORM(
                id=txn_pk, transaction_id=txn_id, account_id=acc_id, merchant_id=merch_id, device_id=dev_id,
                amount=amount, currency="VND", transaction_type="TRANSFER" if is_transfer else "CASH_OUT",
                channel=channels[i % len(channels)], status="SCORED", created_at=ts,
                scored_at=ts + timedelta(milliseconds=rng.randint(18, 48)),
            ))

            shap_vals = None
            if risk_level == "HIGH":
                feats = {
                    "txn_count_5m": float(rng.randint(3, 7)), "txn_count_1h": float(rng.randint(6, 13)),
                    "txn_count_24h": float(rng.randint(10, 22)), "amount_sum_1h": amount * 1.5,
                    "unique_merchants_1h": float(rng.randint(2, 4)), "time_since_last_txn": float(rng.randint(25, 180)),
                    "avg_amount_30d": 2_800_000.0, "amount_ratio": round(amount / 2_800_000.0, 2),
                    "amount_log": round(math.log1p(amount), 4), "amount_cents": 0.0, "is_round_amount": 1.0,
                    "hour_of_day": float(ts.hour), "day_of_week": float(ts.weekday()),
                    "new_device_flag": 1.0, "new_merchant_flag": 1.0 if is_transfer else 0.0, "has_device_info": 1.0,
                    "device_shared_accounts_24h": float(1 if i % 4 == 0 else 0), "device_txn_count_1h": float(rng.randint(1, 3)),
                    "merchant_unique_accounts_1h": float(rng.randint(1, 5)), "merchant_amount_sum_1h_log": round(math.log1p(amount * 1.8), 4),
                }
                shap_vals = generate_shap_explanation(feats, proba)

            preds_batch.append(ModelPredictionORM(
                transaction_id=txn_pk, model_name="xgboost_hybrid", model_version="v1.0.0",
                fraud_probability=proba, anomaly_score=round(min(0.95, proba * 0.85), 4),
                risk_score=risk_score, risk_level=risk_level, threshold_used=0.01,
                shap_values=shap_vals, is_shadow=False, created_at=ts,
            ))

            if i >= n_transactions - 250:
                s_score = max(1, min(99, risk_score + rng.randint(-6, 6)))
                s_lvl = "HIGH" if s_score >= 70 else ("MEDIUM" if s_score >= 30 else "LOW")
                preds_batch.append(ModelPredictionORM(
                    transaction_id=txn_pk, model_name="xgboost_hybrid", model_version="v1.1.0-candidate",
                    fraud_probability=round(s_score / 100.0, 4), anomaly_score=round(min(0.95, (s_score / 100.0) * 0.85), 4),
                    risk_score=s_score, risk_level=s_lvl, threshold_used=0.01,
                    shap_values=None, is_shadow=True, created_at=ts,
                ))

            if risk_level == "HIGH":
                case_id = str(uuid4())
                status = "CLOSED" if day_offset < 11 else ("UNDER_REVIEW" if i % 3 == 0 else "OPEN")
                closed_at = ts + timedelta(minutes=rng.randint(4, 22)) if status == "CLOSED" else None
                cases_batch.append(FraudCaseORM(
                    id=case_id, transaction_id=txn_pk, risk_level="HIGH", risk_score=risk_score,
                    status=status, assigned_to=analyst.id if status != "OPEN" else None,
                    created_at=ts, closed_at=closed_at,
                ))
                if status == "CLOSED":
                    is_conf = rng.random() < 0.34
                    decision = "CONFIRMED_FRAUD" if is_conf else "LEGITIMATE"
                    reviews_batch.append(AnalystReviewORM(
                        case_id=case_id, analyst_id=analyst.id, decision=decision,
                        reason="Xác minh chủ tài khoản và đối chiếu nhật ký thiết bị." if is_conf else "Chủ thẻ xác nhận giao dịch hợp lệ qua cuộc gọi đối chiếu.",
                        created_at=closed_at or ts,
                    ))
                    labels_batch.append(FraudLabelORM(
                        transaction_id=txn_pk, label=1 if is_conf else 0, source="ANALYST", created_at=closed_at or ts,
                    ))

        # Tuân thủ nghiêm thứ tự khóa ngoại (PostgreSQL & SQLite PRAGMA foreign_keys=ON)
        db.add_all(txns_batch)
        db.flush()
        db.add_all(preds_batch)
        db.add_all(cases_batch)
        db.flush()
        db.add_all(reviews_batch)
        db.add_all(labels_batch)
        db.commit()
        ring_case_id = _seed_fraud_ring(db, now)
        print(f"[SUCCESS] Da nap {n_transactions} giao dich 14 ngay + cum Entity-Graph ({ring_case_id}).")
        return ring_case_id
    except Exception as exc:
        db.rollback()
        print(f"[ERROR] Loi khoi tao du lieu demo: {exc}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed_database(n_transactions=int(os.getenv("SEED_DEMO_COUNT", "1200")))
