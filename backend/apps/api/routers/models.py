"""
{
    module : models.py
    desc   : Router API MLOps Registry quản lý phiên bản mô hình, đối sánh Champion vs Shadow, Promote và Rollback (US-05, US-06, BR-09).
}
"""

from datetime import datetime, timezone
from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.apps.api.dependencies import get_current_user, roles_required
from backend.domain.entities.model_version import ModelStatus, ModelVersion
from backend.infrastructure.db.models.orm_models import AuditLogORM, ModelPredictionORM, ModelVersionORM
from backend.infrastructure.db.repositories.postgres_model_repository import PostgresModelRepository
from backend.infrastructure.db.session import get_db
from backend.ml.inference.model_loader import get_model_metadata, set_active_model_version
from backend.services.feedback_retrain_service import FeedbackRetrainService

router = APIRouter(prefix="/api/v1/models", tags=["Models"])


class ModelSwitchPayload(BaseModel):
    reason: str | None = None


class ModelResponseSchema(BaseModel):
    id: str
    name: str
    version: str
    pr_auc: float
    recall: float
    precision: float
    f1_score: float
    brier_score: float
    expected_cost: float
    status: str
    is_shadow: bool
    created_at: str


def _seed_default_models(repo: PostgresModelRepository) -> list[ModelVersion]:
    """Khởi tạo registry mặc định từ metadata.json thực tế khi CSDL chưa có phiên bản nào."""
    meta = get_model_metadata()
    versions_meta = meta.get("versions", {})
    v1_m = versions_meta.get("v1.0.0", meta)
    v2_m = versions_meta.get("v1.1.0-candidate", {})

    v1 = ModelVersion(
        name="xgboost_hybrid",
        version="v1.0.0",
        pr_auc=float(v1_m.get("pr_auc", 0.25)),
        recall=float(v1_m.get("recall", 0.72)),
        precision=float(v1_m.get("precision", 0.22)),
        f1_score=float(v1_m.get("f1_score", 0.34)),
        brier_score=float(v1_m.get("brier_score", 0.03)),
        expected_cost=float(v1_m.get("expected_cost", 1500.0)),
        status=ModelStatus.PRODUCTION,
        is_shadow=False,
    )
    v2 = ModelVersion(
        name="xgboost_hybrid",
        version="v1.1.0-candidate",
        pr_auc=float(v2_m.get("pr_auc", 0.28)),
        recall=float(v2_m.get("recall", 0.75)),
        precision=float(v2_m.get("precision", 0.25)),
        f1_score=float(v2_m.get("f1_score", 0.37)),
        brier_score=float(v2_m.get("brier_score", 0.028)),
        expected_cost=float(v2_m.get("expected_cost", 1400.0)),
        status=ModelStatus.CANDIDATE,
        is_shadow=True,
    )
    repo.save(v1)
    repo.save(v2)
    return [v1, v2]


