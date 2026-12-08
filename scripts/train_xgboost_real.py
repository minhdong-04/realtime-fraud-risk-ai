"""
{
    module : train_xgboost_real.py
    desc   : Huấn luyện 2 phiên bản XGBoost (v1.0.0 Champion & v1.1.0-candidate) + Platt Calibration + Isolation Forest trên 20 đặc trưng online nhân quả (16 bảng + 4 đồ thị thực thể) từ IEEE-CIS (590,540 dòng).
}
"""

from collections import defaultdict, deque
import json
import math
from pathlib import Path
import sys
import time
from typing import Any, cast

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import (
    auc, brier_score_loss, f1_score, precision_recall_curve,
    precision_score, recall_score, roc_auc_score,
)
from xgboost import XGBClassifier

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.ml.evaluation.calibration import fit_platt_scaler, platt_scale_probabilities  # noqa: E402
from backend.ml.evaluation.threshold_optimizer import find_optimal_threshold  # noqa: E402
from backend.ml.features.feature_definitions import FEATURE_NAMES  # noqa: E402

ARTIFACTS_DIR = ROOT_DIR / "backend" / "ml" / "artifacts"
IEEE_DIR = ROOT_DIR / "data" / "processed" / "ieee_cis"
COLS = ["TransactionDT", "TransactionAmt", "card1", "addr1", "ProductCD", "DeviceInfo", "isFraud"]
WIN_5M, WIN_1H, WIN_24H, WIN_30D = 300.0, 3600.0, 86400.0, 2_592_000.0


