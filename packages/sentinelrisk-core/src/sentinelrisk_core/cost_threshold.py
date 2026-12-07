"""Asymmetric business-cost threshold optimization for imbalanced fraud risk scoring."""

from __future__ import annotations

import numpy as np


class CostSensitiveThresholdOptimizer:
    """Tune classification threshold on validation probabilities to minimize C_FN*FN + C_FP*FP."""

    def __init__(self, cost_fn: float = 100.0, cost_fp: float = 1.0) -> None:
        if cost_fn <= 0 or cost_fp <= 0:
            raise ValueError("cost_fn and cost_fp must be positive")
        self.cost_fn = float(cost_fn)
        self.cost_fp = float(cost_fp)
        self.optimal_threshold_: float = 0.5

    def expected_cost(self, y_true: np.ndarray, y_proba: np.ndarray, threshold: float | None = None) -> float:
        """Compute expected business cost at the specified (or fitted optimal) threshold."""
        th = self.optimal_threshold_ if threshold is None else float(threshold)
        yt = np.asarray(y_true, dtype=np.int32)
        preds = (np.asarray(y_proba, dtype=np.float64) >= th).astype(np.int32)
        fn = int(np.sum((yt == 1) & (preds == 0)))
        fp = int(np.sum((yt == 0) & (preds == 1)))
        return float(self.cost_fn * fn + self.cost_fp * fp)

    def fit(self, y_val: np.ndarray, val_proba: np.ndarray) -> "CostSensitiveThresholdOptimizer":
        """Grid-search thresholds in [0.005, 0.90] minimizing asymmetric business cost on validation."""
        grid = np.concatenate([np.linspace(0.005, 0.10, 20), np.linspace(0.12, 0.90, 40)])
        self.optimal_threshold_ = float(min(grid, key=lambda th: self.expected_cost(y_val, val_proba, float(th))))
        return self

    def cost_reduction_pct(self, y_true: np.ndarray, y_proba: np.ndarray, baseline_threshold: float = 0.5) -> float:
        """Compute percentage business-cost reduction compared against a naive threshold (default 0.5)."""
        base = self.expected_cost(y_true, y_proba, baseline_threshold)
        opt = self.expected_cost(y_true, y_proba, self.optimal_threshold_)
        if base <= 0.0:
            return 0.0
        return round((1.0 - opt / base) * 100.0, 2)
