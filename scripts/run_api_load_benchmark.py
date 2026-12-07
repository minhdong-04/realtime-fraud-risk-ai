"""Reproducible concurrent end-to-end API load benchmark against live FastAPI + PostgreSQL + Redis (stdlib HTTP)."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import http.client
import json
import os
from pathlib import Path
import platform
import threading
import time
from typing import Any
from urllib.parse import urlparse
from uuid import uuid4

import numpy as np


def _summarize(latencies_ms: list[float], total_s: float, n_total: int, errors: int) -> dict[str, Any]:
    arr = np.array(latencies_ms, dtype=np.float64) if latencies_ms else np.array([0.0])
    return {
        "requests": n_total,
        "success": len(latencies_ms),
        "errors": errors,
        "error_rate_pct": round((errors / max(n_total, 1)) * 100.0, 3),
        "p50_ms": round(float(np.percentile(arr, 50)), 2),
        "p95_ms": round(float(np.percentile(arr, 95)), 2),
        "p99_ms": round(float(np.percentile(arr, 99)), 2),
        "max_ms": round(float(np.max(arr)), 2),
        "elapsed_s": round(total_s, 2),
        "throughput_tps": round(len(latencies_ms) / max(total_s, 1e-6), 1),
    }


def _request_once(
    host: str,
    port: int,
    method: str,
    path: str,
    headers: dict[str, str],
    body: bytes | None = None,
    tls: dict[str, Any] | None = None,
) -> tuple[int, bytes]:
    conn: http.client.HTTPConnection | None = tls.get("conn") if tls is not None else None
    for attempt in range(2):
        if conn is None:
            conn = http.client.HTTPConnection(host, port, timeout=30)
            if tls is not None:
                tls["conn"] = conn
        try:
            conn.request(method, path, body=body, headers=headers)
            resp = conn.getresponse()
            data = resp.read()
            return resp.status, data
        except (http.client.HTTPException, OSError):
            try:
                conn.close()
            except Exception:
                pass
            conn = None
            if tls is not None:
                tls["conn"] = None
            if attempt == 1:
                raise
    raise RuntimeError("Unreachable HTTP retry state")


def _run_pool(
    host: str,
    port: int,
    n_requests: int,
    concurrency: int,
    build_req: Any,
    ok_status: int,
) -> dict[str, Any]:
    local_state = threading.local()
    lock = threading.Lock()
    latencies: list[float] = []
    errors = 0

    def _worker(idx: int) -> None:
        nonlocal errors
        if not hasattr(local_state, "store"):
            local_state.store = {}
        path, headers, body = build_req(idx)
        t0 = time.perf_counter()
        try:
            status, _ = _request_once(host, port, "POST", path, headers, body, local_state.store)
            dt_ms = (time.perf_counter() - t0) * 1000.0
            with lock:
                if status == ok_status:
                    latencies.append(dt_ms)
                else:
                    errors += 1
        except Exception:
            with lock:
                errors += 1

    t_start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        list(pool.map(_worker, range(n_requests)))
    return _summarize(latencies, time.perf_counter() - t_start, n_requests, errors)


def run_benchmark(
    base_url: str,
    n_requests: int,
    concurrency: int,
    api_key: str,
    email: str,
    password: str,
    stack_label: str,
    workers: int,
    cpu_label: str,
    ram_gb: float,
) -> dict[str, Any]:
    """Benchmark both /internal/v1/score and /api/v1/transactions concurrently over HTTP keep-alive."""
    parsed = urlparse(base_url)
    host, port = parsed.hostname or "127.0.0.1", parsed.port or 8000

    status, _ = _request_once(host, port, "GET", "/health", {})
    if status != 200:
        raise RuntimeError(f"/health returned HTTP {status}")

    login_body = json.dumps({"email": email, "password": password}).encode("utf-8")
    status, data = _request_once(
        host, port, "POST", "/api/v1/auth/login", {"Content-Type": "application/json"}, login_body
    )
    if status != 200:
        raise RuntimeError(f"/api/v1/auth/login returned HTTP {status}: {data[:200]!r}")
    jwt_token = json.loads(data.decode("utf-8"))["access_token"]

    accounts = [str(uuid4()) for _ in range(40)]
    merchants = [str(uuid4()) for _ in range(20)]
    devices = [str(uuid4()) for _ in range(40)]
    int_headers = {"Content-Type": "application/json", "X-Internal-API-Key": api_key}
    pub_headers = {"Content-Type": "application/json", "Authorization": f"Bearer {jwt_token}"}

    def _internal_req(idx: int) -> tuple[str, dict[str, str], bytes]:
        body = json.dumps({
            "transaction_id": f"LOAD-INT-{uuid4().hex[:16]}",
            "account_id": accounts[idx % len(accounts)],
            "merchant_id": merchants[idx % len(merchants)],
            "amount": 250000.0 + (idx % 50) * 2000.0,
            "features": {"amount_log": 12.4, "txn_count_1h": float(idx % 6), "has_device_info": 1.0},
        }).encode("utf-8")
        return "/internal/v1/score", int_headers, body

    def _public_req(idx: int) -> tuple[str, dict[str, str], bytes]:
        body = json.dumps({
            "transaction_id": str(uuid4()),
            "account_id": accounts[idx % len(accounts)],
            "merchant_id": merchants[idx % len(merchants)],
            "device_id": devices[idx % len(devices)],
            "amount": 250000.0 + (idx % 50) * 2000.0,
            "channel": "WEB",
        }).encode("utf-8")
        return "/api/v1/transactions", pub_headers, body

    # Warmup both endpoints before timing
    _run_pool(host, port, 40, min(10, concurrency), _internal_req, 200)
    _run_pool(host, port, 40, min(10, concurrency), _public_req, 202)

    internal_res = _run_pool(host, port, n_requests, concurrency, _internal_req, 200)
    public_res = _run_pool(host, port, n_requests, concurrency, _public_req, 202)

    return {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "stack": stack_label,
        "hardware": {
            "cpu": cpu_label,
            "logical_cores": os.cpu_count(),
            "ram_gb": ram_gb,
            "os": f"{platform.system()} {platform.release()}",
            "python": platform.python_version(),
        },
        "config": {
            "base_url": base_url,
            "requests_per_endpoint": n_requests,
            "concurrency": concurrency,
            "uvicorn_workers": workers,
        },
        "endpoints": {
            "POST /internal/v1/score": internal_res,
            "POST /api/v1/transactions": public_res,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run concurrent end-to-end API load benchmark.")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--requests", type=int, default=2000)
    parser.add_argument("--concurrency", type=int, default=20)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--api-key", default=os.getenv("INTERNAL_API_KEY", "development-internal-key"))
    parser.add_argument("--email", default="analyst@fraud-platform.com")
    parser.add_argument("--password", default=os.getenv("DEMO_PASSWORD", "DemoBenchPass123!"))
    parser.add_argument("--stack", default="Docker Compose (FastAPI + PostgreSQL 15 + Redis 7)")
    parser.add_argument("--cpu", default=platform.processor() or "Unknown CPU")
    parser.add_argument("--ram-gb", type=float, default=15.7)
    parser.add_argument("--output", default="backend/ml/artifacts/api_load_benchmark.json")
    args = parser.parse_args()

    result = run_benchmark(
        base_url=args.base_url,
        n_requests=args.requests,
        concurrency=args.concurrency,
        api_key=args.api_key,
        email=args.email,
        password=args.password,
        stack_label=args.stack,
        workers=args.workers,
        cpu_label=args.cpu,
        ram_gb=args.ram_gb,
    )
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
