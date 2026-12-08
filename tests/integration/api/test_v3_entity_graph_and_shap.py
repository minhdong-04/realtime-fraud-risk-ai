"""Kiểm thử hồi quy v3.0: Entity-Graph API (/entity-graph), đặc trưng cross-account và Conditional SHAP."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.apps.api.main import app
from backend.core.settings import settings
from backend.infrastructure.cache.redis_adapter import get_shared_redis_adapter
from backend.infrastructure.db.models.orm_models import FraudCaseORM, ModelPredictionORM, TransactionORM
from backend.infrastructure.db.session import SessionLocal, init_db

client = TestClient(app)


def _login(email: str = "analyst@fraud-platform.com") -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": "test-password-123"})
    assert res.status_code == 200
    return res.json()["access_token"]


def test_entity_graph_endpoint_detects_shared_device_fraud_ring() -> None:
    """GET /api/v1/fraud-cases/{id}/entity-graph phát hiện vòng chia sẻ thiết bị liên tài khoản và bảo vệ JWT."""
    init_db()
    db = SessionLocal()
    now = datetime.now(timezone.utc)
    shared_dev = f"DEV-RING-{uuid4().hex[:8]}"
    merch_id = f"MERCH-RING-{uuid4().hex[:6]}"
    acc_peer, acc_focal = f"ACC-PEER-{uuid4().hex[:6]}", f"ACC-FOCAL-{uuid4().hex[:6]}"
    peer_txn = TransactionORM(
        id=str(uuid4()), transaction_id=f"T-PEER-{uuid4().hex[:8]}",
        account_id=acc_peer, merchant_id=merch_id, device_id=shared_dev,
        amount=900_000.0, currency="VND", transaction_type="TRANSFER", channel="MOBILE", status="SCORED",
        created_at=now - timedelta(minutes=15),
    )
    focal_txn = TransactionORM(
        id=str(uuid4()), transaction_id=f"T-FOCAL-{uuid4().hex[:8]}",
        account_id=acc_focal, merchant_id=merch_id, device_id=shared_dev,
        amount=4_500_000.0, currency="VND", transaction_type="TRANSFER", channel="MOBILE", status="SCORED",
        created_at=now,
    )
    case = FraudCaseORM(
        id=str(uuid4()), transaction_id=focal_txn.id, risk_level="HIGH", risk_score=89, status="OPEN",
    )
    try:
        db.add_all([peer_txn, focal_txn])
        db.flush()
        db.add(case)
        db.commit()

        assert client.get(f"/api/v1/fraud-cases/{case.id}/entity-graph").status_code == 401
        headers = {"Authorization": f"Bearer {_login()}"}
        assert client.get("/api/v1/fraud-cases/nonexistent-case/entity-graph", headers=headers).status_code == 404

        res = client.get(f"/api/v1/fraud-cases/{case.id}/entity-graph", headers=headers)
        assert res.status_code == 200
        body = res.json()
        assert body["summary"]["shared_device_accounts_24h"] == 1
        assert body["summary"]["device_txn_count_1h"] == 1
        assert body["summary"]["merchant_unique_accounts_1h"] == 1
        assert body["summary"]["connected_peer_accounts"] == 1
        assert body["summary"]["ring_risk_flag"] is True
        node_types = {n["type"] for n in body["nodes"]}
        assert {"ACCOUNT", "DEVICE", "MERCHANT", "PEER_ACCOUNT"}.issubset(node_types)
    finally:
        db.rollback()
        db.query(FraudCaseORM).filter_by(id=case.id).delete()
        db.query(TransactionORM).filter(TransactionORM.id.in_([peer_txn.id, focal_txn.id])).delete(synchronize_session=False)
        db.commit()
        db.close()


def test_conditional_shap_skips_low_hot_path_and_computes_on_demand() -> None:
    """LOW-risk bỏ qua SHAP trên hot-path (trả rỗng), nhưng GET /transactions/{id} tự tính SHAP on-demand + đặc trưng graph."""
    init_db()
    db = SessionLocal()
    now = datetime.now(timezone.utc)
    shared_dev = f"DEV-CSHAP-{uuid4().hex[:8]}"
    merch_id = f"MERCH-CSHAP-{uuid4().hex[:6]}"
    acc_prev, acc_curr = f"ACC-P-{uuid4().hex[:6]}", f"ACC-C-{uuid4().hex[:6]}"
    prev_txn = TransactionORM(
        id=str(uuid4()), transaction_id=f"T-PREV-{uuid4().hex[:8]}",
        account_id=acc_prev, merchant_id=merch_id, device_id=shared_dev,
        amount=120_000.0, currency="VND", transaction_type="PURCHASE", channel="WEB", status="SCORED",
        created_at=now - timedelta(minutes=10),
    )
    low_txn_id = f"T-LOW-{uuid4().hex[:8]}"
    try:
        db.add(prev_txn)
        db.commit()

        res = client.post(
            "/internal/v1/score",
            json={
                "transaction_id": low_txn_id,
                "account_id": acc_curr,
                "merchant_id": merch_id,
                "device_id": shared_dev,
                "amount": 95_000.0,
            },
            headers={"X-Internal-API-Key": settings.internal_api_key},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["risk_level"] == "LOW"
        assert body["shap_mode"] == "skipped_low_risk"
        assert body["shap_values"] == []

        cached = get_shared_redis_adapter().get_features(acc_curr, ["device_shared_accounts_24h", "device_txn_count_1h"])
        assert float(cached["device_shared_accounts_24h"]) >= 1.0
        assert float(cached["device_txn_count_1h"]) >= 1.0

        headers = {"Authorization": f"Bearer {_login()}"}
        detail = client.get(f"/api/v1/transactions/{low_txn_id}", headers=headers)
        assert detail.status_code == 200
        assert len(detail.json()["shap_values"]) == 10
    finally:
        db.query(FraudCaseORM).filter_by(transaction_id=low_txn_id).delete()
        db.query(ModelPredictionORM).filter_by(transaction_id=low_txn_id).delete()
        db.query(TransactionORM).filter(TransactionORM.transaction_id.in_([prev_txn.transaction_id, low_txn_id])).delete(synchronize_session=False)
        db.commit()
        db.close()
