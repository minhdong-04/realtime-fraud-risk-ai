"""
{
    module : model_loader.py
    desc   : Multi-version Singleton loader cho XGBoost, Isolation Forest, Platt Calibration và đồng bộ phiên bản champion qua Redis/DB.
}
"""

import json
import logging
import os
import re
import threading
import time
from typing import Any

from backend.infrastructure.cache.redis_adapter import get_shared_redis_adapter

logger = logging.getLogger(__name__)
_VERSION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_cache_lock = threading.Lock()

_xgb_cache: dict[str, Any] = {}
_if_model: Any = None
_metadata_cache: dict[str, Any] = {}
_models_loaded = False
_active_version = "v1.0.0"
_last_sync_at = 0.0
_SYNC_TTL_SECONDS = 2.0
_ACTIVE_VER_KEY = "ml:active_model_version"

ARTIFACTS_DIR = os.path.join(os.path.dirname(__file__), "..", "artifacts")
GENERATED_ARTIFACTS_DIR = os.getenv("MODEL_ARTIFACTS_DIR") or os.path.join(ARTIFACTS_DIR, "generated")
DEFAULT_XGB_PATH = os.path.join(ARTIFACTS_DIR, "xgboost_hybrid_v1.0.0.joblib")
IF_PATH = os.path.join(ARTIFACTS_DIR, "isolation_forest_v1.0.0.joblib")
METADATA_PATH = os.path.join(ARTIFACTS_DIR, "metadata.json")
_runtime_platt: dict[str, tuple[float, float]] = {}


def _validate_version(version: str) -> str:
    """Chặn path traversal (../, \\) trước khi ghép tên phiên bản vào đường dẫn artifact."""
    if not isinstance(version, str) or not _VERSION_RE.fullmatch(version):
        raise ValueError(f"Tên phiên bản mô hình không hợp lệ: {version!r}")
    return version


def _platt_sidecar_path(folder: str, version: str) -> str:
    return os.path.join(folder, f"xgboost_hybrid_{version}.platt.json")


def _load_joblib_safe(path: str) -> Any:
    if not os.path.exists(path):
        return None
    try:
        import joblib
        model = joblib.load(path)
        # Single-row online inference is much faster without per-call thread-pool contention across workers
        if hasattr(model, "set_params"):
            try:
                model.set_params(n_jobs=1)
            except Exception:
                pass
        elif hasattr(model, "n_jobs"):
            model.n_jobs = 1
        if hasattr(model, "get_booster"):
            try:
                model.get_booster().set_param("nthread", 1)
            except Exception:
                pass
        return model
    except Exception as exc:
        logger.error("Loi khi load artifact %s: %s", path, exc)
        return None


def _ensure_models_loaded() -> None:
    """Tải metadata, champion XGBoost và Isolation Forest từ disk một lần duy nhất."""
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
    """Trả về metadata đã lưu từ lần huấn luyện gần nhất."""
    _ensure_models_loaded()
    return _metadata_cache


def get_active_model_version() -> str:
    """Trả về phiên bản champion hiện tại, đồng bộ liên-process qua Redis/DB với TTL ngắn."""
    global _active_version, _last_sync_at
    _ensure_models_loaded()

    now = time.monotonic()
    if now - _last_sync_at < _SYNC_TTL_SECONDS:
        return _active_version

    _last_sync_at = now
    cached = get_shared_redis_adapter().get(_ACTIVE_VER_KEY)
    if cached:
        _active_version = str(cached)
        return _active_version

    try:
        from backend.infrastructure.db.models.orm_models import ModelVersionORM
        from backend.infrastructure.db.session import SessionLocal
        db = SessionLocal()
        try:
            prod = db.query(ModelVersionORM.version).filter_by(status="PRODUCTION").first()
            if prod and prod[0]:
                _active_version = str(prod[0])
                get_shared_redis_adapter().set(_ACTIVE_VER_KEY, _active_version, ttl=60)
        finally:
            db.close()
    except Exception:
        pass
    return _active_version


