"""
{
    module : main.py
    desc   : Điểm khởi tạo chính cho ứng dụng FastAPI với Lifespan, Security Headers và tắt Docs ở production.
}
"""

import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.apps.api.middleware.latency_tracker import LatencyTrackerMiddleware
from backend.apps.api.middleware.rate_limit_middleware import RateLimitMiddleware
from backend.apps.api.routers import (
    analytics, auth, entity_graph, fraud_cases, internal_scoring, metrics, models, rules, transactions, websocket,
)
from backend.core.settings import settings
from backend.domain.exceptions import DomainError, ScoringError
from backend.infrastructure.db.session import init_db
from backend.ml.features.feature_definitions import FEATURE_NAMES
from backend.ml.inference.model_loader import get_active_model_version


logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Khởi tạo schema CSDL, lưu event loop cho WebSocket và nạp model sẵn khi ứng dụng khởi động."""
    init_db()
    websocket.ws_manager.set_event_loop(asyncio.get_running_loop())
    try:
        yield
    finally:
        websocket.ws_manager.set_event_loop(None)


_is_prod = settings.app_env == "production"
app = FastAPI(
    title="Real-Time Fraud & Transaction Risk Detection Platform API",
    version="2.1.3",
    description="Hệ thống chấm điểm rủi ro giao dịch real-time, Explainable AI (SHAP) và giao diện kiểm duyệt Fraud Analyst.",
    lifespan=lifespan,
    docs_url=None if _is_prod else "/docs",
    redoc_url=None if _is_prod else "/redoc",
    openapi_url=None if _is_prod else "/openapi.json",
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Gắn các HTTP security headers cơ bản và chặn cache trên endpoint dữ liệu nhạy cảm."""
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if request.url.path.startswith(("/api/", "/internal/")):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


app.add_middleware(LatencyTrackerMiddleware)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.allowed_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(DomainError)
async def domain_exception_handler(request: Request, exc: DomainError):
    """Chuẩn hóa phản hồi lỗi nghiệp vụ Domain (HTTP 422)."""
    return JSONResponse(status_code=422, content={"error": str(exc), "type": exc.__class__.__name__})


@app.exception_handler(ScoringError)
async def scoring_exception_handler(request: Request, exc: ScoringError):
    """Chuẩn hóa phản hồi lỗi động cơ chấm điểm rủi ro (HTTP 503) không lộ chi tiết nội bộ."""
    logger.error("ScoringError tai %s: %s", request.url.path, exc)
    return JSONResponse(
        status_code=503,
        content={"error": "Dịch vụ chấm điểm rủi ro tạm thời không khả dụng"},
    )


app.include_router(auth.router)
app.include_router(transactions.router)
app.include_router(fraud_cases.router)
app.include_router(entity_graph.router)
app.include_router(models.router)
app.include_router(rules.router)
app.include_router(analytics.router)
app.include_router(websocket.router)
app.include_router(metrics.router)
app.include_router(internal_scoring.router)


@app.get("/health", tags=["Health"])
def health_check():
    """Kiểm tra trạng thái hoạt động, phiên bản mô hình champion và số đặc trưng online."""
    return {
        "status": "HEALTHY",
        "version": "2.1.3",
        "active_model_version": get_active_model_version(),
        "features_count": len(FEATURE_NAMES),
    }
