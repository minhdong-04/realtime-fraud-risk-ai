"""Unit tests for sentinelrisk-core v0.2.0 drift monitoring and `sentinelrisk audit` CLI."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np
import pytest

from sentinelrisk_core import PageHinkleyDriftMonitor, compute_psi, evaluate_temporal_drift
from sentinelrisk_core.cli import audit_dataset, main


def test_psi_and_page_hinkley_detect_distribution_shift() -> None:
    """PSI stays near 0 on stationary draws and flags DRIFTED; Page-Hinkley alarms on upward mean shift."""
    rng = np.random.default_rng(123)
    ref = rng.beta(1.5, 25.0, size=600)
    same = rng.beta(1.5, 25.0, size=600)
    shifted = rng.beta(6.0, 6.0, size=600)

    assert compute_psi(ref, same) < 0.10
    assert evaluate_temporal_drift(ref, same)["status"] == "HEALTHY"
    drifted = evaluate_temporal_drift(ref, shifted)
    assert drifted["psi"] > 0.20 and drifted["status"] == "DRIFTED"

    mon = PageHinkleyDriftMonitor(delta=0.01, threshold=5.0, min_samples=20)
    alarms_stable = sum(mon.update(float(v)) for v in rng.normal(0.05, 0.01, 50))
    assert alarms_stable == 0
    alarms_shifted = sum(mon.update(float(v)) for v in rng.normal(0.60, 0.01, 40))
    assert alarms_shifted >= 1 and mon.drift_count >= 1


def test_cli_audit_passes_clean_csv_and_fails_leaky_csv(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """`sentinelrisk audit` exits 0 on chronological clean CSV and exits 2 when post-outcome/proxy leaks exist."""
    rng = np.random.default_rng(7)
    clean_csv = tmp_path / "clean.csv"
    with clean_csv.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ts", "amount", "velocity", "proba", "is_fraud"])
        for i in range(60):
            y = 1 if i % 10 == 0 else 0
            p = 0.72 if y else float(rng.uniform(0.02, 0.18))
            w.writerow([1000 + i * 60, 50.0 + (i % 7) * 20.0, i % 5, round(p, 4), y])

    rc_ok = main(["audit", str(clean_csv), "--time-col", "ts", "--target-col", "is_fraud", "--proba-col", "proba", "--json"])
    assert rc_ok == 0
    payload_ok = json.loads(capsys.readouterr().out)
    assert payload_ok["status"] == "PASS"
    assert payload_ok["chronological_split_ok"] is True
    assert payload_ok["calibration"]["ece"] >= 0.0
    assert payload_ok["temporal_drift"]["psi"] >= 0.0

    leaky_csv = tmp_path / "leaky.csv"
    with leaky_csv.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ts", "amount", "newbalanceOrig", "perfect_proxy", "is_fraud"])
        for i in range(40):
            y = 1 if i % 5 == 0 else 0
            ts = 5000 - i * 10  # reversed timestamps -> temporal violation
            w.writerow([ts, 100.0, 0.0, float(y), y])

    report_fail = audit_dataset(leaky_csv, time_col="ts", target_col="is_fraud")
    assert report_fail["status"] == "FAIL"
    assert "newbalanceOrig" in report_fail["post_outcome_leaks"]
    assert report_fail["out_of_order_rows"] > 0
    assert any(p["column"] == "perfect_proxy" for p in report_fail["proxy_leaks"])
    assert main(["audit", str(leaky_csv), "--time-col", "ts", "--target-col", "is_fraud"]) == 2
