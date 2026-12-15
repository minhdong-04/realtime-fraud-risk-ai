"""Full Scopus Q1 (Elsevier ESWA/DSS) benchmark, ablation, calibration, multi-seed, and financial cost suite."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any, cast

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, IsolationForest, RandomForestClassifier
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.ml.evaluation.calibration import fit_platt_scaler, platt_scale_probabilities  # noqa: E402
from backend.ml.evaluation.threshold_optimizer import compute_expected_cost  # noqa: E402
from scripts.journal_cross_eval import (  # noqa: E402
    catboost_clf, lgbm_clf, run_multiseed_and_cross_financial, xgb_params,
)
from scripts.journal_metrics import (  # noqa: E402
    alert_budget_curve, apply_temperature, bahnsen_bayes_eval, best_global_bahnsen_threshold,
    bootstrap_metrics_ci, evaluate_predictions_financial, fit_temperature_scaler,
    paired_bootstrap_test, reliability_bins,
)
from scripts.run_scientific_benchmark import best_cost_threshold, measure_latency_ms  # noqa: E402
from scripts.train_xgboost_real import build_causal_online_features  # noqa: E402

ARTIFACTS_DIR = ROOT_DIR / "backend" / "ml" / "artifacts"
N_BOOT = 1000


def _summarize_model(
    name: str, y_va: np.ndarray, va_p: np.ndarray, y_te: np.ndarray, te_p: np.ndarray,
    amt_va: np.ndarray, amt_te: np.ndarray, lat_ms: tuple[float, float],
) -> dict[str, Any]:
    """Compute complete ML, 1,000-draw CI, latency, fixed-cost, Bahnsen cost, and alert-budget metrics."""
    base = bootstrap_metrics_ci(y_te, te_p, n_boot=N_BOOT)
    opt_th = best_cost_threshold(y_va, va_p, 100.0, 1.0)
    fixed_opt = compute_expected_cost(y_te, te_p, opt_th, 100.0, 1.0)
    fixed_050 = compute_expected_cost(y_te, te_p, 0.50, 100.0, 1.0)
    bahnsen_5 = bahnsen_bayes_eval(y_te, te_p, amt_te, c_admin=5.0, friction_rate=0.0)
    global_th = best_global_bahnsen_threshold(y_va, va_p, amt_va, c_admin=5.0, friction_rate=0.0)
    bahnsen_global = evaluate_predictions_financial(y_te, (te_p >= global_th).astype(np.int32), amt_te, c_admin=5.0)
    budgets = alert_budget_curve(y_te, te_p, amt_te, budgets=(0.005, 0.01, 0.02, 0.05, 0.10))
    return {
        "model": name, **base,
        "latency_p50_ms": lat_ms[0], "latency_p95_ms": lat_ms[1],
        "fixed_cost_opt": round(fixed_opt, 1), "fixed_cost_050": round(fixed_050, 1),
        "bahnsen_c5_bayes": bahnsen_5, "bahnsen_c5_global": bahnsen_global,
        "alert_budgets": budgets,
    }


def run_nine_baselines(
    X_tr: np.ndarray, y_tr: np.ndarray, X_va: np.ndarray, y_va: np.ndarray,
    X_te: np.ndarray, y_te: np.ndarray, amt_va: np.ndarray, amt_te: np.ndarray,
) -> tuple[list[dict[str, Any]], dict[str, np.ndarray], dict[str, np.ndarray]]:
    """Train and benchmark 9 models (incl. CatBoost + MLP) on 20 causal online IEEE-CIS features."""
    specs: list[tuple[str, Any, str]] = [
        ("Logistic Regression", make_pipeline(StandardScaler(), LogisticRegression(max_iter=300, random_state=42)), "fit"),
        ("Random Forest", RandomForestClassifier(n_estimators=100, max_depth=12, min_samples_leaf=20, random_state=42, n_jobs=-1), "fit"),
        ("MLP (Neural Net)", make_pipeline(StandardScaler(), MLPClassifier(hidden_layer_sizes=(64, 32), max_iter=30, early_stopping=True, batch_size=1024, random_state=42)), "fit"),
        ("HistGradientBoosting", HistGradientBoostingClassifier(max_iter=160, max_depth=6, learning_rate=0.06, random_state=42), "fit"),
        ("LightGBM", lgbm_clf(42), "fit"),
        ("CatBoost", catboost_clf(42), "cat"),
        ("XGBoost (Raw)", XGBClassifier(early_stopping_rounds=25, **xgb_params(42)), "xgb"),
    ]
    rows: list[dict[str, Any]] = []
    val_scores: dict[str, np.ndarray] = {}
    test_scores: dict[str, np.ndarray] = {}
    xgb_model: Any = None

    for name, clf, mode in specs:
        if mode == "xgb":
            clf.fit(X_tr, y_tr, eval_set=[(X_va, y_va)], verbose=False)
            xgb_model = clf
        elif mode == "cat":
            clf.fit(X_tr, y_tr, eval_set=(X_va, y_va), early_stopping_rounds=30, verbose=False)
        else:
            clf.fit(X_tr, y_tr)
        va_p, te_p = clf.predict_proba(X_va)[:, 1], clf.predict_proba(X_te)[:, 1]
        val_scores[name], test_scores[name] = va_p, te_p
        if hasattr(clf, "n_jobs"):
            clf.set_params(n_jobs=1)
        lat = measure_latency_ms(clf.predict_proba, X_te)
        print(f"   baseline {name:22s} done (p95={lat[1]:.2f}ms)", flush=True)
        rows.append(_summarize_model(name, y_va, va_p, y_te, te_p, amt_va, amt_te, lat))

    pa, pb = fit_platt_scaler(y_va, val_scores["XGBoost (Raw)"])
    va_platt = platt_scale_probabilities(val_scores["XGBoost (Raw)"], pa, pb)
    te_platt = platt_scale_probabilities(test_scores["XGBoost (Raw)"], pa, pb)
    val_scores["XGBoost + Platt"], test_scores["XGBoost + Platt"] = va_platt, te_platt
    lat_platt = measure_latency_ms(lambda x: platt_scale_probabilities(xgb_model.predict_proba(x)[:, 1], pa, pb), X_te)
    rows.append(_summarize_model("XGBoost + Platt", y_va, va_platt, y_te, te_platt, amt_va, amt_te, lat_platt))

    rng = np.random.default_rng(42)
    norm = X_tr[y_tr == 0]
    iso = IsolationForest(n_estimators=100, max_samples=cast(Any, 256), contamination=cast(Any, 0.02), random_state=42, n_jobs=1)
    iso.fit(norm[rng.choice(len(norm), min(50_000, len(norm)), replace=False)])
    va_hyb = 0.7 * va_platt + 0.3 * np.clip(-iso.score_samples(X_va), 0.0, 1.0)
    te_hyb = 0.7 * te_platt + 0.3 * np.clip(-iso.score_samples(X_te), 0.0, 1.0)
    val_scores["Hybrid (XGB+Platt+IF)"], test_scores["Hybrid (XGB+Platt+IF)"] = va_hyb, te_hyb
    lat_hyb = measure_latency_ms(lambda x: 0.7 * platt_scale_probabilities(xgb_model.predict_proba(x)[:, 1], pa, pb) + 0.3 * np.clip(-iso.score_samples(x), 0.0, 1.0), X_te)
    rows.append(_summarize_model("Hybrid (XGB+Platt+IF)", y_va, va_hyb, y_te, te_hyb, amt_va, amt_te, lat_hyb))
    return rows, val_scores, test_scores


def run_feature_and_rich_ablations(
    X_tr: np.ndarray, y_tr: np.ndarray, X_va: np.ndarray, y_va: np.ndarray,
    X_te: np.ndarray, y_te: np.ndarray, amt_va: np.ndarray, amt_te: np.ndarray,
) -> tuple[list[dict[str, Any]], dict[str, np.ndarray]]:
    """Run granular feature-group ablations (8, 16, 18-dev, 18-merch, 20) plus 71-rich vs 75-rich+graph."""
    subsets: list[tuple[str, list[int]]] = [
        ("8 Core Features", list(range(8))),
        ("16 Causal Tabular", list(range(16))),
        ("18 Tabular + Device-Graph", list(range(16)) + [16, 17]),
        ("18 Tabular + Merchant-Graph", list(range(16)) + [18, 19]),
        ("20 Full Causal (Tab + Graph)", list(range(20))),
    ]
    results: list[dict[str, Any]] = []
    ablation_scores: dict[str, np.ndarray] = {}

    for label, cols in subsets:
        clf = XGBClassifier(early_stopping_rounds=25, **xgb_params(42))
        clf.fit(X_tr[:, cols], y_tr, eval_set=[(X_va[:, cols], y_va)], verbose=False)
        va_raw, te_raw = clf.predict_proba(X_va[:, cols])[:, 1], clf.predict_proba(X_te[:, cols])[:, 1]
        pa, pb = fit_platt_scaler(y_va, va_raw)
        va_p, te_p = platt_scale_probabilities(va_raw, pa, pb), platt_scale_probabilities(te_raw, pa, pb)
        ablation_scores[label] = te_p
        lat = measure_latency_ms(lambda x, c=clf, a=pa, b=pb: platt_scale_probabilities(c.predict_proba(x)[:, 1], a, b), X_te[:, cols])
        results.append({"num_features": len(cols), **_summarize_model(label, y_va, va_p, y_te, te_p, amt_va, amt_te, lat)})

    rich_dir = ROOT_DIR / "data" / "features" / "ieee_cis"
    r_tr, r_va, r_te = [pd.read_parquet(rich_dir / f"rich_{s}.parquet") for s in ("train", "val", "test")]
    assert np.array_equal(r_tr["isFraud"].to_numpy(np.int32), y_tr), "Rich train split mismatch"
    assert np.array_equal(r_va["isFraud"].to_numpy(np.int32), y_va), "Rich val split mismatch"
    assert np.array_equal(r_te["isFraud"].to_numpy(np.int32), y_te), "Rich test split mismatch"
    rcols = [c for c in r_tr.columns if c not in ("isFraud", "TransactionDT")]
    R_tr, R_va, R_te = r_tr[rcols].fillna(0).to_numpy(np.float32), r_va[rcols].fillna(0).to_numpy(np.float32), r_te[rcols].fillna(0).to_numpy(np.float32)

    for label, A_tr, A_va, A_te in [
        ("71 Rich Offline Only", R_tr, R_va, R_te),
        ("75 Rich + 4 Causal Entity-Graph", np.hstack([R_tr, X_tr[:, 16:20]]), np.hstack([R_va, X_va[:, 16:20]]), np.hstack([R_te, X_te[:, 16:20]])),
    ]:
        clf = XGBClassifier(early_stopping_rounds=25, **xgb_params(42))
        clf.fit(A_tr, y_tr, eval_set=[(A_va, y_va)], verbose=False)
        va_raw, te_raw = clf.predict_proba(A_va)[:, 1], clf.predict_proba(A_te)[:, 1]
        pa, pb = fit_platt_scaler(y_va, va_raw)
        va_p, te_p = platt_scale_probabilities(va_raw, pa, pb), platt_scale_probabilities(te_raw, pa, pb)
        ablation_scores[label] = te_p
        lat = measure_latency_ms(lambda x, c=clf, a=pa, b=pb: platt_scale_probabilities(c.predict_proba(x)[:, 1], a, b), A_te)
        results.append({"num_features": A_tr.shape[1], **_summarize_model(label, y_va, va_p, y_te, te_p, amt_va, amt_te, lat)})
    return results, ablation_scores


def run_calibration_and_cost_sensitivity(
    y_va: np.ndarray, y_te: np.ndarray, amt_va: np.ndarray, amt_te: np.ndarray,
    raw_va: np.ndarray, raw_te: np.ndarray, platt_va: np.ndarray, platt_te: np.ndarray, hyb_te: np.ndarray,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Compare 5 calibration regimes and sweep Bahnsen instance-dependent costs across C_a and friction."""
    iso_cal = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip").fit(raw_va, y_va)
    te_iso = np.asarray(iso_cal.predict(raw_te), dtype=np.float64)
    temp = fit_temperature_scaler(y_va, raw_va)
    te_temp = apply_temperature(raw_te, temp)

    cal_rows: list[dict[str, Any]] = []
    for name, te_p in [
        ("Uncalibrated (XGB Raw)", raw_te),
        ("Platt Scaling (Logit)", platt_te),
        ("Isotonic Regression", te_iso),
        (f"Temperature Scaling (T={temp:.2f})", te_temp),
        ("Hybrid Blend (0.7 XGB + 0.3 IF)", hyb_te),
    ]:
        base = bootstrap_metrics_ci(y_te, te_p, n_boot=100)
        cal_rows.append({
            "method": name, "pr_auc": base["pr_auc"], "brier": base["brier"], "ece": base["ece"],
            "bahnsen_c5": bahnsen_bayes_eval(y_te, te_p, amt_te, c_admin=5.0),
            "bahnsen_c10": bahnsen_bayes_eval(y_te, te_p, amt_te, c_admin=10.0),
            "reliability_bins": reliability_bins(y_te, te_p, n_bins=10),
        })

    sens_rows: list[dict[str, Any]] = []
    for c_admin in (1.0, 5.0, 10.0, 25.0):
        for gamma in (0.0, 0.02):
            th_g = best_global_bahnsen_threshold(y_va, platt_va, amt_va, c_admin=c_admin, friction_rate=gamma)
            sens_rows.append({
                "c_admin": c_admin, "friction_rate": gamma,
                "bayes_calibrated": bahnsen_bayes_eval(y_te, platt_te, amt_te, c_admin, gamma),
                "bayes_uncalibrated": bahnsen_bayes_eval(y_te, raw_te, amt_te, c_admin, gamma),
                "global_threshold": evaluate_predictions_financial(y_te, (platt_te >= th_g).astype(np.int32), amt_te, c_admin, gamma),
                "naive_050": evaluate_predictions_financial(y_te, (platt_te >= 0.50).astype(np.int32), amt_te, c_admin, gamma),
            })
    return cal_rows, sens_rows


