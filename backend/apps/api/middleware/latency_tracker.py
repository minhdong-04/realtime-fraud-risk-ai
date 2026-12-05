"""
{
    module : latency_tracker.py
    desc   : Middleware đo độ trễ API, ghi Prometheus Histogram và chia sẻ cửa sổ mẫu qua Redis khi khả dụng.
}
"""

from collections import deque
import logging
import time
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from backend.infrastructure.cache.redis_adapter import get_shared_redis_adapter

logger = logging.getLogger(__name__)

_LATENCY_KEY = "metrics:api_latency_samples"
_latency_samples: deque[float] = deque(maxlen=1000)


class LatencyTrackerMiddleware(BaseHTTPMiddleware):
    """Middleware đo thời gian xử lý từng API request và ghi nhận Prometheus + Redis/bộ nhớ."""

    async def dispatch(self, request: Request, call_next: Any) -> Response:
        """Đo thời gian xử lý request và gắn header X-Process-Time."""
        start = time.perf_counter()
        response = await call_next(request)
        elapsed = time.perf_counter() - start

        _latency_samples.append(elapsed)
        get_shared_redis_adapter().push_bounded_sample(_LATENCY_KEY, elapsed, maxlen=1000)

        try:
            from backend.infrastructure.monitoring.prometheus_metrics import metrics
            metrics.observe_latency(elapsed)
        except Exception:
            pass

        response.headers["X-Process-Time"] = f"{elapsed:.4f}"
        return response


def get_latency_stats() -> dict[str, float]:
    """Tính thống kê P50, P95, P99 từ Redis dùng chung (fallback deque cục bộ nếu Redis offline)."""
    shared = get_shared_redis_adapter().read_bounded_samples(_LATENCY_KEY, maxlen=1000)
    samples = shared if shared is not None else list(_latency_samples)
    if not samples:
        return {"p50": 0.0, "p95": 0.0, "p99": 0.0, "count": 0, "avg": 0.0}

    import numpy as np
    arr = np.array(samples)
    return {
        "p50": round(float(np.percentile(arr, 50)), 4),
        "p95": round(float(np.percentile(arr, 95)), 4),
        "p99": round(float(np.percentile(arr, 99)), 4),
        "count": len(samples),
        "avg": round(float(np.mean(arr)), 4),
    }
