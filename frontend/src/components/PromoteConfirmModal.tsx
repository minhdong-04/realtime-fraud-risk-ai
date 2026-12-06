"use client";

import React, { useEffect } from "react";
import { AlertTriangle, RefreshCw, ShieldCheck, X } from "lucide-react";

interface PromoteConfirmModalProps {
  version: string | null;
  promoting: boolean;
  onConfirm: (version: string) => void;
  onClose: () => void;
}

/**
 * {
 *   func   : PromoteConfirmModal
 *   desc   : Hop thoai xac nhan thang cap phien ban mo hinh len Production Champion voi co che khoa khi dang xu ly
 *   input  : version (string | null), promoting (boolean), onConfirm (function), onClose (function)
 *   output : JSX.Element | null
 *   loop   : 0 loops
 * }
 */
export function PromoteConfirmModal({
  version,
  promoting,
  onConfirm,
  onClose,
}: PromoteConfirmModalProps) {
  useEffect(() => {
    if (!version) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !promoting) {
        onClose();
      }
    };
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [version, promoting, onClose]);

  if (!version) return null;

  return (
    <div
      className="fixed inset-0 bg-[#0B111B]/80 flex items-center justify-center p-4 z-50"
      onClick={(e) => {
        if (e.target === e.currentTarget && !promoting) {
          onClose();
        }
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
              Xác nhận thăng cấp mô hình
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
          Thăng cấp <span className="font-mono font-bold text-[#60B6DF] tabular-nums">{version}</span> lên trạng thái{" "}
          <span className="text-[#4ADE9E] font-semibold">đang vận hành</span>? Phiên bản hiện tại sẽ tự động chuyển về{" "}
          <span className="font-semibold text-[#F1F5F9]">đã lưu trữ</span> và có thể khôi phục tức thì.
        </p>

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
            disabled={promoting}
            onClick={() => onConfirm(version)}
            className="px-4 py-2 rounded-lg text-xs font-semibold text-white bg-[#BE123C] hover:bg-[#9F1239] transition-colors inline-flex items-center gap-2 disabled:opacity-50 cursor-pointer"
          >
            {promoting ? (
              <>
                <RefreshCw className="w-4 h-4 animate-spin" strokeWidth={1.75} />
                Đang thăng cấp...
              </>
            ) : (
              <>
                <ShieldCheck className="w-4 h-4" strokeWidth={1.75} />
                Đồng ý thăng cấp
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
