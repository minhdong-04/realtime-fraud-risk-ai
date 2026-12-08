/**
 * {
 *   module : api.ts
 *   desc   : Client gọi API tập trung kèm Bearer JWT, WebSocket URL, xử lý 401 và báo lỗi trung thực
 * }
 */

import {
  AnalystDecision,
  BusinessRule,
  CaseEntityGraph,
  DashboardMetrics,
  DriftMetrics,
  FeedbackSummary,
  FraudCase,
  LatencyMetrics,
  ModelVersion,
  PaginatedFraudCases,
  RetrainResult,
  ShadowComparison,
} from "@/types/fraud.types";

export const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

/**
 * Chuyển đổi API_BASE_URL sang WebSocket origin hợp lệ (hỗ trợ cả relative URL như /api/v1).
 */
export function getWebSocketUrl(): string {
  const origin = API_BASE_URL.replace(/\/api\/v1\/?$/, "");
  if (/^https?:\/\//i.test(origin)) {
    return origin.replace(/^http/i, "ws");
  }
  if (typeof window !== "undefined") {
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    return `${proto}//${window.location.host}${origin}`;
  }
  return "ws://localhost:8000";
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
    let msg = errBody || `HTTP ${res.status}`;
    try {
      const parsed = JSON.parse(errBody);
      if (typeof parsed?.detail === "string") msg = parsed.detail;
      else if (typeof parsed?.error === "string") msg = parsed.error;
    } catch {
      // Giữ nguyên văn bản lỗi gốc nếu không phải JSON
    }
    throw new Error(msg);
  }
  return res;
}

/** Tải báo cáo CSV tổng hợp thông qua apiFetch (tự đính JWT và xử lý 401/403). */
export async function exportAnalyticsCsvBlob(): Promise<Blob> {
  const res = await apiFetch(`${API_BASE_URL}/analytics/export`, { method: "POST" });
  return await res.blob();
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

/** Kích hoạt phiên bản ứng viên lên chạy chính (PRODUCTION) kèm lý do kiểm toán tùy chọn. */
export async function promoteModelVersion(version: string, reason?: string): Promise<void> {
  await apiFetch(`${API_BASE_URL}/models/${version}/promote`, {
    method: "POST",
    body: reason ? JSON.stringify({ reason }) : undefined,
  });
}

/** Kích hoạt lại phiên bản mô hình đã lưu trữ làm Champion kèm lý do kiểm toán tùy chọn. */
export async function rollbackModelVersion(version: string, reason?: string): Promise<void> {
  await apiFetch(`${API_BASE_URL}/models/${version}/rollback`, {
    method: "POST",
    body: reason ? JSON.stringify({ reason }) : undefined,
  });
}

export async function toggleShadowMode(version: string): Promise<void> {
  await apiFetch(`${API_BASE_URL}/models/${version}/shadow`, { method: "POST" });
}

/** Lấy danh sách quy tắc rủi ro cấu hình động. */
export async function fetchBusinessRules(): Promise<BusinessRule[]> {
  const res = await apiFetch(`${API_BASE_URL}/rules`);
  return await res.json();
}

/** Tạo mới một quy tắc rủi ro động. */
export async function createBusinessRule(payload: {
  name: string;
  field: string;
  operator: string;
  threshold: number;
  action: "FORCE_HIGH" | "ADD_SCORE";
  score_delta: number;
  enabled: boolean;
}): Promise<BusinessRule> {
  const res = await apiFetch(`${API_BASE_URL}/rules`, { method: "POST", body: JSON.stringify(payload) });
  return await res.json();
}

/** Cập nhật trạng thái bật/tắt hoặc ngưỡng của một quy tắc rủi ro động. */
export async function updateBusinessRule(
  ruleId: string,
  payload: { enabled?: boolean; threshold?: number; score_delta?: number }
): Promise<BusinessRule> {
  const res = await apiFetch(`${API_BASE_URL}/rules/${ruleId}`, { method: "PATCH", body: JSON.stringify(payload) });
  return await res.json();
}

/** Xóa một quy tắc rủi ro động khỏi hệ thống. */
export async function deleteBusinessRule(ruleId: string): Promise<void> {
  await apiFetch(`${API_BASE_URL}/rules/${ruleId}`, { method: "DELETE" });
}

/** Lấy thống kê nhãn thẩm định sẵn sàng cho vòng huấn luyện lại mô hình. */
export async function fetchFeedbackSummary(): Promise<FeedbackSummary> {
  const res = await apiFetch(`${API_BASE_URL}/models/feedback-summary`);
  return await res.json();
}

/** Kích hoạt vòng huấn luyện lại XGBoost Candidate từ nhãn phản hồi của thẩm định viên. */
export async function retrainModelFromFeedback(): Promise<RetrainResult> {
  const res = await apiFetch(`${API_BASE_URL}/models/retrain`, { method: "POST" });
  return await res.json();
}

/** Lấy đồ thị mạng lưới thực thể (tài khoản, thiết bị, merchant, peer accounts) của một Fraud Case. */
export async function fetchFraudCaseEntityGraph(caseId: string): Promise<CaseEntityGraph> {
  const res = await apiFetch(`${API_BASE_URL}/fraud-cases/${caseId}/entity-graph`);
  return await res.json();
}

/** Xuất báo cáo CSV tổng hợp qua apiFetch (tự xử lý 401 và lỗi JSON). */
export async function exportAnalyticsCsv(days: number = 30): Promise<Blob> {
  const res = await apiFetch(`${API_BASE_URL}/analytics/export?days=${days}`, { method: "POST" });
  return await res.blob();
}
