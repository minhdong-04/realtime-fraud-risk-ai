"""Reproducible scientific benchmark: baselines, 95% CI, ablations, and 3-dataset leakage proofs."""

from __future__ import annotations

import importlib
import json
import sys
import time
from pathlib import Path
from typing import Any, cast

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, IsolationForest, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import auc, brier_score_loss, f1_score, precision_recall_curve, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.ml.evaluation.calibration import fit_platt_scaler, platt_scale_probabilities  # noqa: E402
from backend.ml.evaluation.threshold_optimizer import compute_expected_cost  # noqa: E402
from scripts.train_xgboost_real import build_causal_online_features  # noqa: E402

ARTIFACTS_DIR = ROOT_DIR / "backend" / "ml" / "artifacts"
XGB_V1_PARAMS: dict[str, Any] = {
    "n_estimators": 140, "max_depth": 4, "learning_rate": 0.08, "subsample": 0.8,
    "colsample_bytree": 0.8, "min_child_weight": 15, "tree_method": "hist",
    "eval_metric": "aucpr", "random_state": 42, "n_jobs": -1,
}


def compute_ece(y_true: np.ndarray, y_proba: np.ndarray, n_bins: int = 15) -> float:
    """Compute Expected Calibration Error (ECE) across uniform probability bins."""
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece, n = 0.0, len(y_true)
    for lo, hi in zip(edges[:-1], edges[1:]):
        mask = (y_proba >= lo) & (y_proba <= hi if hi == 1.0 else y_proba < hi)
        if np.any(mask):
            ece += (float(mask.sum()) / n) * abs(float(y_true[mask].mean()) - float(y_proba[mask].mean()))
    return round(ece, 5)


def bootstrap_auc_ci(y_true: np.ndarray, scores: np.ndarray, n_boot: int = 120) -> tuple[list[float], list[float]]:
    """Compute 95% stratified bootstrap confidence intervals for PR-AUC and ROC-AUC."""
    rng = np.random.default_rng(42)
    pos_idx, neg_idx = np.flatnonzero(y_true == 1), np.flatnonzero(y_true == 0)
    pr_vals, roc_vals = [], []
    for _ in range(n_boot):
        idx = np.concatenate([rng.choice(pos_idx, len(pos_idx), True), rng.choice(neg_idx, len(neg_idx), True)])
        yt, sc = y_true[idx], scores[idx]
        p, r, _ = precision_recall_curve(yt, sc)
        pr_vals.append(float(auc(r, p)))
        roc_vals.append(float(roc_auc_score(yt, sc)))
    pr_ci = [round(float(np.percentile(pr_vals, 2.5)), 4), round(float(np.percentile(pr_vals, 97.5)), 4)]
    roc_ci = [round(float(np.percentile(roc_vals, 2.5)), 4), round(float(np.percentile(roc_vals, 97.5)), 4)]
    return pr_ci, roc_ci


def best_cost_threshold(y_val: np.ndarray, val_p: np.ndarray, cost_fn: float = 100.0, cost_fp: float = 1.0) -> float:
    """Grid-search validation threshold in [0.01, 0.90] minimizing expected business cost."""
    grid = np.concatenate([np.linspace(0.01, 0.10, 19), np.linspace(0.12, 0.90, 40)])
    return float(min(grid, key=lambda th: compute_expected_cost(y_val, val_p, float(th), cost_fn, cost_fp)))


def measure_latency_ms(fn: Any, X_sample: np.ndarray, runs: int = 200) -> tuple[float, float]:
    """Measure single-transaction online scoring latency (p50 and p95 in ms)."""
    rows = [X_sample[i : i + 1] for i in range(min(runs, len(X_sample)))]
    for r in rows[:15]:
        fn(r)
    times = []
    for r in rows:
        t0 = time.perf_counter()
        fn(r)
        times.append((time.perf_counter() - t0) * 1000.0)
    return round(float(np.percentile(times, 50)), 3), round(float(np.percentile(times, 95)), 3)


