"""
{
    module : websocket.py
    desc   : Router API WebSocket đẩy thông báo ca rủi ro mới có xác thực JWT (US-01 AC-01-06).
}
"""

import asyncio
import logging
from typing import Any
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from backend.core.security import TokenValidationError, decode_access_token
from backend.core.settings import settings
from backend.infrastructure.db.models.orm_models import UserORM
from backend.infrastructure.db.session import SessionLocal

logger = logging.getLogger(__name__)
router = APIRouter(tags=["WebSocket"])
MAX_SOCKETS_PER_USER = 10


class ConnectionManager:
    """Quản lý kết nối WebSocket có giới hạn theo người dùng và hỗ trợ broadcast đa luồng."""

    def __init__(self) -> None:
        self.active_connections: list[WebSocket] = []
        self._user_sockets: dict[str, set[WebSocket]] = {}
        self._main_loop: asyncio.AbstractEventLoop | None = None

    def set_event_loop(self, loop: asyncio.AbstractEventLoop | None) -> None:
        """Ghi nhận event loop chính của FastAPI để sync endpoint vẫn broadcast được."""
        self._main_loop = loop

    async def connect(self, websocket: WebSocket, subject: str = "anon", subprotocol: str | None = None) -> bool:
        bucket = self._user_sockets.setdefault(subject, set())
        if len(bucket) >= MAX_SOCKETS_PER_USER:
            await websocket.close(code=1008, reason="Too many concurrent WebSocket connections")
            return False
        await websocket.accept(subprotocol=subprotocol)
        self.active_connections.append(websocket)
        bucket.add(websocket)
        return True

    def disconnect(self, websocket: WebSocket, subject: str | None = None) -> None:
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        if subject and subject in self._user_sockets:
            self._user_sockets[subject].discard(websocket)
            if not self._user_sockets[subject]:
                self._user_sockets.pop(subject, None)
        else:
            for key in list(self._user_sockets.keys()):
                self._user_sockets[key].discard(websocket)
                if not self._user_sockets[key]:
                    self._user_sockets.pop(key, None)

    async def broadcast(self, message: dict[str, Any]) -> None:
        """Phát dữ liệu JSON tới tất cả client đã kết nối và dọn socket đã đóng."""
        stale: list[WebSocket] = []
        # { loop-1: phát thông điệp sự kiện tới tất cả kết nối WebSocket }
        for connection in list(self.active_connections):
            try:
                await connection.send_json(message)
            except Exception:
                stale.append(connection)
        for conn in stale:
            self.disconnect(conn)

    def broadcast_threadsafe(self, message: dict[str, Any]) -> bool:
        """Phát broadcast an toàn từ cả async loop lẫn sync FastAPI threadpool."""
        if not self.active_connections:
            return False
        try:
            running = asyncio.get_running_loop()
            running.create_task(self.broadcast(message))
            return True
        except RuntimeError:
            pass
        if self._main_loop and self._main_loop.is_running():
            asyncio.run_coroutine_threadsafe(self.broadcast(message), self._main_loop)
            return True
        return False


ws_manager = ConnectionManager()


def _extract_ws_token(websocket: WebSocket) -> tuple[str | None, str | None]:
    """Trích xuất JWT từ header Authorization, Sec-WebSocket-Protocol (bearer.<jwt>) hoặc ?token=."""
    auth = websocket.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip(), None
    proto_hdr = websocket.headers.get("sec-websocket-protocol", "")
    for item in (p.strip() for p in proto_hdr.split(",") if p.strip()):
        if item.startswith("bearer.") and len(item) > 7:
            return item[7:], item
    token = websocket.query_params.get("token")
    if token:
        return token, None
    return None, None


def _user_exists(email: str) -> bool:
    db = SessionLocal()
    try:
        return db.query(UserORM.id).filter_by(email=email).first() is not None
    finally:
        db.close()


@router.websocket("/ws/fraud-cases")
async def websocket_fraud_cases(websocket: WebSocket):
    """Endpoint WebSocket đẩy ca rủi ro mới tới Analyst Dashboard (yêu cầu JWT & user hợp lệ)."""
    token, accepted_proto = _extract_ws_token(websocket)
    if not token:
        await websocket.close(code=1008, reason="Missing authentication token")
        return

    try:
        claims = decode_access_token(token, settings)
    except TokenValidationError:
        await websocket.close(code=1008, reason="Invalid or expired token")
        return

    if not _user_exists(claims.subject):
        await websocket.close(code=1008, reason="User no longer active")
        return

    if not await ws_manager.connect(websocket, subject=claims.subject, subprotocol=accepted_proto):
        return
    try:
        # { loop-1: duy trì luồng kết nối WebSocket }
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket, subject=claims.subject)
