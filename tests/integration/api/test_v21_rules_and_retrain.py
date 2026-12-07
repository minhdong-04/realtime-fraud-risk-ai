"""Kiểm thử tích hợp cho Dynamic Rule Engine (CRUD + RBAC + AuditLog + Scoring) và Closed-loop Retrain."""

from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.apps.api.main import app
from backend.infrastructure.db.models.orm_models import (
    AuditLogORM,
    BusinessRuleORM,
    FraudCaseORM,
    FraudLabelORM,
    ModelPredictionORM,
    ModelVersionORM,
    TransactionORM,
)
from backend.infrastructure.db.session import SessionLocal, init_db
from backend.services.scoring_service import ScoringService

client = TestClient(app)


def _login(email: str) -> dict[str, str]:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": "test-password-123"})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_dynamic_rule_engine_crud_rbac_and_scoring_effect() -> None:
    """Chứng minh RBAC, AuditLog BR-10, chặn trường không hợp lệ và tác động thật lên ScoringService."""
    init_db()
    analyst_h = _login("analyst@fraud-platform.com")
    manager_h = _login("manager@fraud-platform.com")

    # Analyst chỉ được xem, không được tạo quy tắc mới
    assert client.get("/api/v1/rules", headers=analyst_h).status_code == 200
    assert client.post(
        "/api/v1/rules",
        headers=analyst_h,
        json={"name": "Blocked Analyst Rule", "field": "amount", "operator": ">", "threshold": 1000, "action": "FORCE_HIGH"},
    ).status_code == 403

    # Từ chối field không nằm trong allowlist (chống injection)
    bad = client.post(
        "/api/v1/rules",
        headers=manager_h,
        json={"name": "Invalid Field Rule", "field": "__import__('os')", "operator": ">", "threshold": 1, "action": "FORCE_HIGH"},
    )
    assert bad.status_code == 422

    rule_name = f"Test Rule {uuid4().hex[:6]}"
    created = client.post(
        "/api/v1/rules",
        headers=manager_h,
        json={"name": rule_name, "field": "amount", "operator": ">=", "threshold": 7_500_000, "action": "FORCE_HIGH", "enabled": True},
    )
    assert created.status_code == 201
    rule_id = created.json()["id"]

    db = SessionLocal()
    txn_id = f"RULE-TXN-{uuid4().hex[:8]}"
    txn_pk: str | None = None
    try:
        txn = TransactionORM(
            id=str(uuid4()), transaction_id=txn_id, account_id="ACC-RULE-1",
            merchant_id="MERCH-RULE-1", device_id="DEV-KNOWN", amount=8_000_000.0,
            currency="VND", transaction_type="TRANSFER", channel="MOBILE", status="PENDING",
        )
        txn_pk = txn.id
        db.add(txn)
        db.commit()
        risk_score, _, _ = ScoringService(db).score_transaction(
            {"id": txn.id, "transaction_id": txn_id, "account_id": txn.account_id, "merchant_id": txn.merchant_id, "device_id": txn.device_id, "amount": txn.amount}
        )
        assert risk_score.level.value == "HIGH"
        assert risk_score.value >= 80

        toggled = client.patch(f"/api/v1/rules/{rule_id}", headers=manager_h, json={"enabled": False})
        assert toggled.status_code == 200 and toggled.json()["enabled"] is False

        deleted = client.delete(f"/api/v1/rules/{rule_id}", headers=manager_h)
        assert deleted.status_code == 200 and deleted.json()["deleted"] is True

        actions = {row.action for row in db.query(AuditLogORM).filter_by(resource_id=rule_id).all()}
        assert {"CREATE_RULE", "UPDATE_RULE", "DELETE_RULE"}.issubset(actions)
    finally:
        db.query(BusinessRuleORM).filter_by(id=rule_id).delete()
        if txn_pk:
            db.query(FraudCaseORM).filter_by(transaction_id=txn_pk).delete()
            db.query(ModelPredictionORM).filter_by(transaction_id=txn_pk).delete()
        db.query(TransactionORM).filter_by(transaction_id=txn_id).delete()
        db.commit()
        db.close()


def test_closed_loop_feedback_retrain_end_to_end() -> None:
    """Chứng minh vòng học khép kín từ nhãn Analyst -> huấn luyện XGBoost Candidate mới + AuditLog."""
    init_db()
    analyst_h = _login("analyst@fraud-platform.com")
    ml_h = _login("mlengineer@fraud-platform.com")

    assert client.post("/api/v1/models/retrain", headers=analyst_h).status_code == 403

    db = SessionLocal()
    t1_id, t2_id = str(uuid4()), str(uuid4())
    created_ver: str | None = None
    artifact_file: str | None = None
    try:
        db.add(TransactionORM(id=t1_id, transaction_id=f"FB-1-{uuid4().hex[:6]}", account_id="ACC-FB-1", merchant_id="M1", amount=25_000_000.0, currency="VND", channel="MOBILE", status="SCORED"))
        db.add(TransactionORM(id=t2_id, transaction_id=f"FB-2-{uuid4().hex[:6]}", account_id="ACC-FB-2", merchant_id="M2", amount=150_000.0, currency="VND", channel="WEB", status="SCORED"))
        db.flush()
        db.add(FraudLabelORM(transaction_id=t1_id, label=1, source="ANALYST_REVIEW"))
        db.add(FraudLabelORM(transaction_id=t2_id, label=0, source="ANALYST_REVIEW"))
        db.commit()

        summary = client.get("/api/v1/models/feedback-summary", headers=ml_h)
        assert summary.status_code == 200
        assert summary.json()["ready_for_retrain"] is True

        res = client.post("/api/v1/models/retrain", headers=ml_h)
        assert res.status_code == 201
        body = res.json()
        created_ver = body["version"]
        artifact_file = body.get("artifact_path")
        assert body["status"] == "CANDIDATE" and body["is_shadow"] is True
        assert body["labels_used"] >= 2 and 0.0 <= body["pr_auc"] <= 1.0
        assert artifact_file and Path(artifact_file).exists()
    finally:
        if created_ver:
            db.query(ModelVersionORM).filter_by(version=created_ver).delete()
        db.query(FraudLabelORM).filter(FraudLabelORM.transaction_id.in_([t1_id, t2_id])).delete(synchronize_session=False)
        db.query(TransactionORM).filter(TransactionORM.id.in_([t1_id, t2_id])).delete(synchronize_session=False)
        db.commit()
        db.close()
        if artifact_file and Path(artifact_file).exists():
            Path(artifact_file).unlink()
            platt_sidecar = Path(artifact_file).with_suffix(".platt.json")
            if platt_sidecar.exists():
                platt_sidecar.unlink()
