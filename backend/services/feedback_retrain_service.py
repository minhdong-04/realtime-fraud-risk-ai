"""
{
    module : feedback_retrain_service.py
    desc   : Vòng lặp Active Learning khép kín: gom nhãn thẩm định từ Analyst (fraud_labels), huấn luyện bản XGBoost Candidate mới + hiệu chỉnh Platt và ghi AuditLog.
}
"""

import threading
from typing import Any, cast
from uuid import uuid4

import numpy as np
from sklearn.metrics import auc, brier_score_loss, f1_score, precision_recall_curve, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sqlalchemy.orm import Session
from xgboost import XGBClassifier

from backend.infrastructure.db.models.orm_models import (
    AuditLogORM,
    FraudLabelORM,
    ModelPredictionORM,
    ModelVersionORM,
    TransactionORM,
)
from backend.ml.evaluation.calibration import fit_platt_scaler, platt_scale_probabilities
from backend.ml.evaluation.threshold_optimizer import compute_expected_cost, find_optimal_threshold
from backend.ml.features.feature_definitions import DEFAULT_FEATURE_VALUES, FEATURE_NAMES
from backend.ml.features.feature_vector import build_feature_vector, extract_online_features
from backend.ml.inference.model_loader import load_xgboost_model, register_trained_model


def _extract_feature_row(txn: TransactionORM | None, pred: ModelPredictionORM | None) -> np.ndarray:
    """Khôi phục vector 20 đặc trưng từ log SHAP đã lưu hoặc tính lại từ giao dịch gốc."""
    values = dict(DEFAULT_FEATURE_VALUES)
    if pred and isinstance(pred.shap_values, list):
        for item in pred.shap_values:
            if isinstance(item, dict):
                fname = item.get("featureName") or item.get("feature_name")
                fval = item.get("featureValue") if "featureValue" in item else item.get("feature_value")
                if fname in values and fval is not None:
                    try:
                        values[str(fname)] = float(fval)
                    except (TypeError, ValueError):
                        pass
        return build_feature_vector(values)[0]

    if txn is not None:
        feats = extract_online_features(
            amount=float(txn.amount),
            created_at=txn.created_at,
            device_id=txn.device_id,
            merchant_id=txn.merchant_id,
            history=[],
            account_id=txn.account_id,
        )
        return build_feature_vector(feats)[0]
    return build_feature_vector(values)[0]


def _build_anchor_batch(champion: Any, n_samples: int = 360) -> tuple[np.ndarray, np.ndarray]:
    """Tạo tập neo 20 đặc trưng ổn định theo phân bố Champion để tránh quên thảm họa khi ít nhãn mới."""
    rng = np.random.default_rng(42)
    X_anchor = np.zeros((n_samples, len(FEATURE_NAMES)), dtype=np.float32)
    X_anchor[:, 0] = rng.poisson(0.6, n_samples)
    X_anchor[:, 1] = X_anchor[:, 0] + rng.poisson(1.5, n_samples)
    X_anchor[:, 2] = X_anchor[:, 1] + rng.poisson(4.0, n_samples)
    amts = np.exp(rng.normal(10.5, 1.5, n_samples))
    X_anchor[:, 3] = amts * (1.0 + X_anchor[:, 1] * 0.4)
    X_anchor[:, 4] = np.maximum(1.0, rng.poisson(1.4, n_samples))
    X_anchor[:, 5] = rng.exponential(3600.0, n_samples)
    X_anchor[:, 6] = np.maximum(1000.0, amts * rng.uniform(0.4, 1.8, n_samples))
    X_anchor[:, 7] = amts / X_anchor[:, 6]
    X_anchor[:, 8] = np.log1p(amts)
    X_anchor[:, 9] = np.round(amts - np.floor(amts), 4)
    X_anchor[:, 10] = (X_anchor[:, 9] < 1e-4).astype(np.float32)
    X_anchor[:, 11] = rng.integers(0, 24, n_samples)
    X_anchor[:, 12] = rng.integers(0, 7, n_samples)
    X_anchor[:, 13] = rng.binomial(1, 0.25, n_samples)
    X_anchor[:, 14] = rng.binomial(1, 0.35, n_samples)
    X_anchor[:, 15] = rng.binomial(1, 0.7, n_samples)
    X_anchor[:, 16] = rng.poisson(0.3, n_samples) * X_anchor[:, 15]
    X_anchor[:, 17] = (X_anchor[:, 16] + rng.poisson(0.6, n_samples)) * X_anchor[:, 15]
    X_anchor[:, 18] = rng.poisson(1.8, n_samples)
    X_anchor[:, 19] = np.log1p(amts * np.maximum(0.0, X_anchor[:, 18]))

    if champion is not None and hasattr(champion, "predict_proba"):
        probs = champion.predict_proba(X_anchor)[:, 1]
        y_anchor = (probs >= float(np.percentile(probs, 82))).astype(np.int32)
    else:
        y_anchor = ((X_anchor[:, 7] > 2.2) & (X_anchor[:, 13] > 0.5)).astype(np.int32)
    return X_anchor, y_anchor


