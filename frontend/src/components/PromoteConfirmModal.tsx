"use client";

import React, { useEffect, useState } from "react";
import { AlertTriangle, RefreshCw, ShieldCheck, X } from "lucide-react";

interface PromoteConfirmModalProps {
  version: string | null;
  mode: "promote" | "rollback";
  promoting: boolean;
  onConfirm: (version: string, mode: "promote" | "rollback", reason: string) => void;
  onClose: () => void;
}

/**
 * Hộp thoại xác nhận kích hoạt phiên bản mô hình lên vận hành chính (PRODUCTION) kèm lý do ghi nhật ký kiểm toán.
 */
export function PromoteConfirmModal({
  version,
  mode,
  promoting,
  onConfirm,
  onClose,
}: PromoteConfirmModalProps) {
  const [reason, setReason] = useState("");

  useEffect(() => {
    if (!version) {
      setReason("");
      return;
    }
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !promoting) onClose();
    };
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [version, promoting, onClose]);

  if (!version) return null;
  const trimmed = reason.trim();
  const canConfirm = trimmed.length >= 5 && !promoting;

  return (
    <div
      className="fixed inset-0 bg-[#0B111B]/80 flex items-center justify-center p-4 z-50"
      onClick={(e) => {
        if (e.target === e.currentTarget && !promoting) onClose();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="promote-modal-title"
        className="bg-[#121A27] border border-[#334764] rounded-xl p-6 sm:p-7 max-w-md w-full shadow-[0_12px_28px_-6px_rgba(0,0,0,0.55)] space-y-5"
      >
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-[#BE123C]/15 border border-[#F28B9C]/35 flex items-center justify-center shrink-0">
              <AlertTriangle className="w-5 h-5 text-[#F28B9C]" strokeWidth={1.75} />
            </div>
            <h2 id="promote-modal-title" className="text-base sm:text-lg font-bold text-[#F1F5F9]">
              Xác nhận kích hoạt mô hình
            </h2>
          </div>
          <button
            type="button"
            onClick={() => { if (!promoting) onClose(); }}
            disabled={promoting}
            aria-label="Đóng hộp thoại"
            className="p-2 rounded-lg bg-[#182233] hover:bg-[#1E2B40] border border-[#5B7192] text-[#94A3B8] hover:text-[#F1F5F9] transition-colors disabled:opacity-50 cursor-pointer"
          >
            <X className="w-4 h-4" strokeWidth={1.75} />
          </button>
        </div>

        <p className="text-xs sm:text-sm text-[#CBD5E1] leading-relaxed">
          Kích hoạt <span className="font-mono font-bold text-[#60B6DF] tabular-nums">{version}</span> làm mô hình{" "}
          <span className="text-[#4ADE9E] font-semibold">đang vận hành chính (Champion)</span>? Phiên bản hiện tại sẽ tự động chuyển sang{" "}
          <span className="font-semibold text-[#F1F5F9]">đã lưu trữ</span> và thao tác này được ghi nhận vào nhật ký kiểm toán.
        </p>

        <div className="space-y-1.5">
          <label htmlFor="model-switch-reason" className="block text-xs font-semibold text-[#CBD5E1]">
            Lý do chuyển đổi mô hình <span className="text-[#F28B9C]">*</span>
          </label>
          <textarea
            id="model-switch-reason"
            rows={3}
            disabled={promoting}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="Ví dụ: PR-AUC và độ ổn định Shadow vượt bản hiện tại sau 200 giao dịch kiểm chứng..."
            className="w-full p-3 rounded-lg bg-[#182233] border border-[#5B7192] text-[#F1F5F9] placeholder-[#94A3B8] text-xs focus:border-[#60B6DF] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#60B6DF] disabled:opacity-50"
          />
          <span className="block text-right text-[11px] text-[#94A3B8] tabular-nums">
            Cần ít nhất 5 ký tự ({trimmed.length}/5)
          </span>
        </div>

        <div className="flex items-center justify-end gap-3 pt-1">
          <button
            type="button"
            disabled={promoting}
            onClick={onClose}
            className="px-4 py-2 rounded-lg text-xs font-semibold text-[#CBD5E1] hover:text-[#F1F5F9] bg-[#182233] hover:bg-[#1E2B40] border border-[#5B7192] transition-colors disabled:opacity-50 cursor-pointer"
          >
            Hủy bỏ
          </button>
          <button
            type="button"
            disabled={!canConfirm}
            onClick={() => onConfirm(version, mode, trimmed)}
            className="px-4 py-2 rounded-lg text-xs font-semibold text-white bg-[#BE123C] hover:bg-[#9F1239] transition-colors inline-flex items-center gap-2 disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed"
          >
            {promoting ? (
              <><RefreshCw className="w-4 h-4 animate-spin" strokeWidth={1.75} /> Đang kích hoạt...</>
            ) : (
              <><ShieldCheck className="w-4 h-4" strokeWidth={1.75} /> Xác nhận kích hoạt</>
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
