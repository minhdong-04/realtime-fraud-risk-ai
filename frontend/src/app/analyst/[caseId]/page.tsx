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
import { TermTooltip } from "@/components/TermTooltip";
import { formatCaseStatus, TERM_TOOLTIPS } from "@/lib/terminology";
import { useNotification } from "@/components/NotificationProvider";
import { useAuth } from "@/components/AuthProvider";
import {
  ArrowLeft, ShieldCheck, AlertTriangle, CheckCircle2, HelpCircle, Send, User, Lock, Eye, RefreshCw,
} from "lucide-react";

const DECISION_OPTIONS: Array<{ value: AnalystDecision; label: string; icon: React.ComponentType<{ className?: string; strokeWidth?: number }>; activeStyle: string; iconColor: string }> = [
  { value: "CONFIRMED_FRAUD", label: "Xác nhận gian lận", icon: AlertTriangle, activeStyle: "bg-[#BE123C]/20 border-[#F28B9C] text-[#F1F5F9]", iconColor: "text-[#F28B9C]" },
  { value: "LEGITIMATE", label: "Giao dịch hợp lệ", icon: CheckCircle2, activeStyle: "bg-[#047857]/20 border-[#4ADE9E] text-[#F1F5F9]", iconColor: "text-[#4ADE9E]" },
  { value: "NEED_MORE_INFO", label: "Cần thêm thông tin (chuyển cấp)", icon: HelpCircle, activeStyle: "bg-[#F3C669]/15 border-[#F3C669] text-[#F1F5F9]", iconColor: "text-[#F3C669]" },
];

