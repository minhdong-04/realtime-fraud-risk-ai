"use client";

import "@/lib/suppress-hydration";
import React, { useEffect, useState, useCallback } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { fetchFraudCaseById, submitAnalystReview } from "@/lib/api";
import { FraudCase, AnalystDecision } from "@/types/fraud.types";
import { RiskBadge } from "@/components/RiskBadge";
import { ShapChart } from "@/components/ShapChart";
import { EntityNetworkPanel } from "@/components/EntityNetworkPanel";
import { AccountHistoryCard } from "@/components/AccountHistoryCard";
import { formatCaseStatus, formatDateTimeShort, formatVnd } from "@/lib/terminology";
import { useNotification } from "@/components/NotificationProvider";
import { useAuth } from "@/components/AuthProvider";
import { ArrowLeft, AlertTriangle, CheckCircle2, HelpCircle, Send, Lock, Eye, RefreshCw } from "lucide-react";

const DECISION_OPTIONS: Array<{
  value: AnalystDecision;
  label: string;
  icon: React.ComponentType<{ className?: string; strokeWidth?: number }>;
  activeStyle: string;
  iconColor: string;
}> = [
  { value: "CONFIRMED_FRAUD", label: "Xác nhận gian lận", icon: AlertTriangle, activeStyle: "bg-risk-high-soft border-risk-high-border text-text-primary", iconColor: "text-risk-high" },
  { value: "LEGITIMATE", label: "Giao dịch hợp lệ", icon: CheckCircle2, activeStyle: "bg-risk-low-soft border-risk-low-border text-text-primary", iconColor: "text-risk-low" },
  { value: "NEED_MORE_INFO", label: "Chuyển cấp cao hơn", icon: HelpCircle, activeStyle: "bg-accent-soft border-accent-border text-text-primary", iconColor: "text-accent-text" },
];

/**
 * Trang rà soát chi tiết vụ việc: nổi bật phân rã SHAP, đồ thị liên kết thực thể và khung quyết định HITL.
 */
