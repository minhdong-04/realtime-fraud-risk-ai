"""
{
    module : rule_engine_service.py
    desc   : Đánh giá và quản trị bộ quy tắc rủi ro động không dùng eval(), có lưu nhật ký kiểm toán BR-10.
}
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timezone
import math
from typing import Callable
from sqlalchemy.orm import Session

from backend.domain.value_objects.risk_score import RiskLevel, RiskScore
from backend.infrastructure.db.models.orm_models import AuditLogORM, BusinessRuleORM

ALLOWED_FIELDS = {
    "amount",
    "txn_count_5m",
    "txn_count_1h",
    "txn_count_24h",
    "amount_sum_1h",
    "amount_ratio",
    "new_device_flag",
    "new_merchant_flag",
}
ALLOWED_ACTIONS = {"FORCE_HIGH", "ADD_SCORE"}
OPERATORS: dict[str, Callable[[float, float], bool]] = {
    ">": lambda a, b: a > b,
    ">=": lambda a, b: a >= b,
    "<": lambda a, b: a < b,
    "<=": lambda a, b: a <= b,
    "==": lambda a, b: abs(a - b) < 1e-9,
}
DEFAULT_RULES = [
    {
        "name": "Giao dịch giá trị lớn bất thường",
        "field": "amount",
        "operator": ">",
        "threshold": 50_000_000.0,
        "action": "FORCE_HIGH",
        "score_delta": 0,
        "enabled": True,
    },
    {
        "name": "Tần suất giao dịch dồn dập trong 5 phút",
        "field": "txn_count_5m",
        "operator": ">=",
        "threshold": 5.0,
        "action": "ADD_SCORE",
        "score_delta": 25,
        "enabled": True,
    },
]


def _score_to_level(score: int) -> RiskLevel:
    if score >= 70:
        return RiskLevel.HIGH
    if score >= 30:
        return RiskLevel.MEDIUM
    return RiskLevel.LOW


class RuleEngineService:
    """Service quản lý CRUD quy tắc rủi ro động và áp dụng vào kết quả chấm điểm thời gian thực."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def list_rules(self, seed_if_empty: bool = True) -> list[BusinessRuleORM]:
        """Lấy toàn bộ quy tắc; khởi tạo 2 quy tắc mặc định khi bảng chưa có dữ liệu."""
        rules = self._db.query(BusinessRuleORM).order_by(BusinessRuleORM.created_at.asc()).all()
        if not rules and seed_if_empty:
            for item in DEFAULT_RULES:
                self._db.add(BusinessRuleORM(**item, updated_by="system"))
            self._db.commit()
            rules = self._db.query(BusinessRuleORM).order_by(BusinessRuleORM.created_at.asc()).all()
        return rules

    def evaluate_active_rules(
        self,
        risk_score: RiskScore,
        amount: float,
        features: Mapping[str, float],
    ) -> tuple[RiskScore, list[str]]:
        """Áp dụng các quy tắc đang bật theo thứ tự xác định (ADD_SCORE trước, FORCE_HIGH sau)."""
        active = (
            self._db.query(BusinessRuleORM)
            .filter(BusinessRuleORM.enabled.is_(True))
            .order_by(BusinessRuleORM.created_at.asc(), BusinessRuleORM.id.asc())
            .all()
        )
        if not active:
            return risk_score, []

        context = {**features, "amount": float(amount)}
        delta_total = 0
        rule_forced_high = False
        triggered: list[str] = []

        for rule in active:
            op = OPERATORS.get(rule.operator)
            if op is None or rule.field not in context:
                continue
            val, th = float(context[rule.field]), float(rule.threshold)
            if not (math.isfinite(val) and math.isfinite(th)):
                continue
            if op(val, th):
                triggered.append(rule.name)
                if rule.action == "FORCE_HIGH":
                    rule_forced_high = True
                elif rule.action == "ADD_SCORE":
                    delta_total += max(-50, min(50, int(rule.score_delta)))

        score_val = max(0, min(100, risk_score.value + delta_total))
        if rule_forced_high:
            score_val = max(score_val, 80)
            return RiskScore(value=score_val, level=RiskLevel.HIGH), triggered
        # Bảo toàn BR-03 khi mức đầu vào là HIGH do override (điểm < 70) và không có delta hạ điểm
        if risk_score.level == RiskLevel.HIGH and risk_score.value < 70 and delta_total >= 0:
            return RiskScore(value=score_val, level=RiskLevel.HIGH), triggered
        return RiskScore(value=score_val, level=_score_to_level(score_val)), triggered

    def create_rule(
        self,
        *,
        name: str,
        field: str,
        operator: str,
        threshold: float,
        action: str,
        score_delta: int,
        enabled: bool,
        actor_id: str,
    ) -> BusinessRuleORM:
        """Validate allowlist, lưu quy tắc mới và ghi nhật ký kiểm toán bất biến."""
        clean_name = name.strip()
        if len(clean_name) < 3:
            raise ValueError("Tên quy tắc phải có ít nhất 3 ký tự hợp lệ")
        if not math.isfinite(float(threshold)):
            raise ValueError("Ngưỡng threshold phải là số hữu hạn")
        self._validate(field, operator, action, score_delta)
        rule = BusinessRuleORM(
            name=clean_name,
            field=field,
            operator=operator,
            threshold=float(threshold),
            action=action,
            score_delta=int(score_delta) if action == "ADD_SCORE" else 0,
            enabled=enabled,
            updated_by=actor_id,
        )
        self._db.add(rule)
        self._db.flush()
        self._db.add(AuditLogORM(
            actor_id=actor_id, actor_type="USER", action="CREATE_RULE",
            resource_type="business_rule", resource_id=rule.id,
            before_state=None,
            after_state={"name": rule.name, "field": rule.field, "operator": rule.operator, "threshold": rule.threshold, "action": rule.action, "enabled": rule.enabled},
        ))
        self._db.commit()
        self._db.refresh(rule)
        return rule

    def update_rule(
        self,
        rule_id: str,
        *,
        enabled: bool | None = None,
        threshold: float | None = None,
        score_delta: int | None = None,
        actor_id: str,
    ) -> BusinessRuleORM | None:
        """Cập nhật trạng thái bật/tắt hoặc ngưỡng của quy tắc cùng audit log nguyên tử."""
        rule = self._db.query(BusinessRuleORM).filter_by(id=rule_id).first()
        if not rule:
            return None
        before = {"enabled": rule.enabled, "threshold": rule.threshold, "score_delta": rule.score_delta}
        if enabled is not None:
            rule.enabled = enabled
        if threshold is not None:
            if not math.isfinite(float(threshold)):
                raise ValueError("Ngưỡng threshold phải là số hữu hạn")
            rule.threshold = float(threshold)
        if score_delta is not None:
            if not (-50 <= score_delta <= 50):
                raise ValueError("score_delta phải nằm trong [-50, 50]")
            rule.score_delta = int(score_delta)
        rule.updated_by = actor_id
        rule.updated_at = datetime.now(timezone.utc)
        self._db.add(AuditLogORM(
            actor_id=actor_id, actor_type="USER", action="UPDATE_RULE",
            resource_type="business_rule", resource_id=rule.id,
            before_state=before,
            after_state={"enabled": rule.enabled, "threshold": rule.threshold, "score_delta": rule.score_delta},
        ))
        self._db.commit()
        self._db.refresh(rule)
        return rule

    def delete_rule(self, rule_id: str, actor_id: str) -> bool:
        """Xóa quy tắc và lưu audit log."""
        rule = self._db.query(BusinessRuleORM).filter_by(id=rule_id).first()
        if not rule:
            return False
        before = {"name": rule.name, "field": rule.field, "operator": rule.operator, "threshold": rule.threshold}
        self._db.delete(rule)
        self._db.add(AuditLogORM(
            actor_id=actor_id, actor_type="USER", action="DELETE_RULE",
            resource_type="business_rule", resource_id=rule_id,
            before_state=before, after_state=None,
        ))
        self._db.commit()
        return True

    @staticmethod
    def _validate(field: str, operator: str, action: str, score_delta: int) -> None:
        if field not in ALLOWED_FIELDS:
            raise ValueError(f"Trường không hợp lệ: {field}")
        if operator not in OPERATORS:
            raise ValueError(f"Toán tử không hợp lệ: {operator}")
        if action not in ALLOWED_ACTIONS:
            raise ValueError(f"Hành động không hợp lệ: {action}")
        if not (-50 <= score_delta <= 50):
            raise ValueError("score_delta phải nằm trong [-50, 50]")
