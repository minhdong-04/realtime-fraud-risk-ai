"""
{
    module : calibration.py
    desc   : Module hiệu chỉnh xác suất (Platt Scaling) và đánh giá chỉ số Brier Score.
}
"""

import numpy as np


def compute_brier_score(y_true: np.ndarray, y_proba: np.ndarray) -> float:
    """Tính chỉ số Brier score đo lường chất lượng hiệu chỉnh xác suất (càng thấp càng tốt)."""
    return float(np.mean((y_proba - y_true) ** 2))


def platt_scale_probabilities(raw_proba: np.ndarray, a: float = 1.0, b: float = 0.0) -> np.ndarray:
    """Áp dụng biến đổi sigmoid Platt scaling trên logit để hiệu chỉnh xác suất dự đoán."""
    eps = 1e-15
    clipped = np.clip(raw_proba, eps, 1.0 - eps)
    logits = np.log(clipped / (1.0 - clipped))
    calibrated = 1.0 / (1.0 + np.exp(-np.clip(a * logits + b, -50.0, 50.0)))
    return np.clip(calibrated, 0.0, 1.0)


def fit_platt_scaler(y_true: np.ndarray, raw_proba: np.ndarray) -> tuple[float, float]:
    """Khớp tham số Platt (a, b) trên tập Validation bằng LogisticRegression 1 chiều trên logit."""
    from sklearn.linear_model import LogisticRegression

    eps = 1e-6
    clipped = np.clip(np.asarray(raw_proba, dtype=np.float64), eps, 1.0 - eps)
    logits = np.log(clipped / (1.0 - clipped)).reshape(-1, 1)
    y = np.asarray(y_true, dtype=np.int32)
    clf = LogisticRegression(C=1e4, max_iter=500, solver="lbfgs")
    clf.fit(logits, y)
    return float(np.asarray(clf.coef_).ravel()[0]), float(np.asarray(clf.intercept_).ravel()[0])