_retrain_lock = threading.Lock()


class FeedbackRetrainService:
    """Service điều phối vòng lặp Active Learning từ nhãn thẩm định của Analyst."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_feedback_summary(self) -> dict[str, Any]:
        """Thống kê số lượng nhãn phản hồi thực tế từ thẩm định viên."""
        labels = self._db.query(FraudLabelORM).all()
        fraud_cnt = sum(1 for row in labels if row.label == 1)
        legit_cnt = sum(1 for row in labels if row.label == 0)
        return {
            "total_labels": len(labels),
            "fraud_labels": fraud_cnt,
            "legitimate_labels": legit_cnt,
            "min_required_per_class": 1,
            "ready_for_retrain": fraud_cnt >= 1 and legit_cnt >= 1,
        }

    def retrain_candidate(self, actor_id: str, version_tag: str | None = None) -> dict[str, Any]:
        """Huấn luyện bản XGBoost Candidate mới kết hợp nhãn Analyst (trọng số 3x) và đăng ký vào Registry."""
        with _retrain_lock:
            return self._retrain_candidate_locked(actor_id=actor_id, version_tag=version_tag)

    def _retrain_candidate_locked(self, actor_id: str, version_tag: str | None = None) -> dict[str, Any]:
        """Thực thi huấn luyện đơn luồng (single-flight), tách riêng tập val/test và gán hậu tố duy nhất."""
        summary = self.get_feedback_summary()
        if not summary["ready_for_retrain"]:
            raise ValueError("Cần ít nhất 1 vụ việc xác nhận gian lận và 1 vụ việc hợp lệ để huấn luyện lại mô hình.")

        labels = self._db.query(FraudLabelORM).order_by(FraudLabelORM.created_at.asc()).all()
        txn_ids = list({row.transaction_id for row in labels})
        txns = {t.id: t for t in self._db.query(TransactionORM).filter(TransactionORM.id.in_(txn_ids)).all()}
        preds = {
            p.transaction_id: p
            for p in self._db.query(ModelPredictionORM)
            .filter(ModelPredictionORM.transaction_id.in_(txn_ids), ModelPredictionORM.is_shadow.is_(False))
            .all()
        }

        X_fb = np.vstack([_extract_feature_row(txns.get(r.transaction_id), preds.get(r.transaction_id)) for r in labels]).astype(np.float32)
        y_fb = np.asarray([int(r.label) for r in labels], dtype=np.int32)

        X_anc, y_anc = _build_anchor_batch(load_xgboost_model())
        X_all = np.vstack([X_anc, X_fb])
        y_all = np.concatenate([y_anc, y_fb])
        weights = np.concatenate([np.ones(len(y_anc), dtype=np.float32), np.full(len(y_fb), 3.0, dtype=np.float32)])

        class_counts = np.bincount(y_all)
        strat = y_all if len(class_counts) >= 2 and int(np.min(class_counts)) >= 4 else None
        X_tr, X_hold, y_tr, y_hold_raw, w_tr, _ = train_test_split(
            X_all, y_all, weights, test_size=0.30, stratify=strat, random_state=42
        )
        y_hold = np.asarray(y_hold_raw, dtype=np.int32)
        hold_counts = np.bincount(y_hold)
        hold_strat = y_hold if len(hold_counts) >= 2 and int(np.min(hold_counts)) >= 2 else None
        X_val, X_te, y_val_raw, y_te_raw = train_test_split(
            X_hold, y_hold, test_size=0.50, stratify=hold_strat, random_state=42
        )
        y_val = np.asarray(y_val_raw, dtype=np.int32)
        y_te = np.asarray(y_te_raw, dtype=np.int32)

        clf = XGBClassifier(
            n_estimators=90, max_depth=4, learning_rate=0.08, subsample=0.85,
            colsample_bytree=0.85, eval_metric="aucpr", random_state=42, n_jobs=2,
        )
        clf.fit(X_tr, y_tr, sample_weight=w_tr, verbose=False)

        raw_val = clf.predict_proba(X_val)[:, 1]
        pa, pb = fit_platt_scaler(y_val, raw_val) if len(np.unique(y_val)) >= 2 else (1.0, 0.0)
        cal_val = platt_scale_probabilities(raw_val, a=pa, b=pb)
        opt_th, _ = find_optimal_threshold(y_val, cal_val, cost_fn=100.0, cost_fp=1.0)

        raw_te = clf.predict_proba(X_te)[:, 1]
        cal_te = platt_scale_probabilities(raw_te, a=pa, b=pb)
        pred_bin = (cal_te >= opt_th).astype(int)
        prec_c, rec_c, _ = precision_recall_curve(y_te, cal_te)

        existing_count = self._db.query(ModelVersionORM).filter(ModelVersionORM.version.like("v1.2.%")).count()
        version = version_tag or f"v1.2.{existing_count + 1}-feedback"
        if self._db.query(ModelVersionORM).filter_by(version=version).first():
            version = f"{version}-{uuid4().hex[:6]}"

        artifact_path = register_trained_model(version, clf, pa, pb)
        pr_auc_val = round(float(auc(rec_c, prec_c)), 4)
        rec_val = round(float(recall_score(y_te, pred_bin, zero_division=cast(Any, 0))), 4)
        prec_val = round(float(precision_score(y_te, pred_bin, zero_division=cast(Any, 0))), 4)
        f1_val = round(float(f1_score(y_te, pred_bin, zero_division=cast(Any, 0))), 4)
        brier_val = round(float(brier_score_loss(y_te, cal_te)), 4)
        cost_val = round(float(compute_expected_cost(y_te, cal_te, opt_th, 100.0, 1.0)), 2)

        mv = ModelVersionORM(
            name="xgboost_hybrid",
            version=version,
            pr_auc=pr_auc_val,
            recall=rec_val,
            precision=prec_val,
            f1_score=f1_val,
            brier_score=brier_val,
            expected_cost=cost_val,
            status="CANDIDATE",
            is_shadow=True,
        )
        self._db.add(mv)
        self._db.flush()
        self._db.add(AuditLogORM(
            actor_id=actor_id,
            actor_type="USER",
            action="RETRAIN_FROM_FEEDBACK",
            resource_type="model_version",
            resource_id=str(mv.id),
            before_state=summary,
            after_state={"version": version, "pr_auc": pr_auc_val, "brier_score": brier_val, "labels_used": len(y_fb)},
        ))
        self._db.commit()
        return {
            "version": version,
            "status": "CANDIDATE",
            "is_shadow": True,
            "labels_used": len(y_fb),
            "fraud_labels": summary["fraud_labels"],
            "legitimate_labels": summary["legitimate_labels"],
            "pr_auc": pr_auc_val,
            "recall": rec_val,
            "precision": prec_val,
            "f1_score": f1_val,
            "brier_score": brier_val,
            "expected_cost": cost_val,
            "artifact_path": artifact_path,
        }
