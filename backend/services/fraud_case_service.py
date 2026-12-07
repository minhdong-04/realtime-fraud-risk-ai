"""
{
    module : fraud_case_service.py
    desc   : Application Service quản lý danh sách Fraud Case và quy trình kiểm tra của Analyst.
}
"""

from uuid import UUID
from sqlalchemy.orm import Session

from backend.domain.entities.fraud_case import FraudCase, AnalystDecision, CaseStatus
from backend.domain.repositories.i_fraud_case_repository import IFraudCaseRepository
from backend.domain.exceptions import CaseAlreadyClosedError
from backend.infrastructure.db.models.orm_models import AnalystReviewORM, FraudLabelORM, AuditLogORM, FraudCaseORM

class FraudCaseService:
    """
    {
        class  : FraudCaseService
        desc   : Application service xử lý hàng chờ review, phân công ca và gửi kết quả của Analyst
    }
    """

    def __init__(self, db: Session, repo: IFraudCaseRepository | None = None) -> None:
        self._db = db
        if repo is None:
            from backend.infrastructure.db.repositories.postgres_fraud_case_repository import PostgresFraudCaseRepository
            self._repo = PostgresFraudCaseRepository(db)
        else:
            self._repo = repo

    def get_review_queue(self, level: str | None = None, status: str | None = None) -> list[FraudCase]:
        """
        {
            func   : get_review_queue
            desc   : Lấy hàng chờ ca gian lận cần review sắp xếp theo risk_score giảm dần (US-01)
            input  : level (str | None), status (str | None)
            output : list[FraudCase]
            loop   : 0 loops
        }
        """
        target_status = status if status and status != "ALL" else "OPEN"
        return self._repo.find_all(status=target_status, limit=100)

    def assign_case(self, case_id: UUID, analyst_id: UUID) -> None:
        """Phân công case cho analyst"""
        case = self._repo.find_by_id(case_id)
        if not case:
            raise ValueError(f"Không tìm thấy fraud case {case_id}")
        case.assign(analyst_id)
        self._repo.save(case)

    def create_case_if_high_risk(self, transaction_id: str, risk_level: str, risk_score: int) -> FraudCaseORM | None:
        """Tự động mở Fraud Case khi rủi ro HIGH (BR-04)"""
        if risk_level == "HIGH":
            case_orm = FraudCaseORM(
                transaction_id=transaction_id,
                risk_level="HIGH",
                risk_score=risk_score,
                status="OPEN",
            )
            self._db.add(case_orm)
            self._db.commit()
            return case_orm
        return None

    def submit_review(
        self,
        case_id: UUID,
        analyst_id: UUID,
        decision: AnalystDecision,
        reason: str,
    ) -> CaseStatus:
        """
        {
            func   : submit_review
            desc   : Gửi kết quả đánh giá của Analyst cho một ca rủi ro (US-03)
            input  : case_id (UUID), analyst_id (UUID), decision (AnalystDecision), reason (str)
            output : None
            loop   : 0 loops
            throws : ValueError nếu reason ngắn hơn 10 ký tự, CaseAlreadyClosedError nếu ca đã closed
        }
        """
        if not reason or len(reason.strip()) < 10:
            raise ValueError("Lý do giải trình là bắt buộc và phải có ít nhất 10 ký tự")

        # Khóa hàng trên PostgreSQL (FOR UPDATE) để chặn tranh chấp 2 Analyst duyệt trùng 1 ca
        locked_orm = (
            self._db.query(FraudCaseORM)
            .filter_by(id=str(case_id))
            .with_for_update()
            .first()
        )
        case = self._repo.find_by_id(case_id)
        if not case:
            raise ValueError(f"Không tìm thấy fraud case {case_id}")

        if (locked_orm and locked_orm.status == CaseStatus.CLOSED.value) or case.status == CaseStatus.CLOSED:
            raise CaseAlreadyClosedError(f"Fraud case {case_id} đã được đóng trước đó")

        raw_txn_id = locked_orm.transaction_id if locked_orm else str(case.transaction_id)
        before_state = {"status": case.status.value, "assigned_to": str(case.assigned_to) if case.assigned_to else None}
        case.assign(analyst_id)
        if decision == AnalystDecision.NEED_MORE_INFO:
            case.mark_under_review()
        else:
            case.close()

        try:
            from backend.infrastructure.db.repositories.postgres_fraud_case_repository import PostgresFraudCaseRepository
            if isinstance(self._repo, PostgresFraudCaseRepository):
                self._repo.save(case, commit=False)
            else:
                self._repo.save(case)

            self._db.add(AnalystReviewORM(
                case_id=str(case.id),
                analyst_id=str(analyst_id),
                decision=decision.value,
                reason=reason.strip(),
            ))

            if decision in (AnalystDecision.CONFIRMED_FRAUD, AnalystDecision.LEGITIMATE):
                label_val = 1 if decision == AnalystDecision.CONFIRMED_FRAUD else 0
                existing_label = self._db.query(FraudLabelORM).filter_by(transaction_id=raw_txn_id).first()
                if existing_label:
                    existing_label.label = label_val
                    existing_label.source = "ANALYST_REVIEW"
                else:
                    self._db.add(FraudLabelORM(transaction_id=raw_txn_id, label=label_val, source="ANALYST_REVIEW"))

            self._db.add(AuditLogORM(
                actor_id=str(analyst_id),
                actor_type="USER",
                action="SUBMIT_REVIEW",
                resource_type="fraud_case",
                resource_id=str(case.id),
                before_state=before_state,
                after_state={"status": case.status.value, "decision": decision.value, "reason": reason.strip()},
            ))
            self._db.commit()
        except Exception:
            self._db.rollback()
            raise
        return case.status
