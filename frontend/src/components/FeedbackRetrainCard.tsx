"use client";

import React from "react";
import { FeedbackSummary } from "@/types/fraud.types";
import { TermTooltip } from "@/components/TermTooltip";
import { RefreshCw, Sparkles, Lock } from "lucide-react";

interface Props {
  summary: FeedbackSummary | null;
  canRetrain: boolean;
  retraining: boolean;
  onRetrain: () => void;
}

const FEEDBACK_TOOLTIP =
  "Gom các vụ việc đã được chuyên viên xác nhận gian lận hoặc hợp lệ để huấn luyện bản mô hình ứng viên mới kèm hiệu chỉnh Platt.";

/**
 * Thẻ vòng lặp học chủ động (Active Learning): hiển thị nhãn thẩm định tích lũy và kích hoạt huấn luyện bản ứng viên mới.
 */
export function FeedbackRetrainCard({ summary, canRetrain, retraining, onRetrain }: Props) {
  const ready = Boolean(summary?.ready_for_retrain);
  const disabled = !canRetrain || !ready || retraining;

  return (
    <div className="surface-card rounded-xl p-5 sm:p-6 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
      <div className="space-y-1.5 min-w-0">
        <div className="flex items-center gap-1.5 text-sm font-bold text-[#F1F5F9]">
          <Sparkles className="w-4 h-4 text-[#60B6DF] shrink-0" strokeWidth={1.75} />
          <span>Học lại từ phản hồi thẩm định</span>
          <TermTooltip text={FEEDBACK_TOOLTIP} label="Giải thích vòng lặp học từ phản hồi" align="left" />
        </div>
        <p className="text-xs text-[#94A3B8] tabular-nums">
          Nhãn đã thu thập: <strong className="text-[#F1F5F9]">{summary?.total_labels ?? 0}</strong> vụ việc (
          <span className="text-[#F28B9C] font-semibold">{summary?.fraud_labels ?? 0} gian lận</span> •{" "}
          <span className="text-[#4ADE9E] font-semibold">{summary?.legitimate_labels ?? 0} hợp lệ</span>)
          {!ready && " — Cần ít nhất 1 gian lận và 1 hợp lệ để huấn luyện bản mới."}
        </p>
      </div>

      <button
        type="button"
        disabled={disabled}
        onClick={onRetrain}
        className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg bg-[#0E7490] hover:bg-[#155E75] text-white text-xs font-semibold whitespace-nowrap transition-colors disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed shrink-0"
      >
        {!canRetrain ? (
          <>
            <Lock className="w-3.5 h-3.5" strokeWidth={1.75} /> Chỉ kỹ sư MLOps được huấn luyện
          </>
        ) : retraining ? (
          <>
            <RefreshCw className="w-3.5 h-3.5 animate-spin" strokeWidth={1.75} /> Đang huấn luyện bản mới...
          </>
        ) : (
          <>
            <Sparkles className="w-3.5 h-3.5" strokeWidth={1.75} /> Huấn luyện bản ứng viên mới
          </>
        )}
      </button>
    </div>
  );
}
