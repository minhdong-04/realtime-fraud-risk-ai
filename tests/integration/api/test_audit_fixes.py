"""
{
    module : test_audit_fixes.py
    desc   : Kiểm thử hồi quy toàn diện cho sửa lỗi ML 8-feature, lịch sử giao dịch, Analytics, Drift, Outbox, WebSocket và RBAC.
}
"""

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest
from starlette.websockets import WebSocketDisconnect

from backend.apps.api.main import app
from backend.apps.worker.outbox_publisher import OutboxPublisher
from backend.core.settings import settings
from backend.domain.entities.transaction import Transaction, TransactionChannel, TransactionType
from backend.infrastructure.cache.rate_limiter import RateLimiter
from backend.infrastructure.db.models.orm_models import (
    AnalystReviewORM, AuditLogORM, FraudCaseORM, FraudLabelORM,
    ModelPredictionORM, ModelVersionORM, OutboxEventORM, TransactionORM,
)
from backend.infrastructure.db.repositories.postgres_outbox_repository import PostgresOutboxRepository
from backend.infrastructure.db.session import SessionLocal, init_db
from backend.ml.inference.model_loader import (
    get_active_model_version, load_isolation_forest_model,
    load_xgboost_model, set_active_model_version,
)
from backend.ml.inference.risk_engine import RiskEngine
from backend.ml.models.xgboost_model import XGBoostStrategy
from backend.services.analytics_service import AnalyticsService
from backend.services.report_service import ReportService
from backend.services.scoring_service import ScoringService

client = TestClient(app)


def _login(email: str) -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": "test-password-123"})
    assert res.status_code == 200
    return res.json()["access_token"]


def test_real_8_feature_artifacts_and_metadata():
    """ML artifacts thực tế có đúng 20 đặc trưng online (16 bảng + 4 đồ thị) và metadata khớp."""
    xgb, iso = load_xgboost_model(), load_isolation_forest_model()
    assert xgb is not None and getattr(xgb, "n_features_in_", None) == 20
    assert iso is not None and getattr(iso, "n_features_in_", None) == 20
    meta = json.loads(Path("backend/ml/artifacts/metadata.json").read_text(encoding="utf-8"))
    assert meta["features_count"] == 20 and len(meta["feature_names"]) == 20


def test_internal_score_returns_structured_dict_and_uses_history():
    """POST /internal/v1/score trả JSON dict chuẩn và nạp lịch sử giao dịch thật của tài khoản."""
    init_db()
    db = SessionLocal()
    acc_id, new_txn_id = f"ACC-HIST-{uuid4().hex[:8]}", f"curr-{uuid4().hex[:8]}"
    prev_txn = TransactionORM(
        id=str(uuid4()), transaction_id=f"prev-{uuid4().hex[:8]}",
        account_id=acc_id, merchant_id="MERCH-01", device_id="dev-known",
        amount=100_000.0, currency="VND", transaction_type="PURCHASE",
        channel="WEB", status="SCORED",
        created_at=datetime.now(timezone.utc) - timedelta(minutes=2),
    )
    try:
        db.add(prev_txn)
        db.commit()
        res = client.post(
            "/internal/v1/score?explain=true",
            json={
                "transaction_id": new_txn_id, "account_id": acc_id,
                "merchant_id": "MERCH-01", "amount": 250_000.0, "device_id": "dev-known",
            },
            headers={"X-Internal-API-Key": settings.internal_api_key},
        )
        assert res.status_code == 200
        body = res.json()
        assert isinstance(body, dict) and body["transaction_id"] == new_txn_id
        assert 0 <= body["risk_score"] <= 100 and body["risk_level"] in {"LOW", "MEDIUM", "HIGH"}
        shap_map = {item["featureName"]: item["featureValue"] for item in body["shap_values"]}
        assert len(body["shap_values"]) == 10
        from backend.infrastructure.cache.redis_adapter import get_shared_redis_adapter
        cached = get_shared_redis_adapter().get_features(acc_id, ["txn_count_5m", "new_device_flag", "new_merchant_flag"])
        assert float(cached["txn_count_5m"]) >= 1.0
        assert float(cached["new_device_flag"]) == 0.0
        assert float(cached["new_merchant_flag"]) == 0.0
        if "txn_count_5m" in shap_map:
            assert shap_map["txn_count_5m"] >= 1.0
    finally:
        db.rollback()
        db.query(FraudCaseORM).filter_by(transaction_id=new_txn_id).delete()
        db.query(ModelPredictionORM).filter_by(transaction_id=new_txn_id).delete()
        db.query(TransactionORM).filter(TransactionORM.id.in_([prev_txn.id, new_txn_id])).delete(synchronize_session=False)
        db.commit()
        db.close()