def _downsample_curve(rec: np.ndarray, prec: np.ndarray, max_pts: int = 120) -> dict[str, list[float]]:
    """Downsample PR curve points evenly so JSON artifacts stay lightweight."""
    idx = np.linspace(0, len(rec) - 1, min(max_pts, len(rec)), dtype=int)
    return {"recall": [round(float(rec[i]), 4) for i in idx], "precision": [round(float(prec[i]), 4) for i in idx]}


def evaluate_scores(
    name: str, y_val: np.ndarray, val_s: np.ndarray, y_te: np.ndarray, te_s: np.ndarray,
    lat_ms: tuple[float, float], with_ci: bool = True, include_curve: bool = False,
) -> dict[str, Any]:
    """Compute complete discrimination, calibration, business-cost, and latency metrics."""
    prec_c, rec_c, _ = precision_recall_curve(y_te, te_s)
    pr_auc, roc_auc = round(float(auc(rec_c, prec_c)), 4), round(float(roc_auc_score(y_te, te_s)), 4)
    opt_th = best_cost_threshold(y_val, val_s)
    preds = (te_s >= opt_th).astype(int)
    cost_opt = compute_expected_cost(y_te, te_s, opt_th, 100.0, 1.0)
    cost_050 = compute_expected_cost(y_te, te_s, 0.50, 100.0, 1.0)
    pr_ci, roc_ci = bootstrap_auc_ci(y_te, te_s) if with_ci else ([pr_auc, pr_auc], [roc_auc, roc_auc])
    row: dict[str, Any] = {
        "model": name, "pr_auc": pr_auc, "pr_auc_ci95": pr_ci, "roc_auc": roc_auc, "roc_auc_ci95": roc_ci,
        "brier": round(float(brier_score_loss(y_te, np.clip(te_s, 0.0, 1.0))), 5),
        "ece": compute_ece(y_te, np.clip(te_s, 0.0, 1.0)),
        "optimal_threshold": round(opt_th, 3), "expected_cost_opt": round(cost_opt, 1),
        "expected_cost_050": round(cost_050, 1),
        "cost_reduction_pct": round((1.0 - cost_opt / max(cost_050, 1.0)) * 100.0, 2),
        "recall_at_opt": round(float(recall_score(y_te, preds, zero_division=cast(Any, 0))), 4),
        "precision_at_opt": round(float(precision_score(y_te, preds, zero_division=cast(Any, 0))), 4),
        "f1_at_opt": round(float(f1_score(y_te, preds, zero_division=cast(Any, 0))), 4),
        "latency_p50_ms": lat_ms[0], "latency_p95_ms": lat_ms[1],
    }
    if include_curve:
        row["pr_curve"] = _downsample_curve(rec_c, prec_c)
    return row


def _make_lgbm(n_estimators: int = 200) -> Any | None:
    """Create LightGBM classifier via dynamic import so production deps stay lean."""
    try:
        lgb = importlib.import_module("lightgbm")
    except ImportError:
        return None
    return lgb.LGBMClassifier(
        n_estimators=n_estimators, max_depth=6, num_leaves=31, learning_rate=0.05,
        subsample=0.8, colsample_bytree=0.8, min_child_samples=50, random_state=42, n_jobs=-1, verbose=-1,
    )


