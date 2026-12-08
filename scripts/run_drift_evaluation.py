"""Chronological concept-drift evaluation on IEEE-CIS (590,540 rows): Static vs. Periodic Adaptive Refit."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import time
from typing import Any

import numpy as np
from sklearn.metrics import auc, brier_score_loss, precision_recall_curve, roc_auc_score
from xgboost import XGBClassifier

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from sentinelrisk_core import (  # noqa: E402
    PageHinkleyDriftMonitor,
    PlattCalibrator,
    compute_ece,
    evaluate_temporal_drift,
)
from scripts.run_scientific_benchmark import XGB_V1_PARAMS  # noqa: E402
from scripts.train_xgboost_real import build_causal_online_features  # noqa: E402

ARTIFACTS_DIR = ROOT_DIR / "backend" / "ml" / "artifacts"


def _fit_calibrated(X_tr: np.ndarray, y_tr: np.ndarray, X_va: np.ndarray, y_va: np.ndarray) -> tuple[XGBClassifier, PlattCalibrator]:
    clf = XGBClassifier(early_stopping_rounds=25, **XGB_V1_PARAMS)
    clf.fit(X_tr, y_tr, eval_set=[(X_va, y_va)], verbose=False)
    cal = PlattCalibrator().fit(y_va, clf.predict_proba(X_va)[:, 1])
    return clf, cal


def _score_slice(y: np.ndarray, probs: np.ndarray) -> dict[str, float]:
    prec, rec, _ = precision_recall_curve(y, probs)
    return {
        "rows": int(len(y)),
        "fraud_rate": round(float(np.mean(y)), 5),
        "pr_auc": round(float(auc(rec, prec)), 4),
        "roc_auc": round(float(roc_auc_score(y, probs)), 4),
        "brier": round(float(brier_score_loss(y, probs)), 5),
        "ece": compute_ece(y, probs),
    }


def run_drift_evaluation() -> dict[str, Any]:
    """Split 590,540 IEEE-CIS rows into 6 chronological slices (~30 days each) and compare static vs adaptive refit."""
    t0 = time.time()
    X_tr, y_tr, X_va, y_va, X_te, y_te, total = build_causal_online_features()
    X_all = np.vstack([X_tr, X_va, X_te])
    y_all = np.concatenate([y_tr, y_va, y_te])

    edges = np.linspace(0, len(y_all), 7, dtype=int)
    slices = [(X_all[edges[i] : edges[i + 1]], y_all[edges[i] : edges[i + 1]]) for i in range(6)]

    # Initial training: Month 1-2 train, Month 3 validation -> static champion evaluated on Months 4, 5, 6
    X_init_tr = np.vstack([slices[0][0], slices[1][0]])
    y_init_tr = np.concatenate([slices[0][1], slices[1][1]])
    X_init_va, y_init_va = slices[2]
    static_clf, static_cal = _fit_calibrated(X_init_tr, y_init_tr, X_init_va, y_init_va)
    ref_probs = static_cal.predict_proba(static_clf.predict_proba(X_init_va)[:, 1])

    ph_monitor = PageHinkleyDriftMonitor(delta=0.002, threshold=15.0, min_samples=200)
    static_months: list[dict[str, Any]] = []
    adaptive_months: list[dict[str, Any]] = []

    # { loop-1: đánh giá tuần tự tháng 4, 5, 6 giữa mô hình tĩnh và mô hình cập nhật cửa sổ trượt }
    for m_idx in (3, 4, 5):
        Xm, ym = slices[m_idx]
        p_static = static_cal.predict_proba(static_clf.predict_proba(Xm)[:, 1])
        drift_info = evaluate_temporal_drift(ref_probs, p_static)

        # Stream absolute prediction error into Page-Hinkley (subsampled every 25 txns for concise trace)
        ph_alarms = sum(
            1 for err in np.abs(ym[::25] - p_static[::25]) if ph_monitor.update(float(err))
        )
        static_metrics = _score_slice(ym, p_static)
        static_months.append({
            "month": m_idx + 1,
            **static_metrics,
            "score_psi_vs_m3": drift_info["psi"],
            "psi_status": drift_info["status"],
            "page_hinkley_alarms": ph_alarms,
        })

        # Adaptive rolling refit: train on all prior months except last (used for Platt calibration)
        X_ad_tr = np.vstack([slices[j][0] for j in range(m_idx - 1)])
        y_ad_tr = np.concatenate([slices[j][1] for j in range(m_idx - 1)])
        X_ad_va, y_ad_va = slices[m_idx - 1]
        ad_clf, ad_cal = _fit_calibrated(X_ad_tr, y_ad_tr, X_ad_va, y_ad_va)
        p_ad = ad_cal.predict_proba(ad_clf.predict_proba(Xm)[:, 1])
        ad_metrics = _score_slice(ym, p_ad)
        adaptive_months.append({
            "month": m_idx + 1,
            **ad_metrics,
            "pr_auc_delta_vs_static": round(ad_metrics["pr_auc"] - static_metrics["pr_auc"], 4),
            "ece_delta_vs_static": round(ad_metrics["ece"] - static_metrics["ece"], 5),
        })

    mean_static_pr = round(float(np.mean([m["pr_auc"] for m in static_months])), 4)
    mean_adapt_pr = round(float(np.mean([m["pr_auc"] for m in adaptive_months])), 4)
    mean_static_ece = round(float(np.mean([m["ece"] for m in static_months])), 5)
    mean_adapt_ece = round(float(np.mean([m["ece"] for m in adaptive_months])), 5)

    report: dict[str, Any] = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "elapsed_sec": round(time.time() - t0, 1),
        "dataset": "IEEE-CIS (590,540 rows, 20 causal tabular + entity-graph features, 6 chronological ~30d slices)",
        "total_rows": total,
        "summary": {
            "mean_static_pr_auc_m4_m6": mean_static_pr,
            "mean_adaptive_pr_auc_m4_m6": mean_adapt_pr,
            "relative_pr_auc_gain_pct": round(((mean_adapt_pr - mean_static_pr) / max(mean_static_pr, 1e-6)) * 100.0, 2),
            "mean_static_ece_m4_m6": mean_static_ece,
            "mean_adaptive_ece_m4_m6": mean_adapt_ece,
            "total_page_hinkley_alarms": int(ph_monitor.drift_count),
        },
        "static_champion_months": static_months,
        "adaptive_refit_months": adaptive_months,
    }
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    out = ARTIFACTS_DIR / "drift_evaluation.json"
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Drift evaluation finished in {report['elapsed_sec']}s -> {out}")
    print(f"  Mean M4-M6 PR-AUC: Static={mean_static_pr:.4f} vs Adaptive={mean_adapt_pr:.4f} ({report['summary']['relative_pr_auc_gain_pct']:+.2f}%)")
    print(f"  Mean M4-M6 ECE   : Static={mean_static_ece:.5f} vs Adaptive={mean_adapt_ece:.5f} | PH alarms={ph_monitor.drift_count}")
    return report


if __name__ == "__main__":
    run_drift_evaluation()
