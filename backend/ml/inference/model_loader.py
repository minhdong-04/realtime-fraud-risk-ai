"""
{
    module : model_loader.py
    desc   : Multi-version Singleton loader cho XGBoost, Isolation Forest và tham số Platt Calibration.
}
"""

import json
import logging
import os
from typing import Any

logger = logging.getLogger(__name__)

_xgb_cache: dict[str, Any] = {}
_if_model: Any = None
_metadata_cache: dict[str, Any] = {}
_models_loaded = False
_active_version = "v1.0.0"

ARTIFACTS_DIR = os.path.join(os.path.dirname(__file__), "..", "artifacts")
DEFAULT_XGB_PATH = os.path.join(ARTIFACTS_DIR, "xgboost_hybrid_v1.0.0.joblib")
IF_PATH = os.path.join(ARTIFACTS_DIR, "isolation_forest_v1.0.0.joblib")
METADATA_PATH = os.path.join(ARTIFACTS_DIR, "metadata.json")


def _load_joblib_safe(path: str) -> Any:
    if not os.path.exists(path):
        return None
    try:
        import joblib
        return joblib.load(path)
    except Exception as exc:
        logger.error("Loi khi load artifact %s: %s", path, exc)
        return None


def _ensure_models_loaded() -> None:
    """Tai metadata, champion XGBoost va Isolation Forest tu disk mot lan duy nhat."""
    global _if_model, _models_loaded, _active_version, _metadata_cache
    if _models_loaded:
        return

    if os.path.exists(METADATA_PATH):
        try:
            with open(METADATA_PATH, "r", encoding="utf-8") as f:
                _metadata_cache = json.load(f)
            _active_version = str(_metadata_cache.get("version", _active_version))
        except Exception as exc:
            logger.warning("Khong doc duoc metadata model: %s", exc)

    default_model = _load_joblib_safe(DEFAULT_XGB_PATH)
    if default_model is not None:
        _xgb_cache["v1.0.0"] = default_model

    _if_model = _load_joblib_safe(IF_PATH)
    _models_loaded = True


def get_model_metadata() -> dict[str, Any]:
    """Tra ve metadata da luu tu lan huan luyen gan nhat."""
    _ensure_models_loaded()
    return _metadata_cache


def get_active_model_version() -> str:
    """Tra ve phien ban champion hien tai dang phuc vu inference."""
    _ensure_models_loaded()
    return _active_version


def set_active_model_version(version: str) -> None:
    """Cap nhat phien ban champion dang phuc vu va nap binary rieng neu co."""
    global _active_version
    _ensure_models_loaded()
    _active_version = version
    load_xgboost_model(version)


def load_xgboost_model(version: str | None = None) -> Any:
    """Tra ve XGBoost model theo phien ban (nap file rieng neu ton tai, fallback champion goc)."""
    _ensure_models_loaded()
    target = version or _active_version
    if target in _xgb_cache:
        return _xgb_cache[target]

    versioned_path = os.path.join(ARTIFACTS_DIR, f"xgboost_hybrid_{target}.joblib")
    model = _load_joblib_safe(versioned_path)
    if model is not None:
        _xgb_cache[target] = model
        logger.info("Da load XGBoost model phien ban %s tu %s", target, versioned_path)
        return model

    # shortcut: fallback to v1.0.0 binary when a custom registry version has no dedicated joblib file yet
    return _xgb_cache.get("v1.0.0")


def load_platt_params(version: str | None = None) -> tuple[float, float]:
    """Tra ve cap tham so Platt Scaling (a, b) cho phien ban chi dinh (mac dinh 1.0, 0.0)."""
    _ensure_models_loaded()
    target = version or _active_version
    versions_map = _metadata_cache.get("versions", {})
    if isinstance(versions_map, dict) and target in versions_map:
        entry = versions_map[target]
        return float(entry.get("platt_a", 1.0)), float(entry.get("platt_b", 0.0))
    return float(_metadata_cache.get("platt_a", 1.0)), float(_metadata_cache.get("platt_b", 0.0))


def load_isolation_forest_model() -> Any:
    """Tra ve Isolation Forest model da load (None neu khong co artifact)."""
    _ensure_models_loaded()
    return _if_model
