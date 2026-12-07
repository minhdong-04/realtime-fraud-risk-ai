"""Data leakage guardrails for temporal splits, post-outcome columns, and target-proxy checks."""

from __future__ import annotations

from collections.abc import Iterable, Sequence

import numpy as np

DEFAULT_POST_OUTCOME_COLUMNS = frozenset({
    "newbalanceorig",
    "newbalancedest",
    "balance_diff_orig",
    "balance_diff_dest",
    "isflaggedfraud",
    "chargeback_flag",
    "chargeback_date",
    "analyst_decision",
})


class LeakageViolation(ValueError):
    """Raised when a dataset split or feature set violates causal leakage invariants."""


class LeakageGuard:
    """Static guardrails preventing common fraud-ML leakage pitfalls before training."""

    @staticmethod
    def assert_chronological_splits(
        train_ts: Sequence[float],
        val_ts: Sequence[float] | None = None,
        test_ts: Sequence[float] | None = None,
    ) -> None:
        """Verify strictly chronological non-overlapping finite train <= val <= test timestamps."""
        tr_arr = np.asarray(train_ts, dtype=np.float64)
        if tr_arr.size == 0:
            raise LeakageViolation("train_ts cannot be empty")
        if not np.all(np.isfinite(tr_arr)):
            raise LeakageViolation("train_ts contains non-finite (NaN/Inf) timestamps")
        tr_max = float(np.max(tr_arr))
        if val_ts is not None and len(val_ts) > 0:
            va_arr = np.asarray(val_ts, dtype=np.float64)
            if not np.all(np.isfinite(va_arr)):
                raise LeakageViolation("val_ts contains non-finite (NaN/Inf) timestamps")
            va_min, va_max = float(np.min(va_arr)), float(np.max(va_arr))
            if tr_max > va_min:
                raise LeakageViolation(f"Temporal overlap between train (max={tr_max}) and val (min={va_min})")
            if test_ts is not None and len(test_ts) > 0:
                te_arr = np.asarray(test_ts, dtype=np.float64)
                if not np.all(np.isfinite(te_arr)):
                    raise LeakageViolation("test_ts contains non-finite (NaN/Inf) timestamps")
                if va_max > float(np.min(te_arr)):
                    raise LeakageViolation(f"Temporal overlap between val (max={va_max}) and test (min={float(np.min(te_arr))})")
        elif test_ts is not None and len(test_ts) > 0:
            te_arr = np.asarray(test_ts, dtype=np.float64)
            if not np.all(np.isfinite(te_arr)):
                raise LeakageViolation("test_ts contains non-finite (NaN/Inf) timestamps")
            if tr_max > float(np.min(te_arr)):
                raise LeakageViolation(f"Temporal overlap between train (max={tr_max}) and test (min={float(np.min(te_arr))})")

    @staticmethod
    def assert_no_post_outcome_columns(
        columns: Iterable[str],
        extra_banned: Iterable[str] = (),
    ) -> None:
        """Reject feature sets containing post-transaction or outcome-derived columns."""
        banned = DEFAULT_POST_OUTCOME_COLUMNS | {c.lower() for c in extra_banned}
        found = [c for c in columns if c.lower() in banned]
        if found:
            raise LeakageViolation(f"Detected post-outcome leaky columns: {found}")

    @staticmethod
    def find_suspicious_proxy_features(
        X: np.ndarray,
        y: np.ndarray,
        feature_names: Sequence[str],
        corr_threshold: float = 0.95,
    ) -> list[tuple[str, float]]:
        """Flag numeric features whose absolute correlation with target exceeds `corr_threshold` (NaN-safe)."""
        y_arr = np.asarray(y, dtype=np.float64)
        flagged: list[tuple[str, float]] = []
        for idx, name in enumerate(feature_names):
            col = np.asarray(X[:, idx], dtype=np.float64)
            mask = np.isfinite(col) & np.isfinite(y_arr)
            if int(mask.sum()) < 2:
                continue
            col_v, y_v = col[mask], y_arr[mask]
            if np.std(col_v) < 1e-12 or np.std(y_v) < 1e-12:
                continue
            corr = float(abs(np.corrcoef(col_v, y_v)[0, 1]))
            if np.isfinite(corr) and corr >= corr_threshold:
                flagged.append((name, round(corr, 4)))
        return flagged
