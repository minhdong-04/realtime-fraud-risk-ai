"use client";

import React from "react";
import { FeedbackSummary } from "@/types/fraud.types";
import { RefreshCw, Lock } from "lucide-react";

interface Props {
  summary: FeedbackSummary | null;
  canRetrain: boolean;
  retraining: boolean;
  onRetrain: () => void;
}

/**
 * Thanh vòng lặp học chủ động: hiển thị nhãn rà soát tích lũy và kích hoạt huấn luyện bản ứng viên mới.
 */
export function FeedbackRetrainCard({ summary, canRetrain, retraining, onRetrain }: Props) {
  const ready = Boolean(summary?.ready_for_retrain);
  const disabled = !canRetrain || !ready || retraining;

  return (
    <div className="surface-card rounded-lg px-5 py-4 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
      <div className="space-y-1 min-w-0">
        <h2 className="text-sm font-bold text-text-primary">Học lại từ phản hồi rà soát</h2>
        <p className="text-xs text-text-muted tabular-nums">
          Nhãn đã thu thập: <strong className="text-text-primary">{summary?.total_labels ?? 0}</strong> vụ việc (
          <span className="font-semibold text-risk-high">{summary?.fraud_labels ?? 0} gian lận</span> ·{" "}
          <span className="font-semibold text-risk-low">{summary?.legitimate_labels ?? 0} hợp lệ</span>)
          {!ready && " — Cần ít nhất 1 gian lận và 1 hợp lệ để huấn luyện bản mới."}
        </p>
      </div>

      <button
        type="button"
        disabled={disabled}
        onClick={onRetrain}
        className="inline-flex items-center justify-center gap-1.5 px-3.5 py-2 rounded-md bg-accent hover:bg-accent-hover text-white text-xs font-semibold whitespace-nowrap transition-colors disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed shrink-0"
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
          "Huấn luyện bản ứng viên mới"
        )}
      </button>
    </div>
  );
}
