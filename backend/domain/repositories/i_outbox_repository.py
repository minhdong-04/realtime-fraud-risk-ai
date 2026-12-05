"""
{
    module : i_outbox_repository.py
    desc   : Interface cho Repository quản lý Transactional Outbox (Domain Layer).
}
"""

from abc import ABC, abstractmethod
from typing import Any


class IOutboxRepository(ABC):
    """Domain interface định nghĩa việc lưu, lấy và xác nhận xuất bản sự kiện Transactional Outbox."""

    @abstractmethod
    def enqueue(self, event_type: str, aggregate_id: str, payload: dict[str, Any]) -> None:
        """Thêm một sự kiện mới vào hàng đợi outbox cùng phiên làm việc DB transaction."""
        ...

    @abstractmethod
    def fetch_pending(self, limit: int = 50) -> list[dict[str, Any]]:
        """Lấy danh sách các sự kiện chưa được xuất bản tới Kafka."""
        ...

    @abstractmethod
    def mark_published(self, event_id: str) -> None:
        """Đánh dấu sự kiện outbox đã được xuất bản thành công để tránh gửi lặp."""
        ...
