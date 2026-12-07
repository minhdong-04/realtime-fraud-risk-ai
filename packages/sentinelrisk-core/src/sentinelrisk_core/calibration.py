"""Platt probability calibration, Brier score, and Expected Calibration Error (ECE)."""

from __future__ import annotations

import numpy as np
from sklearn.linear_model import LogisticRegression


def compute_brier_score(y_true: np.ndarray, y_proba: np.ndarray) -> float:
    """Compute Brier score (mean squared probability error; lower is better)."""
    yt = np.asarray(y_true, dtype=np.float64)
    yp = np.clip(np.asarray(y_proba, dtype=np.float64), 0.0, 1.0)
    return float(np.mean((yp - yt) ** 2))


def compute_ece(y_true: np.ndarray, y_proba: np.ndarray, n_bins: int = 15) -> float:
    """Compute Expected Calibration Error (ECE) over uniform probability bins."""
    yt = np.asarray(y_true, dtype=np.float64)
    yp = np.clip(np.asarray(y_proba, dtype=np.float64), 0.0, 1.0)
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece, n = 0.0, len(yt)
    if n == 0:
        return 0.0
    for lo, hi in zip(edges[:-1], edges[1:]):
        mask = (yp >= lo) & (yp <= hi if hi == 1.0 else yp < hi)
        if np.any(mask):
            ece += (float(mask.sum()) / n) * abs(float(yt[mask].mean()) - float(yp[mask].mean()))
    return float(ece)


class PlattCalibrator:
    """Logit-space Platt sigmoid calibrator fitted strictly on a held-out validation fold."""

    def __init__(self, a: float = 1.0, b: float = 0.0) -> None:
        self.a = float(a)
        self.b = float(b)

    def fit(self, y_val: np.ndarray, raw_proba: np.ndarray) -> "PlattCalibrator":
        """Fit Platt slope (a) and intercept (b) via 1D logistic regression on finite clipped logits."""
        raw = np.asarray(raw_proba, dtype=np.float64)
        y = np.asarray(y_val, dtype=np.int32)
        if raw.size == 0 or raw.size != y.size:
            raise ValueError("y_val and raw_proba must be non-empty arrays of equal length")
        if not np.all(np.isfinite(raw)):
            raise ValueError("raw_proba must contain only finite values")
        if len(np.unique(y)) < 2:
            raise ValueError("y_val must contain at least 2 distinct classes to fit Platt calibration")
        clipped = np.clip(raw, 1e-6, 1.0 - 1e-6)
        logits = np.log(clipped / (1.0 - clipped)).reshape(-1, 1)
        clf = LogisticRegression(C=1e4, max_iter=500, solver="lbfgs")
        clf.fit(logits, y)
        self.a = float(np.asarray(clf.coef_).ravel()[0])
        self.b = float(np.asarray(clf.intercept_).ravel()[0])
        return self

    def predict_proba(self, raw_proba: np.ndarray) -> np.ndarray:
        """Transform raw classifier probabilities into calibrated probabilities in [0, 1]."""
        clipped = np.clip(np.asarray(raw_proba, dtype=np.float64), 1e-15, 1.0 - 1e-15)
        logits = np.log(clipped / (1.0 - clipped))
        return np.clip(1.0 / (1.0 + np.exp(-np.clip(self.a * logits + self.b, -50.0, 50.0))), 0.0, 1.0)
