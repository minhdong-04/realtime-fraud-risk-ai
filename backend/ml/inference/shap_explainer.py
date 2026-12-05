"""
{
    module : shap_explainer.py
    desc   : Bộ tạo giải thích SHAP TreeExplainer thật cho Explainable AI (US-02, FR-05), tự đồng bộ theo phiên bản champion.
}
"""

from typing import Any
import numpy as np
from backend.ml.features.feature_definitions import FEATURE_LABELS, FEATURE_NAMES

_explainer: Any = None
_explainer_version: str | None = None


def _get_explainer():
    """Khởi tạo hoặc nạp lại SHAP TreeExplainer khi phiên bản champion thay đổi."""
    global _explainer, _explainer_version
    from backend.ml.inference.model_loader import get_active_model_version, load_xgboost_model

    active_ver = get_active_model_version()
    if _explainer is not None and _explainer_version == active_ver:
        return _explainer

    try:
        import shap
        model = load_xgboost_model(active_ver)
        if model is not None:
            _explainer = shap.TreeExplainer(model)
            _explainer_version = active_ver
    except Exception:
        _explainer = None

    return _explainer


def generate_shap_explanation(
    features_dict: dict[str, Any],
    fraud_proba: float,
) -> list[dict[str, Any]]:
    """Tạo giải thích SHAP thực tế cho giao dịch bằng TreeExplainer (Top 10 đặc trưng)."""
    explainer = _get_explainer()
    feature_vector = np.array(
        [[float(features_dict.get(name, 0.0)) for name in FEATURE_NAMES]]
    )

    if explainer is not None:
        shap_values = explainer.shap_values(feature_vector)
        if isinstance(shap_values, list):
            values = shap_values[1][0]
        elif shap_values.ndim == 3:
            values = shap_values[0, :, 1]
        else:
            values = shap_values[0]
    else:
        values = _fallback_shap(features_dict, fraud_proba)

    results = []
    # { loop-1: định dạng từng đặc trưng SHAP cho giao diện }
    for i, name in enumerate(FEATURE_NAMES):
        results.append({
            "featureName": name,
            "featureValue": float(features_dict.get(name, 0.0)),
            "shapValue": round(float(values[i]), 4),
            "label": FEATURE_LABELS.get(name, name),
        })

    results.sort(key=lambda x: abs(x["shapValue"]), reverse=True)
    return results[:10]


def _fallback_shap(features_dict: dict[str, Any], fraud_proba: float) -> list[float]:
    """Ước lượng SHAP gần đúng khi chưa nạp được TreeExplainer (chỉ dùng fallback/unit test)."""
    base = (fraud_proba - 0.05) / max(1, len(FEATURE_NAMES))
    values = []
    # { loop-1: ước lượng đóng góp SHAP cho từng đặc trưng }
    for name in FEATURE_NAMES:
        val = float(features_dict.get(name, 0.0))
        if name == "amount_ratio" and val > 2.0:
            values.append(base + 0.12 * (val / 3.0))
        elif name == "new_device_flag" and val == 1:
            values.append(base + 0.18)
        elif name == "new_merchant_flag" and val == 1:
            values.append(base + 0.08)
        else:
            values.append(base)
    return values
