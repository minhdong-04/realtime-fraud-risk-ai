"use client";

import React from "react";
import Link from "next/link";
import { FraudCase, RiskLevel } from "@/types/fraud.types";
import { RiskBadge } from "@/components/RiskBadge";
import { formatCaseStatus, formatDateTimeShort, formatVnd } from "@/lib/terminology";
import { ChevronRight, ChevronLeft, AlertTriangle, RefreshCw, Inbox } from "lucide-react";

interface FraudQueueTableProps {
  cases: FraudCase[];
  loading: boolean;
  errorMsg: string;
  pageNumber: number;
  hasPrev: boolean;
  hasMore: boolean;
  hasActiveFilters: boolean;
  onPrevPage: () => void;
  onNextPage: () => void;
  onRetry: () => void;
  onResetFilters: () => void;
}

/**
 * {
 *   func   : FraudQueueTable
 *   desc   : Bang hien thi hang doi ca rui ro voi trang thai loading, error, empty va phan trang Cursor
 *   input  : FraudQueueTableProps
 *   output : JSX.Element
 *   loop   : 1 loop — ket xuat tung dong giao dich trong bang
 * }
 */
export function FraudQueueTable({
  cases,
  loading,
  errorMsg,
  pageNumber,
  hasPrev,
  hasMore,
  hasActiveFilters,
  onPrevPage,
  onNextPage,
  onRetry,
  onResetFilters,
}: FraudQueueTableProps) {
  const statusStyles: Record<string, string> = {
    OPEN: "bg-[#1E3A5F]/45 text-[#93C5FD] border-[#60A5FA]/40",
    ASSIGNED: "bg-[#4338CA]/20 text-[#A5B4FC] border-[#A5B4FC]/40",
    UNDER_REVIEW: "bg-[#0E7490]/20 text-[#60B6DF] border-[#60B6DF]/40",
    ESCALATED: "bg-[#BE123C]/20 text-[#F28B9C] border-[#F28B9C]/40",
    CLOSED: "bg-[#182233] text-[#94A3B8] border-[#243247]",
  };

  return (
    <div className="surface-card rounded-xl overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm text-[#CBD5E1]">
          <thead className="bg-[#182233] text-xs text-[#94A3B8] font-semibold border-b border-[#243247]">
            <tr>
              <th scope="col" className="px-5 py-3.5">Mã giao dịch</th>
              <th scope="col" className="px-5 py-3.5">Mức rủi ro</th>
              <th scope="col" className="px-5 py-3.5">Số tiền</th>
              <th scope="col" className="px-5 py-3.5">Kênh</th>
              <th scope="col" className="px-5 py-3.5">Trạng thái</th>
              <th scope="col" className="px-5 py-3.5">Thời gian</th>
              <th scope="col" className="px-5 py-3.5 text-right">Thao tác</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#243247] text-xs" suppressHydrationWarning>
            {loading ? (
              <tr>
                <td colSpan={7} className="px-6 py-12 text-center text-[#94A3B8]">
                  <div role="status" className="inline-flex items-center justify-center gap-2">
                    <RefreshCw className="w-4 h-4 animate-spin text-[#60B6DF]" strokeWidth={1.75} />
                    <span>Đang tải hàng đợi rà soát...</span>
                  </div>
                </td>
              </tr>
            ) : errorMsg ? (
              <tr>
                <td colSpan={7} className="px-6 py-12 text-center">
                  <div className="inline-flex flex-col items-center gap-3 max-w-md mx-auto">
                    <AlertTriangle className="w-6 h-6 text-[#F28B9C]" strokeWidth={1.75} />
                    <p className="text-sm font-semibold text-[#F1F5F9]">Không thể tải danh sách vụ việc rủi ro</p>
                    <p className="text-xs text-[#94A3B8]">{errorMsg}</p>
                    <button
                      type="button"
                      onClick={onRetry}
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#0E7490] hover:bg-[#155E75] text-white text-xs font-semibold transition-colors cursor-pointer"
                    >
                      <RefreshCw className="w-3.5 h-3.5" strokeWidth={1.75} /> Thử lại
                    </button>
                  </div>
                </td>
              </tr>
            ) : cases.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-6 py-12 text-center">
                  <div className="inline-flex flex-col items-center gap-2.5">
                    <Inbox className="w-6 h-6 text-[#94A3B8]" strokeWidth={1.75} />
                    <p className="text-sm font-semibold text-[#F1F5F9]">
                      Không có vụ việc nào phù hợp với bộ lọc hiện tại
                    </p>
                    <p className="text-xs text-[#94A3B8]">
                      Thử thay đổi mức rủi ro hoặc trạng thái xử lý để xem thêm giao dịch.
                    </p>
                    {hasActiveFilters && (
                      <button
                        type="button"
                        onClick={onResetFilters}
                        className="mt-1 px-3.5 py-1.5 rounded-lg bg-[#182233] hover:bg-[#1E2B40] border border-[#5B7192] text-xs font-semibold text-[#F1F5F9] transition-colors cursor-pointer"
                      >
                        Đặt lại bộ lọc
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            ) : (
              /* { loop-1: ket xuat tung dong ca rui ro } */
              cases.map((c) => {
                const txnId = c.transactionId || c.transaction_id || `TXN-${c.id.slice(0, 8)}`;
                const rLevel = (c.riskLevel || c.risk_level || "HIGH") as RiskLevel;
                const rScore = c.riskScore ?? c.risk_score ?? 85;
                const createdStr = c.createdAt || c.created_at || c.transaction?.createdAt || c.transaction?.created_at;
                const validTime = formatDateTimeShort(createdStr);
                const fullTime =
                  createdStr && !isNaN(new Date(createdStr).getTime())
                    ? new Date(createdStr).toLocaleString("vi-VN")
                    : undefined;
                const amount = Number(c.transaction?.amount ?? 0);
                const currency = c.transaction?.currency || "VND";
                const channel = c.transaction?.channel || "MOBILE";

                return (
                  <tr key={c.id} className="hover:bg-[#1E2B40]/60 transition-colors">
                    <td className="px-5 py-3.5 font-mono tabular-nums font-semibold text-[#F1F5F9]">
                      {txnId}
                    </td>
                    <td className="px-5 py-3.5">
                      <RiskBadge level={rLevel} score={rScore} />
                    </td>
                    <td className="px-5 py-3.5 font-semibold text-[#F1F5F9] tabular-nums text-sm whitespace-nowrap" suppressHydrationWarning>
                      {formatVnd(amount, currency)}
                    </td>
                    <td className="px-5 py-3.5">
                      <span className="inline-block px-2.5 py-1 rounded-md bg-[#182233] border border-[#243247] text-[11px] font-semibold text-[#CBD5E1]">
                        {channel}
                      </span>
                    </td>
                    <td className="px-5 py-3.5">
                      <span
                        className={`inline-block px-2.5 py-1 rounded-md text-[11px] font-semibold border ${
                          statusStyles[c.status] || statusStyles.CLOSED
                        }`}
                      >
                        {formatCaseStatus(c.status)}
                      </span>
                    </td>
                    <td className="px-5 py-3.5 text-[#94A3B8] tabular-nums whitespace-nowrap" title={fullTime} suppressHydrationWarning>
                      {validTime}
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <Link
                        href={`/analyst/${c.id}`}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-[#182233] text-[#60B6DF] border border-[#5B7192] hover:bg-[#0E7490] hover:text-white hover:border-[#0E7490] transition-colors text-xs font-semibold"
                      >
                        Xem vụ việc <ChevronRight className="w-3.5 h-3.5" strokeWidth={1.75} />
                      </Link>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      <div className="p-4 sm:px-5 bg-[#182233] border-t border-[#243247] flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="text-xs text-[#94A3B8] flex items-center gap-2 tabular-nums">
          <span>
            Trang hiện tại: <strong className="text-[#F1F5F9]">#{pageNumber}</strong>
          </span>
          <span>•</span>
          <span>
            Hiển thị: <strong className="text-[#60B6DF]">{cases.length} vụ việc</strong>
          </span>
        </div>
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={onPrevPage}
            disabled={!hasPrev || loading}
            className="flex items-center gap-1.5 px-3.5 py-2 bg-[#121A27] hover:bg-[#1E2B40] text-[#CBD5E1] hover:text-[#F1F5F9] border border-[#5B7192] rounded-lg text-xs font-semibold transition-colors disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
          >
            <ChevronLeft className="w-3.5 h-3.5" strokeWidth={1.75} /> Trang trước
          </button>
          <button
            type="button"
            onClick={onNextPage}
            disabled={!hasMore || loading}
            className="flex items-center gap-1.5 px-3.5 py-2 bg-[#0E7490] hover:bg-[#155E75] text-white border border-[#5B7192] rounded-lg text-xs font-semibold transition-colors disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
          >
            Trang tiếp theo <ChevronRight className="w-3.5 h-3.5" strokeWidth={1.75} />
          </button>
        </div>
      </div>
    </div>
  );
}
