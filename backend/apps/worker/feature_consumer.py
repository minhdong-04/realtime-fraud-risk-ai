"""
{
    module : feature_consumer.py
    desc   : Worker Consumer lắng nghe transaction.created để tính toán 16 đặc trưng online.
}
"""

from datetime import datetime, timezone
from typing import Any
from backend.ml.features.feature_vector import extract_online_features


class FeatureConsumer:
    """Worker lắng nghe sự kiện tạo giao dịch và tính vector 16 đặc trưng real-time."""

    def process_event(self, event_data: dict[str, Any]) -> dict[str, float]:
        """Xử lý sự kiện transaction.created và tính đầy đủ 16 đặc trưng online."""
        return extract_online_features(
            amount=float(event_data.get("amount", 0.0)),
            created_at=event_data.get("created_at") or datetime.now(timezone.utc),
            device_id=event_data.get("device_id"),
            merchant_id=event_data.get("merchant_id"),
            history=event_data.get("history") or [],
        )
