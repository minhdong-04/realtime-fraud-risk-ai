"""
{
    module : report_service.py
    desc   : Application Service tạo và xuất báo cáo CSV giao dịch, điểm rủi ro và quyết định kiểm duyệt.
}
"""

import csv
from datetime import datetime, timedelta, timezone
import io
from sqlalchemy.orm import Session
from backend.infrastructure.db.models.orm_models import (
    AnalystReviewORM,
    FraudCaseORM,
    ModelPredictionORM,
    TransactionORM,
)


class ReportService:
    """
    {
        class  : ReportService
        desc   : Service tạo báo cáo dữ liệu định dạng CSV phục vụ kiểm toán và xuất báo cáo
    }
    """

    def __init__(self, db: Session) -> None:
        self._db = db

    def export_csv_report(self, days: int = 30) -> str:
        """
        {
            func   : export_csv_report
            desc   : Xuất danh sách giao dịch, điểm rủi ro và quyết định kiểm duyệt trong N ngày gần nhất
            input  : days (int) — số ngày lọc dữ liệu (tối thiểu 1)
            output : (str) — nội dung CSV đầy đủ
            loop   : 1 loop — ghi các dòng dữ liệu giao dịch đã ghép dự đoán và quyết định
        }
        """
        cutoff = datetime.now(timezone.utc) - timedelta(days=max(1, days))
        txns = (
            self._db.query(TransactionORM)
            .filter(TransactionORM.created_at >= cutoff)
            .order_by(TransactionORM.created_at.desc())
            .limit(1000)
            .all()
        )

        txn_keys = {t.id for t in txns} | {t.transaction_id for t in txns}
        pred_map: dict[str, ModelPredictionORM] = {}
        case_map: dict[str, FraudCaseORM] = {}
        review_map: dict[str, AnalystReviewORM] = {}

        if txn_keys:
            preds = (
                self._db.query(ModelPredictionORM)
                .filter(
                    ModelPredictionORM.transaction_id.in_(txn_keys),
                    ModelPredictionORM.is_shadow.is_(False),
                )
                .order_by(ModelPredictionORM.created_at.asc())
                .all()
            )
            for p in preds:
                pred_map[p.transaction_id] = p

            cases = (
                self._db.query(FraudCaseORM)
                .filter(FraudCaseORM.transaction_id.in_(txn_keys))
                .all()
            )
            for c in cases:
                case_map[c.transaction_id] = c

            case_ids = [c.id for c in cases]
            if case_ids:
                reviews = (
                    self._db.query(AnalystReviewORM)
                    .filter(AnalystReviewORM.case_id.in_(case_ids))
                    .order_by(AnalystReviewORM.created_at.asc())
                    .all()
                )
                for r in reviews:
                    review_map[r.case_id] = r

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "Transaction ID", "Account ID", "Amount", "Currency", "Channel",
            "Status", "Risk Score", "Risk Level", "Fraud Probability",
            "Analyst Decision", "Review Reason", "Created At",
        ])

        # { loop-1: ghi từng giao dịch kèm điểm rủi ro và kết quả thẩm định ra dòng CSV (chống CSV Injection) }
        for t in txns:
            pred = pred_map.get(t.id) or pred_map.get(t.transaction_id)
            case = case_map.get(t.id) or case_map.get(t.transaction_id)
            review = review_map.get(case.id) if case else None
            writer.writerow([
                _safe_csv_cell(t.transaction_id),
                _safe_csv_cell(t.account_id),
                t.amount,
                _safe_csv_cell(t.currency),
                _safe_csv_cell(t.channel),
                _safe_csv_cell(t.status),
                pred.risk_score if pred else "",
                _safe_csv_cell(pred.risk_level) if pred else "",
                round(pred.fraud_probability, 4) if pred else "",
                _safe_csv_cell(review.decision) if review else "",
                _safe_csv_cell(review.reason) if review else "",
                t.created_at.isoformat() if t.created_at else "",
            ])

        return output.getvalue()


def _safe_csv_cell(value: object) -> str:
    """Chống lỗ hổng CSV Formula Injection (CWE-1236) khi mở báo cáo bằng Excel/LibreOffice."""
    text = "" if value is None else str(value)
    stripped = text.lstrip(" ")
    if stripped and stripped[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{text}"
    return text
