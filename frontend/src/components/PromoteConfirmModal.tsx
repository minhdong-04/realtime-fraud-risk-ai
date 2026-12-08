"use client";

import React, { useEffect, useState } from "react";
import { RefreshCw, ShieldCheck, X } from "lucide-react";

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
      className="fixed inset-0 flex items-center justify-center p-4 z-50"
      style={{ backgroundColor: "var(--overlay-bg)" }}
      onClick={(e) => {
        if (e.target === e.currentTarget && !promoting) onClose();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="promote-modal-title"
        className="bg-surface border border-border-strong rounded-lg p-6 max-w-md w-full shadow-modal space-y-4"
      >
        <div className="flex items-start justify-between gap-3 border-b border-border-default pb-3">
          <h2 id="promote-modal-title" className="text-base font-bold text-text-primary">
            Xác nhận kích hoạt mô hình
          </h2>
          <button
            type="button"
            onClick={() => { if (!promoting) onClose(); }}
            disabled={promoting}
            aria-label="Đóng hộp thoại"
            className="p-1.5 rounded-md hover:bg-hover text-text-muted hover:text-text-primary transition-colors disabled:opacity-50 cursor-pointer"
          >
            <X className="w-4 h-4" strokeWidth={1.75} />
          </button>
        </div>

        <p className="text-sm text-text-secondary leading-relaxed">
          Kích hoạt <span className="font-mono font-semibold text-accent-text tabular-nums">{version}</span> làm mô hình{" "}
          <strong className="text-text-primary">đang vận hành chính (Champion)</strong>? Phiên bản hiện tại sẽ tự động chuyển sang{" "}
          <strong className="text-text-primary">đã lưu trữ</strong> và thao tác này được ghi nhận vào nhật ký kiểm toán.
        </p>

        <div className="space-y-1.5">
          <label htmlFor="model-switch-reason" className="block text-xs font-semibold text-text-secondary">
            Lý do chuyển đổi mô hình <span className="text-risk-high">*</span>
          </label>
          <textarea
            id="model-switch-reason"
            rows={3}
            disabled={promoting}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="Ví dụ: PR-AUC và độ ổn định Shadow vượt bản hiện tại sau 200 giao dịch kiểm chứng..."
            className="w-full p-3 rounded-md bg-surface border border-border-strong text-text-primary placeholder:text-text-muted text-xs focus:border-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
          />
          <span className="block text-right text-[11px] text-text-muted tabular-nums">
            Cần ít nhất 5 ký tự ({trimmed.length}/5)
          </span>
        </div>

        <div className="flex items-center justify-end gap-2.5 pt-1">
          <button
            type="button"
            disabled={promoting}
            onClick={onClose}
            className="px-3.5 py-2 rounded-md text-xs font-semibold text-text-secondary hover:text-text-primary bg-surface hover:bg-hover border border-border-strong transition-colors disabled:opacity-50 cursor-pointer"
          >
            Hủy bỏ
          </button>
          <button
            type="button"
            disabled={!canConfirm}
            onClick={() => onConfirm(version, mode, trimmed)}
            className="px-3.5 py-2 rounded-md text-xs font-semibold text-white bg-risk-high-fill hover:opacity-90 transition-opacity inline-flex items-center gap-1.5 disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed"
          >
            {promoting ? (
              <><RefreshCw className="w-3.5 h-3.5 animate-spin" strokeWidth={1.75} /> Đang kích hoạt...</>
            ) : (
              <><ShieldCheck className="w-3.5 h-3.5" strokeWidth={1.75} /> Xác nhận kích hoạt</>
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
