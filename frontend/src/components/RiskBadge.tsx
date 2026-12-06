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
 * {
 *   func   : RiskBadge
 *   desc   : Hien thi badge muc do rui ro chuan WCAG AA (Rui ro cao / trung binh / thap)
 *   input  : level (RiskLevel), score (number | undefined), showScore (boolean)
 *   output : JSX.Element
 *   loop   : 0 loops
 * }
 */
export const RiskBadge: React.FC<RiskBadgeProps> = ({ level, score, showScore = true }) => {
  const styles: Record<RiskLevel, { bg: string; text: string; border: string; icon: React.ReactNode }> = {
    HIGH: {
      bg: "bg-[#BE123C]/20",
      text: "text-[#F28B9C]",
      border: "border-[#F28B9C]/40",
      icon: <ShieldAlert className="w-3.5 h-3.5 text-[#F28B9C]" strokeWidth={1.75} />,
    },
    MEDIUM: {
      bg: "bg-[#F3C669]/15",
      text: "text-[#F3C669]",
      border: "border-[#F3C669]/40",
      icon: <AlertTriangle className="w-3.5 h-3.5 text-[#F3C669]" strokeWidth={1.75} />,
    },
    LOW: {
      bg: "bg-[#047857]/20",
      text: "text-[#4ADE9E]",
      border: "border-[#4ADE9E]/40",
      icon: <ShieldCheck className="w-3.5 h-3.5 text-[#4ADE9E]" strokeWidth={1.75} />,
    },
  };

  const style = styles[level] || styles.LOW;

  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-semibold border whitespace-nowrap ${style.bg} ${style.text} ${style.border}`}
    >
      {style.icon}
      <span>{formatRiskLevel(level)}</span>
      {showScore && score !== undefined && (
        <span className="font-mono tabular-nums font-bold text-[#F1F5F9]">
          · {score}
        </span>
      )}
    </span>
  );
};
