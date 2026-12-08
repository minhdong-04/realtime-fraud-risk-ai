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

const STATUS_STYLES: Record<string, string> = {
  OPEN: "bg-accent-soft text-accent-text border-accent-border",
  ASSIGNED: "bg-inset text-text-secondary border-border-strong",
  UNDER_REVIEW: "bg-accent-soft text-accent-text border-accent-border",
  ESCALATED: "bg-risk-high-soft text-risk-high border-risk-high-border",
  CLOSED: "bg-inset text-text-muted border-border-default",
};

/**
 * Bảng hàng đợi vụ việc rủi ro mật độ cao với số liệu căn phải và phân trang Keyset Cursor.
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
  return (
    <div className="surface-card rounded-lg overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs text-text-secondary">
          <thead className="bg-inset text-[11px] uppercase tracking-wider text-text-muted font-semibold border-b border-border-default">
            <tr>
              <th scope="col" className="px-4 py-2.5">Mã giao dịch</th>
              <th scope="col" className="px-4 py-2.5">Mức rủi ro</th>
              <th scope="col" className="px-4 py-2.5 text-right">Số tiền</th>
              <th scope="col" className="px-4 py-2.5">Kênh</th>
              <th scope="col" className="px-4 py-2.5">Trạng thái</th>
              <th scope="col" className="px-4 py-2.5 text-right">Thời gian</th>
              <th scope="col" className="px-4 py-2.5 text-right">Thao tác</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border-default text-[13px]" suppressHydrationWarning>
            {loading ? (
              <tr>
                <td colSpan={7} className="px-6 py-12 text-center text-text-muted">
                  <div role="status" className="inline-flex items-center justify-center gap-2 text-xs">
                    <RefreshCw className="w-4 h-4 animate-spin text-accent-text" strokeWidth={1.75} />
                    <span>Đang tải hàng đợi rà soát...</span>
                  </div>
                </td>
              </tr>
            ) : errorMsg ? (
              <tr>
                <td colSpan={7} className="px-6 py-12 text-center">
                  <div className="inline-flex flex-col items-center gap-2.5 max-w-md mx-auto">
                    <AlertTriangle className="w-5 h-5 text-risk-high" strokeWidth={1.75} />
                    <p className="text-sm font-semibold text-text-primary">Không thể tải danh sách vụ việc rủi ro</p>
                    <p className="text-xs text-text-muted">{errorMsg}</p>
                    <button
                      type="button"
                      onClick={onRetry}
                      className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-md bg-accent hover:bg-accent-hover text-white text-xs font-semibold transition-colors cursor-pointer"
                    >
                      <RefreshCw className="w-3.5 h-3.5" strokeWidth={1.75} /> Thử lại
                    </button>
                  </div>
                </td>
              </tr>
            ) : cases.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-6 py-12 text-center">
                  <div className="inline-flex flex-col items-center gap-2">
                    <Inbox className="w-5 h-5 text-text-muted" strokeWidth={1.75} />
                    <p className="text-sm font-semibold text-text-primary">
                      Không có vụ việc nào phù hợp với bộ lọc hiện tại
                    </p>
                    <p className="text-xs text-text-muted">
                      Thử thay đổi mức rủi ro hoặc trạng thái xử lý để xem thêm giao dịch.
                    </p>
                    {hasActiveFilters && (
                      <button
                        type="button"
                        onClick={onResetFilters}
                        className="mt-1 px-3 py-1.5 rounded-md bg-surface hover:bg-hover border border-border-strong text-xs font-semibold text-text-primary transition-colors cursor-pointer"
                      >
                        Đặt lại bộ lọc
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            ) : (
              /* { loop-1: kết xuất từng dòng giao dịch rủi ro mật độ cao } */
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
                  <tr key={c.id} className="hover:bg-hover/70 transition-colors">
                    <td className="px-4 py-2.5 font-mono text-xs tabular-nums font-semibold text-text-primary whitespace-nowrap">
                      {txnId}
                    </td>
                    <td className="px-4 py-2.5 whitespace-nowrap">
                      <RiskBadge level={rLevel} score={rScore} />
                    </td>
                    <td
                      className="px-4 py-2.5 text-right font-mono text-xs font-semibold text-text-primary tabular-nums whitespace-nowrap"
                      suppressHydrationWarning
                    >
                      {formatVnd(amount, currency)}
                    </td>
                    <td className="px-4 py-2.5 text-xs font-medium text-text-secondary whitespace-nowrap">
                      {channel}
                    </td>
                    <td className="px-4 py-2.5 whitespace-nowrap">
                      <span
                        className={`inline-block px-2 py-0.5 rounded text-[11px] font-semibold border ${
                          STATUS_STYLES[c.status] || STATUS_STYLES.CLOSED
                        }`}
                      >
                        {formatCaseStatus(c.status)}
                      </span>
                    </td>
                    <td
                      className="px-4 py-2.5 text-right font-mono text-xs text-text-muted tabular-nums whitespace-nowrap"
                      title={fullTime}
                      suppressHydrationWarning
                    >
                      {validTime}
                    </td>
                    <td className="px-4 py-2.5 text-right whitespace-nowrap">
                      <Link
                        href={`/analyst/${c.id}`}
                        className="inline-flex items-center gap-0.5 text-xs font-semibold text-accent-text hover:underline"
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

      <div className="px-4 py-2.5 bg-inset/60 border-t border-border-default flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="text-xs text-text-muted flex items-center gap-2 tabular-nums">
          <span>
            Trang <strong className="font-mono text-text-primary">#{pageNumber}</strong>
          </span>
          <span aria-hidden="true">·</span>
          <span>
            Hiển thị <strong className="font-mono text-text-primary">{cases.length}</strong> vụ việc
          </span>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onPrevPage}
            disabled={!hasPrev || loading}
            className="inline-flex items-center gap-1 px-3 py-1.5 bg-surface hover:bg-hover text-text-secondary hover:text-text-primary border border-border-strong rounded-md text-xs font-semibold transition-colors disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
          >
            <ChevronLeft className="w-3.5 h-3.5" strokeWidth={1.75} /> Trang trước
          </button>
          <button
            type="button"
            onClick={onNextPage}
            disabled={!hasMore || loading}
            className="inline-flex items-center gap-1 px-3 py-1.5 bg-surface hover:bg-hover text-text-primary border border-border-strong rounded-md text-xs font-semibold transition-colors disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
          >
            Trang tiếp theo <ChevronRight className="w-3.5 h-3.5" strokeWidth={1.75} />
          </button>
        </div>
      </div>
    </div>
  );
}
