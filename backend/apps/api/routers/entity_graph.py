"""
{
    module : entity_graph.py
    desc   : Router API đồ thị thực thể (Entity-Link / Fraud-Ring) cho từng Fraud Case (v3.0).
}
"""

from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from backend.apps.api.dependencies import get_current_user
from backend.infrastructure.db.models.orm_models import FraudCaseORM, TransactionORM
from backend.infrastructure.db.session import get_db

router = APIRouter(prefix="/api/v1/fraud-cases", tags=["Fraud Cases"])


def _utc(dt: datetime | None) -> datetime:
    if dt is None:
        return datetime.now(timezone.utc)
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _short(val: str) -> str:
    return f"{val[:8]}…{val[-4:]}" if len(val) > 14 else val


@router.get("/{case_id}/entity-graph")
def get_case_entity_graph(
    case_id: str,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
) -> dict[str, Any]:
    """Trả về đồ thị liên kết thực thể (Account - Device - Merchant - Peer Accounts) cho 1 Fraud Case."""
    case_orm = db.query(FraudCaseORM).filter_by(id=case_id).first()
    if not case_orm:
        raise HTTPException(status_code=404, detail="Không tìm thấy ca gian lận rủi ro")

    txn = db.query(TransactionORM).filter(
        or_(TransactionORM.id == case_orm.transaction_id, TransactionORM.transaction_id == case_orm.transaction_id)
    ).first()
    if not txn:
        return {
            "case_id": case_id,
            "focal_account_id": None,
            "device_id": None,
            "merchant_id": None,
            "nodes": [],
            "edges": [],
            "summary": {
                "shared_device_accounts_24h": 0,
                "device_txn_count_1h": 0,
                "merchant_unique_accounts_1h": 0,
                "connected_peer_accounts": 0,
                "ring_risk_flag": False,
            },
        }

    ref_ts = _utc(txn.created_at)
    cut_24h, cut_1h = ref_ts - timedelta(hours=24), ref_ts - timedelta(hours=1)
    focal_acc, dev_id, merch_id = txn.account_id, (txn.device_id or "").strip(), (txn.merchant_id or "").strip()

    dev_rows = (
        db.query(TransactionORM)
        .filter(TransactionORM.device_id == dev_id, TransactionORM.id != txn.id)
        .order_by(TransactionORM.created_at.desc())
        .limit(120)
        .all()
        if dev_id
        else []
    )
    merch_rows = (
        db.query(TransactionORM)
        .filter(TransactionORM.merchant_id == merch_id, TransactionORM.id != txn.id)
        .order_by(TransactionORM.created_at.desc())
        .limit(120)
        .all()
        if merch_id
        else []
    )

    dev_prior_24h = [r for r in dev_rows if cut_24h <= _utc(r.created_at) < ref_ts]
    dev_prior_1h = [r for r in dev_prior_24h if _utc(r.created_at) >= cut_1h]
    merch_prior_1h = [r for r in merch_rows if cut_1h <= _utc(r.created_at) < ref_ts]

    shared_dev_accs_24h = {r.account_id for r in dev_prior_24h if r.account_id != focal_acc}
    merch_uniq_accs_1h = {r.account_id for r in merch_prior_1h}

    peer_stats: dict[str, dict[str, Any]] = {}
    # { loop-1: gom các tài khoản liên kết qua cùng thiết bị hoặc merchant }
    for rel, rows in (("SHARED_DEVICE", dev_rows[:40]), ("SHARED_MERCHANT", merch_rows[:40])):
        for r in rows:
            if r.account_id == focal_acc:
                continue
            entry = peer_stats.setdefault(
                r.account_id,
                {"account_id": r.account_id, "txn_count": 0, "total_amount": 0.0, "relations": set(), "txn_pks": set()},
            )
            entry["txn_count"] += 1
            entry["total_amount"] += float(r.amount or 0.0)
            entry["relations"].add(rel)
            entry["txn_pks"].add(r.id)

    all_peer_txn_pks = [pk for item in peer_stats.values() for pk in item["txn_pks"]]
    flagged_txn_pks = (
        {c.transaction_id for c in db.query(FraudCaseORM.transaction_id).filter(FraudCaseORM.transaction_id.in_(all_peer_txn_pks)).all()}
        if all_peer_txn_pks
        else set()
    )

    top_peers = sorted(peer_stats.values(), key=lambda x: ("SHARED_DEVICE" in x["relations"], x["txn_count"]), reverse=True)[:8]
    nodes: list[dict[str, Any]] = [
        {"id": f"account:{focal_acc}", "type": "ACCOUNT", "label": _short(focal_acc), "full_id": focal_acc, "is_focal": True, "risk_flag": True},
    ]
    edges: list[dict[str, Any]] = []

    if dev_id:
        nodes.append({"id": f"device:{dev_id}", "type": "DEVICE", "label": _short(dev_id), "full_id": dev_id, "is_focal": False, "risk_flag": len(shared_dev_accs_24h) > 0})
        edges.append({"source": f"account:{focal_acc}", "target": f"device:{dev_id}", "relation": "USED_DEVICE", "count": 1})
    if merch_id:
        nodes.append({"id": f"merchant:{merch_id}", "type": "MERCHANT", "label": _short(merch_id), "full_id": merch_id, "is_focal": False, "risk_flag": len(merch_uniq_accs_1h) >= 5})
        edges.append({"source": f"account:{focal_acc}", "target": f"merchant:{merch_id}", "relation": "TRANSACTED_AT", "count": 1})

    any_peer_high_risk = False
    for peer in top_peers:
        has_case = bool(peer["txn_pks"] & flagged_txn_pks)
        any_peer_high_risk = any_peer_high_risk or has_case
        pid = f"account:{peer['account_id']}"
        nodes.append({
            "id": pid,
            "type": "PEER_ACCOUNT",
            "label": _short(peer["account_id"]),
            "full_id": peer["account_id"],
            "is_focal": False,
            "risk_flag": has_case or ("SHARED_DEVICE" in peer["relations"]),
            "txn_count": peer["txn_count"],
            "total_amount": round(peer["total_amount"], 2),
        })
        if dev_id and "SHARED_DEVICE" in peer["relations"]:
            edges.append({"source": pid, "target": f"device:{dev_id}", "relation": "SHARED_DEVICE", "count": peer["txn_count"]})
        if merch_id and "SHARED_MERCHANT" in peer["relations"]:
            edges.append({"source": pid, "target": f"merchant:{merch_id}", "relation": "SHARED_MERCHANT", "count": peer["txn_count"]})

    return {
        "case_id": case_id,
        "focal_account_id": focal_acc,
        "device_id": dev_id or None,
        "merchant_id": merch_id or None,
        "nodes": nodes,
        "edges": edges,
        "summary": {
            "shared_device_accounts_24h": len(shared_dev_accs_24h),
            "device_txn_count_1h": len(dev_prior_1h),
            "merchant_unique_accounts_1h": len(merch_uniq_accs_1h),
            "connected_peer_accounts": len(peer_stats),
            "ring_risk_flag": bool(shared_dev_accs_24h or any_peer_high_risk),
        },
    }
