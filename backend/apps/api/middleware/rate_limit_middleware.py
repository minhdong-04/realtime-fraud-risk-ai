"""
{
    module : rate_limit_middleware.py
    desc   : Middleware kiểm tra giới hạn tần suất gọi API (1000 req/min/token) dùng Redis singleton.
}
"""

import hashlib
import os
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from backend.core.security import TokenValidationError, decode_access_token
from backend.core.settings import settings
from backend.infrastructure.cache.rate_limiter import RateLimiter
from backend.infrastructure.cache.redis_adapter import get_shared_redis_adapter

_api_limit = max(1, int(os.getenv("RATE_LIMIT_MAX_REQUESTS", "1000")))
rate_limiter = RateLimiter(cache_adapter=get_shared_redis_adapter(), max_requests=_api_limit, window_seconds=60)
login_rate_limiter = RateLimiter(cache_adapter=get_shared_redis_adapter(), max_requests=60, window_seconds=60)


def _rate_limit_key(request: Request) -> str:
    """Xác định khóa giới hạn an toàn: /login luôn theo IP; các route khác chỉ tách theo JWT hợp lệ."""
    client_ip = request.client.host if request.client else "127.0.0.1"
    if request.url.path == "/api/v1/auth/login":
        return f"login:{client_ip}"

    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        try:
            claims = decode_access_token(token, settings)
            digest = hashlib.sha256(claims.subject.encode("utf-8")).hexdigest()[:24]
            return f"sub:{digest}"
        except TokenValidationError:
            pass
    return f"ip:{client_ip}"


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Middleware chặn request vượt giới hạn tần suất (trả HTTP 429) mà không tin cậy header giả."""

    async def dispatch(self, request: Request, call_next) -> Response:
        if request.url.path in ["/health", "/docs", "/openapi.json", "/metrics"]:
            return await call_next(request)

        key = _rate_limit_key(request)
        limiter = login_rate_limiter if request.url.path == "/api/v1/auth/login" else rate_limiter
        if limiter.is_rate_limited(key):
            return Response(
                content='{"detail": "Vượt quá giới hạn tần suất gọi API. Thử lại sau."}',
                status_code=429,
                media_type="application/json",
                headers={"Retry-After": "60"},
            )

        return await call_next(request)