def run_ieee_baselines(
    X_tr: np.ndarray, y_tr: np.ndarray, X_va: np.ndarray, y_va: np.ndarray, X_te: np.ndarray, y_te: np.ndarray,
) -> list[dict[str, Any]]:
    """Train and benchmark 7 models on identical 20 causal online tabular + entity-graph features."""
    rows: list[dict[str, Any]] = []
    specs: list[tuple[str, Any, bool]] = [
        ("Logistic Regression", make_pipeline(StandardScaler(), LogisticRegression(max_iter=300, random_state=42)), False),
        ("Random Forest", RandomForestClassifier(n_estimators=100, max_depth=12, min_samples_leaf=20, random_state=42, n_jobs=-1), False),
        ("HistGradientBoosting", HistGradientBoostingClassifier(max_iter=160, max_depth=6, learning_rate=0.06, random_state=42), False),
    ]
    if (lgb_clf := _make_lgbm(220)) is not None:
        specs.append(("LightGBM", lgb_clf, False))
    specs.append(("XGBoost (Raw)", XGBClassifier(early_stopping_rounds=25, **XGB_V1_PARAMS), True))

    xgb_model: Any = None
    xgb_va = xgb_te = np.zeros(1)
    for name, clf, use_eval in specs:
        clf.fit(X_tr, y_tr, eval_set=[(X_va, y_va)], verbose=False) if use_eval else clf.fit(X_tr, y_tr)
        va_p, te_p = clf.predict_proba(X_va)[:, 1], clf.predict_proba(X_te)[:, 1]
        if use_eval:
            xgb_model, xgb_va, xgb_te = clf, va_p, te_p
        rows.append(evaluate_scores(name, y_va, va_p, y_te, te_p, measure_latency_ms(clf.predict_proba, X_te), include_curve=True))

    pa, pb = fit_platt_scaler(y_va, xgb_va)
    va_cal, te_cal = platt_scale_probabilities(xgb_va, pa, pb), platt_scale_probabilities(xgb_te, pa, pb)
    lat_cal = measure_latency_ms(lambda x: platt_scale_probabilities(xgb_model.predict_proba(x)[:, 1], pa, pb), X_te)
    rows.append(evaluate_scores("XGBoost + Platt", y_va, va_cal, y_te, te_cal, lat_cal, include_curve=True))

    rng = np.random.default_rng(42)
    norm = X_tr[y_tr == 0]
    iso = IsolationForest(n_estimators=100, max_samples=cast(Any, 256), contamination=cast(Any, 0.02), random_state=42, n_jobs=-1)
    iso.fit(norm[rng.choice(len(norm), min(50_000, len(norm)), replace=False)])
    va_hyb = 0.7 * va_cal + 0.3 * np.clip(-iso.score_samples(X_va), 0.0, 1.0)
    te_hyb = 0.7 * te_cal + 0.3 * np.clip(-iso.score_samples(X_te), 0.0, 1.0)
    lat_hyb = measure_latency_ms(
        lambda x: 0.7 * platt_scale_probabilities(xgb_model.predict_proba(x)[:, 1], pa, pb) + 0.3 * np.clip(-iso.score_samples(x), 0.0, 1.0),
        X_te,
    )
    rows.append(evaluate_scores("Hybrid (XGB+Platt+IF)", y_va, va_hyb, y_te, te_hyb, lat_hyb, include_curve=True))
    return rows


