"""
{
    module : internal_scoring.py
    desc   : Router chấm điểm nội bộ cho hệ thống Core Banking (Yêu cầu X-Internal-API-Key).
}
"""

import hmac

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy.orm import Session
from backend.apps.api.routers.transactions import risk_engine_instance
from backend.apps.api.schemas.transaction_schema import TransactionCreateSchema
from backend.core.settings import settings
from backend.infrastructure.db.models.orm_models import TransactionORM
from backend.infrastructure.db.repositories.postgres_transaction_repository import PostgresTransactionRepository
from backend.infrastructure.db.session import get_db
from backend.services.scoring_service import ScoringService

router = APIRouter(prefix="/internal/v1", tags=["Internal Scoring"])


@router.post("/score")
def internal_score_transaction(
    payload: TransactionCreateSchema,
    explain: bool = Query(default=False, description="Bắt buộc tính SHAP ngay cả với giao dịch rủi ro LOW"),
    x_internal_api_key: str = Header(..., alias="X-Internal-API-Key"),
    db: Session = Depends(get_db),
):
    """
    {
        func   : internal_score_transaction
        desc   : Endpoint chấm điểm rủi ro trực tiếp cho Core Banking qua API Key (tự upsert TransactionORM đảm bảo FK)
        input  : payload (TransactionCreateSchema), x_internal_api_key (str)
        output : dict — kết quả chấm điểm có cấu trúc rõ ràng
        loop   : 0 loops
    }
    """
    if not hmac.compare_digest(x_internal_api_key.encode(), settings.internal_api_key.encode()):
        raise HTTPException(status_code=403, detail="Xác thực Internal API Key thất bại")

    repo = PostgresTransactionRepository(db)
    history = repo.find_by_account_id(payload.account_id, limit=50)

    # Upsert giao dịch trước khi chấm điểm để ModelPredictionORM & FraudCaseORM thỏa khóa ngoại PostgreSQL
    txn_orm = db.query(TransactionORM).filter_by(transaction_id=payload.transaction_id).first()
    if txn_orm is None:
        txn_kwargs = dict(
            transaction_id=payload.transaction_id,
            account_id=payload.account_id,
            merchant_id=payload.merchant_id,
            amount=payload.amount,
            currency=payload.currency,
            transaction_type=payload.transaction_type,
            channel=payload.channel,
            device_id=payload.device_id,
            status="PENDING",
        )
        if len(payload.transaction_id) <= 36 and not db.query(TransactionORM).filter_by(id=payload.transaction_id).first():
            txn_kwargs["id"] = payload.transaction_id
        txn_orm = TransactionORM(**txn_kwargs)
        db.add(txn_orm)
        db.flush()

    txn_payload = {**payload.model_dump(), "id": txn_orm.id, "created_at": txn_orm.created_at}
    service = ScoringService(db=db, engine=risk_engine_instance)
    risk_score, shap_values, pred = service.score_transaction(txn_payload, history=history, force_shap=explain)
    return {
        "transaction_id": payload.transaction_id,
        "risk_score": risk_score.value,
        "risk_level": risk_score.level.value,
        "fraud_probability": pred.fraud_probability,
        "anomaly_score": pred.anomaly_score,
        "model_version": pred.model_version,
        "shap_mode": "computed" if shap_values else "skipped_low_risk",
        "shap_values": shap_values,
    }
