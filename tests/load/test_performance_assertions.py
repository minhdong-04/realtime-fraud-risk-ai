"""
{
    module : test_performance_assertions.py
    desc   : Kiem thu khang dinh chi tieu hieu nang Latency P95 < 100ms theo BA 3 va 03_SENIOR_TEST_PLAN.
}
"""

import time

import numpy as np

from backend.ml.features.feature_definitions import FEATURE_NAMES
from backend.ml.features.feature_vector import build_feature_vector
from backend.ml.inference.risk_engine import RiskEngine


def test_inference_latency_under_100ms():
    """PERF-01: Thoi gian thuc thi Risk Engine danh gia 1 vector phai < 100ms (P95 SLA)"""
    engine = RiskEngine()
    features = np.zeros((1, len(FEATURE_NAMES)))

    # Warm-up 3 calls so cold lazy-init / coverage setup does not skew steady-state P95.
    for _ in range(3):
        engine.evaluate(features=features, amount=500000.0, is_new_device=False)

    latencies = []
    # { loop-1: chay 50 lan suy luan de do do tre }
    for _ in range(50):
        start = time.perf_counter()
        engine.evaluate(features=features, amount=500000.0, is_new_device=False)
        latencies.append((time.perf_counter() - start) * 1000.0)

    p95_latency = np.percentile(latencies, 95)
    assert p95_latency < 100.0, f"Latency P95 = {p95_latency:.2f}ms vuot qua nguong SLA 100ms"


def test_feature_vector_build_under_10ms():
    """PERF-02: Thoi gian tao feature vector phai < 10ms (P95 sau warm-up)"""
    sample_dict = {"amount": 100000.0}
    vec = build_feature_vector(sample_dict)

    durations = []
    for _ in range(20):
        start = time.perf_counter()
        vec = build_feature_vector(sample_dict)
        durations.append((time.perf_counter() - start) * 1000.0)

    p95_ms = float(np.percentile(durations, 95))
    assert p95_ms < 10.0, f"Feature vector build P95 = {p95_ms:.2f}ms >= 10ms"
    assert vec.shape == (1, len(FEATURE_NAMES))
