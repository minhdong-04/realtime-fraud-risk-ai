"""Kiểm thử worker FeatureConsumer và ScoringConsumer với dữ liệu thấp và rủi ro cao."""

from backend.apps.worker.feature_consumer import FeatureConsumer
from backend.apps.worker.scoring_consumer import ScoringConsumer


def test_feature_and_scoring_consumers_pipeline() -> None:
    """FeatureConsumer tính đủ 20 đặc trưng và ScoringConsumer phân biệt giao dịch rủi ro cao vs thấp."""
    features = FeatureConsumer().process_event({"amount": 250_000.0})
    assert len(features) == 20

    scorer = ScoringConsumer()
    low_res = scorer.process_event({**features, "amount": 100_000.0, "new_device_flag": 0.0, "amount_ratio": 0.8})
    high_res = scorer.process_event({
        **features,
        "txn_count_5m": 8.0,
        "txn_count_1h": 18.0,
        "amount_sum_1h": 90_000_000.0,
        "amount_ratio": 15.0,
        "new_device_flag": 1.0,
        "new_merchant_flag": 1.0,
        "amount": 25_000_000.0,
    })

    assert 0 <= low_res["score"] <= 100
    assert high_res["score"] > low_res["score"]
    assert high_res["risk_level"] == "HIGH"


def test_streaming_outbox_to_consumer_to_case_e2e() -> None:
    """E2E in-process luồng streaming: Outbox PENDING -> OutboxPublisher -> FeatureConsumer -> ScoringConsumer -> FraudCase."""
    from uuid import uuid4
    from sqlalchemy import create_engine, event
    from sqlalchemy.orm import sessionmaker
    from backend.apps.worker.outbox_publisher import OutboxPublisher
    from backend.infrastructure.db.models.orm_models import Base, FraudCaseORM, OutboxEventORM, TransactionORM
    from backend.infrastructure.db.repositories.postgres_outbox_repository import PostgresOutboxRepository
    from backend.infrastructure.messaging.event_bus import event_bus

    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    event.listen(engine, "connect", lambda conn, _: conn.execute("PRAGMA foreign_keys=ON"))
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(bind=engine)()
    topic = f"transaction.created.test.{uuid4().hex[:8]}"
    captured_cases: list[str] = []

    def _on_created(payload: dict) -> None:
        features = FeatureConsumer().process_event(payload)
        scored = ScoringConsumer().process_event({**features, "amount": payload["amount"], "new_device_flag": 1.0})
        if scored["risk_level"] == "HIGH":
            case_id = f"CASE-STREAM-{uuid4().hex[:6]}"
            db.add(FraudCaseORM(id=case_id, transaction_id=payload["transaction_id"], risk_score=scored["score"], risk_level="HIGH", status="OPEN"))
            db.commit()
            captured_cases.append(case_id)

    event_bus.subscribe(topic, _on_created)
    try:
        txn_id = f"TXN-STREAM-{uuid4().hex[:8]}"
        db.add(TransactionORM(id=txn_id, transaction_id=txn_id, account_id="ACC-STREAM", merchant_id="m-99", device_id="new-dev-99", amount=25_000_000.0))
        db.flush()
        PostgresOutboxRepository(db).enqueue(
            event_type=topic,
            aggregate_id=txn_id,
            payload={"transaction_id": txn_id, "amount": 25_000_000.0, "device_id": "new-dev-99", "merchant_id": "m-99"},
        )
        db.commit()

        published = OutboxPublisher(db).publish_pending_events()
        assert published == 1
        outbox_row = db.query(OutboxEventORM).filter_by(aggregate_id=txn_id).one()
        assert outbox_row.status == "PUBLISHED"
        assert len(captured_cases) == 1
        saved_case = db.query(FraudCaseORM).filter_by(id=captured_cases[0]).one()
        assert saved_case.risk_level == "HIGH" and saved_case.status == "OPEN"
    finally:
        event_bus._subscribers.pop(topic, None)
        db.close()
        engine.dispose()
