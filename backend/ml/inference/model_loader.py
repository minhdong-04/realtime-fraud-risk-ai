"""
{
    module : model_loader.py
    desc   : Singleton loader cho XGBoost va Isolation Forest model artifacts.
}
"""

import json
import logging
import os
from typing import Any

logger = logging.getLogger(__name__)

_xgb_model: Any = None
_if_model: Any = None
_models_loaded = False
_active_version = "v1.0.0"

ARTIFACTS_DIR = os.path.join(os.path.dirname(__file__), "..", "artifacts")
XGB_PATH = os.path.join(ARTIFACTS_DIR, "xgboost_hybrid_v1.0.0.joblib")
IF_PATH = os.path.join(ARTIFACTS_DIR, "isolation_forest_v1.0.0.joblib")
METADATA_PATH = os.path.join(ARTIFACTS_DIR, "metadata.json")


def _ensure_models_loaded() -> None:
    """
    {
        func   : _ensure_models_loaded
        desc   : Tai ca hai model tu disk mot lan duy nhat (Singleton Pattern)
        input  : None
        output : None
        loop   : 0 loops
    }
    """
    global _xgb_model, _if_model, _models_loaded, _active_version
    if _models_loaded:
        return

    try:
        import joblib
        if os.path.exists(XGB_PATH):
            _xgb_model = joblib.load(XGB_PATH)
            logger.info("Da load XGBoost model tu %s", XGB_PATH)
        else:
            logger.warning("Khong tim thay XGBoost artifact tai %s", XGB_PATH)
    except Exception as exc:
        logger.error("Loi khi load XGBoost model: %s", exc)

    try:
        import joblib
        if os.path.exists(IF_PATH):
            _if_model = joblib.load(IF_PATH)
            logger.info("Da load Isolation Forest model tu %s", IF_PATH)
        else:
            logger.warning("Khong tim thay Isolation Forest artifact tai %s", IF_PATH)
    except Exception as exc:
        logger.error("Loi khi load Isolation Forest: %s", exc)

    if os.path.exists(METADATA_PATH):
        try:
            with open(METADATA_PATH, "r", encoding="utf-8") as f:
                _active_version = str(json.load(f).get("version", _active_version))
        except Exception as exc:
            logger.warning("Khong doc duoc metadata model: %s", exc)

    _models_loaded = True


def get_active_model_version() -> str:
    """Tra ve phien ban champion hien tai dang phuc vu inference."""
    _ensure_models_loaded()
    return _active_version


def set_active_model_version(version: str) -> None:
    """
    Cap nhat phien ban champion dang phuc vu khi promote/rollback model registry.
    shortcut: reuses base joblib artifact when no version-specific file exists; train and load per-version artifacts when multi-version binaries are deployed.
    """
    global _xgb_model, _if_model, _models_loaded, _active_version
    _active_version = version
    versioned_xgb = os.path.join(ARTIFACTS_DIR, f"xgboost_hybrid_{version}.joblib")
    versioned_if = os.path.join(ARTIFACTS_DIR, f"isolation_forest_{version}.joblib")
    try:
        import joblib
        if os.path.exists(versioned_xgb):
            _xgb_model = joblib.load(versioned_xgb)
        if os.path.exists(versioned_if):
            _if_model = joblib.load(versioned_if)
    except Exception as exc:
        logger.error("Loi khi nap artifact phien ban %s: %s", version, exc)
    _models_loaded = True


def load_xgboost_model():
    """
    {
        func   : load_xgboost_model
        desc   : Tra ve XGBoost model da load (None neu khong co artifact)
        input  : None
        output : model hoac None
        loop   : 0 loops
    }
    """
    _ensure_models_loaded()
    return _xgb_model


def load_isolation_forest_model():
    """
    {
        func   : load_isolation_forest_model
        desc   : Tra ve Isolation Forest model da load (None neu khong co artifact)
        input  : None
        output : IsolationForest model hoac None
        loop   : 0 loops
    }
    """
    _ensure_models_loaded()
    return _if_model
