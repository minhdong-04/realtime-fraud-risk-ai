"""
{
    module : outbox_publisher.py
    desc   : Tiến trình nền xuất bản sự kiện từ Transactional Outbox lên Kafka / event bus và đánh dấu đã phát.
}
"""

import json
import logging
import os
from typing import Any

from sqlalchemy.orm import Session
from backend.infrastructure.db.repositories.postgres_outbox_repository import PostgresOutboxRepository

logger = logging.getLogger(__name__)
KAFKA_BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")


class OutboxPublisher:
    """Publisher đọc sự kiện outbox PENDING, phát lên Kafka hoặc in-memory bus và đánh dấu PUBLISHED."""

    def __init__(self, db: Session) -> None:
        self._repo = PostgresOutboxRepository(db)
        self._producer = None

    async def _get_producer(self) -> Any:
        if self._producer is not None:
            return self._producer
        try:
            from aiokafka import AIOKafkaProducer
            self._producer = AIOKafkaProducer(
                bootstrap_servers=KAFKA_BOOTSTRAP,
                value_serializer=lambda v: json.dumps(v).encode("utf-8"),
            )
            await self._producer.start()
            logger.info("OutboxPublisher da ket noi Kafka tai %s", KAFKA_BOOTSTRAP)
        except ImportError:
            logger.warning("aiokafka chua cai dat — su dung in-memory event bus")
        except Exception as exc:
            logger.error("Loi ket noi Kafka Producer: %s", exc)
        return self._producer

    async def publish_pending_events_async(self) -> int:
        events = self._repo.fetch_pending(limit=20)
        producer = await self._get_producer()
        published_count = 0
        # { loop-1: phát từng sự kiện lên Kafka topic và đánh dấu PUBLISHED }
        for evt in events:
            topic = evt.get("event_type", "unknown")
            payload = evt.get("payload", {})
            if producer:
                try:
                    await producer.send_and_wait(topic, payload)
                except Exception as exc:
                    logger.error("Loi gui event len Kafka: %s", exc)
                    continue
            self._repo.mark_published(evt["id"])
            published_count += 1
        return published_count

    def publish_pending_events(self) -> int:
        from backend.infrastructure.messaging.event_bus import event_bus
        events = self._repo.fetch_pending(limit=20)
        published_count = 0
        for evt in events:
            event_bus.publish(evt.get("event_type", "unknown"), evt.get("payload", {}))
            self._repo.mark_published(evt["id"])
            published_count += 1
        return published_count