@router.get("", response_model=list[ModelResponseSchema])
def list_models(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Lấy danh sách các phiên bản mô hình trong registry cùng chỉ số hiệu năng (US-05)."""
    repo = PostgresModelRepository(db)
    models = repo.list_all() or _seed_default_models(repo)
    # { loop-1: định dạng thực thể phiên bản mô hình thành response DTO }
    return [
        ModelResponseSchema(
            id=str(m.id),
            name=m.name,
            version=m.version,
            pr_auc=m.pr_auc,
            recall=m.recall,
            precision=m.precision,
            f1_score=m.f1_score,
            brier_score=m.brier_score,
            expected_cost=m.expected_cost,
            status=m.status.value,
            is_shadow=m.is_shadow,
            created_at=m.created_at.isoformat(),
        )
        for m in models
    ]


@router.get("/shadow-comparison")
def get_shadow_comparison(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Đối sánh kết quả chấm điểm trực tiếp giữa Champion (PRODUCTION) và Shadow Model (US-06, BR-08)."""
    champ = db.query(ModelVersionORM).filter_by(status=ModelStatus.PRODUCTION.value).first()
    shadow = (
        db.query(ModelVersionORM)
        .filter(ModelVersionORM.is_shadow.is_(True), ModelVersionORM.status != ModelStatus.PRODUCTION.value)
        .first()
    )

    shadow_query = db.query(ModelPredictionORM).filter(ModelPredictionORM.is_shadow.is_(True))
    if shadow is not None:
        shadow_query = shadow_query.filter(ModelPredictionORM.model_version == shadow.version)
    shadow_preds = shadow_query.order_by(ModelPredictionORM.created_at.desc()).limit(200).all()
    if not shadow_preds:
        return {
            "champion_version": champ.version if champ else "v1.0.0",
            "shadow_version": shadow.version if shadow else None,
            "compared_count": 0,
            "agreement_rate": 100.0,
            "avg_score_diff": 0.0,
            "champion_high_count": 0,
            "shadow_high_count": 0,
        }

    txn_ids = list({p.transaction_id for p in shadow_preds})
    champ_rows = (
        db.query(ModelPredictionORM)
        .filter(ModelPredictionORM.is_shadow.is_(False), ModelPredictionORM.transaction_id.in_(txn_ids))
        .all()
    )
    champ_map = {r.transaction_id: r for r in champ_rows}

    compared = 0
    agreements = 0
    score_diffs: list[int] = []
    champ_high = 0
    shadow_high = 0

    # { loop-1: đối sánh từng cặp dự đoán Champion vs Shadow trên cùng transaction_id }
    for sp in shadow_preds:
        cp = champ_map.get(sp.transaction_id)
        if not cp:
            continue
        compared += 1
        if cp.risk_level == sp.risk_level:
            agreements += 1
        score_diffs.append(abs(cp.risk_score - sp.risk_score))
        if cp.risk_level == "HIGH":
            champ_high += 1
        if sp.risk_level == "HIGH":
            shadow_high += 1

    return {
        "champion_version": champ.version if champ else "v1.0.0",
        "shadow_version": shadow.version if shadow else None,
        "compared_count": compared,
        "agreement_rate": round((agreements / compared) * 100, 1) if compared else 100.0,
        "avg_score_diff": round(sum(score_diffs) / compared, 2) if compared else 0.0,
        "champion_high_count": champ_high,
        "shadow_high_count": shadow_high,
    }


def _switch_production_atomic(
    db: Session,
    version: str,
    *,
    clear_shadow: bool,
    actor_id: str,
    action: str,
    reason: str | None = None,
) -> None:
    """Chuyển PRODUCTION sang version mục tiêu có khóa hàng (FOR UPDATE) và ghi AuditLog BR-10."""
    target = db.query(ModelVersionORM).filter_by(version=version).with_for_update().first()
    if not target:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy phiên bản mô hình {version}")

    prev = db.query(ModelVersionORM).filter_by(status=ModelStatus.PRODUCTION.value).first()
    before_state = {"production_version": prev.version if prev else None, "target_status": target.status}
    try:
        (
            db.query(ModelVersionORM)
            .filter(ModelVersionORM.status == ModelStatus.PRODUCTION.value, ModelVersionORM.version != version)
            .update({"status": ModelStatus.RETIRED.value}, synchronize_session=False)
        )
        target.status = ModelStatus.PRODUCTION.value
        if clear_shadow:
            target.is_shadow = False
        target.promoted_at = datetime.now(timezone.utc)
        db.add(AuditLogORM(
            actor_id=actor_id,
            actor_type="USER",
            action=action,
            resource_type="model_version",
            resource_id=str(target.id),
            before_state=before_state,
            after_state={"production_version": version, "status": target.status, "is_shadow": target.is_shadow, **({"reason": reason.strip()} if reason and reason.strip() else {})},
        ))
        db.commit()
    except Exception:
        db.rollback()
        raise

    set_active_model_version(version)


@router.get("/feedback-summary")
def get_feedback_summary(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Thống kê số lượng nhãn thẩm định của chuyên viên sẵn sàng cho vòng huấn luyện lại."""
    return FeedbackRetrainService(db).get_feedback_summary()


@router.post("/retrain", status_code=201)
def retrain_from_feedback(
    db: Session = Depends(get_db),
    current_user=Depends(roles_required("ML_ENGINEER")),
):
    """Huấn luyện phiên bản mô hình ứng viên mới từ nhãn thẩm định thực tế (Closed-loop Active Learning)."""
    actor_id = str(getattr(current_user, "id", None) or getattr(current_user, "email", "unknown"))
    try:
        return FeedbackRetrainService(db).retrain_candidate(actor_id=actor_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/{version}/promote")
def promote_model(
    version: str,
    payload: ModelSwitchPayload | None = Body(default=None),
    db: Session = Depends(get_db),
    current_user=Depends(roles_required("ML_ENGINEER")),
):
    """Thăng cấp phiên bản mô hình ứng viên sang chạy thực tế PRODUCTION (US-05, BR-10)."""
    actor_id = str(getattr(current_user, "id", None) or getattr(current_user, "email", "unknown"))
    _switch_production_atomic(db, version, clear_shadow=True, actor_id=actor_id, action="PROMOTE_MODEL", reason=payload.reason if payload else None)
    return {"message": f"Mô hình phiên bản {version} đã được kích hoạt chạy chính (PRODUCTION)", "version": version, "status": "PRODUCTION"}


@router.post("/{version}/rollback")
def rollback_model(
    version: str,
    payload: ModelSwitchPayload | None = Body(default=None),
    db: Session = Depends(get_db),
    current_user=Depends(roles_required("ML_ENGINEER")),
):
    """Kích hoạt / khôi phục phiên bản mô hình đã lưu trữ làm Champion (BR-09, BR-10)."""
    actor_id = str(getattr(current_user, "id", None) or getattr(current_user, "email", "unknown"))
    _switch_production_atomic(db, version, clear_shadow=False, actor_id=actor_id, action="ROLLBACK_MODEL", reason=payload.reason if payload else None)
    return {"message": f"Đã kích hoạt lại phiên bản {version}", "version": version, "status": "PRODUCTION"}


@router.post("/{version}/shadow")
def toggle_shadow_mode(
    version: str,
    db: Session = Depends(get_db),
    current_user=Depends(roles_required("ML_ENGINEER")),
):
    """Bật/Tắt chế độ chạy ngầm thử nghiệm Shadow Deployment kèm AuditLog BR-10 (US-06)."""
    target = db.query(ModelVersionORM).filter_by(version=version).first()
    if not target:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy phiên bản mô hình {version}")
    if target.status == ModelStatus.PRODUCTION.value and not target.is_shadow:
        raise HTTPException(status_code=400, detail="Không thể bật chế độ Shadow trên phiên bản đang chạy PRODUCTION")

    actor_id = str(getattr(current_user, "id", None) or getattr(current_user, "email", "unknown"))
    before_shadow = target.is_shadow
    target.is_shadow = not target.is_shadow
    db.add(AuditLogORM(
        actor_id=actor_id,
        actor_type="USER",
        action="TOGGLE_SHADOW_MODE",
        resource_type="model_version",
        resource_id=str(target.id),
        before_state={"version": version, "is_shadow": before_shadow},
        after_state={"version": version, "is_shadow": target.is_shadow},
    ))
    db.commit()
    return {"version": version, "is_shadow": target.is_shadow}
