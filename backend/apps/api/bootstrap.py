"""
{
    module : bootstrap.py
    desc   : Khởi tạo idempotent tài khoản đầu tiên (khi bảng users rỗng) và bộ quy tắc rủi ro mặc định khi chạy Docker/Production.
}
"""

import logging
import os

from backend.core.security import hash_password
from backend.infrastructure.db.models.orm_models import UserORM
from backend.infrastructure.db.session import SessionLocal
from backend.services.rule_engine_service import RuleEngineService

logger = logging.getLogger(__name__)

_DEFAULT_USERS = (
    ("analyst@fraud-platform.com", "ANALYST"),
    ("manager@fraud-platform.com", "MANAGER"),
    ("mlengineer@fraud-platform.com", "ML_ENGINEER"),
)


def bootstrap_initial_data() -> None:
    """Seed tài khoản khởi tạo nếu DB chưa có user và đã cấu hình DEMO_PASSWORD/BOOTSTRAP_ADMIN_PASSWORD."""
    db = SessionLocal()
    try:
        RuleEngineService(db).list_rules(seed_if_empty=True)
        if db.query(UserORM.id).first() is not None:
            return

        seed_password = os.getenv("DEMO_PASSWORD") or os.getenv("BOOTSTRAP_ADMIN_PASSWORD")
        if not seed_password:
            logger.warning("Bang users dang rong va chua dat DEMO_PASSWORD/BOOTSTRAP_ADMIN_PASSWORD.")
            return

        pw_hash = hash_password(seed_password)
        for email, role in _DEFAULT_USERS:
            db.add(UserORM(email=email, hashed_password=pw_hash, role=role))
        db.commit()
        logger.info("Da khoi tao 3 tai khoan mac dinh (ANALYST/MANAGER/ML_ENGINEER) cho moi truong moi.")
    finally:
        db.close()


if __name__ == "__main__":
    bootstrap_initial_data()
