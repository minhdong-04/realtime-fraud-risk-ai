"""
{
    module : risk_engine.py
    desc   : Engine chấm điểm rủi ro lai (Hybrid Risk Engine) kết hợp Supervised ML, Isolation Forest và Business Rules.
}
"""

import math
from collections.abc import Mapping
import numpy as np
from backend.domain.policies.risk_threshold_policy import RiskThresholdPolicy
from backend.domain.value_objects.risk_score import RiskScore
from backend.ml.features.feature_definitions import FEATURE_NAMES
from backend.ml.features.feature_vector import build_feature_vector
from backend.ml.inference.model_loader import (
    get_active_model_version,
    load_isolation_forest_model,
    load_platt_params,
    load_xgboost_model,
)
from backend.ml.models.base_model import FraudModelStrategy
from backend.ml.models.isolation_forest_model import IsolationForestStrategy
from backend.ml.models.xgboost_model import XGBoostStrategy


def compute_hybrid_score(
    fraud_proba: float,
    anomaly_score: float,
    alpha: float = 0.7,
    beta: float = 0.3,
) -> int:
    """Kết hợp xác suất XGBoost và điểm dị thường Isolation Forest thành điểm rủi ro 0-100."""
    if not (math.isfinite(alpha) and math.isfinite(beta)) or abs(alpha + beta - 1.0) >= 1e-9:
        raise ValueError("alpha + beta phải bằng 1.0")
    if not math.isfinite(fraud_proba) or not (0.0 <= fraud_proba <= 1.0):
        raise ValueError("fraud_proba phải nằm trong [0, 1]")
    if not math.isfinite(anomaly_score) or not (0.0 <= anomaly_score <= 1.0):
        raise ValueError("anomaly_score phải nằm trong [0, 1]")
    raw = alpha * fraud_proba + beta * anomaly_score
    return min(100, max(0, round(raw * 100)))


class RiskEngine:
    """Bộ điều phối quy trình chấm điểm rủi ro của Risk Engine (Strategy + Policy Pattern)."""

    def __init__(
        self,
        supervised_model: FraudModelStrategy | None = None,
        anomaly_model: FraudModelStrategy | None = None,
        policy: RiskThresholdPolicy | None = None,
        alpha: float = 1.0,
        beta: float = 0.0,
        version: str | None = None,
        anomaly_high_threshold: float = 0.85,
    ) -> None:
        self._custom_supervised = supervised_model is not None
        self._fixed_version = version
        if supervised_model is not None:
            self._supervised = supervised_model
        else:
            ver = version or get_active_model_version()
            pa, pb = load_platt_params(ver)
            self._supervised = XGBoostStrategy(
                model=load_xgboost_model(ver), version=ver, platt_a=pa, platt_b=pb
            )
        self._anomaly = anomaly_model or IsolationForestStrategy(model=load_isolation_forest_model())
        self._policy = policy or RiskThresholdPolicy(anomaly_high_threshold=anomaly_high_threshold)
        self._alpha = alpha
        self._beta = beta

    def _active_supervised(self) -> FraudModelStrategy:
        """Đồng bộ sang model champion mới nếu vừa promote/rollback mà không cần khởi động lại server."""
        if self._custom_supervised or self._fixed_version is not None:
            return self._supervised
        active_ver = get_active_model_version()
        if self._supervised.model_version != active_ver:
            pa, pb = load_platt_params(active_ver)
            self._supervised = XGBoostStrategy(
                model=load_xgboost_model(active_ver), version=active_ver, platt_a=pa, platt_b=pb
            )
        return self._supervised

    def evaluate(
        self,
        features: np.ndarray | Mapping[str, float] | None = None,
        amount: float = 100000.0,
        is_new_device: bool = False,
    ) -> tuple[float, float, RiskScore]:
        """Đánh giá vector/dict đặc trưng và trả về xác suất gian lận, điểm dị thường cùng RiskScore."""
        if features is None:
            features_mat = np.zeros((1, len(FEATURE_NAMES)))
        elif isinstance(features, Mapping):
            features_mat = build_feature_vector(features)
        else:
            features_mat = features

        sup = self._active_supervised()
        fraud_proba = sup.predict_proba(features_mat)
        anomaly_score = self._anomaly.get_anomaly_score(features_mat) if self._anomaly else fraud_proba

        numeric_score = compute_hybrid_score(
            fraud_proba=fraud_proba,
            anomaly_score=anomaly_score,
            alpha=self._alpha,
            beta=self._beta,
        )
        level = self._policy.determine_level(
            score=numeric_score,
            amount=amount,
            is_new_device=is_new_device,
            anomaly_score=anomaly_score,
        )
        return fraud_proba, anomaly_score, RiskScore(value=numeric_score, level=level)