def run_ablations_and_datasets(
    X_tr: np.ndarray, y_tr: np.ndarray, X_va: np.ndarray, y_va: np.ndarray, X_te: np.ndarray, y_te: np.ndarray,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Run leakage/feature/offline-vs-online ablations and 3-dataset temporal benchmarks."""
    ablations: dict[str, Any] = {}

    m8 = XGBClassifier(early_stopping_rounds=25, **XGB_V1_PARAMS)
    m8.fit(X_tr[:, :8], y_tr, eval_set=[(X_va[:, :8], y_va)], verbose=False)
    ablations["ieee_8_core_features"] = evaluate_scores(
        "IEEE 8 Core Features", y_va, m8.predict_proba(X_va[:, :8])[:, 1], y_te, m8.predict_proba(X_te[:, :8])[:, 1],
        measure_latency_ms(m8.predict_proba, X_te[:, :8]), with_ci=False,
    )

    m16 = XGBClassifier(early_stopping_rounds=25, **XGB_V1_PARAMS)
    m16.fit(X_tr[:, :16], y_tr, eval_set=[(X_va[:, :16], y_va)], verbose=False)
    p16_a, p16_b = fit_platt_scaler(y_va, m16.predict_proba(X_va[:, :16])[:, 1])
    v16 = platt_scale_probabilities(m16.predict_proba(X_va[:, :16])[:, 1], p16_a, p16_b)
    t16 = platt_scale_probabilities(m16.predict_proba(X_te[:, :16])[:, 1], p16_a, p16_b)
    ablations["ieee_16_tabular_features"] = evaluate_scores(
        "IEEE 16 Tabular (v2.1)", y_va, v16, y_te, t16,
        measure_latency_ms(m16.predict_proba, X_te[:, :16]), with_ci=True,
    )

    X_all, y_all = np.vstack([X_tr, X_va, X_te]), np.concatenate([y_tr, y_va, y_te])
    Xr_tr, Xr_tmp, yr_tr, yr_tmp = train_test_split(X_all, y_all, test_size=0.40, stratify=y_all, random_state=42)
    Xr_va, Xr_te, yr_va, yr_te = train_test_split(Xr_tmp, yr_tmp, test_size=0.50, stratify=yr_tmp, random_state=42)
    mlk = XGBClassifier(early_stopping_rounds=25, **XGB_V1_PARAMS)
    mlk.fit(Xr_tr, yr_tr, eval_set=[(Xr_va, yr_va)], verbose=False)
    ablations["ieee_random_split_leaky"] = evaluate_scores(
        "IEEE Random Split (Leaky)", np.asarray(yr_va), mlk.predict_proba(Xr_va)[:, 1],
        np.asarray(yr_te), mlk.predict_proba(Xr_te)[:, 1], (0.0, 0.0), with_ci=False,
    )

    rich_dir = ROOT_DIR / "data" / "features" / "ieee_cis"
    r_tr, r_va, r_te = [pd.read_parquet(rich_dir / f"rich_{s}.parquet") for s in ("train", "val", "test")]
    rcols = [c for c in r_tr.columns if c not in ("isFraud", "TransactionDT")]
    Xrt, yrt = r_tr[rcols].fillna(0).to_numpy(np.float32), r_tr["isFraud"].to_numpy(np.int32)
    Xrv, yrv = r_va[rcols].fillna(0).to_numpy(np.float32), r_va["isFraud"].to_numpy(np.int32)
    Xre, yre = r_te[rcols].fillna(0).to_numpy(np.float32), r_te["isFraud"].to_numpy(np.int32)
    m_rich = XGBClassifier(early_stopping_rounds=25, **XGB_V1_PARAMS)
    m_rich.fit(Xrt, yrt, eval_set=[(Xrv, yrv)], verbose=False)
    r_rich = evaluate_scores(
        "IEEE Offline Rich (71 feat)", yrv, m_rich.predict_proba(Xrv)[:, 1], yre, m_rich.predict_proba(Xre)[:, 1],
        measure_latency_ms(m_rich.predict_proba, Xre), with_ci=False, include_curve=True,
    )
    r_rich["features_count"] = len(rcols)
    ablations["ieee_offline_rich_71_features"] = r_rich

    cross: list[dict[str, Any]] = []
    ulb_dir = ROOT_DIR / "data" / "processed" / "ubl_creditcard"
    ut, uv, ue = [pd.read_parquet(ulb_dir / f"{s}.parquet") for s in ("train", "val", "test")]
    ucols = [c for c in ut.columns if c != "isFraud"]
    for label, clf, ev in [("XGBoost", XGBClassifier(early_stopping_rounds=25, **XGB_V1_PARAMS), True), ("LightGBM", _make_lgbm(200), False)]:
        if clf is None:
            continue
        Xut, yut = ut[ucols].to_numpy(np.float32), ut["isFraud"].to_numpy(np.int32)
        Xuv, yuv = uv[ucols].to_numpy(np.float32), uv["isFraud"].to_numpy(np.int32)
        Xue, yue = ue[ucols].to_numpy(np.float32), ue["isFraud"].to_numpy(np.int32)
        clf.fit(Xut, yut, eval_set=[(Xuv, yuv)], verbose=False) if ev else clf.fit(Xut, yut)
        res = evaluate_scores(label, yuv, clf.predict_proba(Xuv)[:, 1], yue, clf.predict_proba(Xue)[:, 1], measure_latency_ms(clf.predict_proba, Xue), with_ci=False)
        cross.append({"dataset": "ULB CreditCard (284K)", "regime": "Temporal (30 PCA+Amt+Time)", "rows": len(ut) + len(uv) + len(ue), **res})

    ps_dir = ROOT_DIR / "data" / "processed" / "paysim"
    pt, pv, pe = [pd.read_parquet(ps_dir / f"{s}.parquet") for s in ("train", "val", "test")]
    ps_causal = ["step", "amount", "oldbalanceOrg", "oldbalanceDest", "amount_ratio_orig", "dest_is_merchant", "dest_empty_before", "is_transfer"]
    ps_leaky = [c for c in pt.columns if c != "isFraud"]
    for regime, cols in [("Pre-Txn Causal (8 feat, Leakage-Free)", ps_causal), ("Post-Balance (12 feat, Leaky)", ps_leaky)]:
        clf = XGBClassifier(early_stopping_rounds=25, **XGB_V1_PARAMS)
        Xpt, ypt = pt[cols].to_numpy(np.float32), pt["isFraud"].to_numpy(np.int32)
        Xpv, ypv = pv[cols].to_numpy(np.float32), pv["isFraud"].to_numpy(np.int32)
        Xpe, ype = pe[cols].to_numpy(np.float32), pe["isFraud"].to_numpy(np.int32)
        clf.fit(Xpt, ypt, eval_set=[(Xpv, ypv)], verbose=False)
        res = evaluate_scores("XGBoost", ypv, clf.predict_proba(Xpv)[:, 1], ype, clf.predict_proba(Xpe)[:, 1], measure_latency_ms(clf.predict_proba, Xpe), with_ci=False)
        entry = {"dataset": "PaySim (2.77M)", "regime": regime, "rows": len(pt) + len(pv) + len(pe), **res}
        cross.append(entry)
        ablations["paysim_post_balance_leaky" if "Leaky" in regime else "paysim_pre_txn_causal"] = entry

    return ablations, cross


def main() -> dict[str, Any]:
    """Run all scientific experiments and write benchmark_results.json."""
    t0 = time.time()
    X_tr, y_tr, X_va, y_va, X_te, y_te, total = build_causal_online_features()
    baselines = run_ieee_baselines(X_tr, y_tr, X_va, y_va, X_te, y_te)
    ablations, cross = run_ablations_and_datasets(X_tr, y_tr, X_va, y_va, X_te, y_te)
    report = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "elapsed_sec": round(time.time() - t0, 1),
        "ieee_cis_split": {"total": total, "train": len(y_tr), "val": len(y_va), "test": len(y_te), "test_fraud_rate": round(float(y_te.mean()), 5)},
        "baselines_ieee_20_causal": baselines,
        "ablations": ablations,
        "cross_dataset": cross,
    }
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    with open(ARTIFACTS_DIR / "benchmark_results.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(f"Benchmark completed in {report['elapsed_sec']}s -> {ARTIFACTS_DIR / 'benchmark_results.json'}")
    for r in baselines:
        print(f"  {r['model']:24s} PR={r['pr_auc']:.4f} {r['pr_auc_ci95']} ROC={r['roc_auc']:.4f} ECE={r['ece']:.4f} Cost={r['expected_cost_opt']:,.0f} p95={r['latency_p95_ms']:.2f}ms")
    return report


if __name__ == "__main__":
    main()
