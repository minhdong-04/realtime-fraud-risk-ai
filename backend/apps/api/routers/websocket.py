"""
{
    module : websocket.py
    desc   : Router API WebSocket đẩy thông báo ca rủi ro mới có xác thực JWT (US-01 AC-01-06).
}
"""

from typing import Any
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from backend.core.security import TokenValidationError, decode_access_token
from backend.core.settings import settings

router = APIRouter(tags=["WebSocket"])


class ConnectionManager:
    """Quản lý các kết nối WebSocket đang hoạt động của giao diện Analyst Dashboard."""

    def __init__(self) -> None:
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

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


ws_manager = ConnectionManager()


def _extract_ws_token(websocket: WebSocket) -> str | None:
    """Trích xuất JWT từ query ?token= hoặc header Authorization: Bearer."""
    token = websocket.query_params.get("token")
    if token:
        return token
    auth = websocket.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return None


@router.websocket("/ws/fraud-cases")
async def websocket_fraud_cases(websocket: WebSocket):
    """Endpoint WebSocket đẩy ca rủi ro mới tới Analyst Dashboard (yêu cầu JWT hợp lệ)."""
    token = _extract_ws_token(websocket)
    if not token:
        await websocket.close(code=1008, reason="Missing authentication token")
        return

    try:
        decode_access_token(token, settings)
    except TokenValidationError:
        await websocket.close(code=1008, reason="Invalid or expired token")
        return

    await ws_manager.connect(websocket)
    try:
        # { loop-1: duy trì luồng kết nối WebSocket }
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
