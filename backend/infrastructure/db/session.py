"""
{
    module : session.py
    desc   : Khởi tạo database engine và quản lý phiên kết nối (session management).
}
"""

import os
from collections.abc import Iterator
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, Session
from backend.infrastructure.db.models.orm_models import Base

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./fraud_platform.db",
)

is_sqlite = "sqlite" in DATABASE_URL
connect_args = {"check_same_thread": False} if is_sqlite else {}
engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=not is_sqlite,
    echo=False,
)

if is_sqlite:
    @event.listens_for(engine, "connect")
    def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
        """Bật kiểm tra khóa ngoại nghiêm ngặt trên SQLite để khớp 100% hành vi PostgreSQL."""
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def init_db() -> None:
    """
    {
        func   : init_db
        desc   : Khởi tạo schema và các bảng database nếu chưa tồn tại
        input  : None
        output : None
        loop   : 0 loops
    }
    """
    Base.metadata.create_all(bind=engine)

def get_db() -> Iterator[Session]:
    """
    {
        func   : get_db
        desc   : Generator dependency cung cấp database session cho API requests
        input  : None
        output : Session
        loop   : 0 loops
    }
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
