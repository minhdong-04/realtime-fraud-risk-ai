"""Streaming concept-drift detection: Population Stability Index (PSI) and Page-Hinkley monitor."""

from __future__ import annotations

import math
from typing import Any, Sequence

import numpy as np


def compute_psi(
    reference: Sequence[float] | np.ndarray,
    current: Sequence[float] | np.ndarray,
    n_bins: int = 10,
) -> float:
    """Compute quantile-binned Population Stability Index (PSI) between reference and current distributions."""
    ref = np.asarray(reference, dtype=np.float64)
    cur = np.asarray(current, dtype=np.float64)
    ref = ref[np.isfinite(ref)]
    cur = cur[np.isfinite(cur)]
    if ref.size == 0 or cur.size == 0:
        raise ValueError("reference and current must contain at least one finite value")

    edges = np.unique(np.quantile(ref, np.linspace(0.0, 1.0, max(2, int(n_bins)) + 1)))
    if edges.size < 2:
        return 0.0
    edges[0], edges[-1] = -np.inf, np.inf

    ref_hist, _ = np.histogram(ref, bins=edges)
    cur_hist, _ = np.histogram(cur, bins=edges)
    ref_pct = np.clip(ref_hist / float(ref.size), 1e-6, 1.0)
    cur_pct = np.clip(cur_hist / float(cur.size), 1e-6, 1.0)
    psi = float(np.sum((cur_pct - ref_pct) * np.log(cur_pct / ref_pct)))
    return round(max(0.0, psi), 6)


def evaluate_temporal_drift(
    reference: Sequence[float] | np.ndarray,
    current: Sequence[float] | np.ndarray,
    *,
    warn_threshold: float = 0.10,
    drift_threshold: float = 0.20,
    n_bins: int = 10,
) -> dict[str, Any]:
    """Summarize score/feature shift with standard PSI health bands (HEALTHY / WARNING / DRIFTED)."""
    ref = np.asarray(reference, dtype=np.float64)
    cur = np.asarray(current, dtype=np.float64)
    ref, cur = ref[np.isfinite(ref)], cur[np.isfinite(cur)]
    psi = compute_psi(ref, cur, n_bins=n_bins)
    if psi >= drift_threshold:
        status = "DRIFTED"
    elif psi >= warn_threshold:
        status = "WARNING"
    else:
        status = "HEALTHY"
    ref_mean, cur_mean = float(np.mean(ref)), float(np.mean(cur))
    return {
        "psi": psi,
        "status": status,
        "reference_count": int(ref.size),
        "current_count": int(cur.size),
        "reference_mean": round(ref_mean, 6),
        "current_mean": round(cur_mean, 6),
        "mean_shift": round(cur_mean - ref_mean, 6),
    }


class PageHinkleyDriftMonitor:
    """Sequential Page-Hinkley change-point detector for streaming fraud-rate or calibration error drift."""

    def __init__(
        self,
        delta: float = 0.005,
        threshold: float = 50.0,
        min_samples: int = 30,
        alpha: float = 0.9999,
    ) -> None:
        if threshold <= 0.0 or delta < 0.0 or not (0.0 < alpha <= 1.0):
            raise ValueError("Invalid Page-Hinkley parameters")
        self._delta = float(delta)
        self._threshold = float(threshold)
        self._min_samples = max(1, int(min_samples))
        self._alpha = float(alpha)
        self.reset()

    def reset(self) -> None:
        """Reset cumulative statistics while retaining total historical alarm count."""
        self.n_samples: int = 0
        self.running_mean: float = 0.0
        self.cumulative_sum: float = 0.0
        self.min_cumulative_sum: float = 0.0
        if not hasattr(self, "drift_count"):
            self.drift_count: int = 0

    def update(self, value: float) -> bool:
        """Ingest one streaming observation (e.g., Brier error or risk score) and return True on drift alarm."""
        val = float(value)
        if not math.isfinite(val):
            raise ValueError("value must be finite")
        self.n_samples += 1
        self.running_mean += (val - self.running_mean) / self.n_samples
        self.cumulative_sum = self._alpha * self.cumulative_sum + (val - self.running_mean - self._delta)
        if self.cumulative_sum < self.min_cumulative_sum:
            self.min_cumulative_sum = self.cumulative_sum
        if self.n_samples >= self._min_samples and (self.cumulative_sum - self.min_cumulative_sum) > self._threshold:
            self.drift_count += 1
            self.reset()
            return True
        return False
