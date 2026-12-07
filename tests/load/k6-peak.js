/*
 * k6 peak load test for SentinelRisk AI real-time scoring API (POST /internal/v1/score).
 * Run: k6 run -e API_URL=http://localhost:8000 -e INTERNAL_API_KEY=<key> tests/load/k6-peak.js
 */

import http from 'k6/http';
import { check, sleep } from 'k6';

const BASE_URL = __ENV.API_URL || 'http://localhost:8000';
const API_KEY = __ENV.INTERNAL_API_KEY || 'development-internal-key';

export const options = {
  stages: [
    { duration: '20s', target: 20 },
    { duration: '40s', target: 50 },
    { duration: '15s', target: 0 },
  ],
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<250'],
  },
};

export default function () {
  const txnId = `k6-${__VU}-${__ITER}-${Date.now()}`;
  const payload = JSON.stringify({
    transaction_id: txnId,
    account_id: `ACC-K6-${__VU % 50}`,
    merchant_id: `MERCH-K6-${__ITER % 20}`,
    amount: 150000 + (__ITER % 50) * 10000,
    features: {
      txn_count_5m: __ITER % 4,
      txn_count_1h: __ITER % 10,
      txn_count_24h: __ITER % 25,
      amount_sum_1h: 500000,
      unique_merchants_1h: 2,
      time_since_last_txn: 120,
      avg_amount_30d: 300000,
      amount_ratio: 1.1,
      amount_log: 12.2,
      amount_cents: 0.0,
      is_round_amount: 1.0,
      hour_of_day: 14,
      day_of_week: 2,
      new_device_flag: 0,
      new_merchant_flag: 0,
      has_device_info: 1,
    },
  });
  const res = http.post(`${BASE_URL}/internal/v1/score`, payload, {
    headers: { 'Content-Type': 'application/json', 'X-Internal-API-Key': API_KEY },
  });
  check(res, {
    'status is 200': (r) => r.status === 200,
    'has risk_score': (r) => r.json('risk_score') !== undefined,
  });
  sleep(0.05);
}
