"use client";

import React from "react";
import { ShapFeature } from "@/types/fraud.types";
import { formatFeatureLabel, formatViNumber, TERM_TOOLTIPS } from "@/lib/terminology";
import { TermTooltip } from "@/components/TermTooltip";

interface ShapChartProps {
  features: ShapFeature[];
}

/**
 * Biểu đồ phân rã SHAP hai chiều quanh trục 0 (trái: giảm rủi ro màu xanh, phải: tăng rủi ro màu hồng).
 */
export const ShapChart: React.FC<ShapChartProps> = ({ features }) => {
  if (!features || features.length === 0) {
    return (
      <section aria-label="Giải thích SHAP" className="surface-card rounded-lg p-6 text-center text-text-muted text-sm">
        Chưa có dữ liệu giải thích SHAP cho giao dịch này.
      </section>
    );
  }

  const sorted = [...features].sort((a, b) => Math.abs(b.shapValue) - Math.abs(a.shapValue)).slice(0, 10);
  const maxAbsShap = Math.max(...sorted.map((f) => Math.abs(f.shapValue)), 0.01);

  return (
    <section aria-label="Giải thích điểm rủi ro SHAP" className="surface-card rounded-lg overflow-hidden">
      <div className="px-5 py-4 border-b border-border-default flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-bold text-text-primary flex items-center gap-1.5">
            <span>Phân rã yếu tố ảnh hưởng (SHAP · TreeExplainer)</span>
            <TermTooltip text={TERM_TOOLTIPS.shap} label="Giải thích phương pháp SHAP" align="left" />
          </h2>
          <p className="text-xs text-text-muted mt-0.5">
            10 đặc trưng tác động mạnh nhất đến log-odds rủi ro của giao dịch, sắp theo biên độ tuyệt đối
          </p>
        </div>

        <div className="flex items-center gap-4 text-xs text-text-secondary shrink-0">
          <span className="inline-flex items-center gap-1.5 font-medium">
            <span className="w-2.5 h-2.5 rounded-sm bg-shap-neg" aria-hidden="true" />
            Giảm rủi ro
          </span>
          <span className="inline-flex items-center gap-1.5 font-medium">
            <span className="w-2.5 h-2.5 rounded-sm bg-shap-pos" aria-hidden="true" />
            Tăng rủi ro
          </span>
        </div>
      </div>

      <div className="px-5 py-2 bg-inset/70 border-b border-border-default hidden sm:grid grid-cols-12 gap-3 text-[11px] font-semibold uppercase tracking-wider text-text-muted">
        <div className="col-span-5">Đặc trưng &amp; giá trị quan sát</div>
        <div className="col-span-5 grid grid-cols-2 text-center">
          <span className="text-right pr-2">← Giảm</span>
          <span className="text-left pl-2">Tăng →</span>
        </div>
        <div className="col-span-2 text-right">Đóng góp</div>
      </div>

      <div className="divide-y divide-border-default">
        {/* { loop-1: kết xuất từng thanh phân kỳ hai chiều quanh trục 0 } */}
        {sorted.map((item, idx) => {
          const isIncrease = item.shapValue >= 0;
          const halfPct = Math.min(100, Math.max(6, Math.round((Math.abs(item.shapValue) / maxAbsShap) * 100)));
          const displayLabel = formatFeatureLabel(item.featureName, item.label);

          return (
            <div
              key={`${item.featureName}-${idx}`}
              className="px-5 py-2.5 grid grid-cols-1 sm:grid-cols-12 sm:items-center gap-2 sm:gap-3 hover:bg-hover/60 transition-colors"
            >
              <div className="sm:col-span-5 min-w-0">
                <div className="text-[13px] font-semibold text-text-primary leading-snug truncate" title={displayLabel}>
                  {displayLabel}
                </div>
                <div className="text-[11px] font-mono tabular-nums text-text-muted truncate">
                  {item.featureName} = <span className="text-text-secondary font-medium">{formatViNumber(item.featureValue, 2)}</span>
                </div>
              </div>

              <div className="sm:col-span-5 flex items-center" aria-hidden="true">
                <div className="w-1/2 flex justify-end pr-0.5">
                  {!isIncrease && (
                    <div
                      className="h-3.5 rounded-l-sm bg-shap-neg transition-all duration-200"
                      style={{ width: `${halfPct}%` }}
                    />
                  )}
                </div>
                <div className="w-px h-6 bg-border-strong shrink-0" />
                <div className="w-1/2 flex justify-start pl-0.5">
                  {isIncrease && (
                    <div
                      className="h-3.5 rounded-r-sm bg-shap-pos transition-all duration-200"
                      style={{ width: `${halfPct}%` }}
                    />
                  )}
                </div>
              </div>

              <div className="sm:col-span-2 flex sm:justify-end">
                <span
                  className={`font-mono tabular-nums text-xs font-bold ${
                    isIncrease ? "text-shap-pos-text" : "text-shap-neg-text"
                  }`}
                >
                  {isIncrease ? "+" : ""}
                  {formatViNumber(item.shapValue, 4, 4)}
                </span>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
};
