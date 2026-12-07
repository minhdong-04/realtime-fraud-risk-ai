"""
{
    module : scoring_service.py
    desc   : Application Service điều phối trích xuất 16 đặc trưng online, chấm điểm Champion, Shadow Inference (BR-08) và cảnh báo WebSocket.
}
"""

from datetime import datetime, timezone
import logging
from typing import Any
from uuid import uuid4
import numpy as np
from sqlalchemy.orm import Session

from backend.domain.entities.transaction import Transaction
from backend.domain.exceptions import ScoringError
from backend.domain.value_objects.risk_score import RiskLevel, RiskScore
from backend.infrastructure.cache.redis_adapter import RedisAdapter, get_shared_redis_adapter
from backend.infrastructure.db.models.orm_models import (
    FraudCaseORM,
    ModelPredictionORM,
    ModelVersionORM,
    TransactionORM,
)
from backend.ml.features.feature_vector import build_feature_vector, extract_online_features
from backend.ml.inference.risk_engine import RiskEngine
from backend.ml.inference.shap_explainer import generate_shap_explanation
from backend.services.rule_engine_service import RuleEngineService

logger = logging.getLogger(__name__)
_shadow_engines: dict[str, RiskEngine] = {}


def _get_shadow_engine(version: str) -> RiskEngine:
    """Cache RiskEngine theo từng phiên bản Shadow để không tạo lại mỗi request."""
    engine = _shadow_engines.get(version)
    if engine is None:
        engine = RiskEngine(version=version)
        _shadow_engines[version] = engine
    return engine


