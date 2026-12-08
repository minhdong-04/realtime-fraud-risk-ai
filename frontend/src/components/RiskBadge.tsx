import React from "react";
import { RiskLevel } from "@/types/fraud.types";
import { formatRiskLevel } from "@/lib/terminology";
import { ShieldAlert, AlertTriangle, ShieldCheck } from "lucide-react";

interface RiskBadgeProps {
  level: RiskLevel;
  score?: number;
  showScore?: boolean;
}

/**
 * Hiển thị nhãn mức độ rủi ro chuẩn WCAG AA (đỏ/vàng/xanh lá chỉ dành riêng cho mức rủi ro).
 */
export const RiskBadge: React.FC<RiskBadgeProps> = ({ level, score, showScore = true }) => {
  const styles: Record<RiskLevel, { classes: string; icon: React.ReactNode }> = {
    HIGH: {
      classes: "bg-risk-high-soft text-risk-high border-risk-high-border",
      icon: <ShieldAlert className="w-3.5 h-3.5 shrink-0" strokeWidth={1.75} />,
    },
    MEDIUM: {
      classes: "bg-risk-medium-soft text-risk-medium border-risk-medium-border",
      icon: <AlertTriangle className="w-3.5 h-3.5 shrink-0" strokeWidth={1.75} />,
    },
    LOW: {
      classes: "bg-risk-low-soft text-risk-low border-risk-low-border",
      icon: <ShieldCheck className="w-3.5 h-3.5 shrink-0" strokeWidth={1.75} />,
    },
  };

  const style = styles[level] || styles.LOW;

  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded text-xs font-semibold border whitespace-nowrap ${style.classes}`}
    >
      {style.icon}
      <span>{formatRiskLevel(level)}</span>
      {showScore && score !== undefined && (
        <span className="font-mono tabular-nums font-bold">
          · {score}
        </span>
      )}
    </span>
  );
};
