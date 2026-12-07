"""
{
    module : model_metrics.py
    desc   : Tính toán tập chỉ số đánh giá mô hình ML (PR-AUC, Recall, Precision, F1, Brier, Cost).
}
"""

import numpy as np
from sklearn.metrics import average_precision_score
from backend.ml.evaluation.calibration import compute_brier_score
from backend.ml.evaluation.threshold_optimizer import find_optimal_threshold

def evaluate_model_metrics(
    y_true: np.ndarray,
    y_proba: np.ndarray,
) -> dict[str, float]:
    """
    {
        func   : evaluate_model_metrics
        desc   : Tính toán bộ chỉ số đo lường hiệu năng thực (PR-AUC chuẩn average_precision_score, Recall, F1, Brier, Cost)
        input  : y_true (np.ndarray), y_proba (np.ndarray)
        output : dict — { pr_auc, recall, precision, f1_score, brier_score, expected_cost }
        loop   : 0 loops
    }
    """
    yt = np.asarray(y_true, dtype=int)
    yp = np.asarray(y_proba, dtype=float)
    opt_th, min_cost = find_optimal_threshold(yt, yp)
    preds = (yp >= 0.5).astype(int)
    tp = float(np.sum((yt == 1) & (preds == 1)))
    fp = float(np.sum((yt == 0) & (preds == 1)))
    fn = float(np.sum((yt == 1) & (preds == 0)))

    precision = tp / max(1.0, tp + fp)
    recall = tp / max(1.0, tp + fn)
    f1 = 2 * (precision * recall) / max(1e-9, precision + recall)
    brier = compute_brier_score(yt, yp)
    pr_auc = float(average_precision_score(yt, yp)) if len(np.unique(yt)) >= 2 else 0.0

    return {
        "pr_auc": round(pr_auc, 4),
        "recall": round(recall, 4),
        "precision": round(precision, 4),
        "f1_score": round(f1, 4),
        "brier_score": round(brier, 4),
        "expected_cost": round(min_cost, 2),
        "optimal_threshold": round(float(opt_th), 4),
    }
