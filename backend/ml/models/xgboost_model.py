"""
{
    module : xgboost_model.py
    desc   : Cài đặt Chiến lược Mô hình XGBoost (Concrete Strategy) hỗ trợ Platt Scaling.
}
"""

import math
from typing import Any
import numpy as np
from backend.ml.evaluation.calibration import platt_scale_probabilities
from backend.ml.models.base_model import FraudModelStrategy


class XGBoostStrategy(FraudModelStrategy):
    """Concrete Strategy sử dụng thuật toán XGBoost cho phân loại gian lận kèm Platt Calibration."""

    def __init__(
        self,
        model: Any = None,
        version: str = "v1.0.0",
        platt_a: float = 1.0,
        platt_b: float = 0.0,
    ) -> None:
        self._model = model
        self._version = version
        self._platt_a = float(platt_a)
        self._platt_b = float(platt_b)

    def predict_proba(self, features: np.ndarray) -> float:
        """Tính xác suất gian lận (đã hiệu chỉnh Platt nếu có tham số) trong [0, 1]."""
        if self._model is None:
            import warnings
            warnings.warn("XGBoost model chua duoc load — su dung fallback 0.1")
            return 0.1

        if hasattr(self._model, "predict_proba"):
            proba = np.asarray(self._model.predict_proba(features))
            val = float(proba[0, 1]) if proba.ndim == 2 and proba.shape[1] >= 2 else float(proba.ravel()[0])
        elif hasattr(self._model, "predict"):
            val = float(self._model.predict(features)[0])
        else:
            val = 0.1

        if not math.isfinite(val):
            return 0.1
        val = max(0.0, min(1.0, val))
        if self._platt_a != 1.0 or self._platt_b != 0.0:
            val = float(platt_scale_probabilities(np.array([val]), a=self._platt_a, b=self._platt_b)[0])
        if not math.isfinite(val):
            return 0.1
        return max(0.0, min(1.0, val))

    def get_anomaly_score(self, features: np.ndarray) -> float:
        """Trả về xác suất gian lận làm giá trị đại diện cho anomaly score của XGBoost."""
        return self.predict_proba(features)

    @property
    def model_name(self) -> str:
        return "xgboost"

    @property
    def model_version(self) -> str:
        return self._version