def set_active_model_version(version: str) -> None:
    """Cập nhật phiên bản champion cho toàn bộ worker qua Redis cache và nạp binary tương ứng."""
    global _active_version, _last_sync_at
    _ensure_models_loaded()
    _active_version = version
    _last_sync_at = time.monotonic()
    get_shared_redis_adapter().set(_ACTIVE_VER_KEY, version, ttl=60)
    load_xgboost_model(version)


def register_trained_model(version: str, model: Any, platt_a: float = 1.0, platt_b: float = 0.0) -> str:
    """Lưu nguyên tử binary XGBoost + sidecar Platt JSON vào artifacts/generated và nạp vào cache."""
    import joblib

    safe_ver = _validate_version(version)
    _ensure_models_loaded()
    os.makedirs(GENERATED_ARTIFACTS_DIR, exist_ok=True)
    path = os.path.join(GENERATED_ARTIFACTS_DIR, f"xgboost_hybrid_{safe_ver}.joblib")
    tmp_path = f"{path}.tmp.{os.getpid()}"
    joblib.dump(model, tmp_path)
    os.replace(tmp_path, path)

    platt_path = _platt_sidecar_path(GENERATED_ARTIFACTS_DIR, safe_ver)
    tmp_platt = f"{platt_path}.tmp.{os.getpid()}"
    with open(tmp_platt, "w", encoding="utf-8") as fp:
        json.dump({"platt_a": float(platt_a), "platt_b": float(platt_b)}, fp)
    os.replace(tmp_platt, platt_path)

    with _cache_lock:
        _xgb_cache[safe_ver] = model
        _runtime_platt[safe_ver] = (float(platt_a), float(platt_b))
    return path


def load_xgboost_model(version: str | None = None) -> Any:
    """Trả về XGBoost model theo phiên bản (ưu tiên artifacts/generated rồi artifacts/, fallback champion gốc)."""
    _ensure_models_loaded()
    target = _validate_version(version or _active_version)
    with _cache_lock:
        if target in _xgb_cache:
            return _xgb_cache[target]

    for folder in (GENERATED_ARTIFACTS_DIR, ARTIFACTS_DIR):
        versioned_path = os.path.join(folder, f"xgboost_hybrid_{target}.joblib")
        model = _load_joblib_safe(versioned_path)
        if model is not None:
            with _cache_lock:
                _xgb_cache[target] = model
            logger.info("Da load XGBoost model phien ban %s tu %s", target, versioned_path)
            return model

    # shortcut: falls back to v1.0.0 binary for ad-hoc registry versions without a joblib file, train and save xgboost_hybrid_<version>.joblib when shipping a new production model family
    with _cache_lock:
        return _xgb_cache.get("v1.0.0")


def load_platt_params(version: str | None = None) -> tuple[float, float]:
    """Trả về cặp tham số Platt Scaling (a, b) từ cache, file sidecar bền vững hoặc metadata.json."""
    _ensure_models_loaded()
    target = _validate_version(version or _active_version)
    with _cache_lock:
        if target in _runtime_platt:
            return _runtime_platt[target]

    for folder in (GENERATED_ARTIFACTS_DIR, ARTIFACTS_DIR):
        sidecar = _platt_sidecar_path(folder, target)
        if os.path.exists(sidecar):
            try:
                with open(sidecar, "r", encoding="utf-8") as fp:
                    data = json.load(fp)
                pair = (float(data.get("platt_a", 1.0)), float(data.get("platt_b", 0.0)))
                with _cache_lock:
                    _runtime_platt[target] = pair
                return pair
            except Exception as exc:
                logger.warning("Khong doc duoc Platt sidecar %s: %s", sidecar, exc)

    versions_map = _metadata_cache.get("versions", {})
    if isinstance(versions_map, dict) and target in versions_map:
        entry = versions_map[target]
        return float(entry.get("platt_a", 1.0)), float(entry.get("platt_b", 0.0))
    return float(_metadata_cache.get("platt_a", 1.0)), float(_metadata_cache.get("platt_b", 0.0))


def load_isolation_forest_model() -> Any:
    """Trả về Isolation Forest model đã load (None nếu không có artifact)."""
    _ensure_models_loaded()
    return _if_model
