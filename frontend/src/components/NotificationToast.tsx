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
 * {
 *   func   : NotificationToast
 *   desc   : Component the thong bao Notification Card chuan WCAG AA
 *   input  : notification (NotificationItem), onClose (func)
 *   output : JSX.Element
 *   loop   : 0 loops
 * }
 */
export const NotificationToast: React.FC<NotificationToastProps> = ({ notification, onClose }) => {
  const { id, type, title, message } = notification;

  const styles: Record<
    NotificationType,
    {
      cardBg: string;
      border: string;
      icon: React.ReactNode;
    }
  > = {
    info: {
      cardBg: "bg-[#122634]",
      border: "border-[#60B6DF]/40",
      icon: <Info className="w-4 h-4 text-[#60B6DF] shrink-0" strokeWidth={1.75} />,
    },
    success: {
      cardBg: "bg-[#102821]",
      border: "border-[#4ADE9E]/40",
      icon: <CheckCircle2 className="w-4 h-4 text-[#4ADE9E] shrink-0" strokeWidth={1.75} />,
    },
    warning: {
      cardBg: "bg-[#282115]",
      border: "border-[#F3C669]/40",
      icon: <AlertTriangle className="w-4 h-4 text-[#F3C669] shrink-0" strokeWidth={1.75} />,
    },
    error: {
      cardBg: "bg-[#2B151D]",
      border: "border-[#F28B9C]/40",
      icon: <AlertOctagon className="w-4 h-4 text-[#F28B9C] shrink-0" strokeWidth={1.75} />,
    },
  };

  const style = styles[type] || styles.info;

  return (
    <div
      role="status"
      aria-live="polite"
      className={`relative w-full max-w-sm rounded-xl p-4 border ${style.border} ${style.cardBg} shadow-[0_12px_28px_-6px_rgba(0,0,0,0.55)] transition-all duration-200 font-sans`}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-2.5">
          {style.icon}
          <h4 className="text-xs font-bold text-[#F1F5F9]">{title}</h4>
        </div>
        <button
          type="button"
          onClick={() => onClose(id)}
          className="rounded-lg p-1 text-[#94A3B8] hover:text-[#F1F5F9] hover:bg-[#1E2B40] transition-colors cursor-pointer"
          aria-label="Đóng thông báo"
        >
          <X className="w-3.5 h-3.5" strokeWidth={1.75} />
        </button>
      </div>

      <p className="mt-1.5 text-xs leading-relaxed text-[#CBD5E1]">
        {message}
      </p>
    </div>
  );
};
