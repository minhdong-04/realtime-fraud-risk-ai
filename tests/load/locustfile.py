"""Locust load test for SentinelRisk AI real-time scoring API (unique transactions + 16 features)."""

import os
from uuid import uuid4
from locust import HttpUser, between, task


class FraudScoringUser(HttpUser):
    wait_time = between(0.05, 0.25)

    def on_start(self) -> None:
        self._api_key = os.environ.get("INTERNAL_API_KEY", "development-internal-key")
        self._account_id = f"ACC-LOCUST-{uuid4().hex[:8]}"
        self._iter = 0

    @task
    def submit_score_request(self) -> None:
        self._iter += 1
        payload = {
            "transaction_id": f"LOCUST-{uuid4().hex[:16]}",
            "account_id": self._account_id,
            "merchant_id": f"MERCH-{self._iter % 20}",
            "amount": 150000.0 + (self._iter % 40) * 5000.0,
            "features": {
                "txn_count_5m": float(self._iter % 5),
                "txn_count_1h": float(self._iter % 12),
                "txn_count_24h": float(self._iter % 30),
                "amount_sum_1h": 600000.0,
                "unique_merchants_1h": 2.0,
                "time_since_last_txn": 90.0,
                "avg_amount_30d": 250000.0,
                "amount_ratio": 1.2,
                "amount_log": 12.1,
                "amount_cents": 0.0,
                "is_round_amount": 1.0,
                "hour_of_day": 14.0,
                "day_of_week": 2.0,
                "new_device_flag": 0.0,
                "new_merchant_flag": 0.0,
                "has_device_info": 1.0,
            },
        }
        with self.client.post(
            "/internal/v1/score",
            json=payload,
            headers={"X-Internal-API-Key": self._api_key},
            catch_response=True,
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"HTTP {resp.status_code}: {resp.text[:120]}")
