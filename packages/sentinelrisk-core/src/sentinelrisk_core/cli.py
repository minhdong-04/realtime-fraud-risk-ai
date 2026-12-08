"""CLI entry point (`sentinelrisk audit`) for leakage, calibration, and temporal drift auditing."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys
from typing import Any

import numpy as np

from sentinelrisk_core.calibration import compute_brier_score, compute_ece
from sentinelrisk_core.cost_threshold import CostSensitiveThresholdOptimizer
from sentinelrisk_core.drift import evaluate_temporal_drift
from sentinelrisk_core.leakage_guard import LeakageGuard, LeakageViolation


def _load_tabular(path: Path) -> tuple[list[str], list[dict[str, Any]]]:
    """Load CSV (stdlib) or Parquet (optional pandas/pyarrow) into column headers and row dicts."""
    if not path.exists():
        raise FileNotFoundError(f"Input file not found: {path}")
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            if not reader.fieldnames:
                raise ValueError("CSV file has no header row")
            return list(reader.fieldnames), list(reader)
    if suffix == ".parquet":
        try:
            import pandas as pd
        except ImportError as exc:
            raise RuntimeError("Reading .parquet requires optional pandas + pyarrow") from exc
        df = pd.read_parquet(path)
        return list(df.columns), df.to_dict(orient="records")
    raise ValueError(f"Unsupported file format '{suffix}' (expected .csv or .parquet)")


def _to_float(val: Any) -> float:
    if val is None or val == "":
        return float("nan")
    try:
        return float(val)
    except (TypeError, ValueError):
        return float("nan")


def audit_dataset(
    path: Path,
    *,
    time_col: str,
    target_col: str,
    proba_col: str | None = None,
    proxy_corr_threshold: float = 0.85,
) -> dict[str, Any]:
    """Audit a tabular fraud dataset for post-outcome leaks, temporal ordering, proxy leaks, ECE, and PSI."""
    columns, rows = _load_tabular(path)
    if time_col not in columns:
        raise ValueError(f"Missing time column '{time_col}'")
    if target_col not in columns:
        raise ValueError(f"Missing target column '{target_col}'")
    if len(rows) < 10:
        raise ValueError("Dataset must contain at least 10 rows to audit")

    issues: list[str] = []
    feature_cols = [c for c in columns if c not in {time_col, target_col, proba_col}]

    # 1. Post-outcome column check
    post_outcome_leaks: list[str] = []
    try:
        LeakageGuard.assert_no_post_outcome_columns(feature_cols)
    except LeakageViolation as exc:
        post_outcome_leaks = [c for c in feature_cols if c in str(exc)]
        issues.append(str(exc))

    # 2. Temporal ordering & chronological 60/20/20 split check
    timestamps = np.array([_to_float(r.get(time_col)) for r in rows], dtype=np.float64)
    if not np.all(np.isfinite(timestamps)):
        issues.append(f"Non-finite timestamp values detected in '{time_col}'")
    out_of_order = int(np.sum(np.diff(timestamps) < 0)) if np.all(np.isfinite(timestamps)) else -1
    if out_of_order > 0:
        issues.append(f"Temporal ordering violation: {out_of_order} out-of-order rows in '{time_col}'")

    n = len(rows)
    i1, i2 = int(n * 0.6), int(n * 0.8)
    try:
        LeakageGuard.assert_chronological_splits(timestamps[:i1], timestamps[i1:i2], timestamps[i2:])
        split_ok = True
    except LeakageViolation as exc:
        split_ok = False
        issues.append(str(exc))

    # 3. Proxy feature leakage check on numeric feature columns
    y = np.array([int(round(_to_float(r.get(target_col)))) for r in rows], dtype=np.int32)
    num_cols: list[str] = []
    num_arrays: list[np.ndarray] = []
    for col in feature_cols:
        arr = np.array([_to_float(r.get(col)) for r in rows], dtype=np.float64)
        if np.isfinite(arr).mean() >= 0.5:
            num_cols.append(col)
            num_arrays.append(arr)

    proxy_leaks: list[dict[str, Any]] = []
    if num_arrays and len(np.unique(y)) >= 2:
        X = np.column_stack(num_arrays)
        flagged = LeakageGuard.find_suspicious_proxy_features(X, y, num_cols, corr_threshold=proxy_corr_threshold)
        proxy_leaks = [{"column": name, "abs_corr": corr} for name, corr in flagged]
        if proxy_leaks:
            issues.append(f"Suspicious proxy features (|r| >= {proxy_corr_threshold}): {[p['column'] for p in proxy_leaks]}")

    # 4. Optional probability calibration + temporal PSI check
    calibration: dict[str, Any] | None = None
    drift: dict[str, Any] | None = None
    if proba_col:
        if proba_col not in columns:
            raise ValueError(f"Missing probability column '{proba_col}'")
        probs = np.clip(np.array([_to_float(r.get(proba_col)) for r in rows], dtype=np.float64), 0.0, 1.0)
        opt = CostSensitiveThresholdOptimizer().fit(y, probs)
        calibration = {
            "ece": compute_ece(y, probs),
            "brier": compute_brier_score(y, probs),
            "optimal_threshold": opt.optimal_threshold_,
            "cost_reduction_pct": opt.cost_reduction_pct(y, probs),
        }
        drift = evaluate_temporal_drift(probs[:i1], probs[i2:])

    return {
        "file": str(path),
        "rows": n,
        "positive_rate": round(float(np.mean(y == 1)), 5),
        "status": "FAIL" if issues else "PASS",
        "post_outcome_leaks": post_outcome_leaks,
        "out_of_order_rows": out_of_order,
        "chronological_split_ok": split_ok,
        "proxy_leaks": proxy_leaks,
        "calibration": calibration,
        "temporal_drift": drift,
        "issues": issues,
    }


def main(argv: list[str] | None = None) -> int:
    """CLI dispatcher supporting `sentinelrisk audit <file> --time-col ... --target-col ...`."""
    parser = argparse.ArgumentParser(prog="sentinelrisk", description="SentinelRisk AI fraud-ML auditing CLI")
    sub = parser.add_subparsers(dest="command", required=True)
    aud = sub.add_parser("audit", help="Audit a CSV/Parquet fraud dataset for leakage, calibration, and drift")
    aud.add_argument("file", type=Path, help="Path to CSV or Parquet dataset")
    aud.add_argument("--time-col", required=True, help="Timestamp column name")
    aud.add_argument("--target-col", required=True, help="Binary fraud label column (0/1)")
    aud.add_argument("--proba-col", default=None, help="Optional predicted probability column for ECE & PSI")
    aud.add_argument("--proxy-threshold", type=float, default=0.85, help="Max allowed |r| with target (default: 0.85)")
    aud.add_argument("--json", action="store_true", dest="as_json", help="Emit machine-readable JSON report")

    args = parser.parse_args(argv)
    report = audit_dataset(
        args.file,
        time_col=args.time_col,
        target_col=args.target_col,
        proba_col=args.proba_col,
        proxy_corr_threshold=args.proxy_threshold,
    )
    if args.as_json:
        print(json.dumps(report, indent=2))
    else:
        print(f"SentinelRisk Audit [{report['status']}] — {report['file']} ({report['rows']:,} rows, fraud={report['positive_rate']:.3%})")
        print(f"  Chronological split OK : {report['chronological_split_ok']} (out_of_order={report['out_of_order_rows']})")
        print(f"  Post-outcome leaks     : {report['post_outcome_leaks'] or 'None'}")
        print(f"  Proxy feature leaks    : {[p['column'] for p in report['proxy_leaks']] or 'None'}")
        if report["calibration"]:
            cal = report["calibration"]
            print(f"  Calibration            : ECE={cal['ece']} | Brier={cal['brier']} | OptTh={cal['optimal_threshold']} (-{cal['cost_reduction_pct']}% cost)")
        if report["temporal_drift"]:
            dr = report["temporal_drift"]
            print(f"  Temporal Score PSI     : {dr['psi']} ({dr['status']})")
        for issue in report["issues"]:
            print(f"  [!] {issue}")
    return 0 if report["status"] == "PASS" else 2


if __name__ == "__main__":
    sys.exit(main())
