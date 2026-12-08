"""
{
    module : fraud_cases.py
    desc   : Router API Hang cho Fraud Case ho tro Cursor-based Keyset Pagination va mapping chuan (US-01..03).
}
"""

from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_

from backend.infrastructure.db.session import get_db
from backend.infrastructure.db.repositories.postgres_fraud_case_repository import PostgresFraudCaseRepository
from backend.infrastructure.db.models.orm_models import FraudCaseORM, TransactionORM, ModelPredictionORM
from backend.domain.entities.fraud_case import AnalystDecision
from backend.domain.exceptions import DomainError
from backend.services.fraud_case_service import FraudCaseService
from backend.services.scoring_service import ScoringService
from backend.services.sla_monitoring_service import SLAMonitoringService
from backend.apps.api.schemas.fraud_case_schema import (
    ReviewSubmissionSchema,
    FraudCaseResponseSchema,
    PaginatedFraudCasesSchema,
)
from backend.apps.api.dependencies import get_current_user, roles_required

router = APIRouter(prefix="/api/v1/fraud-cases", tags=["Fraud Cases"])


@router.get("", response_model=PaginatedFraudCasesSchema)
def list_fraud_cases(
    level: str | None = Query(default=None, description="HIGH | MEDIUM | ALL"),
    status: str | None = Query(default=None, description="OPEN | ASSIGNED | CLOSED | ALL"),
    cursor: str | None = Query(default=None, description="Con tro thoi gian (created_at_id)"),
    limit: int = Query(default=20, ge=1, le=100, description="So ban ghi moi trang"),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Lay danh sach ca gian lan dung Cursor-based Keyset Pagination O(1) va batch-fetch chong N+1."""
    repo = PostgresFraudCaseRepository(db)
    try:
        cases, next_cursor, has_more, total_count = repo.find_paginated(
            risk_level=level,
            status=status,
            cursor=cursor,
            limit=limit,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Batch-fetch ORM, Transaction va Prediction de loai bo N+1 queries (3 truy van IN co dinh)
    case_ids = [str(c.id) for c in cases]
    orm_map: dict[str, FraudCaseORM] = {}
    txn_map: dict[str, TransactionORM] = {}
    pred_map: dict[str, ModelPredictionORM] = {}

    if case_ids:
        for row in db.query(FraudCaseORM).filter(FraudCaseORM.id.in_(case_ids)).all():
            orm_map[row.id] = row

        raw_txn_ids = {
            orm_map[str(c.id)].transaction_id if str(c.id) in orm_map else str(c.transaction_id)
            for c in cases
        }
        txns = db.query(TransactionORM).filter(
            or_(TransactionORM.id.in_(raw_txn_ids), TransactionORM.transaction_id.in_(raw_txn_ids))
        ).all()
        for t in txns:
            txn_map[t.id] = t
            txn_map[t.transaction_id] = t

        preds = db.query(ModelPredictionORM).filter(
            or_(ModelPredictionORM.transaction_id.in_(raw_txn_ids), ModelPredictionORM.id.in_(raw_txn_ids)),
            ModelPredictionORM.is_shadow.is_(False),
        ).all()
        for p in preds:
            pred_map[p.transaction_id] = p
            pred_map[p.id] = p

    results = []
    # { loop-1: bo sung chi tiet giao dich cho tung fraud case tu map da batch-fetch }
    for c in cases:
        orm_case = orm_map.get(str(c.id))
        raw_txn_id = orm_case.transaction_id if orm_case else str(c.transaction_id)
        txn_orm = txn_map.get(raw_txn_id)
        pred_orm = pred_map.get(raw_txn_id)

        txn_human_id = txn_orm.transaction_id if txn_orm else f"TXN-{str(c.transaction_id)[:8].upper()}"
        r_level = c.risk_score.level.value
        r_score = c.risk_score.value
        c_status = c.status.value
        shap_list = pred_orm.shap_values if pred_orm and pred_orm.shap_values else []

        results.append(
            FraudCaseResponseSchema(
                id=str(c.id),
                transaction_id=txn_human_id,
                transactionId=txn_human_id,
                risk_level=r_level,
                riskLevel=r_level,
                risk_score=r_score,
                riskScore=r_score,
                status=c_status,
                assigned_to=str(c.assigned_to) if c.assigned_to else None,
                assignedTo=str(c.assigned_to) if c.assigned_to else None,
                created_at=c.created_at,
                createdAt=c.created_at.isoformat() if c.created_at else None,
                closed_at=c.closed_at,
                closedAt=c.closed_at.isoformat() if c.closed_at else None,
                transaction={
                    "amount": txn_orm.amount if txn_orm else 0.0,
                    "currency": txn_orm.currency if txn_orm else "VND",
                    "channel": txn_orm.channel if txn_orm else "MOBILE",
                    "created_at": txn_orm.created_at.isoformat() if txn_orm else c.created_at.isoformat(),
                    "account_id": txn_orm.account_id if txn_orm else "acc-default",
                    "merchant_id": txn_orm.merchant_id if txn_orm else "merch-default",
                },
                shap_values=shap_list,
                shapValues=shap_list,
            )
        )

    return PaginatedFraudCasesSchema(
        items=results,
        next_cursor=next_cursor,
        has_more=has_more,
        total_count=total_count,
    )

@router.get("/overdue", response_model=list[FraudCaseResponseSchema])
def get_overdue_fraud_cases(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Lay danh sach cac Fraud Case vi pham SLA 24 gio (BR-06)."""
    sla_service = SLAMonitoringService(db)
    overdue_cases = sla_service.get_overdue_cases()

    # { loop-1: chuyen doi danh sach case qua han sang response schema }
    return [
        FraudCaseResponseSchema(
            id=c.id,
            transaction_id=c.transaction_id,
            transactionId=c.transaction_id,
            risk_level=c.risk_level,
            riskLevel=c.risk_level,
            risk_score=c.risk_score,
            riskScore=c.risk_score,
            status=c.status,
            assigned_to=c.assigned_to,
            assignedTo=c.assigned_to,
            created_at=c.created_at,
            createdAt=c.created_at.isoformat() if c.created_at else None,
            closed_at=c.closed_at,
        )
        for c in overdue_cases
    ]

@router.get("/{id}", response_model=FraudCaseResponseSchema)
def get_fraud_case_detail(
    id: str,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Lay chi tiet ca gian lan cung giai thich dac trung SHAP va lich su 30 ngay (US-02, US-09)."""
    case_orm = db.query(FraudCaseORM).filter_by(id=id).first()
    if not case_orm:
        raise HTTPException(status_code=404, detail="Khong tim thay ca gian lan rui ro")

    raw_txn_id = case_orm.transaction_id
    txn_orm = db.query(TransactionORM).filter(
        or_(TransactionORM.id == raw_txn_id, TransactionORM.transaction_id == raw_txn_id)
    ).first()
    pred_orm = db.query(ModelPredictionORM).filter(
        or_(ModelPredictionORM.transaction_id == raw_txn_id, ModelPredictionORM.id == raw_txn_id),
        ModelPredictionORM.is_shadow.is_(False),
    ).order_by(ModelPredictionORM.created_at.desc()).first()

    txn_human_id = txn_orm.transaction_id if txn_orm else f"TXN-{str(case_orm.transaction_id)[:8].upper()}"
    shap_list = ScoringService.compute_shap_on_demand(db, txn_orm, pred_orm) if (pred_orm or txn_orm) else []

    history = []
    if txn_orm:
        hist_rows = (
            db.query(TransactionORM)
            .filter_by(account_id=txn_orm.account_id)
            .order_by(TransactionORM.created_at.desc())
            .limit(20)
            .all()
        )
        # { loop-1: dinh dang lich su giao dich tai khoan }
        history = [
            {
                "id": r.id,
                "amount": r.amount,
                "currency": r.currency,
                "channel": r.channel,
                "status": r.status,
                "created_at": r.created_at.isoformat(),
            }
            for r in hist_rows
        ]

    return FraudCaseResponseSchema(
        id=case_orm.id,
        transaction_id=txn_human_id,
        transactionId=txn_human_id,
        risk_level=case_orm.risk_level,
        riskLevel=case_orm.risk_level,
        risk_score=case_orm.risk_score,
        riskScore=case_orm.risk_score,
        status=case_orm.status,
        assigned_to=case_orm.assigned_to,
        assignedTo=case_orm.assigned_to,
        created_at=case_orm.created_at,
        createdAt=case_orm.created_at.isoformat() if case_orm.created_at else None,
        closed_at=case_orm.closed_at,
        closedAt=case_orm.closed_at.isoformat() if case_orm.closed_at else None,
        transaction={
            "amount": txn_orm.amount if txn_orm else 0.0,
            "currency": txn_orm.currency if txn_orm else "VND",
            "channel": txn_orm.channel if txn_orm else "MOBILE",
            "created_at": txn_orm.created_at.isoformat() if txn_orm else case_orm.created_at.isoformat(),
            "account_id": txn_orm.account_id if txn_orm else "acc-default",
            "merchant_id": txn_orm.merchant_id if txn_orm else "merch-default",
        },
        shap_values=shap_list,
        shapValues=shap_list,
        history=history,
    )

@router.post("/{id}/assign")
def assign_fraud_case(
    id: str,
    db: Session = Depends(get_db),
    current_user=Depends(roles_required("ANALYST")),
):
    """Nhan phan cong Case cho Analyst hien tai dang dang nhap."""
    try:
        case_uuid = UUID(id)
    except ValueError:
        raise HTTPException(status_code=400, detail="ID ca gian lan khong hop le")

    repo = PostgresFraudCaseRepository(db)
    service = FraudCaseService(repo=repo, db=db)
    try:
        service.assign_case(case_id=case_uuid, analyst_id=UUID(current_user.id))
        return {"message": "Nhan phan cong ca kiem duyet thanh cong", "assigned_to": str(current_user.id)}
    except (ValueError, DomainError) as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

@router.post("/{id}/review")
def submit_case_review(
    id: str,
    payload: ReviewSubmissionSchema,
    db: Session = Depends(get_db),
    current_user=Depends(roles_required("ANALYST")),
):
    """Gui ket qua danh gia kiem tra ca gian lan cua Analyst (US-03)."""
    try:
        case_uuid = UUID(id)
    except ValueError:
        raise HTTPException(status_code=400, detail="ID ca gian lan khong hop le")

    repo = PostgresFraudCaseRepository(db)
    service = FraudCaseService(repo=repo, db=db)
    try:
        decision_enum = AnalystDecision(payload.decision)
        new_status = service.submit_review(
            case_id=case_uuid,
            analyst_id=UUID(current_user.id),
            decision=decision_enum,
            reason=payload.reason,
        )
        return {"message": "Gui ket qua danh gia kiem tra thanh cong", "status": new_status.value}
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except DomainError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
