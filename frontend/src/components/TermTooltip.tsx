"use client";

import React from "react";
import { Info } from "lucide-react";

interface TermTooltipProps {
  text: string;
  label: string;
  align?: "left" | "right" | "center";
  placement?: "top" | "bottom";
}

/**
 * Biểu tượng (i) hiển thị tooltip giải thích thuật ngữ chuyên môn khi rê chuột hoặc focus bàn phím.
 */
export function TermTooltip({ text, label, align = "center", placement = "top" }: TermTooltipProps) {
  const posClass =
    align === "left"
      ? "left-0"
      : align === "right"
      ? "right-0"
      : "left-1/2 -translate-x-1/2";
  const vertClass = placement === "bottom" ? "top-full mt-2" : "bottom-full mb-2";

  return (
    <span className="relative inline-flex items-center group/tip align-middle">
      <span
        role="button"
        tabIndex={0}
        aria-label={label}
        onClick={(e) => e.stopPropagation()}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") e.stopPropagation();
        }}
        className="inline-flex items-center justify-center w-4 h-4 rounded-full text-text-muted hover:text-accent-text focus-visible:text-accent-text focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent cursor-help transition-colors"
      >
        <Info className="w-3.5 h-3.5" strokeWidth={1.75} />
      </span>
      <span
        role="tooltip"
        className={`pointer-events-none invisible opacity-0 group-hover/tip:visible group-hover/tip:opacity-100 group-focus-within/tip:visible group-focus-within/tip:opacity-100 transition-opacity duration-150 absolute ${vertClass} ${posClass} z-50 w-64 px-3 py-2 rounded-md bg-surface border border-border-strong text-xs leading-relaxed font-normal normal-case tracking-normal text-text-primary shadow-modal text-left whitespace-normal`}
      >
        {text}
      </span>
    </span>
  );
}
