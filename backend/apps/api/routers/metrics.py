"""
{
    module : metrics.py
    desc   : Router API xuất các chỉ số Prometheus Metrics tại endpoint /metrics.
}
"""

import hmac
from fastapi import APIRouter, Header, HTTPException, Response
from backend.core.settings import settings
from backend.infrastructure.monitoring.prometheus_metrics import metrics

router = APIRouter(tags=["Metrics"])


@router.get("/metrics")
def get_prometheus_metrics(x_internal_api_key: str | None = Header(default=None, alias="X-Internal-API-Key")):
    """
    {
        func   : get_prometheus_metrics
        desc   : Endpoint xuất chỉ số Prometheus (bắt buộc X-Internal-API-Key ở staging/production)
        input  : x_internal_api_key (str | None)
        output : Response text/plain
        loop   : 0 loops
    }
    """
    if settings.app_env in {"staging", "production"}:
        if not x_internal_api_key or not hmac.compare_digest(
            x_internal_api_key.encode(), settings.internal_api_key.encode()
        ):
            raise HTTPException(status_code=403, detail="Metrics endpoint requires X-Internal-API-Key")
    data = metrics.generate_exposition()
    return Response(content=data, media_type="text/plain; version=0.0.4")
