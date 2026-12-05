"""
{
    module : main.py
    desc   : Điểm khởi tạo chính cho ứng dụng FastAPI (Main Entry Point) với Lifespan hiện đại.
}
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.apps.api.middleware.latency_tracker import LatencyTrackerMiddleware
from backend.apps.api.middleware.rate_limit_middleware import RateLimitMiddleware
from backend.apps.api.routers import (
    analytics, auth, fraud_cases, internal_scoring, metrics, models, transactions, websocket,
)
from backend.core.settings import settings
from backend.domain.exceptions import DomainError, ScoringError
from backend.infrastructure.db.session import init_db
from backend.ml.features.feature_definitions import FEATURE_NAMES
from backend.ml.inference.model_loader import get_active_model_version


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Khởi tạo schema CSDL và nạp model sẵn khi ứng dụng khởi động."""
    init_db()
    yield


app = FastAPI(
    title="Real-Time Fraud & Transaction Risk Detection Platform API",
    version="2.0.0",
    description="Hệ thống chấm điểm rủi ro giao dịch real-time, Explainable AI (SHAP) và giao diện kiểm duyệt Fraud Analyst.",
    lifespan=lifespan,
)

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
    """Chuẩn hóa phản hồi lỗi động cơ chấm điểm rủi ro (HTTP 503)."""
    return JSONResponse(
        status_code=503,
        content={"error": "Dịch vụ chấm điểm rủi ro tạm thời không khả dụng", "detail": str(exc)},
    )


app.include_router(auth.router)
app.include_router(transactions.router)
app.include_router(fraud_cases.router)
app.include_router(models.router)
app.include_router(analytics.router)
app.include_router(websocket.router)
app.include_router(metrics.router)
app.include_router(internal_scoring.router)


@app.get("/health", tags=["Health"])
def health_check():
    """Kiểm tra trạng thái hoạt động, phiên bản mô hình champion và số đặc trưng online."""
    return {
        "status": "HEALTHY",
        "version": "2.0.0",
        "active_model_version": get_active_model_version(),
        "features_count": len(FEATURE_NAMES),
    }
