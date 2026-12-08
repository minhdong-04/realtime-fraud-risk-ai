"""SentinelRisk Core: Leakage-free causal tabular + entity-graph fraud features, calibration, drift, and CLI auditing."""

from sentinelrisk_core.calibration import PlattCalibrator, compute_brier_score, compute_ece
from sentinelrisk_core.causal_features import (
    CAUSAL_FEATURE_NAMES,
    CAUSAL_TABULAR_FEATURE_NAMES,
    ENTITY_GRAPH_FEATURE_NAMES,
    CausalOnlineFeatureBuilder,
)
from sentinelrisk_core.cost_threshold import CostSensitiveThresholdOptimizer
from sentinelrisk_core.drift import PageHinkleyDriftMonitor, compute_psi, evaluate_temporal_drift
from sentinelrisk_core.leakage_guard import LeakageGuard, LeakageViolation

__version__ = "0.2.0"

__all__ = [
    "CAUSAL_FEATURE_NAMES",
    "CAUSAL_TABULAR_FEATURE_NAMES",
    "ENTITY_GRAPH_FEATURE_NAMES",
    "CausalOnlineFeatureBuilder",
    "CostSensitiveThresholdOptimizer",
    "LeakageGuard",
    "LeakageViolation",
    "PageHinkleyDriftMonitor",
    "PlattCalibrator",
    "compute_brier_score",
    "compute_ece",
    "compute_psi",
    "evaluate_temporal_drift",
    "__version__",
]