def main() -> dict[str, Any]:
    """Execute complete Q1 benchmark suite and write backend/ml/artifacts/journal_experiments.json."""
    t0 = time.time()
    print("[1/5] Building 20 causal online features...", flush=True)
    X_tr, y_tr, X_va, y_va, X_te, y_te, _ = build_causal_online_features()
    amt_va, amt_te = np.expm1(X_va[:, 8].astype(np.float64)), np.expm1(X_te[:, 8].astype(np.float64))

    print("[2/5] Running 9 baselines (n_boot=1000)...", flush=True)
    baselines, val_scores, test_scores = run_nine_baselines(X_tr, y_tr, X_va, y_va, X_te, y_te, amt_va, amt_te)
    print("[3/5] Running granular feature & 71/75 rich+graph ablations...", flush=True)
    ablations, abl_scores = run_feature_and_rich_ablations(X_tr, y_tr, X_va, y_va, X_te, y_te, amt_va, amt_te)
    print("[4/5] Running calibration & Bahnsen financial sensitivity...", flush=True)
    cal_rows, sens_rows = run_calibration_and_cost_sensitivity(
        y_va, y_te, amt_va, amt_te, val_scores["XGBoost (Raw)"], test_scores["XGBoost (Raw)"],
        val_scores["XGBoost + Platt"], test_scores["XGBoost + Platt"], test_scores["Hybrid (XGB+Platt+IF)"],
    )
    print("[5/5] Running 5-seed stability, paired tests & cross-dataset financial audit...", flush=True)
    ms_rows, cross_fin = run_multiseed_and_cross_financial(X_tr, y_tr, X_va, y_va, X_te, y_te, amt_te, n_boot=N_BOOT)

    pairs: list[tuple[str, np.ndarray, np.ndarray]] = [
        ("20_Causal_vs_16_Tabular", abl_scores["20 Full Causal (Tab + Graph)"], abl_scores["16 Causal Tabular"]),
        ("18_DeviceGraph_vs_16_Tabular", abl_scores["18 Tabular + Device-Graph"], abl_scores["16 Causal Tabular"]),
        ("18_MerchantGraph_vs_16_Tabular", abl_scores["18 Tabular + Merchant-Graph"], abl_scores["16 Causal Tabular"]),
        ("75_RichPlusGraph_vs_71_RichOnly", abl_scores["75 Rich + 4 Causal Entity-Graph"], abl_scores["71 Rich Offline Only"]),
        ("XGBPlatt_vs_CatBoost", test_scores["XGBoost + Platt"], test_scores["CatBoost"]),
        ("XGBPlatt_vs_LightGBM", test_scores["XGBoost + Platt"], test_scores["LightGBM"]),
        ("XGBPlatt_vs_MLP", test_scores["XGBoost + Platt"], test_scores["MLP (Neural Net)"]),
        ("XGBPlatt_vs_RandomForest", test_scores["XGBoost + Platt"], test_scores["Random Forest"]),
        ("XGBPlatt_vs_HybridIF", test_scores["XGBoost + Platt"], test_scores["Hybrid (XGB+Platt+IF)"]),
    ]
    sig_tests = {name: paired_bootstrap_test(y_te, a, b, n_boot=N_BOOT) for name, a, b in pairs}

    out = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "elapsed_sec": round(time.time() - t0, 1),
        "n_boot": N_BOOT,
        "ieee_test_total_fraud_usd": round(float(amt_te[y_te == 1].sum()), 2),
        "baselines_9_models": baselines,
        "feature_and_rich_ablations": ablations,
        "paired_significance_tests": sig_tests,
        "calibration_ablation": cal_rows,
        "financial_sensitivity_ieee": sens_rows,
        "multiseed_stability_5seeds": ms_rows,
        "cross_dataset_financial": cross_fin,
    }
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    with open(ARTIFACTS_DIR / "journal_experiments.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"[DONE] journal_experiments.json written in {out['elapsed_sec']}s")
    return out


if __name__ == "__main__":
    main()
