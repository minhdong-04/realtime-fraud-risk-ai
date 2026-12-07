"""
{
    module : rules.py
    desc   : Router API quản trị quy tắc rủi ro động không dùng eval(), phân quyền RBAC và lưu AuditLog BR-10.
}
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.apps.api.dependencies import get_current_user, roles_required
from backend.infrastructure.db.models.orm_models import BusinessRuleORM
from backend.infrastructure.db.session import get_db
from backend.services.rule_engine_service import RuleEngineService

router = APIRouter(prefix="/api/v1/rules", tags=["Rules"])


class RuleCreateSchema(BaseModel):
    name: str = Field(..., min_length=3, max_length=150)
    field: str
    operator: str
    threshold: float = Field(..., allow_inf_nan=False)
    action: str = "FORCE_HIGH"
    score_delta: int = Field(default=0, ge=-50, le=50)
    enabled: bool = True


class RuleUpdateSchema(BaseModel):
    enabled: bool | None = None
    threshold: float | None = Field(default=None, allow_inf_nan=False)
    score_delta: int | None = Field(default=None, ge=-50, le=50)


def _serialize(rule: BusinessRuleORM) -> dict:
    return {
        "id": rule.id,
        "name": rule.name,
        "field": rule.field,
        "operator": rule.operator,
        "threshold": rule.threshold,
        "action": rule.action,
        "score_delta": rule.score_delta,
        "enabled": rule.enabled,
        "updated_by": rule.updated_by,
        "created_at": rule.created_at.isoformat(),
        "updated_at": rule.updated_at.isoformat(),
    }


def _actor_id(current_user: object) -> str:
    return str(getattr(current_user, "id", None) or getattr(current_user, "email", "unknown"))


@router.get("")
def list_rules(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """Trả về danh sách quy tắc rủi ro động đang cấu hình."""
    return [_serialize(r) for r in RuleEngineService(db).list_rules(seed_if_empty=True)]


@router.post("", status_code=201)
def create_rule(
    payload: RuleCreateSchema,
    db: Session = Depends(get_db),
    current_user=Depends(roles_required("MANAGER", "ML_ENGINEER")),
):
    """Tạo quy tắc rủi ro động mới (chỉ MANAGER/ML_ENGINEER) kèm AuditLog BR-10."""
    try:
        rule = RuleEngineService(db).create_rule(
            name=payload.name,
            field=payload.field,
            operator=payload.operator,
            threshold=payload.threshold,
            action=payload.action,
            score_delta=payload.score_delta,
            enabled=payload.enabled,
            actor_id=_actor_id(current_user),
        )
        return _serialize(rule)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.patch("/{rule_id}")
def update_rule(
    rule_id: str,
    payload: RuleUpdateSchema,
    db: Session = Depends(get_db),
    current_user=Depends(roles_required("MANAGER", "ML_ENGINEER")),
):
    """Bật/tắt hoặc điều chỉnh ngưỡng quy tắc rủi ro động kèm AuditLog."""
    try:
        rule = RuleEngineService(db).update_rule(
            rule_id,
            enabled=payload.enabled,
            threshold=payload.threshold,
            score_delta=payload.score_delta,
            actor_id=_actor_id(current_user),
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not rule:
        raise HTTPException(status_code=404, detail="Không tìm thấy quy tắc rủi ro")
    return _serialize(rule)


@router.delete("/{rule_id}")
def delete_rule(
    rule_id: str,
    db: Session = Depends(get_db),
    current_user=Depends(roles_required("MANAGER", "ML_ENGINEER")),
):
    """Xóa một quy tắc rủi ro động và lưu AuditLog."""
    deleted = RuleEngineService(db).delete_rule(rule_id, actor_id=_actor_id(current_user))
    if not deleted:
        raise HTTPException(status_code=404, detail="Không tìm thấy quy tắc rủi ro")
    return {"deleted": True, "id": rule_id}