/**
 * {
 *   func   : CaseDetailPage
 *   desc   : Trang chi tiet ca gian lan, giai thich SHAP, lich su giao dich va phe duyet HITL
 *   input  : None
 *   output : JSX.Element
 *   loop   : 1 loop — danh sach 3 lua chon quyet dinh tham dinh
 * }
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
      showNotification("error", "Không đủ quyền thực hiện", "Chỉ chuyên viên thẩm định mới có quyền phê duyệt vụ việc rủi ro.");
      return;
    }
    if (reason.trim().length < 10) {
      setSubmitError("Vui lòng nhập lý do quyết định tối thiểu 10 ký tự.");
      return;
    }

    setSubmitting(true);
    setSubmitError("");
    try {
      await submitAnalystReview(caseId, decision, reason.trim());
      showNotification("success", "Đã lưu quyết định thẩm định", "Kết quả đã được ghi vào nhật ký kiểm toán.");
      router.push("/analyst");
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Gửi kết quả thẩm định thất bại.";
      setSubmitError(msg);
      showNotification("error", "Lỗi thao tác", msg);
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div role="status" className="surface-card rounded-xl p-12 text-center space-y-3">
        <RefreshCw className="w-6 h-6 animate-spin text-[#60B6DF] mx-auto" strokeWidth={1.75} />
        <p className="text-sm font-medium text-[#CBD5E1]">Đang tải thông tin vụ việc rủi ro...</p>
      </div>
    );
  }

  if (!fraudCase) {
    return (
      <div className="surface-card rounded-xl p-10 text-center space-y-4 max-w-lg mx-auto">
        <AlertTriangle className="w-8 h-8 text-[#F28B9C] mx-auto" strokeWidth={1.75} />
        <div className="space-y-1">
          <h1 className="text-lg font-bold text-[#F1F5F9]">Không thể mở vụ việc rủi ro</h1>
          <p className="text-sm text-[#94A3B8]">{loadError || "Không tìm thấy vụ việc tương ứng."}</p>
        </div>
        <div className="flex flex-wrap items-center justify-center gap-3 pt-1">
          <button type="button" onClick={loadCase} className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#0E7490] hover:bg-[#155E75] text-white text-xs font-semibold transition-colors cursor-pointer">
            <RefreshCw className="w-3.5 h-3.5" strokeWidth={1.75} /> Thử lại
          </button>
          <Link href="/analyst" className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#182233] hover:bg-[#1E2B40] border border-[#5B7192] text-[#F1F5F9] text-xs font-semibold transition-colors">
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
  const createdStr = fraudCase.createdAt || fraudCase.created_at;
  const validTime = createdStr && !isNaN(new Date(createdStr).getTime()) ? new Date(createdStr).toLocaleString("vi-VN") : "Vừa xong";
  const amount = Number(txn?.amount ?? 0);
  const currency = txn?.currency || "VND";
  const channel = txn?.channel || "MOBILE";

  return (
    <div className="space-y-6" suppressHydrationWarning>
      {!isAnalyst && (
        <div className="p-4 rounded-xl bg-[#4338CA]/15 border border-[#A5B4FC]/40 flex flex-wrap items-center justify-between gap-3 text-xs text-[#CBD5E1]">
          <span className="flex items-center gap-2 font-semibold text-[#F1F5F9]">
            <Eye className="w-4 h-4 text-[#A5B4FC]" strokeWidth={1.75} />
            Chế độ chỉ xem — Vai trò hiện tại: {user?.role || "Chưa đăng nhập"}. Chỉ chuyên viên thẩm định mới có quyền phê duyệt.
          </span>
          <span className="px-2.5 py-1 rounded-md bg-[#4338CA]/30 text-[#A5B4FC] border border-[#A5B4FC]/40 font-mono font-semibold">Chỉ xem</span>
        </div>
      )}

      <div className="flex flex-wrap items-center gap-4 surface-card p-6 rounded-xl">
        <Link href="/analyst" aria-label="Quay lại hàng đợi thẩm định" className="p-2.5 rounded-lg bg-[#182233] hover:bg-[#1E2B40] border border-[#5B7192] text-[#CBD5E1] hover:text-[#F1F5F9] transition-colors">
          <ArrowLeft className="w-4 h-4" strokeWidth={1.75} />
        </Link>
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-lg sm:text-xl font-bold text-[#F1F5F9] tabular-nums">
              Vụ việc gian lận <span className="font-mono">{txnId}</span>
            </h1>
            <RiskBadge level={rLevel} score={rScore} />
            <TermTooltip text={TERM_TOOLTIPS.riskScore} label="Giải thích điểm rủi ro" align="left" />
          </div>
          <p className="text-xs text-[#94A3B8] mt-1 tabular-nums" suppressHydrationWarning>
            Tạo lúc {validTime} • Kênh: <span className="text-[#CBD5E1] font-semibold">{channel}</span>
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          <div className="surface-card p-6 rounded-xl space-y-4">
            <h2 className="text-sm font-bold text-[#F1F5F9] border-b border-[#243247] pb-3 flex items-center gap-2">
              <User className="w-4 h-4 text-[#60B6DF]" strokeWidth={1.75} /> Chi tiết giao dịch
            </h2>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs">
              <div>
                <span className="text-[#94A3B8] block mb-1">Số tiền</span>
                <span className="font-bold text-[#60B6DF] font-sans tabular-nums text-sm" suppressHydrationWarning>{amount.toLocaleString("vi-VN")} {currency}</span>
              </div>
              <div>
                <span className="text-[#94A3B8] block mb-1">Tài khoản nguồn</span>
                <span className="font-mono tabular-nums text-[#F1F5F9] font-semibold">{txn?.accountId || txn?.account_id || "N/A"}</span>
              </div>
              <div>
                <span className="text-[#94A3B8] block mb-1">Merchant</span>
                <span className="font-mono tabular-nums text-[#F1F5F9] font-semibold">{txn?.merchantId || txn?.merchant_id || "N/A"}</span>
              </div>
              <div>
                <span className="text-[#94A3B8] block mb-1">Trạng thái</span>
                <span className="inline-block px-2.5 py-0.5 rounded-md bg-[#0E7490]/20 text-[#60B6DF] border border-[#60B6DF]/35 font-semibold">{formatCaseStatus(fraudCase.status)}</span>
              </div>
            </div>
          </div>

          <ShapChart features={fraudCase.shapValues || fraudCase.shap_values || []} />
          <EntityNetworkPanel caseId={caseId} />
          <AccountHistoryCard history={fraudCase.history || []} />
        </div>

        <div className="surface-card p-6 rounded-xl h-fit space-y-5">
          <div className="flex items-center gap-2 border-b border-[#243247] pb-3">
            <ShieldCheck className="w-5 h-5 text-[#60B6DF]" strokeWidth={1.75} />
            <h2 className="text-base font-bold text-[#F1F5F9]">Quyết định thẩm định</h2>
          </div>

          <form onSubmit={handleSubmit} className="space-y-5">
            <div className="space-y-2">
              <span id="decision-group-label" className="text-xs font-semibold text-[#94A3B8] block">
                Chọn kết quả
              </span>
              <div role="radiogroup" aria-labelledby="decision-group-label" className="space-y-2.5">
                {/* { loop-1: danh sach 3 quyet dinh tham dinh } */}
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
                      className={`w-full flex items-center gap-3 p-3.5 rounded-lg border text-xs font-semibold text-left transition-colors disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed ${
                        selected ? opt.activeStyle : "bg-[#182233] border-[#5B7192] text-[#CBD5E1] hover:border-[#60B6DF] hover:text-[#F1F5F9]"
                      }`}
                    >
                      <Icon className={`w-4 h-4 shrink-0 ${opt.iconColor}`} strokeWidth={1.75} />
                      <span className="flex-1">{opt.label}</span>
                      {opt.value === "NEED_MORE_INFO" && (
                        <TermTooltip text={TERM_TOOLTIPS.escalate} label="Giải thích chuyển cấp" align="right" />
                      )}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="space-y-1.5">
              <label htmlFor="audit-reason" className="text-xs font-semibold text-[#94A3B8] flex items-center gap-1.5">
                <span>Lý do quyết định (lưu vào nhật ký kiểm toán) <span className="text-[#F28B9C]">*</span></span>
                <TermTooltip text={TERM_TOOLTIPS.auditTrail} label="Giải thích nhật ký kiểm toán" align="right" />
              </label>
              <textarea
                id="audit-reason"
                name="reason"
                rows={4}
                disabled={!isAnalyst || fraudCase.status === "CLOSED"}
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                placeholder="Nêu căn cứ quyết định, ví dụ các yếu tố nổi bật trong biểu đồ SHAP..."
                className="w-full p-3.5 rounded-lg bg-[#182233] border border-[#5B7192] text-[#F1F5F9] placeholder-[#94A3B8] text-xs focus:border-[#60B6DF] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#60B6DF] disabled:opacity-50 transition-colors"
              />
              <span className="text-[11px] text-[#94A3B8] block text-right tabular-nums">Tối thiểu 10 ký tự (hiện có {reason.trim().length})</span>
            </div>

            {submitError && (
              <div role="alert" className="p-3 rounded-lg bg-[#BE123C]/15 border border-[#F28B9C]/40 text-[#F28B9C] text-xs font-semibold">{submitError}</div>
            )}

            <button
              type="submit"
              disabled={submitting || !isAnalyst || fraudCase.status === "CLOSED"}
              className="w-full flex items-center justify-center gap-2 py-3 px-4 rounded-lg bg-[#0E7490] hover:bg-[#155E75] text-white font-semibold text-xs transition-colors disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed"
            >
              {fraudCase.status === "CLOSED" ? (
                <><Lock className="w-4 h-4" strokeWidth={1.75} /> Vụ việc đã đóng — chỉ xem</>
              ) : !isAnalyst ? (
                <><Lock className="w-4 h-4" strokeWidth={1.75} /> Chỉ chuyên viên thẩm định mới có quyền phê duyệt</>
              ) : submitting ? (
                "Đang lưu..."
              ) : (
                <><Send className="w-4 h-4" strokeWidth={1.75} /> Xác nhận và lưu quyết định</>
              )}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
