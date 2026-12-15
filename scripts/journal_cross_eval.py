"""Multi-seed stability and cross-dataset Bahnsen financial evaluation helpers for journal experiments."""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from xgboost import XGBClassifier

from backend.ml.evaluation.calibration import fit_platt_scaler, platt_scale_probabilities
from scripts.journal_metrics import (
    alert_budget_curve, bahnsen_bayes_eval, bootstrap_metrics_ci, evaluate_predictions_financial,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
SEEDS = (42, 101, 202, 303, 404)


def xgb_params(seed: int = 42) -> dict[str, Any]:
    """Return canonical IEEE-CIS XGBoost hyperparameters for deterministic seed runs."""
    return {
        "n_estimators": 140, "max_depth": 4, "learning_rate": 0.08, "subsample": 0.8,
        "colsample_bytree": 0.8, "min_child_weight": 15, "tree_method": "hist",
        "eval_metric": "aucpr", "random_state": seed, "n_jobs": -1,
    }


def lgbm_clf(seed: int = 42) -> LGBMClassifier:
    """Create LightGBM baseline classifier with deterministic seed."""
    return LGBMClassifier(
        n_estimators=220, max_depth=6, num_leaves=31, learning_rate=0.05,
        subsample=0.8, colsample_bytree=0.8, min_child_samples=50,
        random_state=seed, n_jobs=-1, verbose=-1,
    )


def catboost_clf(seed: int = 42) -> Any:
    """Create CatBoost baseline classifier via dynamic import so production deps stay lean."""
    cb = importlib.import_module("catboost")
    return cb.CatBoostClassifier(
        iterations=300, depth=6, learning_rate=0.08, eval_metric="PRAUC",
        random_seed=seed, thread_count=-1, verbose=0, allow_writing_files=False,
    )


def run_multiseed_and_cross_financial(
    X_tr: np.ndarray, y_tr: np.ndarray, X_va: np.ndarray, y_va: np.ndarray,
    X_te: np.ndarray, y_te: np.ndarray, amt_te: np.ndarray, n_boot: int = 1000,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Run 5-seed stability for top-3 GBDT models and real-amount Bahnsen audit on ULB & PaySim."""
    ms_rows: list[dict[str, Any]] = []
    for label, builder in [("XGBoost + Platt", "xgb"), ("LightGBM", "lgb"), ("CatBoost", "cat")]:
        prs, rocs, eces, savs = [], [], [], []
        for s in SEEDS:
            if builder == "xgb":
                clf = XGBClassifier(early_stopping_rounds=25, **xgb_params(s))
                clf.fit(X_tr, y_tr, eval_set=[(X_va, y_va)], verbose=False)
                pa, pb = fit_platt_scaler(y_va, clf.predict_proba(X_va)[:, 1])
                te_p = platt_scale_probabilities(clf.predict_proba(X_te)[:, 1], pa, pb)
            elif builder == "lgb":
                te_p = lgbm_clf(s).fit(X_tr, y_tr).predict_proba(X_te)[:, 1]
            else:
                clf = catboost_clf(s)
                clf.fit(X_tr, y_tr, eval_set=(X_va, y_va), early_stopping_rounds=30, verbose=False)
                te_p = clf.predict_proba(X_te)[:, 1]
            m = bootstrap_metrics_ci(y_te, te_p, n_boot=100, seed=s)
            prs.append(m["pr_auc"])
            rocs.append(m["roc_auc"])
            eces.append(m["ece"])
            savs.append(bahnsen_bayes_eval(y_te, te_p, amt_te, c_admin=5.0)["savings_pct"])
        ms_rows.append({
            "model": label, "seeds": list(SEEDS),
            "pr_auc_mean": round(float(np.mean(prs)), 4), "pr_auc_std": round(float(np.std(prs, ddof=1)), 4),
            "roc_auc_mean": round(float(np.mean(rocs)), 4), "roc_auc_std": round(float(np.std(rocs, ddof=1)), 4),
            "ece_mean": round(float(np.mean(eces)), 5), "ece_std": round(float(np.std(eces, ddof=1)), 5),
            "bahnsen_c5_savings_mean": round(float(np.mean(savs)), 2), "bahnsen_c5_savings_std": round(float(np.std(savs, ddof=1)), 2),
        })

    cross_fin: list[dict[str, Any]] = []
    ulb_raw = ROOT_DIR / "data" / "raw" / "ubl_creditcard" / "creditcard.csv"
    ulb_dir = ROOT_DIR / "data" / "processed" / "ubl_creditcard"
    ut, uv, ue = [pd.read_parquet(ulb_dir / f"{s}.parquet") for s in ("train", "val", "test")]
    ucols = [c for c in ut.columns if c != "isFraud"]
    if ulb_raw.exists():
        raw_df = pd.read_csv(ulb_raw, usecols=["Time", "Amount", "Class"]).sort_values("Time").reset_index(drop=True)
        u_amt_te = raw_df.iloc[int(len(raw_df) * 0.80):]["Amount"].to_numpy(np.float64)
        assert len(u_amt_te) == len(ue), "ULB test amount length mismatch"
        clf_u = XGBClassifier(early_stopping_rounds=25, **xgb_params(42))
        clf_u.fit(ut[ucols].to_numpy(np.float32), ut["isFraud"].to_numpy(np.int32), eval_set=[(uv[ucols].to_numpy(np.float32), uv["isFraud"].to_numpy(np.int32))], verbose=False)
        pa, pb = fit_platt_scaler(uv["isFraud"].to_numpy(np.int32), clf_u.predict_proba(uv[ucols].to_numpy(np.float32))[:, 1])
        te_u = platt_scale_probabilities(clf_u.predict_proba(ue[ucols].to_numpy(np.float32))[:, 1], pa, pb)
        yu = ue["isFraud"].to_numpy(np.int32)
        cross_fin.append({
            "dataset": "ULB CreditCard (284K, EUR)", "currency": "EUR", "c_admin": 5.0,
            **bootstrap_metrics_ci(yu, te_u, n_boot=n_boot),
            "bayes_calibrated": bahnsen_bayes_eval(yu, te_u, u_amt_te, c_admin=5.0),
            "naive_050": evaluate_predictions_financial(yu, (te_u >= 0.50).astype(np.int32), u_amt_te, c_admin=5.0),
            "alert_budgets": alert_budget_curve(yu, te_u, u_amt_te),
        })

    ps_dir = ROOT_DIR / "data" / "processed" / "paysim"
    pt, pv, pe = [pd.read_parquet(ps_dir / f"{s}.parquet") for s in ("train", "val", "test")]
    ps_causal = ["step", "amount", "oldbalanceOrg", "oldbalanceDest", "amount_ratio_orig", "dest_is_merchant", "dest_empty_before", "is_transfer"]
    clf_p = XGBClassifier(early_stopping_rounds=25, **xgb_params(42))
    clf_p.fit(pt[ps_causal].to_numpy(np.float32), pt["isFraud"].to_numpy(np.int32), eval_set=[(pv[ps_causal].to_numpy(np.float32), pv["isFraud"].to_numpy(np.int32))], verbose=False)
    pa, pb = fit_platt_scaler(pv["isFraud"].to_numpy(np.int32), clf_p.predict_proba(pv[ps_causal].to_numpy(np.float32))[:, 1])
    te_ps = platt_scale_probabilities(clf_p.predict_proba(pe[ps_causal].to_numpy(np.float32))[:, 1], pa, pb)
    yp, p_amt_te = pe["isFraud"].to_numpy(np.int32), pe["amount"].to_numpy(np.float64)
    cross_fin.append({
        "dataset": "PaySim (2.77M, Pre-Txn Causal)", "currency": "SIM", "c_admin": 50.0,
        **bootstrap_metrics_ci(yp, te_ps, n_boot=300),
        "bayes_calibrated": bahnsen_bayes_eval(yp, te_ps, p_amt_te, c_admin=50.0),
        "naive_050": evaluate_predictions_financial(yp, (te_ps >= 0.50).astype(np.int32), p_amt_te, c_admin=50.0),
        "alert_budgets": alert_budget_curve(yp, te_ps, p_amt_te),
    })
    return ms_rows, cross_fin