def test_account_history_accepts_non_uuid_paysim_id_and_invalid_case_uuid_returns_400():
    """GET /accounts/{id}/transactions hỗ trợ ID dạng chuỗi PaySim; UUID case sai trả 400."""
    init_db()
    db = SessionLocal()
    acc_id = f"ACC-PAYSIM-{uuid4().hex[:6]}"
    txn = TransactionORM(
        id=str(uuid4()), transaction_id=f"PS-{uuid4().hex[:8]}",
        account_id=acc_id, merchant_id="MERCH-PAYSIM-VN", device_id="device-known-001",
        amount=500_000.0, currency="VND", transaction_type="CASH_OUT", channel="MOBILE", status="SCORED",
    )
    try:
        db.add(txn)
        db.commit()
        headers = {"Authorization": f"Bearer {_login('analyst@fraud-platform.com')}"}
        res = client.get(f"/api/v1/accounts/{acc_id}/transactions", headers=headers)
        assert res.status_code == 200 and res.json()[0]["transaction_id"] == txn.transaction_id
        assert client.post("/api/v1/fraud-cases/not-a-valid-uuid/assign", headers=headers).status_code == 400
    finally:
        db.query(TransactionORM).filter_by(id=txn.id).delete()
        db.commit()
        db.close()


def test_need_more_info_keeps_case_under_review_and_medium_creates_no_case():
    """NEED_MORE_INFO giữ case ở UNDER_REVIEW; MEDIUM không tự tạo Fraud Case (BR-04)."""
    init_db()
    db = SessionLocal()
    txn = TransactionORM(
        id=str(uuid4()), transaction_id=f"t-nmi-{uuid4().hex[:8]}",
        account_id=str(uuid4()), merchant_id=str(uuid4()), amount=1_200_000.0,
    )
    case = FraudCaseORM(
        id=str(uuid4()), transaction_id=txn.id, risk_level="HIGH", risk_score=84, status="OPEN",
    )
    pred = None
    med_txn_id: str | None = None
    try:
        db.add(txn)
        db.flush()
        db.add(case)
        db.commit()
        headers = {"Authorization": f"Bearer {_login('analyst@fraud-platform.com')}"}

        r1 = client.post(
            f"/api/v1/fraud-cases/{case.id}/review",
            json={"decision": "NEED_MORE_INFO", "reason": "Cần xác minh sao kê giao dịch với chủ thẻ"},
            headers=headers,
        )
        assert r1.status_code == 200 and r1.json()["status"] == "UNDER_REVIEW"

        r2 = client.post(
            f"/api/v1/fraud-cases/{case.id}/review",
            json={"decision": "CONFIRMED_FRAUD", "reason": "Chủ thẻ xác nhận không thực hiện giao dịch này"},
            headers=headers,
        )
        assert r2.status_code == 200 and r2.json()["status"] == "CLOSED"

        mock_xgb = XGBoostStrategy(model=None)
        setattr(mock_xgb, "predict_proba", lambda x: 0.50)
        svc = ScoringService(db=db, engine=RiskEngine(supervised_model=mock_xgb))
        domain_txn = Transaction(
            transaction_id=f"t-med-{uuid4().hex[:8]}", account_id=uuid4(), merchant_id=uuid4(),
            amount=300_000.0, currency="VND", transaction_type=TransactionType.PURCHASE,
            channel=TransactionChannel.WEB, created_at=datetime.now(timezone.utc),
        )
        med_txn_id = str(domain_txn.id)
        db.add(TransactionORM(id=med_txn_id, transaction_id=domain_txn.transaction_id, account_id=str(domain_txn.account_id), merchant_id=str(domain_txn.merchant_id), amount=300_000.0))
        db.commit()
        risk_score, _, pred = svc.score_transaction(domain_txn, history=[])
        assert risk_score.level.value == "MEDIUM"
        assert db.query(FraudCaseORM).filter_by(transaction_id=med_txn_id).first() is None
    finally:
        db.rollback()
        db.query(FraudLabelORM).filter_by(transaction_id=txn.id).delete()
        db.query(AnalystReviewORM).filter_by(case_id=case.id).delete()
        db.query(AuditLogORM).filter_by(resource_id=case.id).delete()
        db.query(FraudCaseORM).filter_by(id=case.id).delete()
        if med_txn_id:
            db.query(ModelPredictionORM).filter_by(transaction_id=med_txn_id).delete()
            db.query(TransactionORM).filter_by(id=med_txn_id).delete()
        db.query(TransactionORM).filter_by(id=txn.id).delete()
        db.commit()
        db.close()


