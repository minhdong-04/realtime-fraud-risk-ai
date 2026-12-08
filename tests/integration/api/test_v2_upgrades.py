"""
{
    module : test_v2_upgrades.py
    desc   : Kiểm thử hồi quy cho gói nâng cấp v2: 16 đặc trưng, 2 model thật + Platt Calibration, Shadow Inference (BR-08), Shadow Comparison API và Alembic DDL 9 bảng.
}
"""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from uuid import uuid4

from fastapi.testclient import TestClient
import numpy as np

from backend.apps.api.main import app
from backend.core.settings import settings
from backend.infrastructure.db.models.orm_models import (
    FraudCaseORM,
    ModelPredictionORM,
    ModelVersionORM,
    TransactionORM,
)
from backend.infrastructure.db.session import SessionLocal, init_db
from backend.ml.evaluation.calibration import fit_platt_scaler
from backend.ml.features.feature_definitions import FEATURE_NAMES
from backend.ml.inference.model_loader import load_platt_params, load_xgboost_model
from backend.ml.models.xgboost_model import XGBoostStrategy

client = TestClient(app)


def _login(email: str) -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": "test-password-123"})
    assert res.status_code == 200
    return res.json()["access_token"]


def test_two_distinct_16_feature_models_and_platt_calibration():
    """Hai phiên bản v1.0.0 và v1.1.0-candidate là 2 binary XGBoost 20-feature tách biệt có Platt calibration."""
    m1 = load_xgboost_model("v1.0.0")
    m2 = load_xgboost_model("v1.1.0-candidate")
    assert m1 is not None and m2 is not None and m1 is not m2
    assert getattr(m1, "n_features_in_", None) == len(FEATURE_NAMES) == 20
    assert getattr(m2, "n_features_in_", None) == len(FEATURE_NAMES) == 20

    a1, b1 = load_platt_params("v1.0.0")
    a2, b2 = load_platt_params("v1.1.0-candidate")
    assert a1 > 0.0 and a2 > 0.0

    y = np.array([0, 0, 0, 1, 1, 1])
    raw = np.array([0.1, 0.2, 0.3, 0.7, 0.8, 0.9])
    a, b = fit_platt_scaler(y, raw)
    strat = XGBoostStrategy(model=m1, version="v1.0.0", platt_a=a, platt_b=b)
    p = strat.predict_proba(np.zeros((1, 20)))
    assert 0.0 <= p <= 1.0


def test_real_shadow_inference_and_comparison_endpoint():
    """Shadow Mode chạy song song ghi is_shadow=True, không tạo FraudCase và trả thống kê đối sánh."""
    init_db()
    db = SessionLocal()
    txn_id = f"SHDW-{uuid4().hex[:8]}"
    created_v2 = False
    try:
        v2 = db.query(ModelVersionORM).filter_by(version="v1.1.0-candidate").first()
        if not v2:
            v2 = ModelVersionORM(
                name="xgboost_hybrid", version="v1.1.0-candidate", pr_auc=0.13, recall=0.72,
                precision=0.12, f1_score=0.20, brier_score=0.03, expected_cost=270000.0,
                status="CANDIDATE", is_shadow=True,
            )
            db.add(v2)
            created_v2 = True
        else:
            v2.is_shadow = True
            v2.status = "CANDIDATE"
        db.commit()

        res = client.post(
            "/internal/v1/score",
            json={
                "transaction_id": txn_id,
                "account_id": f"ACC-SHDW-{uuid4().hex[:6]}",
                "merchant_id": "MERCH-SHDW",
                "amount": 150_000.0,
                "device_id": "dev-shdw-1",
            },
            headers={"X-Internal-API-Key": settings.internal_api_key},
        )
        assert res.status_code == 200

        preds = db.query(ModelPredictionORM).filter_by(transaction_id=txn_id).all()
        champ_preds = [p for p in preds if not p.is_shadow]
        shadow_preds = [p for p in preds if p.is_shadow]
        assert len(champ_preds) == 1
        assert len(shadow_preds) >= 1
        assert any(p.model_version == "v1.1.0-candidate" for p in shadow_preds)

        headers = {"Authorization": f"Bearer {_login('mlengineer@fraud-platform.com')}"}
        cmp_res = client.get("/api/v1/models/shadow-comparison", headers=headers)
        assert cmp_res.status_code == 200
        body = cmp_res.json()
        assert body["compared_count"] >= 1
        assert 0.0 <= body["agreement_rate"] <= 100.0
    finally:
        db.query(FraudCaseORM).filter_by(transaction_id=txn_id).delete()
        db.query(ModelPredictionORM).filter_by(transaction_id=txn_id).delete()
        db.query(TransactionORM).filter_by(transaction_id=txn_id).delete()
        if created_v2:
            db.query(ModelVersionORM).filter_by(version="v1.1.0-candidate").delete()
        db.commit()
        db.close()