class ScoringService:
    """Application service thực thi pipeline 16 đặc trưng, Hybrid Risk Engine và Shadow Inference (BR-08)."""

    def __init__(self, db: Session, engine: RiskEngine | None = None, cache: RedisAdapter | None = None) -> None:
        self._db = db
        self._engine = engine or RiskEngine()
        self._cache = cache or get_shared_redis_adapter()

    def _run_shadow_inference(
        self,
        txn_pk: str,
        feature_vector: np.ndarray,
        amount: float,
        is_new_device: bool,
        champion_version: str,
    ) -> None:
        """Chạy song song các model Shadow đang bật và lưu is_shadow=True (BR-08: không bao giờ tạo FraudCase)."""
        shadows = (
            self._db.query(ModelVersionORM)
            .filter(
                ModelVersionORM.is_shadow.is_(True),
                ModelVersionORM.status != "PRODUCTION",
                ModelVersionORM.version != champion_version,
            )
            .all()
        )
        # { loop-1: chấm song song từng mô hình shadow đang kích hoạt }
        for shadow in shadows:
            try:
                s_engine = _get_shadow_engine(shadow.version)
                s_proba, s_anom, s_risk = s_engine.evaluate(
                    features=feature_vector,
                    amount=amount,
                    is_new_device=is_new_device,
                )
                self._db.add(ModelPredictionORM(
                    transaction_id=txn_pk,
                    model_name=shadow.name,
                    model_version=shadow.version,
                    fraud_probability=s_proba,
                    anomaly_score=s_anom,
                    risk_score=s_risk.value,
                    risk_level=s_risk.level.value,
                    threshold_used=0.5,
                    shap_values=None,
                    is_shadow=True,
                ))
            except Exception as exc:
                logger.warning("Bo qua loi Shadow Inference %s: %s", shadow.version, exc)

    def score_transaction(
        self,
        transaction: Transaction | dict,
        history: list[Transaction] | None = None,
    ) -> tuple[RiskScore, list[dict[str, Any]], ModelPredictionORM]:
        """Thực thi pipeline trích xuất 16 đặc trưng, chấm điểm Champion + Shadow và tạo Fraud Case khi HIGH (BR-04)."""
        try:
            hist_list = history or []
            if isinstance(transaction, dict):
                amount = float(transaction.get("amount", 100000.0))
                txn_id = str(transaction.get("transaction_id", str(uuid4())))
                txn_pk = str(transaction.get("id", txn_id))
                account_id = str(transaction.get("account_id", str(uuid4())))
                device_id = transaction.get("device_id")
                merchant_id = transaction.get("merchant_id")
                created_at = transaction.get("created_at") or datetime.now(timezone.utc)
            else:
                amount = transaction.amount
                txn_id = transaction.transaction_id
                txn_pk = str(transaction.id)
                account_id = str(transaction.account_id)
                device_id = transaction.device_id
                merchant_id = transaction.merchant_id
                created_at = transaction.created_at

            # 1. Trích xuất 16 đặc trưng nhân quả theo Single Source of Truth
            features_dict = extract_online_features(
                amount=amount,
                created_at=created_at,
                device_id=device_id,
                merchant_id=merchant_id,
                history=hist_list,
            )
            self._cache.set_features(account_id, features_dict)
            feature_vector = build_feature_vector(features_dict)
            is_new_device = bool(features_dict["new_device_flag"])

            # 2. Đánh giá rủi ro qua Champion Risk Engine + Bộ quy tắc rủi ro động
            fraud_proba, anomaly_score, risk_score = self._engine.evaluate(
                features=feature_vector,
                amount=amount,
                is_new_device=is_new_device,
            )
            risk_score, _ = RuleEngineService(self._db).evaluate_active_rules(
                risk_score=risk_score,
                amount=amount,
                features=features_dict,
            )
            active_sup = self._engine._active_supervised()

            # 3. Tạo giải thích SHAP TreeExplainer
            shap_list = generate_shap_explanation(features_dict, fraud_proba)

            # 4. Lưu dự đoán Champion
            pred_orm = ModelPredictionORM(
                transaction_id=txn_pk,
                model_name=active_sup.model_name,
                model_version=active_sup.model_version,
                fraud_probability=fraud_proba,
                anomaly_score=anomaly_score,
                risk_score=risk_score.value,
                risk_level=risk_score.level.value,
                threshold_used=0.5,
                shap_values=shap_list,
                is_shadow=False,
            )
            self._db.add(pred_orm)

            # 5. Chạy Shadow Inference song song (BR-08: chỉ lưu log dự đoán, không tạo case)
            self._run_shadow_inference(txn_pk, feature_vector, amount, is_new_device, active_sup.model_version)

            # 6. Cập nhật trạng thái transaction
            txn_orm = self._db.query(TransactionORM).filter_by(transaction_id=txn_id).first()
            if txn_orm:
                txn_orm.status = "SCORED"
                txn_orm.scored_at = datetime.now(timezone.utc)

            # 7. Tự động tạo Fraud Case chỉ khi rủi ro HIGH (BR-04)
            created_new_case = False
            if risk_score.level == RiskLevel.HIGH:
                existing_case = self._db.query(FraudCaseORM).filter_by(transaction_id=txn_pk).first()
                if not existing_case:
                    self._db.add(FraudCaseORM(
                        transaction_id=txn_pk,
                        risk_level=risk_score.level.value,
                        risk_score=risk_score.value,
                        status="OPEN",
                    ))
                    created_new_case = True

            self._db.commit()
            if created_new_case:
                self._broadcast_new_case(txn_pk, txn_id, risk_score, amount)
            return risk_score, shap_list, pred_orm

        except Exception as e:
            self._db.rollback()
            raise ScoringError(f"Quy trình chấm điểm thất bại cho giao dịch: {e}")

    @staticmethod
    def _broadcast_new_case(txn_pk: str, txn_id: str, risk_score: RiskScore, amount: float) -> None:
        """Phát thông báo ca gian lận mới qua WebSocket nếu có event loop đang chạy."""
        try:
            import asyncio
            from backend.apps.api.routers.websocket import ws_manager
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                loop = None
            if loop and loop.is_running():
                loop.create_task(ws_manager.broadcast({
                    "type": "NEW_FRAUD_CASE",
                    "transaction_id": txn_id,
                    "transaction_pk": txn_pk,
                    "amount": amount,
                    "risk_level": risk_score.level.value,
                    "risk_score": risk_score.value,
                }))
        except Exception as ws_exc:
            logger.debug("Bo qua broadcast WebSocket: %s", ws_exc)
