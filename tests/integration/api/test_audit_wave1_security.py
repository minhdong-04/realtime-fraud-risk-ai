"""
{
    module : test_audit_wave1_security.py
    desc   : Kiểm thử hồi quy cho toàn bộ lỗi Must Fix Đợt 1 (BR-03, FK, Shadow, Rate Limit, CSV Injection, PSI, Platt, Rules, NaN).
}
"""

from uuid import uuid4
import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.apps.api.main import app
from backend.apps.api.middleware.rate_limit_middleware import login_rate_limiter
from backend.core.settings import settings
from backend.domain.value_objects.risk_score import RiskLevel, RiskScore
from backend.infrastructure.db.models.orm_models import ModelPredictionORM, TransactionORM
from backend.infrastructure.db.session import SessionLocal
from backend.ml.inference import model_loader
from backend.ml.models.isolation_forest_model import IsolationForestStrategy
from backend.ml.models.xgboost_model import XGBoostStrategy
from backend.services.drift_service import compute_psi
from backend.services.report_service import ReportService
from backend.services.rule_engine_service import RuleEngineService

client = TestClient(app)


def _reset_login_rate_limit() -> None:
    login_rate_limiter._local_counts.clear()
    cache = getattr(login_rate_limiter, "_cache", None)
    redis_cli = getattr(cache, "_client", None)
    if redis_cli is not None:
        try:
            redis_cli.delete("rate_limit:login:testclient")
        except Exception:
            pass


def _login(email: str) -> dict[str, str]:
    _reset_login_rate_limit()
    res = client.post("/api/v1/auth/login", json={"email": email, "password": "test-password-123"})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_w1_01_br03_not_disabled_by_self_contamination():
    """#1: Giao dịch đầu tiên > 10M trên thiết bị mới phải giữ new_device_flag=1 và kích hoạt BR-03 HIGH."""
    headers = _login("analyst@fraud-platform.com")
    txn_id = f"W1-BR03-{uuid4().hex[:8]}"
    res = client.post("/api/v1/transactions", headers=headers, json={
        "transaction_id": txn_id,
        "account_id": str(uuid4()),
        "merchant_id": str(uuid4()),
        "device_id": str(uuid4()),
        "amount": 25_000_000.0,
        "currency": "VND",
        "transaction_type": "TRANSFER",
        "channel": "MOBILE",
    })
    assert res.status_code == 202, res.text
    detail = client.get(f"/api/v1/transactions/{txn_id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["risk_level"] == "HIGH"


def test_w1_02_internal_score_persists_transaction_satisfying_fk():
    """#2: POST /internal/v1/score tự tạo TransactionORM thỏa mãn Foreign Key nghiêm ngặt (PRAGMA foreign_keys=ON)."""
    from sqlalchemy import create_engine, event
    from sqlalchemy.orm import sessionmaker
    from backend.apps.api.routers.internal_scoring import internal_score_transaction
    from backend.apps.api.schemas.transaction_schema import TransactionCreateSchema
    from backend.infrastructure.db.models.orm_models import Base

    eng = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})

    @event.listens_for(eng, "connect")
    def _fk_on(dbapi_conn, _rec):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(bind=eng)
    db = sessionmaker(bind=eng)()
    try:
        txn_id = f"W1-INT-{uuid4().hex[:8]}"
        payload = TransactionCreateSchema(
            transaction_id=txn_id,
            account_id=str(uuid4()),
            merchant_id=str(uuid4()),
            device_id=str(uuid4()),
            amount=15_000_000.0,
            currency="VND",
        )
        out = internal_score_transaction(payload, x_internal_api_key=settings.internal_api_key, db=db)
        assert out["transaction_id"] == txn_id
        txn = db.query(TransactionORM).filter_by(transaction_id=txn_id).first()
        assert txn is not None
        assert db.query(ModelPredictionORM).filter_by(transaction_id=txn.id, is_shadow=False).first() is not None
    finally:
        db.close()
        eng.dispose()

    # Kiểm chứng thêm trực tiếp qua HTTP trên DB chính (PostgreSQL trên CI / SQLite local)
    live_id = f"W1-INT-LIVE-{uuid4().hex[:8]}"
    live_res = client.post(
        "/internal/v1/score",
        headers={"X-Internal-API-Key": settings.internal_api_key},
        json={
            "transaction_id": live_id,
            "account_id": str(uuid4()),
            "merchant_id": str(uuid4()),
            "device_id": str(uuid4()),
            "amount": 15_000_000.0,
            "currency": "VND",
        },
    )
    assert live_res.status_code == 200, live_res.text