export default function CaseDetailPage() {
  const params = useParams();
  const router = useRouter();
  const caseId = params.caseId as string;
  const { showNotification } = useNotification();
  const { user } = useAuth();

  const [fraudCase, setFraudCase] = useState<FraudCase | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [decision, setDecision] = useState<AnalystDecision>("CONFIRMED_FRAUD");
  const [reason, setReason] = useState("");
  const [loadError, setLoadError] = useState("");
  const [submitError, setSubmitError] = useState("");

  const isAnalyst = user?.role === "ANALYST";

  const loadCase = useCallback(async () => {
    setLoading(true);
    setLoadError("");
    try {
      setFraudCase(await fetchFraudCaseById(caseId));
    } catch (err: unknown) {
      setLoadError(err instanceof Error ? err.message : "Không thể tải thông tin vụ việc rủi ro.");
    } finally {
      setLoading(false);
    }
  }, [caseId]);

  useEffect(() => {
    loadCase();
  }, [loadCase]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!isAnalyst) {
      showNotification("error", "Không đủ quyền thực hiện", "Chỉ chuyên viên rà soát mới có quyền lưu quyết định vụ việc rủi ro.");
      return;
    }
    if (reason.trim().length < 10) {
      setSubmitError("Cần nhập lý do quyết định ít nhất 10 ký tự.");
      return;
    }

    setSubmitting(true);
    setSubmitError("");
    try {
      await submitAnalystReview(caseId, decision, reason.trim());
      showNotification("success", "Đã lưu quyết định rà soát", "Kết quả đã được ghi vào nhật ký kiểm toán.");
      router.push("/analyst");
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Lưu quyết định rà soát thất bại.";
      setSubmitError(msg);
      showNotification("error", "Lỗi thao tác", msg);
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div role="status" className="surface-card rounded-lg p-12 text-center space-y-2.5">
        <RefreshCw className="w-5 h-5 animate-spin text-accent-text mx-auto" strokeWidth={1.75} />
        <p className="text-sm font-medium text-text-secondary">Đang tải thông tin vụ việc rủi ro...</p>
      </div>
    );
  }

  if (!fraudCase) {
    return (
      <div className="surface-card rounded-lg p-8 text-center space-y-4 max-w-lg mx-auto">
        <AlertTriangle className="w-7 h-7 text-risk-high mx-auto" strokeWidth={1.75} />
        <div className="space-y-1">
          <h1 className="text-base font-bold text-text-primary">Không thể mở vụ việc rủi ro</h1>
          <p className="text-sm text-text-muted">{loadError || "Không tìm thấy vụ việc tương ứng."}</p>
        </div>
        <div className="flex flex-wrap items-center justify-center gap-2.5">
          <button type="button" onClick={loadCase} className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md bg-accent hover:bg-accent-hover text-white text-xs font-semibold transition-colors cursor-pointer">
            <RefreshCw className="w-3.5 h-3.5" strokeWidth={1.75} /> Thử lại
          </button>
          <Link href="/analyst" className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md bg-surface hover:bg-hover border border-border-strong text-text-primary text-xs font-semibold transition-colors">
            <ArrowLeft className="w-3.5 h-3.5" strokeWidth={1.75} /> Quay lại hàng đợi
          </Link>
        </div>
      </div>
    );
  }

  const txn = fraudCase.transaction;
  const txnId = fraudCase.transactionId || fraudCase.transaction_id || "TXN-AUTO";
  const rLevel = fraudCase.riskLevel || fraudCase.risk_level || "HIGH";
  const rScore = fraudCase.riskScore ?? fraudCase.risk_score ?? 85;
  const validTime = formatDateTimeShort(fraudCase.createdAt || fraudCase.created_at);
  const amount = Number(txn?.amount ?? 0);
  const currency = txn?.currency || "VND";
  const channel = txn?.channel || "MOBILE";

  return (
    <div className="space-y-5" suppressHydrationWarning>
      {!isAnalyst && (
        <div className="px-4 py-2.5 rounded-md bg-accent-soft border border-accent-border flex flex-wrap items-center justify-between gap-2 text-xs text-text-primary">
          <span className="flex items-center gap-2 font-medium">
            <Eye className="w-4 h-4 text-accent-text shrink-0" strokeWidth={1.75} />
            Chế độ chỉ xem — Vai trò hiện tại: {user?.role || "Chưa đăng nhập"}. Chỉ chuyên viên rà soát mới có quyền phê duyệt.
          </span>
          <span className="font-mono font-semibold text-accent-text">Chỉ xem</span>
        </div>
      )}

      <div className="border-b border-border-default pb-4 space-y-2">
        <Link href="/analyst" className="inline-flex items-center gap-1 text-xs font-semibold text-text-muted hover:text-text-primary transition-colors">
          <ArrowLeft className="w-3.5 h-3.5" strokeWidth={1.75} /> Quay lại hàng đợi rà soát
        </Link>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-xl font-bold text-text-primary tabular-nums">
              Vụ việc cần rà soát · <span className="font-mono">{txnId}</span>
            </h1>
            <RiskBadge level={rLevel} score={rScore} />
          </div>
          <p className="text-xs text-text-muted font-mono tabular-nums" suppressHydrationWarning>
            {validTime} · Kênh {channel}
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <div className="lg:col-span-8 space-y-5">
          <div className="surface-card rounded-lg grid grid-cols-2 sm:grid-cols-4 divide-y sm:divide-y-0 sm:divide-x divide-border-default">
            <div className="px-4 py-3">
              <span className="text-[11px] font-medium text-text-muted block">Số tiền</span>
              <span className="font-mono font-bold text-text-primary tabular-nums text-sm mt-0.5 block" suppressHydrationWarning>{formatVnd(amount, currency)}</span>
            </div>
            <div className="px-4 py-3">
              <span className="text-[11px] font-medium text-text-muted block">Tài khoản nguồn</span>
              <span className="font-mono tabular-nums text-xs text-text-primary font-semibold mt-0.5 block truncate">{txn?.accountId || txn?.account_id || "N/A"}</span>
            </div>
            <div className="px-4 py-3">
              <span className="text-[11px] font-medium text-text-muted block">Merchant</span>
              <span className="font-mono tabular-nums text-xs text-text-primary font-semibold mt-0.5 block truncate">{txn?.merchantId || txn?.merchant_id || "N/A"}</span>
            </div>
            <div className="px-4 py-3">
              <span className="text-[11px] font-medium text-text-muted block">Trạng thái</span>
              <span className="inline-block mt-0.5 px-2 py-0.5 rounded bg-accent-soft text-accent-text border border-accent-border text-[11px] font-semibold">{formatCaseStatus(fraudCase.status)}</span>
            </div>
          </div>

          <ShapChart features={fraudCase.shapValues || fraudCase.shap_values || []} />
          <EntityNetworkPanel caseId={caseId} />
          <AccountHistoryCard history={fraudCase.history || []} />
        </div>

        <aside className="lg:col-span-4 lg:sticky lg:top-20 surface-card p-5 rounded-lg space-y-4">
          <div className="border-b border-border-default pb-3">
            <h2 className="text-sm font-bold text-text-primary">Quyết định rà soát</h2>
            <p className="text-xs text-text-muted mt-0.5">Nguyên tắc BR-01: quyết định cuối cùng do chuyên viên xác nhận</p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-2">
              <span id="decision-group-label" className="text-xs font-semibold text-text-secondary block">Chọn kết quả</span>
              <div role="radiogroup" aria-labelledby="decision-group-label" className="space-y-2">
                {/* { loop-1: danh sách 3 lựa chọn quyết định rà soát } */}
                {DECISION_OPTIONS.map((opt) => {
                  const Icon = opt.icon;
                  const selected = decision === opt.value;
                  return (
                    <button
                      key={opt.value}
                      type="button"
                      role="radio"
                      aria-checked={selected}
                      disabled={!isAnalyst || fraudCase.status === "CLOSED"}
                      onClick={() => setDecision(opt.value)}
                      className={`w-full flex items-center gap-2.5 px-3.5 py-2.5 rounded-md border text-xs font-semibold text-left transition-colors disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed ${
                        selected ? opt.activeStyle : "bg-surface border-border-strong text-text-secondary hover:bg-hover hover:text-text-primary"
                      }`}
                    >
                      <Icon className={`w-4 h-4 shrink-0 ${opt.iconColor}`} strokeWidth={1.75} />
                      <span className="flex-1">{opt.label}</span>
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="space-y-1.5">
              <label htmlFor="audit-reason" className="text-xs font-semibold text-text-secondary block">
                Lý do quyết định (lưu vào nhật ký kiểm toán) <span className="text-risk-high">*</span>
              </label>
              <textarea
                id="audit-reason"
                name="reason"
                rows={4}
                disabled={!isAnalyst || fraudCase.status === "CLOSED"}
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                placeholder="Nêu căn cứ quyết định, ví dụ các yếu tố nổi bật trong biểu đồ SHAP..."
                className="w-full p-3 rounded-md bg-surface border border-border-strong text-text-primary placeholder:text-text-muted text-xs focus:border-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50 transition-colors"
              />
              <span className="text-[11px] text-text-muted block text-right font-mono tabular-nums">
                Cần ít nhất 10 ký tự ({reason.trim().length}/10)
              </span>
            </div>

            {submitError && (
              <div role="alert" className="p-2.5 rounded-md bg-risk-high-soft border border-risk-high-border text-risk-high text-xs font-semibold">
                {submitError}
              </div>
            )}

            <button
              type="submit"
              disabled={submitting || !isAnalyst || fraudCase.status === "CLOSED"}
              className="w-full flex items-center justify-center gap-2 py-2.5 px-4 rounded-md bg-accent hover:bg-accent-hover text-white font-semibold text-xs transition-colors disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed"
            >
              {fraudCase.status === "CLOSED" ? (
                <><Lock className="w-3.5 h-3.5" strokeWidth={1.75} /> Vụ việc đã đóng — chỉ xem</>
              ) : !isAnalyst ? (
                <><Lock className="w-3.5 h-3.5" strokeWidth={1.75} /> Chỉ chuyên viên rà soát mới có quyền phê duyệt</>
              ) : submitting ? (
                "Đang lưu..."
              ) : (
                <><Send className="w-3.5 h-3.5" strokeWidth={1.75} /> Lưu quyết định</>
              )}
            </button>
          </form>
        </aside>
      </div>
    </div>
  );
}
