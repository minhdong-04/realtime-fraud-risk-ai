"""
{
    module : train_xgboost_real.py
    desc   : Huấn luyện XGBoost + Isolation Forest trên đúng 8 đặc trưng online nhân quả từ dữ liệu thật IEEE-CIS (590,540 dòng).
}
"""

from collections import defaultdict, deque
import json
from pathlib import Path
import sys
import time
from typing import Any, cast

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import auc, brier_score_loss, precision_recall_curve, roc_auc_score
from xgboost import XGBClassifier

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.ml.evaluation.threshold_optimizer import find_optimal_threshold  # noqa: E402
from backend.ml.features.feature_definitions import FEATURE_NAMES  # noqa: E402

ARTIFACTS_DIR = ROOT_DIR / "backend" / "ml" / "artifacts"
IEEE_DIR = ROOT_DIR / "data" / "processed" / "ieee_cis"
COLS = ["TransactionDT", "TransactionAmt", "card1", "addr1", "ProductCD", "DeviceInfo", "isFraud"]
WIN_5M, WIN_1H, WIN_30D = 300.0, 3600.0, 2_592_000.0


def build_causal_online_features() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, int]:
    """
    {
        func   : build_causal_online_features
        desc   : Trích xuất đúng 8 đặc trưng phục vụ online một cách nhân quả (không rò rỉ tương lai) từ IEEE-CIS
        input  : None
        output : tuple[X_train, y_train, X_val, y_val, X_test, y_test, total_rows]
        loop   : 1 loop — quét tuyến tính theo thời gian TransactionDT
    }
    """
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
    hist_30d: dict[int, deque[tuple[float, float]]] = defaultdict(deque)
    sum_1h: dict[int, float] = defaultdict(float)
    sum_30d: dict[int, float] = defaultdict(float)
    merch_1h_cnt: dict[int, dict[str, int]] = defaultdict(dict)
    seen_devs: dict[int, set[str]] = defaultdict(set)
    seen_merchs: dict[int, set[str]] = defaultdict(set)

    # { loop-1: tính 8 đặc trưng chỉ từ lịch sử trước thời điểm giao dịch hiện tại }
    for i in range(n):
        c = int(cards[i])
        dt = float(dts[i])
        amt = float(amts[i])
        merch = f"{int(addrs[i])}:{prods[i]}"
        dev = devs[i]

        q5 = hist_5m[c]
        while q5 and dt - q5[0] > WIN_5M:
            q5.popleft()

        q1 = hist_1h[c]
        mc = merch_1h_cnt[c]
        while q1 and dt - q1[0][0] > WIN_1H:
            _, old_amt, old_m = q1.popleft()
            sum_1h[c] -= old_amt
            rem = mc.get(old_m, 1) - 1
            if rem <= 0:
                mc.pop(old_m, None)
            else:
                mc[old_m] = rem

        q30 = hist_30d[c]
        while q30 and dt - q30[0][0] > WIN_30D:
            _, old_amt = q30.popleft()
            sum_30d[c] -= old_amt

        avg_30d = (sum_30d[c] / len(q30)) if q30 else default_avg
        safe_avg = avg_30d if avg_30d > 0.0 else 1.0
        new_dev = 1.0 if (not dev or dev not in seen_devs[c]) else 0.0
        new_merch = 1.0 if (merch not in seen_merchs[c]) else 0.0

        X[i, 0] = float(len(q5))
        X[i, 1] = float(len(q1))
        X[i, 2] = max(0.0, sum_1h[c])
        X[i, 3] = float(len(mc))
        X[i, 4] = avg_30d
        X[i, 5] = amt / safe_avg
        X[i, 6] = new_dev
        X[i, 7] = new_merch

        q5.append(dt)
        q1.append((dt, amt, merch))
        sum_1h[c] += amt
        mc[merch] = mc.get(merch, 0) + 1
        q30.append((dt, amt))
        sum_30d[c] += amt
        if dev:
            seen_devs[c].add(dev)
        seen_merchs[c].add(merch)

    tr, va, te = splits == 0, splits == 1, splits == 2
    return X[tr], labels[tr], X[va], labels[va], X[te], labels[te], n


