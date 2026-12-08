"""
{
    module : analytics_service.py
    desc   : Application Service tính toán chỉ số thống kê Dashboard bằng SQL GROUP BY (loại trừ bản ghi shadow).
}
"""

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.infrastructure.db.models.orm_models import (
    AnalystReviewORM,
    FraudCaseORM,
    ModelPredictionORM,
    TransactionORM,
)


class AnalyticsService:
    """Application service tính toán các chỉ số KPI cho Risk Manager và ML Engineer."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_dashboard_metrics(self) -> dict[str, Any]:
        """Tính chỉ số KPI và xu hướng 14 ngày tổng hợp trực tiếp trong SQL (US-04, BR-08)."""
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
        # FPR chuẩn = FP / (FP + TN), với tập giao dịch không gian lận = total_txns - confirmed_frauds
        non_fraud_txns = max(0, total_txns - confirmed_frauds)
        fp_rate = round((legit_reviews / non_fraud_txns) * 100, 2) if non_fraud_txns > 0 else 0.0

        # Chỉ đếm dự đoán Champion (is_shadow == False) để không nhân đôi phân bố rủi ro
        level_rows = (
            self._db.query(ModelPredictionORM.risk_level, func.count(ModelPredictionORM.id))
            .filter(ModelPredictionORM.is_shadow.is_(False))
            .group_by(ModelPredictionORM.risk_level)
            .all()
        )
        level_counts = {lvl: int(cnt) for lvl, cnt in level_rows}
        risk_distribution = [
            {"level": "HIGH", "count": level_counts.get("HIGH", 0), "color": "#EF4444"},
            {"level": "MEDIUM", "count": level_counts.get("MEDIUM", 0), "color": "#F59E0B"},
            {"level": "LOW", "count": level_counts.get("LOW", 0), "color": "#10B981"},
        ]

        # Gom nhóm lưu lượng & quyết định theo ngày trực tiếp trên SQL (tương thích SQLite & PostgreSQL)
        daily_volume: dict[str, int] = defaultdict(int)
        daily_confirmed: dict[str, int] = defaultdict(int)
        daily_legit: dict[str, int] = defaultdict(int)

        txn_day = func.date(TransactionORM.created_at)
        for day_val, cnt in (
            self._db.query(txn_day, func.count(TransactionORM.id))
            .filter(TransactionORM.created_at >= window_start)
            .group_by(txn_day)
            .all()
        ):
            if day_val is not None:
                daily_volume[str(day_val)] = int(cnt)

        rev_day = func.date(AnalystReviewORM.created_at)
        for day_val, decision, cnt in (
            self._db.query(rev_day, AnalystReviewORM.decision, func.count(AnalystReviewORM.id))
            .filter(AnalystReviewORM.created_at >= window_start)
            .group_by(rev_day, AnalystReviewORM.decision)
            .all()
        ):
            if day_val is None:
                continue
            key = str(day_val)
            if decision == "CONFIRMED_FRAUD":
                daily_confirmed[key] += int(cnt)
            elif decision == "LEGITIMATE":
                daily_legit[key] += int(cnt)

        trend = []
        # { loop-1: ghép chuỗi 14 ngày liên tục, ngày không phát sinh có volume = 0 }
        for i in range(13, -1, -1):
            date_str = (today_start - timedelta(days=i)).strftime("%Y-%m-%d")
            vol = daily_volume[date_str]
            conf = daily_confirmed[date_str]
            legit = daily_legit[date_str]
            day_non_fraud = max(0, vol - conf)
            trend.append({
                "date": date_str,
                "fraud_rate": round((conf / vol) * 100, 2) if vol > 0 else 0.0,
                "fp_rate": round((legit / day_non_fraud) * 100, 2) if day_non_fraud > 0 else 0.0,
                "volume": vol,
                "reviewed": conf + legit,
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
