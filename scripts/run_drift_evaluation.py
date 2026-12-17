"""Chronological concept-drift evaluation on IEEE-CIS (590,540 rows): Static vs. Page-Hinkley vs. Monthly Refit."""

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
PH_DELTA = 0.002
PH_THRESHOLD = 50.0
PH_MIN_SAMPLES = 1000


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


def _stream_ph_squared_errors(
    monitor: PageHinkleyDriftMonitor, y: np.ndarray, probs: np.ndarray,
) -> int:
    """Feed streaming squared prediction errors e_t = (y_t - p_t)^2 into Page-Hinkley (Eq. 10)."""
    errs = (y.astype(np.float64) - probs.astype(np.float64)) ** 2
    return sum(1 for e in errs if monitor.update(float(e)))


def _seed_monitor(y_ref: np.ndarray, p_ref: np.ndarray) -> PageHinkleyDriftMonitor:
    """Create a Page-Hinkley monitor warmed up on reference validation squared errors without counting warm-up alarms."""
    mon = PageHinkleyDriftMonitor(delta=PH_DELTA, threshold=PH_THRESHOLD, min_samples=PH_MIN_SAMPLES, alpha=1.0)
    errs = (y_ref.astype(np.float64) - p_ref.astype(np.float64)) ** 2
    mon.n_samples = int(len(errs))
    mon.running_mean = float(np.mean(errs))
    mon.cumulative_sum = 0.0
    mon.min_cumulative_sum = 0.0
    return mon


