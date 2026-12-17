"""Extended Q1 journal evaluation on Feedzai BAF (NeurIPS 2022, 1M rows) and IBM AML HI-Small (5.08M rows)."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBClassifier

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.ml.evaluation.calibration import fit_platt_scaler, platt_scale_probabilities  # noqa: E402
from sentinelrisk_core.drift import PageHinkleyDriftMonitor, compute_psi  # noqa: E402
from scripts.ibm_aml_features import build_ibm_aml_causal_features  # noqa: E402
from scripts.journal_cross_eval import catboost_clf, lgbm_clf, xgb_params  # noqa: E402
from scripts.journal_metrics import (  # noqa: E402
    alert_budget_curve, bahnsen_bayes_eval, best_global_bahnsen_threshold,
    bootstrap_metrics_ci, evaluate_predictions_financial, paired_bootstrap_test,
)

ARTIFACTS_DIR = ROOT_DIR / "backend" / "ml" / "artifacts"


def _recall_and_fairness_at_fpr(
    y_val: np.ndarray, va_p: np.ndarray, y_te: np.ndarray, te_p: np.ndarray,
    protected_te: np.ndarray, target_fpr: float = 0.05,
) -> dict[str, float]:
    """Compute official BAF NeurIPS 2022 Recall@5%FPR and Predictive Equality (FPR ratio older/younger)."""
    th = float(np.quantile(va_p[y_val == 0], 1.0 - target_fpr))
    pred = (te_p >= th).astype(np.int32)
    pos, neg = (y_te == 1), (y_te == 0)
    overall_tpr = float(pred[pos].mean())
    overall_fpr = float(pred[neg].mean())

    old_neg, yng_neg = neg & protected_te, neg & (~protected_te)
    old_pos, yng_pos = pos & protected_te, pos & (~protected_te)
    fpr_old = float(pred[old_neg].mean())
    fpr_yng = float(pred[yng_neg].mean())
    tpr_old = float(pred[old_pos].mean())
    tpr_yng = float(pred[yng_pos].mean())
    pe_ratio = min(fpr_old, fpr_yng) / max(fpr_old, fpr_yng, 1e-9)
    return {
        "threshold_5pct_fpr_val": round(th, 5),
        "recall_at_5pct_fpr": round(overall_tpr * 100.0, 2),
        "realized_fpr_pct": round(overall_fpr * 100.0, 2),
        "fpr_age_ge50_pct": round(fpr_old * 100.0, 2),
        "fpr_age_lt50_pct": round(fpr_yng * 100.0, 2),
        "predictive_equality_ratio": round(pe_ratio, 4),
        "tpr_age_ge50_pct": round(tpr_old * 100.0, 2),
        "tpr_age_lt50_pct": round(tpr_yng * 100.0, 2),
    }


def evaluate_baf_neurips2022(baf_csv: Path) -> dict[str, Any]:
    """Run Feedzai BAF (1M rows, Months 0-7) benchmark, fairness audit, and chronological drift evaluation."""
    t0 = time.time()
    print("[BAF] Loading Feedzai BAF Base.csv (1,000,000 rows)...", flush=True)
    df = pd.read_csv(baf_csv)
    cat_cols = ["payment_type", "employment_status", "housing_status", "source", "device_os"]
    drop_cols = {"fraud_bool", "month", "device_fraud_count"}
    num_cols = [c for c in df.columns if c not in drop_cols and c not in cat_cols]

    tr_mask = df["month"] <= 4
    va_mask = df["month"] == 5
    te_mask = df["month"] >= 6

    enc = OneHotEncoder(sparse_output=False, handle_unknown="ignore", dtype=np.float32)
    X_tr = np.hstack([df.loc[tr_mask, num_cols].to_numpy(np.float32), enc.fit_transform(df.loc[tr_mask, cat_cols])])
    X_va = np.hstack([df.loc[va_mask, num_cols].to_numpy(np.float32), enc.transform(df.loc[va_mask, cat_cols])])
    X_te = np.hstack([df.loc[te_mask, num_cols].to_numpy(np.float32), enc.transform(df.loc[te_mask, cat_cols])])
    y_tr = df.loc[tr_mask, "fraud_bool"].to_numpy(np.int32)
    y_va = df.loc[va_mask, "fraud_bool"].to_numpy(np.int32)
    y_te = df.loc[te_mask, "fraud_bool"].to_numpy(np.int32)
    prot_te = (df.loc[te_mask, "customer_age"].to_numpy() >= 50)
    amt_te = np.maximum(df.loc[te_mask, "proposed_credit_limit"].to_numpy(np.float64), 100.0)

    models: list[tuple[str, Any, str]] = [
        ("Logistic Regression", make_pipeline(StandardScaler(), LogisticRegression(max_iter=300, random_state=42)), "fit"),
        ("MLP (Neural Net)", make_pipeline(StandardScaler(), MLPClassifier(hidden_layer_sizes=(64, 32), max_iter=25, early_stopping=True, batch_size=2048, random_state=42)), "fit"),
        ("LightGBM", lgbm_clf(42), "fit"),
        ("CatBoost", catboost_clf(42), "cat"),
        ("XGBoost (Raw)", XGBClassifier(early_stopping_rounds=25, **xgb_params(42)), "xgb"),
    ]
    rows: list[dict[str, Any]] = []
    va_scores: dict[str, np.ndarray] = {}
    te_scores: dict[str, np.ndarray] = {}

    for name, clf, mode in models:
        if mode == "xgb":
            clf.fit(X_tr, y_tr, eval_set=[(X_va, y_va)], verbose=False)
        elif mode == "cat":
            clf.fit(X_tr, y_tr, eval_set=(X_va, y_va), early_stopping_rounds=30, verbose=False)
        else:
            clf.fit(X_tr, y_tr)
        vp, tp = clf.predict_proba(X_va)[:, 1], clf.predict_proba(X_te)[:, 1]
        va_scores[name], te_scores[name] = vp, tp
        m = bootstrap_metrics_ci(y_te, tp, n_boot=500)
        fair = _recall_and_fairness_at_fpr(y_va, vp, y_te, tp, prot_te)
        b_sav = bahnsen_bayes_eval(y_te, tp, amt_te, c_admin=10.0)
        rows.append({"model": name, **m, "fairness_5pct_fpr": fair, "bahnsen_c10_bayes": b_sav})
        print(f"  [BAF] {name:22s} | PR={m['pr_auc']:.4f} | R@5%FPR={fair['recall_at_5pct_fpr']:.2f}% | PE={fair['predictive_equality_ratio']:.4f} | ECE={m['ece']:.5f}", flush=True)

    # XGBoost + Platt & Hybrid IF calibration destruction check on BAF
    pa, pb = fit_platt_scaler(y_va, va_scores["XGBoost (Raw)"])
    va_pl = platt_scale_probabilities(va_scores["XGBoost (Raw)"], pa, pb)
    te_pl = platt_scale_probabilities(te_scores["XGBoost (Raw)"], pa, pb)
    va_scores["XGBoost + Platt"], te_scores["XGBoost + Platt"] = va_pl, te_pl
    rows.append({
        "model": "XGBoost + Platt",
        **bootstrap_metrics_ci(y_te, te_pl, n_boot=500),
        "fairness_5pct_fpr": _recall_and_fairness_at_fpr(y_va, va_pl, y_te, te_pl, prot_te),
        "bahnsen_c10_bayes": bahnsen_bayes_eval(y_te, te_pl, amt_te, c_admin=10.0),
    })

    # Group-calibrated thresholds (age >= 50 vs < 50) for fairness mitigation demo
    prot_va = (df.loc[va_mask, "customer_age"].to_numpy() >= 50)
    th_old = float(np.quantile(va_pl[(y_va == 0) & prot_va], 0.95))
    th_yng = float(np.quantile(va_pl[(y_va == 0) & (~prot_va)], 0.95))
    pred_mit = np.where(prot_te, te_pl >= th_old, te_pl >= th_yng).astype(np.int32)
    fpr_old_m = float(pred_mit[(y_te == 0) & prot_te].mean())
    fpr_yng_m = float(pred_mit[(y_te == 0) & (~prot_te)].mean())
    th_glob = float(np.quantile(va_pl[y_va == 0], 0.95))
    fin_glob_5fpr = evaluate_predictions_financial(y_te, (te_pl >= th_glob).astype(np.int32), amt_te, c_admin=10.0)
    mitigated_fairness = {
        "threshold_age_ge50": round(th_old, 5), "threshold_age_lt50": round(th_yng, 5),
        "recall_at_5pct_fpr": round(float(pred_mit[y_te == 1].mean()) * 100.0, 2),
        "realized_fpr_pct": round(float(pred_mit[y_te == 0].mean()) * 100.0, 2),
        "fpr_age_ge50_pct": round(fpr_old_m * 100.0, 2), "fpr_age_lt50_pct": round(fpr_yng_m * 100.0, 2),
        "predictive_equality_ratio": round(min(fpr_old_m, fpr_yng_m) / max(fpr_old_m, fpr_yng_m, 1e-9), 4),
        "bahnsen_c10_realized": evaluate_predictions_financial(y_te, pred_mit, amt_te, c_admin=10.0),
    }

    rng = np.random.default_rng(42)
    norm_tr = X_tr[y_tr == 0]
    iso = IsolationForest(n_estimators=100, max_samples=256, contamination=0.02, random_state=42, n_jobs=-1)
    iso.fit(norm_tr[rng.choice(len(norm_tr), min(50_000, len(norm_tr)), replace=False)])
    va_hyb = 0.7 * va_pl + 0.3 * np.clip(-iso.score_samples(X_va), 0.0, 1.0)
    te_hyb = 0.7 * te_pl + 0.3 * np.clip(-iso.score_samples(X_te), 0.0, 1.0)
    rows.append({
        "model": "Hybrid (XGB+Platt+IF)",
        **bootstrap_metrics_ci(y_te, te_hyb, n_boot=500),
        "fairness_5pct_fpr": _recall_and_fairness_at_fpr(y_va, va_hyb, y_te, te_hyb, prot_te),
        "bahnsen_c10_bayes": bahnsen_bayes_eval(y_te, te_hyb, amt_te, c_admin=10.0),
    })

    # Monthly chronological drift M5 -> M6 -> M7 (Static vs Page-Hinkley rolling refit)
    drift_slices = []
    ph = PageHinkleyDriftMonitor(delta=0.002, threshold=5.0, min_samples=1000)
    for m_idx in (5, 6, 7):
        mm = df["month"] == m_idx
        Xm = np.hstack([df.loc[mm, num_cols].to_numpy(np.float32), enc.transform(df.loc[mm, cat_cols])])
        ym = df.loc[mm, "fraud_bool"].to_numpy(np.int32)
        p_stat = platt_scale_probabilities(
            models[-1][1].predict_proba(Xm)[:, 1], pa, pb,
        )
        psi_val = compute_psi(va_pl, p_stat)
        alarms = sum(1 for err in (ym - p_stat) ** 2 if ph.update(float(err)))
        st_m = bootstrap_metrics_ci(ym, p_stat, n_boot=200)
        if m_idx == 5:
            ad_m = st_m
        else:
            roll_mask = (df["month"] >= m_idx - 5) & (df["month"] < m_idx)
            X_roll = np.hstack([df.loc[roll_mask, num_cols].to_numpy(np.float32), enc.transform(df.loc[roll_mask, cat_cols])])
            y_roll = df.loc[roll_mask, "fraud_bool"].to_numpy(np.int32)
            cut = int(len(y_roll) * 0.85)
            clf_r = XGBClassifier(early_stopping_rounds=25, **xgb_params(42))
            clf_r.fit(X_roll[:cut], y_roll[:cut], eval_set=[(X_roll[cut:], y_roll[cut:])], verbose=False)
            ra, rb = fit_platt_scaler(y_roll[cut:], clf_r.predict_proba(X_roll[cut:])[:, 1])
            p_ad = platt_scale_probabilities(clf_r.predict_proba(Xm)[:, 1], ra, rb)
            ad_m = bootstrap_metrics_ci(ym, p_ad, n_boot=200)
        drift_slices.append({
            "month": m_idx, "rows": int(mm.sum()), "fraud_rate_pct": round(float(ym.mean()) * 100.0, 3),
            "score_psi_vs_m5": round(float(psi_val), 5), "ph_alarms": int(alarms),
            "static_pr_auc": st_m["pr_auc"], "adaptive_pr_auc": ad_m["pr_auc"],
            "static_ece": st_m["ece"], "adaptive_ece": ad_m["ece"],
        })

    return {
        "dataset": "Feedzai BAF (NeurIPS 2022, Base)", "total_rows": int(len(df)),
        "train_rows": int(tr_mask.sum()), "val_rows": int(va_mask.sum()), "test_rows": int(te_mask.sum()),
        "test_fraud_rate_pct": round(float(y_te.mean()) * 100.0, 3),
        "num_encoded_features": int(X_tr.shape[1]),
        "elapsed_sec": round(time.time() - t0, 1),
        "models": rows, "global_5pct_fpr_bahnsen_c10": fin_glob_5fpr,
        "group_calibrated_fairness_xgb_platt": mitigated_fairness,
        "paired_xgb_vs_mlp": paired_bootstrap_test(y_te, te_pl, te_scores["MLP (Neural Net)"], n_boot=500),
        "paired_xgb_vs_hybrid": paired_bootstrap_test(y_te, te_pl, te_hyb, n_boot=500),
        "drift_months_5_to_7": drift_slices,
    }


def evaluate_ibm_aml_real_graph(aml_csv: Path) -> dict[str, Any]:
    """Run IBM AML HI-Small (5.08M rows) ablation proving real counterparty Entity-Graph uplift without proxies."""
    t0 = time.time()
    print("[IBM-AML] Extracting 18 strictly causal features over 5.08M chronological txns...", flush=True)
    X, y, amts, is_usd, _ = build_ibm_aml_causal_features(aml_csv)
    n = len(y)
    i1, i2 = int(n * 0.60), int(n * 0.80)
    X_tr, y_tr = X[:i1], y[:i1]
    X_va, y_va, amt_va, usd_va = X[i1:i2], y[i1:i2], amts[i1:i2], is_usd[i1:i2]
    X_te, y_te, amt_te, usd_te = X[i2:], y[i2:], amts[i2:], is_usd[i2:]
    print(f"  [IBM-AML] Feature extraction done in {time.time()-t0:.1f}s (test={len(y_te):,}, fraud={int(y_te.sum()):,})", flush=True)

    scores: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    rows: list[dict[str, Any]] = []
    for label, cols in [("14 Causal Tabular Only", list(range(14))), ("18 Tabular + Real Counterparty Entity-Graph", list(range(18)))]:
        clf = XGBClassifier(early_stopping_rounds=25, **xgb_params(42))
        clf.fit(X_tr[:, cols], y_tr, eval_set=[(X_va[:, cols], y_va)], verbose=False)
        va_raw, te_raw = clf.predict_proba(X_va[:, cols])[:, 1], clf.predict_proba(X_te[:, cols])[:, 1]
        pa, pb = fit_platt_scaler(y_va, va_raw)
        va_p, te_p = platt_scale_probabilities(va_raw, pa, pb), platt_scale_probabilities(te_raw, pa, pb)
        scores[label] = (va_p, te_p)
        m = bootstrap_metrics_ci(y_te, te_p, n_boot=500)
        # USD-only real-dollar Bahnsen financial audit (zero synthetic FX conversion)
        yu, pu, au = y_te[usd_te], te_p[usd_te], amt_te[usd_te]
        yvu, pvu, avu = y_va[usd_va], va_p[usd_va], amt_va[usd_va]
        th_g = best_global_bahnsen_threshold(yvu, pvu, avu, c_admin=25.0)
        usd_bayes = bahnsen_bayes_eval(yu, pu, au, c_admin=25.0)
        usd_global = evaluate_predictions_financial(yu, (pu >= th_g).astype(np.int32), au, c_admin=25.0)
        usd_naive = evaluate_predictions_financial(yu, (pu >= 0.50).astype(np.int32), au, c_admin=25.0)
        rows.append({
            "config": label, "num_features": len(cols), **m,
            "usd_test_rows": int(usd_te.sum()),
            "usd_bahnsen_c25_bayes": usd_bayes,
            "usd_bahnsen_c25_global": usd_global,
            "usd_bahnsen_c25_naive050": usd_naive,
            "alert_budgets_usd": alert_budget_curve(yu, pu, au, budgets=(0.001, 0.005, 0.01, 0.02, 0.05)),
        })
        print(f"  [IBM-AML] {label:44s} | PR={m['pr_auc']:.4f} | ROC={m['roc_auc']:.4f} | ECE={m['ece']:.5f} | USD Sav@$25={usd_bayes['savings_pct']:.2f}%", flush=True)

    # Also test Hybrid IF calibration collapse on IBM AML
    rng = np.random.default_rng(42)
    norm_tr = X_tr[y_tr == 0]
    iso = IsolationForest(n_estimators=100, max_samples=256, contamination=0.01, random_state=42, n_jobs=-1)
    iso.fit(norm_tr[rng.choice(len(norm_tr), min(50_000, len(norm_tr)), replace=False)])
    _, te_graph = scores["18 Tabular + Real Counterparty Entity-Graph"]
    te_hyb = 0.7 * te_graph + 0.3 * np.clip(-iso.score_samples(X_te), 0.0, 1.0)
    hyb_m = bootstrap_metrics_ci(y_te, te_hyb, n_boot=300)
    hyb_usd = bahnsen_bayes_eval(y_te[usd_te], te_hyb[usd_te], amt_te[usd_te], c_admin=25.0)
    print(f"  [IBM-AML] Hybrid (0.7 XGB+Platt + 0.3 IF) | PR={hyb_m['pr_auc']:.4f} | ECE={hyb_m['ece']:.5f} | USD Sav@$25={hyb_usd['savings_pct']:.2f}%", flush=True)

    sig = paired_bootstrap_test(
        y_te, scores["18 Tabular + Real Counterparty Entity-Graph"][1],
        scores["14 Causal Tabular Only"][1], n_boot=500,
    )
    usd_pos = amt_te[usd_te & (y_te == 1)]
    return {
        "dataset": "IBM AML HI-Small (NeurIPS 2023)", "total_rows": n,
        "train_rows": i1, "val_rows": i2 - i1, "test_rows": n - i2,
        "test_fraud_rate_pct": round(float(y_te.mean()) * 100.0, 4),
        "elapsed_sec": round(time.time() - t0, 1),
        "usd_test_fraud_stats": {
            "usd_test_rows": int(usd_te.sum()), "usd_fraud_count": int(len(usd_pos)),
            "mean_illicit_usd": round(float(usd_pos.mean()), 2), "median_illicit_usd": round(float(np.median(usd_pos)), 2),
            "total_illicit_usd": round(float(usd_pos.sum()), 2),
        },
        "ablations": rows,
        "hybrid_if_collapse": {**hyb_m, "usd_bahnsen_c25_bayes": hyb_usd},
        "paired_graph_vs_tabular": sig,
    }


def main() -> dict[str, Any]:
    """Run BAF + IBM AML evaluations and persist backend/ml/artifacts/extended_journal_experiments.json."""
    t0 = time.time()
    baf_res = evaluate_baf_neurips2022(ROOT_DIR / "data" / "raw" / "baf" / "Base.csv")
    aml_res = evaluate_ibm_aml_real_graph(ROOT_DIR / "data" / "raw" / "ibm_aml" / "HI-Small_Trans.csv")
    out = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "elapsed_sec": round(time.time() - t0, 1),
        "baf_neurips_2022": baf_res,
        "ibm_aml_hi_small": aml_res,
    }
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    with open(ARTIFACTS_DIR / "extended_journal_experiments.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"[DONE] extended_journal_experiments.json written in {out['elapsed_sec']}s")
    return out


if __name__ == "__main__":
    main()