def train_and_save() -> dict[str, Any]:
    """
    {
        func   : train_and_save
        desc   : Huấn luyện XGBoost & Isolation Forest 8 đặc trưng từ IEEE-CIS thật và lưu artifacts + metadata trung thực
        input  : None
        output : dict[str, Any] — metadata đánh giá trên tập Test độc lập
        loop   : 0 loops
    }
    """
    t0 = time.time()
    X_tr, y_tr, X_va, y_va, X_te, y_te, total_rows = build_causal_online_features()
    pos = int(y_tr.sum())
    print(f"IEEE-CIS 8-feature causal build: train={len(y_tr):,} (fraud={pos:,}), val={len(y_va):,}, test={len(y_te):,}")

    # Giữ xác suất có ý nghĩa gần xác suất thực tế thay vì đẩy lệch mạnh bởi scale_pos_weight quá lớn
    xgb = XGBClassifier(
        n_estimators=220,
        max_depth=5,
        learning_rate=0.06,
        subsample=0.8,
        colsample_bytree=0.8,
        min_child_weight=10,
        eval_metric="aucpr",
        early_stopping_rounds=25,
        random_state=42,
        n_jobs=-1,
    )
    xgb.fit(X_tr, y_tr, eval_set=[(X_va, y_va)], verbose=False)

    # Fit Isolation Forest trên tối đa 50,000 giao dịch hợp lệ thực tế để giữ artifact gọn nhẹ và không học từ nhiễu giả
    normal_tr = X_tr[y_tr == 0]
    rng = np.random.RandomState(42)
    sample_idx = rng.choice(len(normal_tr), size=min(50_000, len(normal_tr)), replace=False)
    iso = IsolationForest(
        n_estimators=100,
        max_samples=cast(Any, 256),
        contamination=cast(Any, 0.02),
        random_state=42,
        n_jobs=-1,
    )
    iso.fit(normal_tr[sample_idx])

    val_proba = xgb.predict_proba(X_va)[:, 1]
    optimal_th, _ = find_optimal_threshold(y_va, val_proba, cost_fn=100.0, cost_fp=1.0)

    test_proba = xgb.predict_proba(X_te)[:, 1]
    prec, rec, _ = precision_recall_curve(y_te, test_proba)
    pr_auc = float(auc(rec, prec))
    roc_auc = float(roc_auc_score(y_te, test_proba))
    brier = float(brier_score_loss(y_te, test_proba))
    preds = (test_proba >= optimal_th).astype(int)
    fn = int(((y_te == 1) & (preds == 0)).sum())
    fp = int(((y_te == 0) & (preds == 1)).sum())
    test_cost = float(fn * 100.0 + fp * 1.0)

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(xgb, ARTIFACTS_DIR / "xgboost_hybrid_v1.0.0.joblib")
    joblib.dump(iso, ARTIFACTS_DIR / "isolation_forest_v1.0.0.joblib")

    metadata: dict[str, Any] = {
        "model_name": "xgboost_hybrid",
        "version": "v1.0.0",
        "dataset": "IEEE-CIS Fraud Detection (8 causal online features)",
        "feature_names": list(FEATURE_NAMES),
        "features_count": len(FEATURE_NAMES),
        "total_records_processed": total_rows,
        "train_rows": int(len(y_tr)),
        "val_rows": int(len(y_va)),
        "test_rows": int(len(y_te)),
        "pr_auc": round(pr_auc, 4),
        "roc_auc": round(roc_auc, 4),
        "brier_score": round(brier, 4),
        "optimal_threshold": round(float(optimal_th), 2),
        "expected_cost": round(test_cost, 2),
        "status": "PRODUCTION",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    with open(ARTIFACTS_DIR / "metadata.json", "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    elapsed = time.time() - t0
    print(f"Done in {elapsed:.1f}s | Test PR-AUC={pr_auc:.4f} | ROC-AUC={roc_auc:.4f} | Brier={brier:.4f} | Th={optimal_th:.2f}")
    return metadata


if __name__ == "__main__":
    train_and_save()
