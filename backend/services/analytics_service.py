"""
{
    module : analytics_service.py
    desc   : Application Service tính toán chỉ số thống kê Dashboard từ dữ liệu SQL thực tế.
}
"""

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.infrastructure.db.models.orm_models import (
    TransactionORM, FraudCaseORM, AnalystReviewORM, ModelPredictionORM
)


class AnalyticsService:
    """
    {
        class  : AnalyticsService
        desc   : Application service tính toán các chỉ số KPI cho Risk Manager và ML Engineer
    }
    """

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_dashboard_metrics(self) -> dict[str, Any]:
        """
        {
            func   : get_dashboard_metrics
            desc   : Tính toán chỉ số KPI và xu hướng 14 ngày thực tế từ CSDL (US-04)
            input  : None
            output : dict — { fraud_rate, fp_rate, cases_reviewed_today, risk_distribution, trend }
            loop   : 2 loops — tổng hợp thống kê theo từng ngày trong 14 ngày gần nhất
        }
        """
        now = datetime.now(timezone.utc)
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        window_start = today_start - timedelta(days=13)

        total_txns = self._db.query(func.count(TransactionORM.id)).scalar() or 0
        total_cases = self._db.query(func.count(FraudCaseORM.id)).scalar() or 0
        confirmed_frauds = (
            self._db.query(func.count(AnalystReviewORM.id))
            .filter(AnalystReviewORM.decision == "CONFIRMED_FRAUD")
            .scalar() or 0
        )
        legit_reviews = (
            self._db.query(func.count(AnalystReviewORM.id))
            .filter(AnalystReviewORM.decision == "LEGITIMATE")
            .scalar() or 0
        )
        cases_today = (
            self._db.query(func.count(AnalystReviewORM.id))
            .filter(AnalystReviewORM.created_at >= today_start)
            .scalar() or 0
        )

        fraud_rate = round((confirmed_frauds / total_txns) * 100, 2) if total_txns > 0 else 0.0
        total_reviews = confirmed_frauds + legit_reviews
        fp_rate = round((legit_reviews / total_reviews) * 100, 2) if total_reviews > 0 else 0.0

        high_count = self._db.query(func.count(ModelPredictionORM.id)).filter(ModelPredictionORM.risk_level == "HIGH").scalar() or 0
        med_count = self._db.query(func.count(ModelPredictionORM.id)).filter(ModelPredictionORM.risk_level == "MEDIUM").scalar() or 0
        low_count = self._db.query(func.count(ModelPredictionORM.id)).filter(ModelPredictionORM.risk_level == "LOW").scalar() or 0

        risk_distribution = [
            {"level": "HIGH", "count": high_count, "color": "#EF4444"},
            {"level": "MEDIUM", "count": med_count, "color": "#F59E0B"},
            {"level": "LOW", "count": low_count, "color": "#10B981"},
        ]

        # Truy vấn dữ liệu 14 ngày thực tế (tương thích cả SQLite lẫn PostgreSQL)
        daily_volume: dict[str, int] = defaultdict(int)
        daily_confirmed: dict[str, int] = defaultdict(int)
        daily_legit: dict[str, int] = defaultdict(int)

        txn_rows = (
            self._db.query(TransactionORM.created_at)
            .filter(TransactionORM.created_at >= window_start)
            .all()
        )
        # { loop-1: gom nhóm lưu lượng giao dịch theo ngày }
        for (created_at,) in txn_rows:
            if created_at is not None:
                daily_volume[created_at.strftime("%Y-%m-%d")] += 1

        review_rows = (
            self._db.query(AnalystReviewORM.created_at, AnalystReviewORM.decision)
            .filter(AnalystReviewORM.created_at >= window_start)
            .all()
        )
        for created_at, decision in review_rows:
            if created_at is None:
                continue
            day_key = created_at.strftime("%Y-%m-%d")
            if decision == "CONFIRMED_FRAUD":
                daily_confirmed[day_key] += 1
            elif decision == "LEGITIMATE":
                daily_legit[day_key] += 1

        trend = []
        # { loop-2: tính tỷ lệ gian lận, tỷ lệ báo động giả và lưu lượng thực từng ngày }
        for i in range(13, -1, -1):
            date_str = (today_start - timedelta(days=i)).strftime("%Y-%m-%d")
            vol = daily_volume[date_str]
            conf = daily_confirmed[date_str]
            legit = daily_legit[date_str]
            rev_total = conf + legit
            trend.append({
                "date": date_str,
                "fraud_rate": round((conf / vol) * 100, 2) if vol > 0 else 0.0,
                "fp_rate": round((legit / rev_total) * 100, 2) if rev_total > 0 else 0.0,
                "volume": vol,
            })

        return {
            "fraud_rate": fraud_rate,
            "fp_rate": fp_rate,
            "cases_reviewed_today": cases_today,
            "total_cases": total_cases,
            "total_transactions": total_txns,
            "risk_distribution": risk_distribution,
            "trend": trend,
        }
