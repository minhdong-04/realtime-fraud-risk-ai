"""Statistical, calibration, and Bahnsen instance-dependent financial metrics for journal experiments."""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy.optimize import minimize_scalar
from sklearn.metrics import auc, brier_score_loss, precision_recall_curve, roc_auc_score


def compute_ece(y_true: np.ndarray, y_proba: np.ndarray, n_bins: int = 15) -> float:
    """Compute uniform-bin Expected Calibration Error (ECE)."""
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    p = np.clip(y_proba, 0.0, 1.0)
    ece, n = 0.0, len(y_true)
    for lo, hi in zip(edges[:-1], edges[1:]):
        mask = (p >= lo) & (p <= hi if hi == 1.0 else p < hi)
        if np.any(mask):
            ece += (float(mask.sum()) / n) * abs(float(y_true[mask].mean()) - float(p[mask].mean()))
    return round(ece, 5)


def reliability_bins(y_true: np.ndarray, y_proba: np.ndarray, n_bins: int = 10) -> list[dict[str, float]]:
    """Return quantile-aware reliability diagram bins for calibration plots."""
    p = np.clip(y_proba, 0.0, 1.0)
    edges = np.unique(np.quantile(p, np.linspace(0.0, 1.0, n_bins + 1)))
    if len(edges) < 3:
        edges = np.linspace(0.0, 1.0, n_bins + 1)
    bins: list[dict[str, float]] = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        mask = (p >= lo) & (p <= hi if hi == edges[-1] else p < hi)
        if np.any(mask):
            bins.append({
                "mean_pred": round(float(p[mask].mean()), 5),
                "mean_true": round(float(y_true[mask].mean()), 5),
                "count": int(mask.sum()),
            })
    return bins


def fit_temperature_scaler(y_val: np.ndarray, raw_proba: np.ndarray) -> float:
    """Fit single-parameter logit temperature scaler minimizing negative log-likelihood on validation."""
    eps = 1e-6
    p = np.clip(raw_proba, eps, 1.0 - eps)
    logits = np.log(p / (1.0 - p))

    def nll(temp: float) -> float:
        scaled = 1.0 / (1.0 + np.exp(-np.clip(logits / temp, -30.0, 30.0)))
        scaled = np.clip(scaled, eps, 1.0 - eps)
        return float(-np.mean(y_val * np.log(scaled) + (1.0 - y_val) * np.log(1.0 - scaled)))

    res = minimize_scalar(nll, bounds=(0.15, 5.0), method="bounded")
    return float(res.x)


def apply_temperature(raw_proba: np.ndarray, temp: float) -> np.ndarray:
    """Apply fitted temperature scaling to raw predicted probabilities."""
    eps = 1e-6
    p = np.clip(raw_proba, eps, 1.0 - eps)
    logits = np.log(p / (1.0 - p))
    return 1.0 / (1.0 + np.exp(-np.clip(logits / temp, -30.0, 30.0)))


def _pr_auc(y_true: np.ndarray, scores: np.ndarray) -> float:
    prec, rec, _ = precision_recall_curve(y_true, scores)
    return float(auc(rec, prec))


def _prepare_sorted_eval(y_true: np.ndarray, scores: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, int]:
    """Pre-sort scores once so each exact bootstrap draw runs in O(N) via cumsum without re-sorting."""
    n = len(y_true)
    order = np.argsort(-scores, kind="mergesort")
    sc_s = scores[order]
    distinct = np.r_[np.flatnonzero(np.diff(sc_s) != 0), n - 1]
    inv = np.empty(n, dtype=np.int64)
    inv[order] = np.arange(n)
    pos_ranks = inv[np.flatnonzero(y_true == 1)]
    neg_ranks = inv[np.flatnonzero(y_true == 0)]
    return pos_ranks, neg_ranks, distinct, n


def _weighted_pr_roc(
    pos_ranks: np.ndarray, neg_ranks: np.ndarray, distinct: np.ndarray, n: int,
    wp: np.ndarray, wn: np.ndarray,
) -> tuple[float, float]:
    """Compute exact trapezoidal PR-AUC and ROC-AUC from pre-sorted bootstrap sample multiplicities."""
    w_pos = np.zeros(n, dtype=np.int32)
    w_neg = np.zeros(n, dtype=np.int32)
    w_pos[pos_ranks] = wp
    w_neg[neg_ranks] = wn
    tps = np.cumsum(w_pos)[distinct]
    fps = np.cumsum(w_neg)[distinct]
    keep = (tps + fps) > 0
    tps, fps = tps[keep], fps[keep]
    tpr = tps / float(tps[-1])
    fpr = fps / float(fps[-1])
    prec = tps / (tps + fps)
    return float(np.trapezoid(np.r_[1.0, prec], np.r_[0.0, tpr])), float(np.trapezoid(np.r_[0.0, tpr], np.r_[0.0, fpr]))