def test_w1_03_and_05_shadow_isolated_and_csv_formula_sanitized():
    """#3 & #5: Dự đoán Shadow không đè Champion ở CSV/Case, và ô CSV chống công thức độc hại."""
    db = SessionLocal()
    try:
        txn = TransactionORM(
            transaction_id=f"=CMD|{uuid4().hex[:6]}",
            account_id=str(uuid4()),
            merchant_id=str(uuid4()),
            amount=500_000.0,
            currency="VND",
            transaction_type="PURCHASE",
            channel="WEB",
            status="SCORED",
        )
        db.add(txn)
        db.flush()
        db.add(ModelPredictionORM(
            transaction_id=txn.id, model_name="xgboost", model_version="v1.0.0",
            fraud_probability=0.11, anomaly_score=0.1, risk_score=11, risk_level="LOW",
            threshold_used=0.5, shap_values=[{"featureName": "amount", "shapValue": 0.1}], is_shadow=False,
        ))
        db.add(ModelPredictionORM(
            transaction_id=txn.id, model_name="xgboost", model_version="v1.1.0-candidate",
            fraud_probability=0.99, anomaly_score=0.9, risk_score=99, risk_level="HIGH",
            threshold_used=0.5, shap_values=None, is_shadow=True,
        ))
        db.commit()

        csv_out = ReportService(db).export_csv_report(days=30)
        matching = [line for line in csv_out.splitlines() if txn.transaction_id in line]
        assert matching, "Không tìm thấy giao dịch trong CSV"
        assert matching[0].startswith("'=CMD|")
        assert ",11,LOW," in matching[0]
        assert ",99,HIGH," not in matching[0]
    finally:
        if "txn" in locals():
            db.query(ModelPredictionORM).filter_by(transaction_id=txn.id).delete()
            db.query(TransactionORM).filter_by(id=txn.id).delete()
            db.commit()
        db.close()


def test_w1_04_login_rate_limit_cannot_be_bypassed_by_fake_auth_header():
    """#4: Header Authorization ngẫu nhiên không vượt qua được rate-limit theo IP trên /login."""
    _reset_login_rate_limit()
    orig_max = login_rate_limiter._max
    login_rate_limiter._max = 3
    try:
        statuses = [
            client.post(
                "/api/v1/auth/login",
                headers={"Authorization": f"Bearer fake-bypass-{i}"},
                json={"email": "nobody@example.com", "password": "wrong"},
            ).status_code
            for i in range(5)
        ]
        assert 429 in statuses
    finally:
        login_rate_limiter._max = orig_max
        _reset_login_rate_limit()


def test_w1_07_psi_detects_total_distribution_collapse():
    """#7: compute_psi phải trả > 0.2 khi toàn bộ actual dịch chuyển ra ngoài khoảng expected."""
    expected = np.linspace(0.01, 0.20, 100)
    actual = np.linspace(0.80, 0.99, 100)
    psi = compute_psi(expected, actual)
    assert psi > 1.0, f"PSI bị mất nhạy trên lệch toàn phần: {psi}"
    assert compute_psi(np.array([0.1, np.nan, 0.2]), np.array([0.8, np.inf, 0.9])) >= 0.0


def test_w1_09_platt_sidecar_persists_and_blocks_path_traversal(tmp_path, monkeypatch):
    """#9: Tham số Platt sống sót sau khi xóa RAM cache, và tên version ../ bị từ chối."""
    monkeypatch.setattr(model_loader, "GENERATED_ARTIFACTS_DIR", str(tmp_path))
    with pytest.raises(ValueError):
        model_loader.register_trained_model("../evil", {"dummy": 1}, 1.5, -0.3)

    ver = f"v1.9.test-{uuid4().hex[:6]}"
    model_loader.register_trained_model(ver, {"dummy": 1}, platt_a=2.25, platt_b=-0.75)
    model_loader._runtime_platt.pop(ver, None)
    assert model_loader.load_platt_params(ver) == pytest.approx((2.25, -0.75))


def test_w1_12_rule_engine_determinism_and_nan_model_guard():
    """#12: Quy tắc ADD_SCORE + FORCE_HIGH ổn định thứ tự, chặn NaN; model NaN không bị ép thành 1.0."""
    class _NanModel:
        def predict_proba(self, _x):
            return np.array([[0.5, float("nan")]])

        def score_samples(self, _x):
            return np.array([float("nan")])

    assert XGBoostStrategy(model=_NanModel()).predict_proba(np.zeros((1, 16))) < 0.5
    assert IsolationForestStrategy(model=_NanModel()).get_anomaly_score(np.zeros((1, 16))) < 0.5

    db = SessionLocal()
    try:
        svc = RuleEngineService(db)
        with pytest.raises(ValueError):
            svc.create_rule(
                name="NaN Rule", field="amount", operator=">", threshold=float("nan"),
                action="FORCE_HIGH", score_delta=0, enabled=True, actor_id="tester",
            )
        with pytest.raises(ValueError):
            svc.create_rule(
                name="   ", field="amount", operator=">", threshold=100.0,
                action="FORCE_HIGH", score_delta=0, enabled=True, actor_id="tester",
            )
        r1 = svc.create_rule(
            name=f"W1-Force-{uuid4().hex[:4]}", field="amount", operator=">", threshold=1.0,
            action="FORCE_HIGH", score_delta=0, enabled=True, actor_id="tester",
        )
        r2 = svc.create_rule(
            name=f"W1-Sub-{uuid4().hex[:4]}", field="amount", operator=">", threshold=1.0,
            action="ADD_SCORE", score_delta=-40, enabled=True, actor_id="tester",
        )
        try:
            score, triggered = svc.evaluate_active_rules(
                RiskScore(value=20, level=RiskLevel.LOW), amount=100.0, features={"amount": 100.0},
            )
            assert score.level == RiskLevel.HIGH and score.value == 80
            assert len(triggered) >= 2
        finally:
            svc.delete_rule(r1.id, actor_id="tester")
            svc.delete_rule(r2.id, actor_id="tester")
    finally:
        db.close()
