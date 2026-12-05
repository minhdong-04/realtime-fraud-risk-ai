"""Regression tests for Audit #1..#15 fixes."""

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
    AnalystReviewORM, AuditLogORM, FraudCaseORM, ModelPredictionORM,
    ModelVersionORM, OutboxEventORM, TransactionORM,
)
from backend.infrastructure.db.repositories.postgres_outbox_repository import PostgresOutboxRepository
from backend.infrastructure.db.session import SessionLocal, init_db
from backend.ml.inference.model_loader import (
    get_active_model_version, load_isolation_forest_model, load_xgboost_model, set_active_model_version,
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


def test_audit_01_real_8_feature_artifacts_and_no_stale_scaler():
    """#1: Artifacts khớp 8 đặc trưng online, không còn scaler 30-feature."""
    xgb, iso = load_xgboost_model(), load_isolation_forest_model()
    assert xgb is not None and xgb.n_features_in_ == 8
    assert iso is not None and iso.n_features_in_ == 8
    artifacts_dir = Path("backend/ml/artifacts")
    assert not (artifacts_dir / "scaler.joblib").exists()
    meta = json.loads((artifacts_dir / "metadata.json").read_text(encoding="utf-8"))
    assert meta["features_count"] == 8 and len(meta["feature_names"]) == 8


def test_audit_02_15_internal_score_uses_history_and_structured_json():
    """#2 & #15: /internal/v1/score nạp lịch sử DB và trả JSON có cấu trúc."""
    init_db()
    db = SessionLocal()
    acc_id, hist_id, now_id = f"ACC-INT-{uuid4().hex[:6]}", f"TXN-H-{uuid4().hex[:6]}", f"TXN-N-{uuid4().hex[:6]}"
    try:
        db.add(TransactionORM(
            id=str(uuid4()), transaction_id=hist_id, account_id=acc_id, merchant_id="MERCH-01",
            device_id="dev-known", amount=500_000.0, currency="VND", transaction_type="PURCHASE",
            channel="MOBILE", status="SCORED", created_at=datetime.now(timezone.utc) - timedelta(minutes=2),
        ))
        db.commit()

        res = client.post(
            "/internal/v1/score",
            json={"transaction_id": now_id, "account_id": acc_id, "merchant_id": "MERCH-01", "device_id": "dev-known", "amount": 500_000.0},
            headers={"X-Internal-API-Key": settings.internal_api_key},
        )
        assert res.status_code == 200
        body = res.json()
        assert isinstance(body, dict) and body["transaction_id"] == now_id
        assert 0 <= body["risk_score"] <= 100 and body["risk_level"] in {"LOW", "MEDIUM", "HIGH"}
        shap_map = {s["featureName"]: s["featureValue"] for s in body["shap_values"]}
        assert shap_map["txn_count_5m"] >= 1.0 and shap_map["txn_count_1h"] >= 1.0
    finally:
        db.query(FraudCaseORM).filter_by(transaction_id=now_id).delete()
        db.query(ModelPredictionORM).filter_by(transaction_id=now_id).delete()
        db.query(TransactionORM).filter(TransactionORM.account_id == acc_id).delete()
        db.commit()
        db.close()


def test_audit_03_analytics_trend_real_sql():
    """#3: Xu hướng 14 ngày phản ánh dữ liệu SQL thực tế, không sinh giả 120 + i*8."""
    init_db()
    db = SessionLocal()
    try:
        trend = AnalyticsService(db).get_dashboard_metrics()["trend"]
        assert len(trend) == 14
        assert [row["volume"] for row in trend] != [120 + i * 8 for i in range(13, -1, -1)]
    finally:
        db.close()


def test_audit_05_non_uuid_paysim_history_and_invalid_case_uuid():
    """#5: Tài khoản chuỗi PaySim trả 200; UUID case sai trả 400."""
    init_db()
    db = SessionLocal()
    acc_id, txn_id = f"ACC-PAYSIM-{uuid4().hex[:4]}", f"PAYSIM-{uuid4().hex[:6]}"
    try:
        db.add(TransactionORM(
            id=str(uuid4()), transaction_id=txn_id, account_id=acc_id, merchant_id="MERCH-PAYSIM-VN",
            device_id="device-known-001", amount=1_200_000.0, currency="VND",
            transaction_type="TRANSFER", channel="MOBILE", status="SCORED",
        ))
        db.commit()
        headers = {"Authorization": f"Bearer {_login('analyst@fraud-platform.com')}"}
        res = client.get(f"/api/v1/accounts/{acc_id}/transactions", headers=headers)
        assert res.status_code == 200 and res.json()[0]["transaction_id"] == txn_id

        bad = client.post(
            "/api/v1/fraud-cases/not-a-uuid/review",
            json={"decision": "LEGITIMATE", "reason": "Ly do hop le tren 10 ky tu"},
            headers=headers,
        )
        assert bad.status_code == 400
    finally:
        db.query(TransactionORM).filter_by(transaction_id=txn_id).delete()
        db.commit()
        db.close()


def test_audit_06_websocket_auth_and_export_rbac():
    """#6: WebSocket chặn thiếu/sai JWT (1008) và nhận JWT hợp lệ; /export chỉ cho MANAGER/ML_ENGINEER."""
    with pytest.raises(WebSocketDisconnect) as exc1:
        with client.websocket_connect("/ws/fraud-cases"):
            pass
    assert exc1.value.code == 1008

    with pytest.raises(WebSocketDisconnect) as exc2:
        with client.websocket_connect("/ws/fraud-cases?token=bad.jwt.token"):
            pass
    assert exc2.value.code == 1008

    analyst_tok = _login("analyst@fraud-platform.com")
    with client.websocket_connect(f"/ws/fraud-cases?token={analyst_tok}") as ws:
        assert ws is not None

    assert client.post("/api/v1/analytics/export", headers={"Authorization": f"Bearer {analyst_tok}"}).status_code == 403
    mgr_tok = _login("manager@fraud-platform.com")
    exp = client.post("/api/v1/analytics/export?days=7", headers={"Authorization": f"Bearer {mgr_tok}"})
    assert exp.status_code == 200 and "Risk Score" in exp.text and "Analyst Decision" in exp.text


def test_audit_07_br04_high_only_and_need_more_info():
    """#7: Chỉ HIGH mở case (BR-04); NEED_MORE_INFO giữ case ở UNDER_REVIEW."""
    init_db()
    db = SessionLocal()
    txn_pk, case_id, pred_id = str(uuid4()), str(uuid4()), None
    try:
        mock_xgb = XGBoostStrategy(model=None)
        setattr(mock_xgb, "predict_proba", lambda _x: 0.55)
        mock_iso = XGBoostStrategy(model=None)
        setattr(mock_iso, "get_anomaly_score", lambda _x: 0.55)
        svc = ScoringService(db=db, engine=RiskEngine(supervised_model=mock_xgb, anomaly_model=mock_iso))
        txn = Transaction(
            transaction_id=f"t-med-{uuid4().hex[:6]}", account_id=uuid4(), merchant_id=uuid4(),
            amount=500_000.0, currency="VND", transaction_type=TransactionType.PURCHASE,
            channel=TransactionChannel.WEB, created_at=datetime.now(timezone.utc),
        )
        risk_score, _, pred = svc.score_transaction(txn, history=[])
        pred_id = pred.id
        assert risk_score.level.value == "MEDIUM"
        assert db.query(FraudCaseORM).filter_by(transaction_id=str(txn.id)).first() is None

        db.add(TransactionORM(id=txn_pk, transaction_id=f"t-nmi-{uuid4().hex[:6]}", account_id=str(uuid4()), merchant_id=str(uuid4()), amount=5_000_000.0))
        db.add(FraudCaseORM(id=case_id, transaction_id=txn_pk, risk_level="HIGH", risk_score=89, status="OPEN"))
        db.commit()

        headers = {"Authorization": f"Bearer {_login('analyst@fraud-platform.com')}"}
        r1 = client.post(
            f"/api/v1/fraud-cases/{case_id}/review",
            json={"decision": "NEED_MORE_INFO", "reason": "Can goi dien xac minh chu the truoc khi chot"},
            headers=headers,
        )
        assert r1.status_code == 200 and r1.json()["status"] == "UNDER_REVIEW"

        r2 = client.post(
            f"/api/v1/fraud-cases/{case_id}/review",
            json={"decision": "CONFIRMED_FRAUD", "reason": "Khach hang xac nhan khong thuc hien giao dich"},
            headers=headers,
        )
        assert r2.status_code == 200 and r2.json()["status"] == "CLOSED"
    finally:
        if pred_id:
            db.query(ModelPredictionORM).filter_by(id=pred_id).delete()
        db.query(AnalystReviewORM).filter_by(case_id=case_id).delete()
        db.query(AuditLogORM).filter_by(resource_id=case_id).delete()
        db.query(FraudCaseORM).filter_by(id=case_id).delete()
        db.query(TransactionORM).filter_by(id=txn_pk).delete()
        db.commit()
        db.close()


def test_audit_08_12_13_outbox_ratelimit_report_and_atomic_promote():
    """#8, #12, #13: Outbox phát 1 lần trên bảng riêng, RateLimiter dọn rác, Report lọc days, Promote nguyên tử."""
    init_db()
    db = SessionLocal()
    agg_id = f"agg-{uuid4().hex[:6]}"
    old_id, new_id = f"OLD-{uuid4().hex[:6]}", f"NEW-{uuid4().hex[:6]}"
    ver_a, ver_b = f"v-a-{uuid4().hex[:4]}", f"v-b-{uuid4().hex[:4]}"
    prev_ver = get_active_model_version()
    try:
        audit_before = db.query(AuditLogORM).count()
        PostgresOutboxRepository(db).enqueue("fraud.scored", agg_id, {"risk": 90})
        db.commit()
        assert db.query(AuditLogORM).count() == audit_before

        pub = OutboxPublisher(db)
        assert pub.publish_pending_events() >= 1 and pub.publish_pending_events() == 0

        rl = RateLimiter(max_requests=5, window_seconds=1)
        rl._local_counts["expired-key"] = [0.0]
        rl._prune_stale_keys(now=100.0)
        assert "expired-key" not in rl._local_counts

        now = datetime.now(timezone.utc)
        db.add(TransactionORM(id=str(uuid4()), transaction_id=old_id, account_id="a1", merchant_id="m1", amount=100.0, created_at=now - timedelta(days=45)))
        db.add(TransactionORM(id=str(uuid4()), transaction_id=new_id, account_id="a1", merchant_id="m1", amount=200.0, created_at=now))
        db.commit()
        csv_text = ReportService(db).export_csv_report(days=7)
        assert new_id in csv_text and old_id not in csv_text

        db.add(ModelVersionORM(name="xgb", version=ver_a, pr_auc=0.1, recall=0.7, precision=0.4, f1_score=0.5, brier_score=0.03, expected_cost=100.0, status="PRODUCTION"))
        db.add(ModelVersionORM(name="xgb", version=ver_b, pr_auc=0.2, recall=0.8, precision=0.5, f1_score=0.6, brier_score=0.02, expected_cost=80.0, status="CANDIDATE", is_shadow=True))
        db.commit()
        ml_headers = {"Authorization": f"Bearer {_login('mlengineer@fraud-platform.com')}"}
        assert client.post(f"/api/v1/models/{ver_b}/promote", headers=ml_headers).status_code == 200
        assert get_active_model_version() == ver_b
        db.expire_all()
        prods = db.query(ModelVersionORM).filter(ModelVersionORM.version.in_([ver_a, ver_b]), ModelVersionORM.status == "PRODUCTION").all()
        assert [r.version for r in prods] == [ver_b]
    finally:
        set_active_model_version(prev_ver)
        db.query(OutboxEventORM).filter_by(aggregate_id=agg_id).delete()
        db.query(TransactionORM).filter(TransactionORM.transaction_id.in_([old_id, new_id])).delete()
        db.query(ModelVersionORM).filter(ModelVersionORM.version.in_([ver_a, ver_b])).delete()
        db.commit()
        db.close()