def bootstrap_metrics_ci(
    y_true: np.ndarray, scores: np.ndarray, n_boot: int = 1000, seed: int = 42,
) -> dict[str, Any]:
    """Compute exact point estimates and stratified bootstrap 95% CIs for PR-AUC and ROC-AUC."""
    rng = np.random.default_rng(seed)
    pos_ranks, neg_ranks, distinct, n = _prepare_sorted_eval(y_true, scores)
    n_pos, n_neg = len(pos_ranks), len(neg_ranks)
    pr_vals = np.empty(n_boot, dtype=np.float64)
    roc_vals = np.empty(n_boot, dtype=np.float64)
    for b in range(n_boot):
        wp = np.bincount(rng.integers(0, n_pos, size=n_pos), minlength=n_pos)
        wn = np.bincount(rng.integers(0, n_neg, size=n_neg), minlength=n_neg)
        pr_vals[b], roc_vals[b] = _weighted_pr_roc(pos_ranks, neg_ranks, distinct, n, wp, wn)
    return {
        "pr_auc": round(_pr_auc(y_true, scores), 4),
        "pr_auc_ci95": [round(float(np.percentile(pr_vals, 2.5)), 4), round(float(np.percentile(pr_vals, 97.5)), 4)],
        "roc_auc": round(float(roc_auc_score(y_true, scores)), 4),
        "roc_auc_ci95": [round(float(np.percentile(roc_vals, 2.5)), 4), round(float(np.percentile(roc_vals, 97.5)), 4)],
        "brier": round(float(brier_score_loss(y_true, np.clip(scores, 0.0, 1.0))), 5),
        "ece": compute_ece(y_true, scores),
    }


def paired_bootstrap_test(
    y_true: np.ndarray, scores_a: np.ndarray, scores_b: np.ndarray, n_boot: int = 1000, seed: int = 42,
) -> dict[str, Any]:
    """Exact paired stratified bootstrap significance test comparing model A against model B (delta = A - B)."""
    rng = np.random.default_rng(seed)
    pos_a, neg_a, dist_a, n = _prepare_sorted_eval(y_true, scores_a)
    pos_b, neg_b, dist_b, _ = _prepare_sorted_eval(y_true, scores_b)
    n_pos, n_neg = len(pos_a), len(neg_a)
    pr_diffs = np.empty(n_boot, dtype=np.float64)
    roc_diffs = np.empty(n_boot, dtype=np.float64)
    for b in range(n_boot):
        wp = np.bincount(rng.integers(0, n_pos, size=n_pos), minlength=n_pos)
        wn = np.bincount(rng.integers(0, n_neg, size=n_neg), minlength=n_neg)
        pr_a, roc_a = _weighted_pr_roc(pos_a, neg_a, dist_a, n, wp, wn)
        pr_b, roc_b = _weighted_pr_roc(pos_b, neg_b, dist_b, n, wp, wn)
        pr_diffs[b], roc_diffs[b] = pr_a - pr_b, roc_a - roc_b

    obs_pr = _pr_auc(y_true, scores_a) - _pr_auc(y_true, scores_b)
    obs_roc = float(roc_auc_score(y_true, scores_a) - roc_auc_score(y_true, scores_b))
    p_pr = float(2.0 * min(np.mean(pr_diffs <= 0.0), np.mean(pr_diffs >= 0.0)))
    p_roc = float(2.0 * min(np.mean(roc_diffs <= 0.0), np.mean(roc_diffs >= 0.0)))
    return {
        "delta_pr_auc": round(obs_pr, 4),
        "delta_pr_ci95": [round(float(np.percentile(pr_diffs, 2.5)), 4), round(float(np.percentile(pr_diffs, 97.5)), 4)],
        "p_value_pr": round(max(p_pr, 1.0 / n_boot), 4),
        "delta_roc_auc": round(obs_roc, 4),
        "delta_roc_ci95": [round(float(np.percentile(roc_diffs, 2.5)), 4), round(float(np.percentile(roc_diffs, 97.5)), 4)],
        "p_value_roc": round(max(p_roc, 1.0 / n_boot), 4),
    }


