"use client";

import React from "react";
import { Info, CheckCircle2, AlertTriangle, AlertOctagon, X } from "lucide-react";

export type NotificationType = "info" | "success" | "warning" | "error";

export interface NotificationItem {
  id: string;
  type: NotificationType;
  title: string;
  message: string;
  duration?: number;
}

interface NotificationToastProps {
  notification: NotificationItem;
  onClose: (id: string) => void;
}

/**
 * Thẻ thông báo hệ thống tương thích cả chế độ Sáng và Tối chuẩn WCAG AA.
 */
export const NotificationToast: React.FC<NotificationToastProps> = ({ notification, onClose }) => {
  const { id, type, title, message } = notification;

  const styles: Record<NotificationType, { border: string; icon: React.ReactNode }> = {
    info: {
      border: "border-accent-border",
      icon: <Info className="w-4 h-4 text-accent-text shrink-0" strokeWidth={1.75} />,
    },
    success: {
      border: "border-risk-low-border",
      icon: <CheckCircle2 className="w-4 h-4 text-risk-low shrink-0" strokeWidth={1.75} />,
    },
    warning: {
      border: "border-risk-medium-border",
      icon: <AlertTriangle className="w-4 h-4 text-risk-medium shrink-0" strokeWidth={1.75} />,
    },
    error: {
      border: "border-risk-high-border",
      icon: <AlertOctagon className="w-4 h-4 text-risk-high shrink-0" strokeWidth={1.75} />,
    },
  };

  const style = styles[type] || styles.info;

  return (
    <div
      role="status"
      aria-live="polite"
      className={`relative w-full max-w-sm rounded-lg p-3.5 border ${style.border} bg-surface shadow-modal transition-all duration-150 font-sans`}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-2">
          {style.icon}
          <h4 className="text-xs font-semibold text-text-primary">{title}</h4>
        </div>
        <button
          type="button"
          onClick={() => onClose(id)}
          className="rounded p-1 text-text-muted hover:text-text-primary hover:bg-hover transition-colors cursor-pointer"
          aria-label="Đóng thông báo"
        >
          <X className="w-3.5 h-3.5" strokeWidth={1.75} />
        </button>
      </div>

      <p className="mt-1 text-xs leading-relaxed text-text-secondary">
        {message}
      </p>
    </div>
  );
};