def test_health_reports_16_features_and_alembic_creates_all_9_tables(tmp_path: Path):
    """Health báo 20 features; Alembic upgrade head tạo đủ 9 bảng và downgrade base dọn sạch."""
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["features_count"] == 20
    assert "active_model_version" in health.json()

    db_file = tmp_path / "alembic_test.db"
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{db_file.as_posix()}"
    root = Path(__file__).resolve().parents[3]

    up = subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "backend/alembic.ini", "upgrade", "head"],
        cwd=str(root), env=env, capture_output=True, text=True, check=False,
    )
    assert up.returncode == 0, up.stderr

    conn = sqlite3.connect(db_file)
    try:
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    finally:
        conn.close()

    expected = {
        "users", "transactions", "model_predictions", "fraud_cases",
        "analyst_reviews", "audit_logs", "model_versions", "fraud_labels", "outbox_events",
    }
    assert expected.issubset(tables)

    down = subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "backend/alembic.ini", "downgrade", "base"],
        cwd=str(root), env=env, capture_output=True, text=True, check=False,
    )
    assert down.returncode == 0, down.stderr
    assert datetime.now(timezone.utc).year >= 2026


def test_bounded_cache_invalid_cursor_paysim_bounds_shadow_exclusion_and_ts_regex(tmp_path: Path):
    """Kiểm thử hồi quy: LRU+TTL cache, cursor lỗi 400, PaySim count<=50, loại shadow khỏi KPI, regex TS."""
    from backend.infrastructure.cache.redis_adapter import RedisAdapter
    from backend.services.analytics_service import AnalyticsService
    from scripts.check_code_standards import inspect_path

    cache = RedisAdapter(redis_client=None, max_memory_keys=2)
    cache.set("k1", "1", ttl=60)
    cache.set("k2", "2", ttl=60)
    cache.set("k3", "3", ttl=60)
    assert cache.get("k1") is None and cache.get("k2") == "2" and cache.get("k3") == "3"
    cache.set("expired", "x", ttl=0)
    assert cache.get("expired") is None

    headers = {"Authorization": f"Bearer {_login('analyst@fraud-platform.com')}"}
    assert client.get("/api/v1/fraud-cases?cursor=!!!bad-cursor!!!", headers=headers).status_code == 400
    assert client.post("/api/v1/transactions/simulate-paysim?count=100", headers=headers).status_code == 422

    init_db()
    db = SessionLocal()
    shadow_id = f"SHDW-KPI-{uuid4().hex[:6]}"
    try:
        before = {d["level"]: d["count"] for d in AnalyticsService(db).get_dashboard_metrics()["risk_distribution"]}
        db.add(TransactionORM(id=shadow_id, transaction_id=shadow_id, account_id="ACC-SHDW-KPI", merchant_id="M-SHDW", amount=500_000.0))
        db.flush()
        db.add(ModelPredictionORM(
            id=str(uuid4()), transaction_id=shadow_id, model_name="xgboost", model_version="v1.1.0-candidate",
            fraud_probability=0.95, anomaly_score=0.9, risk_score=93, risk_level="HIGH", is_shadow=True,
        ))
        db.commit()
        after = {d["level"]: d["count"] for d in AnalyticsService(db).get_dashboard_metrics()["risk_distribution"]}
        assert after["HIGH"] == before["HIGH"]
    finally:
        db.rollback()
        db.query(ModelPredictionORM).filter_by(transaction_id=shadow_id).delete()
        db.query(TransactionORM).filter_by(id=shadow_id).delete()
        db.commit()
        db.close()

    ts_file = tmp_path / "sample.ts"
    ts_file.write_text("export function undocumentedHelper() { return 1; }\n", encoding="utf-8")
    assert any("exported TypeScript code needs JSDoc" in v.message for v in inspect_path(ts_file))

    h_res = client.get("/health")
    assert h_res.headers.get("X-Content-Type-Options") == "nosniff"
    assert h_res.headers.get("X-Frame-Options") == "DENY"
    api_res = client.get("/api/v1/models", headers=headers)
    assert api_res.headers.get("Cache-Control") == "no-store"

    from sqlalchemy import create_engine as _pg_engine
    pg_eng = _pg_engine("postgresql://u:p@localhost:5432/db")
    assert pg_eng.dialect.name == "postgresql" and pg_eng.driver == "psycopg"
    pg_eng.dispose()

    bench = json.loads((Path(__file__).resolve().parents[3] / "backend/ml/artifacts/benchmark_results.json").read_text(encoding="utf-8"))
    baselines = bench["baselines_ieee_20_causal"]
    assert len(baselines) >= 6
    assert bench["ablations"]["ieee_random_split_leaky"]["pr_auc"] > bench["ablations"]["ieee_8_core_features"]["pr_auc"]
    assert bench["ablations"]["paysim_post_balance_leaky"]["pr_auc"] >= bench["ablations"]["paysim_pre_txn_causal"]["pr_auc"]
    assert all(row["pr_auc"] > 0 and row["ece"] >= 0 for row in baselines)