def evaluate_predictions_financial(
    y_true: np.ndarray, preds: np.ndarray, amounts: np.ndarray, c_admin: float = 5.0, friction_rate: float = 0.0,
) -> dict[str, float]:
    """Compute Bahnsen (2016) realized dollar cost, savings (%) vs no-defense, and Value Detection Rate (VDR%)."""
    amt = np.maximum(amounts.astype(np.float64), 0.0)
    fraud = y_true == 1
    flagged = preds == 1
    total_fraud_val = float(amt[fraud].sum())
    caught_val = float(amt[fraud & flagged].sum())
    missed_val = float(amt[fraud & (~flagged)].sum())
    tp_cost = float(np.sum(fraud & flagged)) * c_admin
    fp_mask = (~fraud) & flagged
    fp_cost = float(np.sum(fp_mask)) * c_admin + float(amt[fp_mask].sum()) * friction_rate
    total_cost = missed_val + tp_cost + fp_cost
    savings_pct = (1.0 - total_cost / max(total_fraud_val, 1.0)) * 100.0
    vdr_pct = (caught_val / max(total_fraud_val, 1.0)) * 100.0
    return {
        "baseline_fraud_loss": round(total_fraud_val, 2),
        "realized_cost": round(total_cost, 2),
        "savings_pct": round(savings_pct, 2),
        "vdr_pct": round(vdr_pct, 2),
        "alert_rate_pct": round(float(flagged.mean()) * 100.0, 2),
        "recall_pct": round(float((fraud & flagged).sum() / max(fraud.sum(), 1)) * 100.0, 2),
    }


def bahnsen_bayes_eval(
    y_true: np.ndarray, y_proba: np.ndarray, amounts: np.ndarray, c_admin: float = 5.0, friction_rate: float = 0.0,
) -> dict[str, float]:
    """Apply Bayes-optimal instance-dependent rule p_i > (C_a + gamma*A_i) / ((1 + gamma)*A_i)."""
    amt = np.maximum(amounts.astype(np.float64), 1e-6)
    p_thresh = (c_admin + friction_rate * amt) / ((1.0 + friction_rate) * amt)
    preds = (y_proba > p_thresh).astype(np.int32)
    return evaluate_predictions_financial(y_true, preds, amt, c_admin=c_admin, friction_rate=friction_rate)


def best_global_bahnsen_threshold(
    y_val: np.ndarray, val_proba: np.ndarray, val_amounts: np.ndarray, c_admin: float = 5.0, friction_rate: float = 0.0,
) -> float:
    """Search single global threshold tau* minimizing Bahnsen financial cost on validation split."""
    grid = np.concatenate([np.linspace(0.005, 0.15, 30), np.linspace(0.18, 0.90, 25)])
    best_th, best_cost = 0.5, float("inf")
    for th in grid:
        res = evaluate_predictions_financial(y_val, (val_proba >= th).astype(np.int32), val_amounts, c_admin, friction_rate)
        if res["realized_cost"] < best_cost:
            best_cost, best_th = res["realized_cost"], float(th)
    return best_th


def alert_budget_curve(
    y_true: np.ndarray, y_proba: np.ndarray, amounts: np.ndarray,
    budgets: tuple[float, ...] = (0.005, 0.01, 0.02, 0.05, 0.10),
) -> list[dict[str, float]]:
    """Evaluate Recall, Precision, Value Detection Rate (VDR), and Lift under HITL alert-capacity budgets."""
    n = len(y_true)
    order = np.argsort(-y_proba)
    y_sorted = y_true[order]
    amt_sorted = np.maximum(amounts[order].astype(np.float64), 0.0)
    total_fraud = max(int(y_true.sum()), 1)
    total_fraud_val = max(float(amt_sorted[y_sorted == 1].sum()), 1.0)
    base_rate = float(y_true.mean())

    rows: list[dict[str, float]] = []
    for frac in budgets:
        k = max(1, int(round(n * frac)))
        top_y, top_amt = y_sorted[:k], amt_sorted[:k]
        tp = int(top_y.sum())
        prec = tp / k
        rows.append({
            "budget_pct": round(frac * 100.0, 2),
            "alerts": k,
            "recall_pct": round((tp / total_fraud) * 100.0, 2),
            "precision_pct": round(prec * 100.0, 2),
            "vdr_pct": round((float(top_amt[top_y == 1].sum()) / total_fraud_val) * 100.0, 2),
            "lift": round(prec / max(base_rate, 1e-9), 2),
        })
    return rows