def run_drift_evaluation() -> dict[str, Any]:
    """Compare Static, Page-Hinkley-triggered adaptive refit, and Scheduled monthly refit on IEEE-CIS Months 4-6."""
    t0 = time.time()
    X_tr, y_tr, X_va, y_va, X_te, y_te, total = build_causal_online_features()
    X_all = np.vstack([X_tr, X_va, X_te])
    y_all = np.concatenate([y_tr, y_va, y_te])

    edges = np.linspace(0, len(y_all), 7, dtype=int)
    slices = [(X_all[edges[i] : edges[i + 1]], y_all[edges[i] : edges[i + 1]]) for i in range(6)]
    slice_rates = [round(float(np.mean(s[1])), 5) for s in slices]

    # Initial model: Months 1-2 train, Month 3 Platt validation
    X_init_tr = np.vstack([slices[0][0], slices[1][0]])
    y_init_tr = np.concatenate([slices[0][1], slices[1][1]])
    X_init_va, y_init_va = slices[2]
    static_clf, static_cal = _fit_calibrated(X_init_tr, y_init_tr, X_init_va, y_init_va)
    ref_probs = static_cal.predict_proba(static_clf.predict_proba(X_init_va)[:, 1])
    ref_brier = round(float(brier_score_loss(y_init_va, ref_probs)), 5)

    # Track Page-Hinkley on both the static model (passive alert trace) and the active PH-triggered model
    static_ph = _seed_monitor(y_init_va, ref_probs)
    active_ph = _seed_monitor(y_init_va, ref_probs)
    ph_clf, ph_cal = static_clf, static_cal
    ph_refits = 0

    static_months: list[dict[str, Any]] = []
    ph_months: list[dict[str, Any]] = []
    scheduled_months: list[dict[str, Any]] = []

    for m_idx in (3, 4, 5):
        Xm, ym = slices[m_idx]

        # 1. Static champion (0 refits)
        p_static = static_cal.predict_proba(static_clf.predict_proba(Xm)[:, 1])
        drift_info = evaluate_temporal_drift(ref_probs, p_static)
        static_alarms = _stream_ph_squared_errors(static_ph, ym, p_static)
        st_m = _score_slice(ym, p_static)
        static_months.append({
            "month": m_idx + 1,
            **st_m,
            "score_psi_vs_m3": drift_info["psi"],
            "psi_status": drift_info["status"],
            "page_hinkley_alarms": static_alarms,
        })

        # 2. Scheduled monthly expanding-window refit (unconditional refit before Months 5 & 6)
        if m_idx == 3:
            sch_clf, sch_cal = static_clf, static_cal
        else:
            X_s_tr = np.vstack([slices[j][0] for j in range(m_idx - 1)])
            y_s_tr = np.concatenate([slices[j][1] for j in range(m_idx - 1)])
            X_s_va, y_s_va = slices[m_idx - 1]
            sch_clf, sch_cal = _fit_calibrated(X_s_tr, y_s_tr, X_s_va, y_s_va)
        p_sch = sch_cal.predict_proba(sch_clf.predict_proba(Xm)[:, 1])
        sch_m = _score_slice(ym, p_sch)
        scheduled_months.append({
            "month": m_idx + 1,
            **sch_m,
            "refit_before_month": m_idx > 3,
            "pr_auc_delta_vs_static": round(sch_m["pr_auc"] - st_m["pr_auc"], 4),
            "ece_delta_vs_static": round(sch_m["ece"] - st_m["ece"], 5),
        })

        # 3. Page-Hinkley triggered adaptive refit (scores current month, then refits for NEXT month only if alarm fires)
        p_ph = ph_cal.predict_proba(ph_clf.predict_proba(Xm)[:, 1])
        ph_m = _score_slice(ym, p_ph)
        active_alarms = _stream_ph_squared_errors(active_ph, ym, p_ph)
        triggered_next = active_alarms > 0 and m_idx < 5
        ph_months.append({
            "month": m_idx + 1,
            **ph_m,
            "page_hinkley_alarms_on_active": active_alarms,
            "triggered_refit_for_next_month": triggered_next,
            "pr_auc_delta_vs_static": round(ph_m["pr_auc"] - st_m["pr_auc"], 4),
            "ece_delta_vs_static": round(ph_m["ece"] - st_m["ece"], 5),
        })
        if triggered_next:
            X_p_tr = np.vstack([slices[j][0] for j in range(m_idx)])
            y_p_tr = np.concatenate([slices[j][1] for j in range(m_idx)])
            X_p_va, y_p_va = slices[m_idx]
            ph_clf, ph_cal = _fit_calibrated(X_p_tr, y_p_tr, X_p_va, y_p_va)
            p_va_new = ph_cal.predict_proba(ph_clf.predict_proba(X_p_va)[:, 1])
            active_ph = _seed_monitor(y_p_va, p_va_new)
            ph_refits += 1

    mean_st_pr = round(float(np.mean([m["pr_auc"] for m in static_months])), 4)
    mean_ph_pr = round(float(np.mean([m["pr_auc"] for m in ph_months])), 4)
    mean_sc_pr = round(float(np.mean([m["pr_auc"] for m in scheduled_months])), 4)
    mean_st_ece = round(float(np.mean([m["ece"] for m in static_months])), 5)
    mean_ph_ece = round(float(np.mean([m["ece"] for m in ph_months])), 5)
    mean_sc_ece = round(float(np.mean([m["ece"] for m in scheduled_months])), 5)

    report: dict[str, Any] = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "elapsed_sec": round(time.time() - t0, 1),
        "dataset": "IEEE-CIS (590,540 rows, 20 causal tabular + entity-graph features, 6 chronological ~30d slices)",
        "total_rows": total,
        "slice_fraud_rates_m1_m6": slice_rates,
        "reference_m3_brier": ref_brier,
        "page_hinkley_config": {
            "error_stream": "squared_error (y_t - p_t)^2",
            "delta": PH_DELTA,
            "threshold_lambda": PH_THRESHOLD,
            "min_samples": PH_MIN_SAMPLES,
            "alpha": 1.0,
            "warmup_slice": "Month 3 validation",
        },
        "summary": {
            "mean_static_pr_auc_m4_m6": mean_st_pr,
            "mean_ph_triggered_pr_auc_m4_m6": mean_ph_pr,
            "mean_adaptive_pr_auc_m4_m6": mean_sc_pr,
            "relative_pr_auc_gain_pct": round(((mean_sc_pr - mean_st_pr) / max(mean_st_pr, 1e-6)) * 100.0, 2),
            "ph_relative_pr_auc_gain_pct": round(((mean_ph_pr - mean_st_pr) / max(mean_st_pr, 1e-6)) * 100.0, 2),
            "mean_static_ece_m4_m6": mean_st_ece,
            "mean_ph_triggered_ece_m4_m6": mean_ph_ece,
            "mean_adaptive_ece_m4_m6": mean_sc_ece,
            "ph_refits_executed": ph_refits,
            "scheduled_monthly_refits_executed": 2,
            "total_page_hinkley_alarms_static": int(static_ph.drift_count),
        },
        "static_champion_months": static_months,
        "ph_triggered_months": ph_months,
        "adaptive_refit_months": scheduled_months,
    }
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    out = ARTIFACTS_DIR / "drift_evaluation.json"
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Drift evaluation finished in {report['elapsed_sec']}s -> {out}")
    print(f"  Slice fraud rates M1-M6: {slice_rates} | M3 ref Brier={ref_brier}")
    print(f"  Static   M4-M6 mean: PR={mean_st_pr:.4f} | ECE={mean_st_ece:.5f} | Static PH alarms={static_ph.drift_count}")
    print(f"  PH-Trig  M4-M6 mean: PR={mean_ph_pr:.4f} | ECE={mean_ph_ece:.5f} | Refits={ph_refits}")
    print(f"  Monthly  M4-M6 mean: PR={mean_sc_pr:.4f} | ECE={mean_sc_ece:.5f} | Refits=2")
    for s, p, c in zip(static_months, ph_months, scheduled_months):
        print(
            f"  M{s['month']}: PSI={s['score_psi_vs_m3']:.4f} | stPH={s['page_hinkley_alarms']} actPH={p['page_hinkley_alarms_on_active']} "
            f"| PR st={s['pr_auc']:.4f} ph={p['pr_auc']:.4f} mo={c['pr_auc']:.4f} "
            f"| ECE st={s['ece']:.5f} ph={p['ece']:.5f} mo={c['ece']:.5f}"
        )
    return report


if __name__ == "__main__":
    run_drift_evaluation()
