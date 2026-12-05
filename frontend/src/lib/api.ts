/**
 * {
 *   module : api.ts
 *   desc   : Client gọi API tập trung kèm Bearer JWT, WebSocket URL, xử lý 401 và báo lỗi trung thực
 * }
 */

import {
  AnalystDecision,
  DashboardMetrics,
  DriftMetrics,
  FraudCase,
  LatencyMetrics,
  ModelVersion,
  PaginatedFraudCases,
  ShadowComparison,
} from "@/types/fraud.types";

export const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export function getWebSocketUrl(): string {
  const origin = API_BASE_URL.replace(/\/api\/v1\/?$/, "");
  return origin.replace(/^http/i, "ws");
}

export function getAuthHeaders(): Record<string, string> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (typeof window !== "undefined") {
    const token = localStorage.getItem("sentinel_token");
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }
  }
  return headers;
}

async function apiFetch(url: string, init: RequestInit = {}): Promise<Response> {
  const res = await fetch(url, {
    ...init,
    headers: { ...getAuthHeaders(), ...(init.headers as Record<string, string> | undefined) },
    cache: "no-store",
  });

  if (res.status === 401 && typeof window !== "undefined") {
    localStorage.removeItem("sentinel_token");
    localStorage.removeItem("sentinel_user");
    if (window.location.pathname !== "/login") {
      window.location.href = "/login";
    }
    throw new Error("Phiên đăng nhập hết hạn hoặc không hợp lệ (HTTP 401)");
  }

  if (!res.ok) {
    const errBody = await res.text();
    throw new Error(errBody || `HTTP ${res.status}`);
  }
  return res;
}

export async function fetchFraudCases(
  level?: string,
  status?: string,
  cursor?: string | null,
  limit: number = 20
): Promise<PaginatedFraudCases> {
  const params = new URLSearchParams();
  if (level && level !== "ALL") params.append("level", level);
  if (status && status !== "ALL") params.append("status", status);
  if (cursor) params.append("cursor", cursor);
  params.append("limit", limit.toString());

  const res = await apiFetch(`${API_BASE_URL}/fraud-cases?${params.toString()}`);
  const data = await res.json();
  if (Array.isArray(data)) {
    return { items: data, next_cursor: null, has_more: false, total_count: data.length };
  }
  return data as PaginatedFraudCases;
}

export async function fetchFraudCaseById(id: string): Promise<FraudCase> {
  const res = await apiFetch(`${API_BASE_URL}/fraud-cases/${id}`);
  return await res.json();
}

export async function submitAnalystReview(
  caseId: string,
  decision: AnalystDecision,
  reason: string
): Promise<void> {
  await apiFetch(`${API_BASE_URL}/fraud-cases/${caseId}/review`, {
    method: "POST",
    body: JSON.stringify({ decision, reason }),
  });
}

export async function simulatePaySimTransactions(count: number = 5, fraudOnly: boolean = false): Promise<any> {
  const res = await apiFetch(`${API_BASE_URL}/transactions/simulate-paysim?count=${count}&fraud_only=${fraudOnly}`, {
    method: "POST",
  });
  return await res.json();
}

export async function fetchDashboardMetrics(): Promise<DashboardMetrics> {
  const res = await apiFetch(`${API_BASE_URL}/analytics/fraud`);
  return await res.json();
}

export async function fetchDriftMetrics(): Promise<DriftMetrics> {
  const res = await apiFetch(`${API_BASE_URL}/analytics/drift`);
  return await res.json();
}

export async function fetchLatencyMetrics(): Promise<LatencyMetrics> {
  const res = await apiFetch(`${API_BASE_URL}/analytics/latency`);
  return await res.json();
}

export async function fetchModelVersions(): Promise<ModelVersion[]> {
  const res = await apiFetch(`${API_BASE_URL}/models`);
  return await res.json();
}

export async function fetchShadowComparison(): Promise<ShadowComparison> {
  const res = await apiFetch(`${API_BASE_URL}/models/shadow-comparison`);
  return await res.json();
}

export async function promoteModelVersion(version: string): Promise<void> {
  await apiFetch(`${API_BASE_URL}/models/${version}/promote`, { method: "POST" });
}

export async function rollbackModelVersion(version: string): Promise<void> {
  await apiFetch(`${API_BASE_URL}/models/${version}/rollback`, { method: "POST" });
}

export async function toggleShadowMode(version: string): Promise<void> {
  await apiFetch(`${API_BASE_URL}/models/${version}/shadow`, { method: "POST" });
}
