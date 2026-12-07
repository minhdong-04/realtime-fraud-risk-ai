"""
{
    module : drift_service.py
    desc   : Application Service theo doi va tinh toan do troi dac trung
             (Feature Population Stability Index - PSI) thuc te.
}
"""

import numpy as np
import logging
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def compute_psi(expected: np.ndarray, actual: np.ndarray, bins: int = 10) -> float:
    """
    {
        func   : compute_psi
        desc   : Tinh toan PSI thuc te giua hai phan bo du lieu
        input  : expected (np.ndarray), actual (np.ndarray), bins (int)
        output : (float) — gia tri PSI
        loop   : 0 loops
    }
    """
    exp = np.asarray(expected, dtype=np.float64)
    act = np.asarray(actual, dtype=np.float64)
    exp = exp[np.isfinite(exp)]
    act = act[np.isfinite(act)]
    if exp.size == 0 or act.size == 0:
        return 0.0

    quantiles = np.linspace(0.0, 1.0, bins + 1)[1:-1]
    inner_edges = np.unique(np.quantile(exp, quantiles))
    if inner_edges.size == 0:
        inner_edges = np.array([float(exp[0])], dtype=np.float64)
    bin_edges = np.concatenate(([-np.inf], inner_edges, [np.inf]))

    expected_hist, _ = np.histogram(exp, bins=bin_edges)
    actual_hist, _ = np.histogram(act, bins=bin_edges)
    n_bins = expected_hist.size

    # Laplace smoothing nhẹ theo tỷ lệ tối thiểu để không che lấp phân bố dịch chuyển hoàn toàn
    eps = 1e-4
    expected_pct = (expected_hist / max(expected_hist.sum(), 1)) + eps
    actual_pct = (actual_hist / max(actual_hist.sum(), 1)) + eps
    expected_pct = expected_pct / expected_pct.sum()
    actual_pct = actual_pct / actual_pct.sum()

    psi_val = np.sum((actual_pct - expected_pct) * np.log(actual_pct / expected_pct))
    return round(float(max(0.0, psi_val)), 4) if n_bins > 0 else 0.0


class DriftService:
    """
    {
        class  : DriftService
        desc   : Service tinh toan chi so PSI de phat hien hien tuong Data Drift
    }
    """

    def __init__(self, db: Session, psi_threshold: float = 0.2) -> None:
        self._db = db
        self._threshold = psi_threshold

    def calculate_psi(self, expected: np.ndarray, actual: np.ndarray) -> float:
        """
        {
            func   : calculate_psi
            desc   : Tinh toan chi so PSI giua phan bo chuan va thuc te
            input  : expected (np.ndarray), actual (np.ndarray)
            output : (float) — gia tri PSI
            loop   : 0 loops
        }
        """
        return compute_psi(expected, actual)

    def check_drift(self, expected: np.ndarray, actual: np.ndarray) -> dict:
        """
        {
            func   : check_drift
            desc   : Kiem tra drift va tra ve ket qua chi tiet
            input  : expected (np.ndarray), actual (np.ndarray)
            output : dict — psi, is_drifted, threshold
            loop   : 0 loops
        }
        """
        psi = compute_psi(expected, actual)
        is_drifted = psi > self._threshold
        if is_drifted:
            logger.warning("Phat hien Data Drift: PSI=%.4f > threshold=%.2f", psi, self._threshold)
        return {
            "psi": psi,
            "is_drifted": is_drifted,
            "threshold": self._threshold,
        }
