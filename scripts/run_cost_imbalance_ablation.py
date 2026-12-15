"""Predict-then-Optimize vs. Cost-Sensitive Training & Imbalance Resampling (SMOTE, scale_pos_weight, CS-XGBoost)."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.ml.evaluation.calibration import fit_platt_scaler, platt_scale_probabilities  # noqa: E402
from scripts.journal_cross_eval import xgb_params  # noqa: E402
from scripts.journal_metrics import (  # noqa: E402
    bahnsen_bayes_eval, best_global_bahnsen_threshold, bootstrap_metrics_ci,
    evaluate_predictions_financial, paired_bootstrap_test,
)
from scripts.train_xgboost_real import build_causal_online_features  # noqa: E402

ARTIFACTS_DIR = ROOT_DIR / "backend" / "ml" / "artifacts"


def exact_smote(
    X: np.ndarray, y: np.ndarray, target_ratio: float = 0.25, k: int = 5, seed: int = 42,
) -> tuple[np.ndarray, np.ndarray]:
    """Deterministic Chawla (2002) k-NN SMOTE in standardized feature space without extra dependencies."""
    rng = np.random.default_rng(seed)
    pos_idx = np.flatnonzero(y == 1)
    n_neg = int(np.sum(y == 0))
    n_synth = max(0, int(round(n_neg * target_ratio)) - len(pos_idx))
    if n_synth == 0 or len(pos_idx) <= k:
        return X, y
    scaler = StandardScaler().fit(X)
    X_pos_s = scaler.transform(X[pos_idx])
    nn = NearestNeighbors(n_neighbors=k + 1, n_jobs=-1).fit(X_pos_s)
    nbrs = nn.kneighbors(X_pos_s, return_distance=False)[:, 1:]
    base_i = rng.integers(0, len(pos_idx), size=n_synth)
    nbr_pick = nbrs[base_i, rng.integers(0, k, size=n_synth)]
    lam = rng.random((n_synth, 1), dtype=np.float32)
    X_pos = X[pos_idx].astype(np.float32)
    X_synth = X_pos[base_i] + lam * (X_pos[nbr_pick] - X_pos[base_i])
    X_out = np.vstack([X, X_synth]).astype(np.float32)
    y_out = np.concatenate([y, np.ones(n_synth, dtype=y.dtype)])
    return X_out, y_out


def _eval_regime(
    name: str, y_va: np.ndarray, va_p: np.ndarray, y_te: np.ndarray, te_p: np.ndarray,
    amt_va: np.ndarray, amt_te: np.ndarray, ref_te: np.ndarray, n_boot: int = 1000,
) -> dict[str, Any]:
    """Evaluate discrimination, calibration, paired p-value vs Champion, and Bahnsen savings."""
    base = bootstrap_metrics_ci(y_te, te_p, n_boot=n_boot)
    sig = paired_bootstrap_test(y_te, te_p, ref_te, n_boot=n_boot) if name != "XGBoost + Platt (Champion)" else None
    th5 = best_global_bahnsen_threshold(y_va, va_p, amt_va, c_admin=5.0)
    return {
        "regime": name,
        **base,
        "bahnsen_c5_bayes": bahnsen_bayes_eval(y_te, te_p, amt_te, c_admin=5.0),
        "bahnsen_c10_bayes": bahnsen_bayes_eval(y_te, te_p, amt_te, c_admin=10.0),
        "bahnsen_c5_global": evaluate_predictions_financial(y_te, (te_p >= th5).astype(np.int32), amt_te, c_admin=5.0),
        "vs_champion": sig,
    }


def run_ablation() -> dict[str, Any]:
    """Run Predict-then-Optimize vs. Cost-Sensitive Training and Resampling study on IEEE-CIS."""
    t0 = time.time()
    X_tr, y_tr, X_va, y_va, X_te, y_te, _ = build_causal_online_features()
    amt_tr = np.expm1(X_tr[:, 8].astype(np.float64))
    amt_va = np.expm1(X_va[:, 8].astype(np.float64))
    amt_te = np.expm1(X_te[:, 8].astype(np.float64))

    # 1. Champion: Predict-then-Optimize (unweighted BCE + validation Platt + Bayes rule)
    clf_base = XGBClassifier(early_stopping_rounds=25, **xgb_params(42))
    clf_base.fit(X_tr, y_tr, eval_set=[(X_va, y_va)], verbose=False)
    pa, pb = fit_platt_scaler(y_va, clf_base.predict_proba(X_va)[:, 1])
    champ_va = platt_scale_probabilities(clf_base.predict_proba(X_va)[:, 1], pa, pb)
    champ_te = platt_scale_probabilities(clf_base.predict_proba(X_te)[:, 1], pa, pb)

    regimes: list[tuple[str, np.ndarray, np.ndarray]] = [
        ("XGBoost + Platt (Champion)", champ_va, champ_te),
    ]

    # 2. Textbook class weighting (scale_pos_weight = N_neg / N_pos)
    spw = float(np.sum(y_tr == 0) / max(int(np.sum(y_tr == 1)), 1))
    clf_spw = XGBClassifier(early_stopping_rounds=25, scale_pos_weight=spw, **xgb_params(42))
    clf_spw.fit(X_tr, y_tr, eval_set=[(X_va, y_va)], verbose=False)
    va_spw, te_spw = clf_spw.predict_proba(X_va)[:, 1], clf_spw.predict_proba(X_te)[:, 1]
    a_spw, b_spw = fit_platt_scaler(y_va, va_spw)
    regimes.append(("XGBoost (scale_pos_weight, Raw)", va_spw, te_spw))
    regimes.append(("XGBoost (scale_pos_weight + Platt)", platt_scale_probabilities(va_spw, a_spw, b_spw), platt_scale_probabilities(te_spw, a_spw, b_spw)))

    # 3. Random Undersampling (1:4 pos:neg ratio, Dal Pozzolo 2015)
    rng = np.random.default_rng(42)
    pos_i, neg_i = np.flatnonzero(y_tr == 1), np.flatnonzero(y_tr == 0)
    keep_neg = rng.choice(neg_i, size=min(len(neg_i), 4 * len(pos_i)), replace=False)
    rus_i = np.sort(np.concatenate([pos_i, keep_neg]))
    clf_rus = XGBClassifier(early_stopping_rounds=25, **xgb_params(42))
    clf_rus.fit(X_tr[rus_i], y_tr[rus_i], eval_set=[(X_va, y_va)], verbose=False)
    va_rus, te_rus = clf_rus.predict_proba(X_va)[:, 1], clf_rus.predict_proba(X_te)[:, 1]
    a_rus, b_rus = fit_platt_scaler(y_va, va_rus)
    regimes.append(("XGBoost + Undersampling 1:4 (Raw)", va_rus, te_rus))
    regimes.append(("XGBoost + Undersampling 1:4 + Platt", platt_scale_probabilities(va_rus, a_rus, b_rus), platt_scale_probabilities(te_rus, a_rus, b_rus)))

    # 4. SMOTE k-NN Oversampling (target 1:4 ratio, Chawla 2002)
    X_sm, y_sm = exact_smote(X_tr, y_tr, target_ratio=0.25, k=5, seed=42)
    clf_sm = XGBClassifier(early_stopping_rounds=25, **xgb_params(42))
    clf_sm.fit(X_sm, y_sm, eval_set=[(X_va, y_va)], verbose=False)
    va_sm, te_sm = clf_sm.predict_proba(X_va)[:, 1], clf_sm.predict_proba(X_te)[:, 1]
    a_sm, b_sm = fit_platt_scaler(y_va, va_sm)
    regimes.append(("XGBoost + SMOTE (Raw)", va_sm, te_sm))
    regimes.append(("XGBoost + SMOTE + Platt", platt_scale_probabilities(va_sm, a_sm, b_sm), platt_scale_probabilities(te_sm, a_sm, b_sm)))

    # 5. Predict-and-Optimize Instance-Dependent CS-XGBoost (w_i = A_i - C_a for fraud, C_a for legit)
    c_admin = 5.0
    w_tr = np.where(y_tr == 1, np.maximum(amt_tr - c_admin, 1.0), c_admin)
    w_tr = w_tr / float(np.mean(w_tr))
    w_va = np.where(y_va == 1, np.maximum(amt_va - c_admin, 1.0), c_admin)
    w_va = w_va / float(np.mean(w_va))
    clf_cs = XGBClassifier(early_stopping_rounds=25, **xgb_params(42))
    clf_cs.fit(X_tr, y_tr, sample_weight=w_tr, eval_set=[(X_va, y_va)], sample_weight_eval_set=[w_va], verbose=False)
    va_cs, te_cs = clf_cs.predict_proba(X_va)[:, 1], clf_cs.predict_proba(X_te)[:, 1]
    a_cs, b_cs = fit_platt_scaler(y_va, va_cs)
    regimes.append(("CS-XGBoost (Amount-Weighted, Raw)", va_cs, te_cs))
    regimes.append(("CS-XGBoost (Amount-Weighted + Platt)", platt_scale_probabilities(va_cs, a_cs, b_cs), platt_scale_probabilities(te_cs, a_cs, b_cs)))

    rows = []
    for name, vp, tp in regimes:
        row = _eval_regime(name, y_va, vp, y_te, tp, amt_va, amt_te, champ_te, n_boot=1000)
        print(
            f"  {name:38s} | PR={row['pr_auc']:.4f} | ECE={row['ece']:.5f} "
            f"| Sav@$5={row['bahnsen_c5_bayes']['savings_pct']:6.2f}% | Sav@$10={row['bahnsen_c10_bayes']['savings_pct']:6.2f}%",
            flush=True,
        )
        rows.append(row)

    out = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "elapsed_sec": round(time.time() - t0, 1),
        "scale_pos_weight": round(spw, 2),
        "regimes": rows,
    }
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    with open(ARTIFACTS_DIR / "cost_imbalance_ablation.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"[DONE] cost_imbalance_ablation.json written in {out['elapsed_sec']}s")
    return out


if __name__ == "__main__":
    run_ablation()
