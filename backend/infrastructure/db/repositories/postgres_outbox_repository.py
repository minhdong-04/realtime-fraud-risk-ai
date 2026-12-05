"""
{
    module : postgres_outbox_repository.py
    desc   : Cài đặt thực tế của IOutboxRepository trên bảng riêng outbox_events (không ghi lẫn vào audit_logs).
}
"""

from datetime import datetime, timezone
from typing import Any
from sqlalchemy.orm import Session
from backend.domain.repositories.i_outbox_repository import IOutboxRepository
from backend.infrastructure.db.models.orm_models import OutboxEventORM


class PostgresOutboxRepository(IOutboxRepository):
    """Repository quản lý các sự kiện Transactional Outbox trên bảng outbox_events."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def enqueue(self, event_type: str, aggregate_id: str, payload: dict[str, Any]) -> None:
        """Lưu sự kiện mới vào bảng outbox_events trong cùng DB session."""
        orm = OutboxEventORM(
            event_type=event_type,
            aggregate_id=aggregate_id,
            payload=payload,
            status="PENDING",
        )
        self._db.add(orm)

    def fetch_pending(self, limit: int = 50) -> list[dict[str, Any]]:
        """Truy vấn các sự kiện outbox đang ở trạng thái PENDING theo thứ tự thời gian."""
        rows = (
            self._db.query(OutboxEventORM)
            .filter_by(status="PENDING")
            .order_by(OutboxEventORM.created_at.asc())
            .limit(limit)
            .all()
        )
        # { loop-1: định dạng danh sách sự kiện outbox }
        return [
            {"id": r.id, "event_type": r.event_type, "aggregate_id": r.aggregate_id, "payload": r.payload}
            for r in rows
        ]

    def mark_published(self, event_id: str) -> None:
        """Đánh dấu sự kiện đã được xuất bản để không gửi trùng lặp ở chu kỳ tiếp theo."""
        row = self._db.query(OutboxEventORM).filter_by(id=event_id).first()
        if row:
            row.status = "PUBLISHED"
            row.published_at = datetime.now(timezone.utc)
            self._db.commit()