def test_websocket_requires_jwt_and_export_enforces_rbac_and_days():
    """WebSocket từ chối thiếu JWT; /analytics/export khóa ANALYST, lọc ngày và trend SQL thật."""
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect("/ws/fraud-cases"):
            pass
    assert exc_info.value.code == 1008

    analyst_token = _login("analyst@fraud-platform.com")
    manager_token = _login("manager@fraud-platform.com")
    with client.websocket_connect(f"/ws/fraud-cases?token={analyst_token}"):
        pass

    assert client.post("/api/v1/analytics/export", headers={"Authorization": f"Bearer {analyst_token}"}).status_code == 403
    ok = client.post("/api/v1/analytics/export?days=7", headers={"Authorization": f"Bearer {manager_token}"})
    assert ok.status_code == 200 and "Risk Score" in ok.text

    init_db()
    db = SessionLocal()
    old_txn = TransactionORM(
        id=str(uuid4()), transaction_id=f"OLD-{uuid4().hex[:6]}",
        account_id="ACC-OLD", merchant_id="M-OLD", amount=999_000.0,
        created_at=datetime.now(timezone.utc) - timedelta(days=45),
    )
    try:
        before_trend = AnalyticsService(db).get_dashboard_metrics()["trend"]
        db.add(old_txn)
        db.commit()
        assert old_txn.transaction_id not in ReportService(db).export_csv_report(days=7)
        metrics = AnalyticsService(db).get_dashboard_metrics()
        assert len(metrics["trend"]) == 14
        assert sum(d["volume"] for d in metrics["trend"]) == sum(d["volume"] for d in before_trend)
    finally:
        db.rollback()
        db.query(TransactionORM).filter_by(id=old_txn.id).delete()
        db.commit()
        db.close()