def build_causal_online_features() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, int]:
    """Trích xuất đúng 20 đặc trưng online nhân quả (16 bảng + 4 đồ thị thực thể, zero leakage) từ IEEE-CIS."""
    parts: list[pd.DataFrame] = []
    for split_id, name in ((0, "train"), (1, "val"), (2, "test")):
        path = IEEE_DIR / f"{name}_merged.parquet"
        if not path.exists():
            raise FileNotFoundError(f"Thiếu dữ liệu thật IEEE-CIS tại {path}")
        df = pd.read_parquet(path, columns=COLS)
        df["_split"] = split_id
        parts.append(df)

    full = pd.concat(parts, ignore_index=True).sort_values("TransactionDT", kind="mergesort")
    n = len(full)
    default_avg = float(full.loc[full["_split"] == 0, "TransactionAmt"].median())

    dts = full["TransactionDT"].to_numpy(dtype=np.float64)
    amts = full["TransactionAmt"].to_numpy(dtype=np.float64)
    cards = full["card1"].fillna(-1).to_numpy(dtype=np.int64)
    addrs = full["addr1"].fillna(-1).to_numpy(dtype=np.int64)
    prods = full["ProductCD"].astype(str).to_numpy()
    devs = full["DeviceInfo"].fillna("").astype(str).to_numpy()
    labels = full["isFraud"].to_numpy(dtype=np.int32)
    splits = full["_split"].to_numpy(dtype=np.int8)

    X = np.empty((n, len(FEATURE_NAMES)), dtype=np.float32)
    hist_5m: dict[int, deque[float]] = defaultdict(deque)
    hist_1h: dict[int, deque[tuple[float, float, str]]] = defaultdict(deque)
    hist_24h: dict[int, deque[float]] = defaultdict(deque)
    hist_30d: dict[int, deque[tuple[float, float]]] = defaultdict(deque)
    last_dt: dict[int, float] = {}
    sum_1h: dict[int, float] = defaultdict(float)
    sum_30d: dict[int, float] = defaultdict(float)
    merch_1h_cnt: dict[int, dict[str, int]] = defaultdict(dict)
    seen_devs: dict[int, set[str]] = defaultdict(set)
    seen_merchs: dict[int, set[str]] = defaultdict(set)
    q24_dev: dict[str, deque[tuple[float, int]]] = defaultdict(deque)
    dev_acc_24h: dict[str, dict[int, int]] = defaultdict(dict)
    q1_dev: dict[str, deque[float]] = defaultdict(deque)
    q1_merch: dict[str, deque[tuple[float, int, float]]] = defaultdict(deque)
    merch_acc_1h: dict[str, dict[int, int]] = defaultdict(dict)
    merch_sum_1h: dict[str, float] = defaultdict(float)

    # { loop-1: tính tuần tự 20 đặc trưng chỉ từ lịch sử trước thời điểm giao dịch hiện tại }
    for i in range(n):
        c, dt, amt = int(cards[i]), float(dts[i]), max(0.0, float(amts[i]))
        merch, dev = f"{int(addrs[i])}:{prods[i]}", devs[i]

        q5, q1, q24, q30, mc = hist_5m[c], hist_1h[c], hist_24h[c], hist_30d[c], merch_1h_cnt[c]
        while q5 and dt - q5[0] > WIN_5M:
            q5.popleft()
        while q1 and dt - q1[0][0] > WIN_1H:
            _, old_amt, old_m = q1.popleft()
            sum_1h[c] -= old_amt
            rem = mc.get(old_m, 1) - 1
            if rem <= 0:
                mc.pop(old_m, None)
            else:
                mc[old_m] = rem
        while q24 and dt - q24[0] > WIN_24H:
            q24.popleft()
        while q30 and dt - q30[0][0] > WIN_30D:
            _, old_amt = q30.popleft()
            sum_30d[c] -= old_amt

        dev_shared_24h, dev_cnt_1h = 0.0, 0.0
        if dev:
            qd24, dac = q24_dev[dev], dev_acc_24h[dev]
            while qd24 and dt - qd24[0][0] > WIN_24H:
                _, old_c = qd24.popleft()
                rem = dac.get(old_c, 1) - 1
                if rem <= 0:
                    dac.pop(old_c, None)
                else:
                    dac[old_c] = rem
            dev_shared_24h = float(len(dac) - (1 if c in dac else 0))
            qd1 = q1_dev[dev]
            while qd1 and dt - qd1[0] > WIN_1H:
                qd1.popleft()
            dev_cnt_1h = float(len(qd1))

        qm1, mac = q1_merch[merch], merch_acc_1h[merch]
        while qm1 and dt - qm1[0][0] > WIN_1H:
            _, old_c, old_amt = qm1.popleft()
            merch_sum_1h[merch] = max(0.0, merch_sum_1h[merch] - old_amt)
            rem = mac.get(old_c, 1) - 1
            if rem <= 0:
                mac.pop(old_c, None)
            else:
                mac[old_c] = rem

        avg_30d = (sum_30d[c] / len(q30)) if q30 else default_avg
        safe_avg = avg_30d if avg_30d > 0.0 else 1.0
        dt_since = (dt - last_dt[c]) if c in last_dt else -1.0
        cents = amt - math.floor(amt)

        X[i, 0], X[i, 1], X[i, 2], X[i, 3] = float(len(q5)), float(len(q1)), float(len(q24)), max(0.0, sum_1h[c])
        X[i, 4], X[i, 5], X[i, 6], X[i, 7] = float(len(mc)), dt_since, avg_30d, amt / safe_avg
        X[i, 8], X[i, 9], X[i, 10] = math.log1p(amt), round(cents, 4), 1.0 if abs(cents) < 1e-6 else 0.0
        X[i, 11], X[i, 12] = float(int(dt // 3600) % 24), float(int(dt // 86400) % 7)
        X[i, 13] = 1.0 if (not dev or dev not in seen_devs[c]) else 0.0
        X[i, 14] = 1.0 if (merch not in seen_merchs[c]) else 0.0
        X[i, 15] = 1.0 if dev else 0.0
        X[i, 16], X[i, 17] = dev_shared_24h, dev_cnt_1h
        X[i, 18], X[i, 19] = float(len(mac)), math.log1p(max(0.0, merch_sum_1h[merch]))

        q5.append(dt)
        q1.append((dt, amt, merch))
        q24.append(dt)
        q30.append((dt, amt))
        last_dt[c] = dt
        sum_1h[c] += amt
        sum_30d[c] += amt
        mc[merch] = mc.get(merch, 0) + 1
        seen_merchs[c].add(merch)
        qm1.append((dt, c, amt))
        mac[c] = mac.get(c, 0) + 1
        merch_sum_1h[merch] += amt
        if dev:
            seen_devs[c].add(dev)
            q24_dev[dev].append((dt, c))
            dev_acc_24h[dev][c] = dev_acc_24h[dev].get(c, 0) + 1
            q1_dev[dev].append(dt)

    tr, va, te = splits == 0, splits == 1, splits == 2
    return X[tr], labels[tr], X[va], labels[va], X[te], labels[te], n


def _fit_and_evaluate(
    version: str,
    params: dict[str, Any],
    X_tr: np.ndarray,
    y_tr: np.ndarray,
    X_va: np.ndarray,
    y_va: np.ndarray,
    X_te: np.ndarray,
    y_te: np.ndarray,
) -> tuple[XGBClassifier, dict[str, Any]]:
    """Huấn luyện 1 phiên bản XGBoost, hiệu chỉnh Platt trên Validation và chấm Test độc lập."""
    model = XGBClassifier(eval_metric="aucpr", early_stopping_rounds=25, random_state=42, n_jobs=-1, **params)
    model.fit(X_tr, y_tr, eval_set=[(X_va, y_va)], verbose=False)

    val_raw = model.predict_proba(X_va)[:, 1]
    platt_a, platt_b = fit_platt_scaler(y_va, val_raw)
    val_cal = platt_scale_probabilities(val_raw, a=platt_a, b=platt_b)
    optimal_th, _ = find_optimal_threshold(y_va, val_cal, cost_fn=100.0, cost_fp=1.0)

    test_raw = model.predict_proba(X_te)[:, 1]
    test_cal = platt_scale_probabilities(test_raw, a=platt_a, b=platt_b)
    prec_c, rec_c, _ = precision_recall_curve(y_te, test_cal)
    preds = (test_cal >= optimal_th).astype(int)
    fn = int(((y_te == 1) & (preds == 0)).sum())
    fp = int(((y_te == 0) & (preds == 1)).sum())

    metrics = {
        "version": version,
        "pr_auc": round(float(auc(rec_c, prec_c)), 4),
        "roc_auc": round(float(roc_auc_score(y_te, test_cal)), 4),
        "recall": round(float(recall_score(y_te, preds, zero_division=cast(Any, 0))), 4),
        "precision": round(float(precision_score(y_te, preds, zero_division=cast(Any, 0))), 4),
        "f1_score": round(float(f1_score(y_te, preds, zero_division=cast(Any, 0))), 4),
        "brier_raw": round(float(brier_score_loss(y_te, test_raw)), 4),
        "brier_score": round(float(brier_score_loss(y_te, test_cal)), 4),
        "platt_a": round(platt_a, 6),
        "platt_b": round(platt_b, 6),
        "optimal_threshold": round(float(optimal_th), 2),
        "expected_cost": round(float(fn * 100.0 + fp * 1.0), 2),
    }
    return model, metrics


def train_and_save() -> dict[str, Any]:
    """Huấn luyện Champion v1.0.0, Challenger v1.1.0-candidate & Isolation Forest 20 đặc trưng và lưu artifacts."""
    t0 = time.time()
    X_tr, y_tr, X_va, y_va, X_te, y_te, total_rows = build_causal_online_features()
    print(f"IEEE-CIS 20-feature causal build: train={len(y_tr):,} (fraud={int(y_tr.sum()):,}), val={len(y_va):,}, test={len(y_te):,}")

    xgb_v1, m_v1 = _fit_and_evaluate(
        "v1.0.0",
        {"n_estimators": 140, "max_depth": 4, "learning_rate": 0.08, "subsample": 0.8, "colsample_bytree": 0.8, "min_child_weight": 15},
        X_tr, y_tr, X_va, y_va, X_te, y_te,
    )
    xgb_v2, m_v2 = _fit_and_evaluate(
        "v1.1.0-candidate",
        {"n_estimators": 360, "max_depth": 6, "learning_rate": 0.035, "subsample": 0.8, "colsample_bytree": 0.75, "min_child_weight": 25, "reg_lambda": 5.0, "reg_alpha": 1.0},
        X_tr, y_tr, X_va, y_va, X_te, y_te,
    )

    normal_tr = X_tr[y_tr == 0]
    rng = np.random.RandomState(42)
    sample_idx = rng.choice(len(normal_tr), size=min(50_000, len(normal_tr)), replace=False)
    iso = IsolationForest(
        n_estimators=100, max_samples=cast(Any, 256), contamination=cast(Any, 0.02), random_state=42, n_jobs=-1
    )
    iso.fit(normal_tr[sample_idx])

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(xgb_v1, ARTIFACTS_DIR / "xgboost_hybrid_v1.0.0.joblib")
    joblib.dump(xgb_v2, ARTIFACTS_DIR / "xgboost_hybrid_v1.1.0-candidate.joblib")
    joblib.dump(iso, ARTIFACTS_DIR / "isolation_forest_v1.0.0.joblib")

    metadata: dict[str, Any] = {
        "model_name": "xgboost_hybrid",
        "version": "v1.0.0",
        "dataset": "IEEE-CIS Fraud Detection (20 causal online tabular + entity-graph features + Platt calibration)",
        "feature_names": list(FEATURE_NAMES),
        "features_count": len(FEATURE_NAMES),
        "total_records_processed": total_rows,
        "train_rows": int(len(y_tr)),
        "val_rows": int(len(y_va)),
        "test_rows": int(len(y_te)),
        **{k: v for k, v in m_v1.items() if k != "version"},
        "status": "PRODUCTION",
        "versions": {
            "v1.0.0": {**m_v1, "status": "PRODUCTION", "is_shadow": False},
            "v1.1.0-candidate": {**m_v2, "status": "CANDIDATE", "is_shadow": True},
        },
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    with open(ARTIFACTS_DIR / "metadata.json", "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    elapsed = time.time() - t0
    print(f"Done in {elapsed:.1f}s")
    print(f"  v1.0.0           | PR-AUC={m_v1['pr_auc']} ROC={m_v1['roc_auc']} Brier={m_v1['brier_raw']}->{m_v1['brier_score']} Cost=${m_v1['expected_cost']}")
    print(f"  v1.1.0-candidate | PR-AUC={m_v2['pr_auc']} ROC={m_v2['roc_auc']} Brier={m_v2['brier_raw']}->{m_v2['brier_score']} Cost=${m_v2['expected_cost']}")
    return metadata


if __name__ == "__main__":
    train_and_save()
