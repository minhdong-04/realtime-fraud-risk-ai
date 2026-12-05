"""
{
    module : main.py
    desc   : Điểm chạy chính cho các Asynchronous Event Worker Consumers (Worker Engine).
}
"""

import logging
import time
from backend.infrastructure.db.session import SessionLocal, init_db
from backend.apps.worker.outbox_publisher import OutboxPublisher

logger = logging.getLogger(__name__)


def run_worker_loop(max_cycles: int | None = None, poll_interval: float = 2.0) -> int:
    """
    Vòng lặp nền quét và xuất bản sự kiện từ Transactional Outbox.
    Truyền max_cycles để dừng hữu hạn trong kiểm thử; để None để chạy liên tục ở production.
    """
    init_db()
    logger.info("Worker Engine dang khoi chay Outbox Publisher...")
    total_published = 0
    cycles = 0

    try:
        # { loop-1: quét và xuất bản sự kiện outbox theo chu kỳ }
        while max_cycles is None or cycles < max_cycles:
            db = SessionLocal()
            try:
                count = OutboxPublisher(db).publish_pending_events()
                if count > 0:
                    total_published += count
                    logger.info("Outbox Publisher da xuat ban %d su kien", count)
            finally:
                db.close()

            cycles += 1
            if max_cycles is None or cycles < max_cycles:
                time.sleep(poll_interval)
    except KeyboardInterrupt:
        logger.info("Worker Engine da dung theo tin hieu ngat.")

    return total_published


if __name__ == "__main__":
    run_worker_loop()