def test_outbox_isolated_published_once_and_atomic_model_promotion():
    """Outbox ghi bảng riêng, phát 1 lần; promote/rollback nguyên tử và cập nhật version phục vụ."""
    init_db()
    db = SessionLocal()
    audit_before = db.query(AuditLogORM).count()
    agg_id, orig_ver, cand_ver = f"agg-{uuid4().hex[:8]}", get_active_model_version(), f"v9.9.{uuid4().hex[:4]}"
    cand = ModelVersionORM(
        name="xgboost_hybrid", version=cand_ver, pr_auc=0.80, recall=0.88,
        precision=0.80, f1_score=0.84, brier_score=0.02, expected_cost=500.0,
        status="CANDIDATE", is_shadow=True,
    )
    try:
        PostgresOutboxRepository(db).enqueue("txn.scored", agg_id, {"risk": 88})
        db.commit()
        assert db.query(AuditLogORM).count() == audit_before

        pub = OutboxPublisher(db)
        assert pub.publish_pending_events() >= 1 and pub.publish_pending_events() == 0

        db.add(cand)
        db.commit()
        ml_headers = {"Authorization": f"Bearer {_login('mlengineer@fraud-platform.com')}"}
        assert client.post(f"/api/v1/models/{cand_ver}/promote", headers=ml_headers).status_code == 200
        assert get_active_model_version() == cand_ver
        assert db.query(ModelVersionORM).filter_by(status="PRODUCTION").count() == 1

        if db.query(ModelVersionORM).filter_by(version=orig_ver).first():
            assert client.post(f"/api/v1/models/{orig_ver}/rollback", headers=ml_headers).status_code == 200
            assert get_active_model_version() == orig_ver

        limiter = RateLimiter(max_requests=2, window_seconds=1)
        limiter._local_counts["expired-ip"] = [0.0]
        limiter._prune_stale_keys(now=100.0)
        assert "expired-ip" not in limiter._local_counts
    finally:
        db.query(OutboxEventORM).filter_by(aggregate_id=agg_id).delete()
        db.query(ModelVersionORM).filter_by(version=cand_ver).delete()
        db.commit()
        set_active_model_version(orig_ver)
        db.close()


def test_drift_endpoint_detects_chronological_shift():
    """GET /api/v1/analytics/drift sắp xếp theo created_at (cũ -> mới) và phát hiện PSI drift."""
    init_db()
    db = SessionLocal()
    tag = f"drift-{uuid4().hex[:6]}"
    now = datetime.now(timezone.utc)
    txns: list[TransactionORM] = []
    preds: list[ModelPredictionORM] = []
    for i in range(60):
        old_id, new_id = f"{tag}-old-{i}", f"{tag}-new-{i}"
        t_old, t_new = now - timedelta(hours=3, minutes=60 - i), now + timedelta(minutes=i + 1)
        txns.append(TransactionORM(id=old_id, transaction_id=old_id, account_id="ACC-DRIFT", merchant_id="M-DRIFT", amount=100_000.0, created_at=t_old))
        txns.append(TransactionORM(id=new_id, transaction_id=new_id, account_id="ACC-DRIFT", merchant_id="M-DRIFT", amount=5_000_000.0, created_at=t_new))
        preds.append(ModelPredictionORM(id=str(uuid4()), transaction_id=old_id, model_name="xgboost", model_version="v1.0.0", fraud_probability=0.05 + (i % 5) * 0.01, anomaly_score=0.1, risk_score=10, risk_level="LOW", created_at=t_old))
        preds.append(ModelPredictionORM(id=str(uuid4()), transaction_id=new_id, model_name="xgboost", model_version="v1.0.0", fraud_probability=0.80 + (i % 5) * 0.03, anomaly_score=0.8, risk_score=85, risk_level="HIGH", created_at=t_new))
    try:
        db.add_all(txns)
        db.flush()
        db.add_all(preds)
        db.commit()
        headers = {"Authorization": f"Bearer {_login('manager@fraud-platform.com')}"}
        res = client.get("/api/v1/analytics/drift", headers=headers)
        assert res.status_code == 200
        body = res.json()
        assert body["overall_psi"] > 0.2 and body["status"] == "DRIFTED"
    finally:
        db.rollback()
        db.query(ModelPredictionORM).filter(ModelPredictionORM.transaction_id.like(f"{tag}-%")).delete(synchronize_session=False)
        db.query(TransactionORM).filter(TransactionORM.id.like(f"{tag}-%")).delete(synchronize_session=False)
        db.commit()
        db.close()
