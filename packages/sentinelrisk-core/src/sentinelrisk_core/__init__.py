"""sentinelrisk-core: leakage-free fraud features, guards, calibration, and cost thresholding."""

from sentinelrisk_core.calibration import PlattCalibrator, compute_brier_score, compute_ece
from sentinelrisk_core.causal_features import CAUSAL_FEATURE_NAMES, CausalOnlineFeatureBuilder
from sentinelrisk_core.cost_threshold import CostSensitiveThresholdOptimizer
from sentinelrisk_core.leakage_guard import LeakageGuard, LeakageViolation

__version__ = "0.1.1"
__all__ = [
    "__version__",
    "CAUSAL_FEATURE_NAMES",
    "CausalOnlineFeatureBuilder",
    "LeakageGuard",
    "LeakageViolation",
    "PlattCalibrator",
    "compute_brier_score",
    "compute_ece",
    "CostSensitiveThresholdOptimizer",
]
