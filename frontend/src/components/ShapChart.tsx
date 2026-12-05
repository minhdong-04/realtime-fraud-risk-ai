"use client";

import React from "react";
import { ShapFeature } from "@/types/fraud.types";
import { Info, TrendingUp, TrendingDown } from "lucide-react";

interface ShapChartProps {
  features: ShapFeature[];
}

/**
 * {
 *   func   : ShapChart
 *   desc   : Bieu do SHAP su dung bang ma mau #F28B9C (+SHAP) va #60B6DF (-SHAP)
 *   input  : features (ShapFeature[])
 *   output : JSX.Element
 *   loop   : 1 loop — anh xa cac dac trung thanh thanh bieu do
 * }
 */
export const ShapChart: React.FC<ShapChartProps> = ({ features }) => {
  if (!features || features.length === 0) {
    return (
      <div className="p-8 text-center text-[#94A3B8] text-sm bg-[#121A27] rounded-xl border border-[#243247]">
        <Info className="w-5 h-5 text-[#60B6DF] mx-auto mb-2" strokeWidth={1.75} />
        Chưa có dữ liệu giải thích đặc trưng SHAP cho giao dịch này.
      </div>
    );
  }

  const sorted = [...features].sort((a, b) => Math.abs(b.shapValue) - Math.abs(a.shapValue)).slice(0, 10);
  const maxAbsShap = Math.max(...sorted.map((f) => Math.abs(f.shapValue)), 0.01);

  return (
    <div className="bg-[#121A27] rounded-xl p-6 border border-[#243247] space-y-5 shadow-[0_1px_2px_rgba(0,0,0,0.3)]">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between border-b border-[#243247] pb-4 gap-3">
        <div>
          <h3 className="text-sm font-bold text-[#F1F5F9]">
            Top 10 Đặc Trưng SHAP Đóng Góp Lớn Nhất
          </h3>
          <p className="text-xs text-[#94A3B8] mt-0.5">TreeExplainer Model Interpretability</p>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="inline-flex items-center gap-1.5 text-[#F28B9C] font-semibold bg-[#BE123C]/15 px-2.5 py-1 rounded-md border border-[#F28B9C]/35">
            <TrendingUp className="w-3.5 h-3.5" strokeWidth={1.75} /> Tăng rủi ro (+SHAP)
          </span>
          <span className="inline-flex items-center gap-1.5 text-[#60B6DF] font-semibold bg-[#0E7490]/15 px-2.5 py-1 rounded-md border border-[#60B6DF]/35">
            <TrendingDown className="w-3.5 h-3.5" strokeWidth={1.75} /> Giảm rủi ro (-SHAP)
          </span>
        </div>
      </div>

      <div className="space-y-3.5">
        {/* { loop-1: hien thi tung thanh do thi luc SHAP } */}
        {sorted.map((item, idx) => {
          const isIncrease = item.shapValue >= 0;
          const barWidthPercent = Math.min(100, Math.round((Math.abs(item.shapValue) / maxAbsShap) * 100));

          return (
            <div key={idx} className="group flex flex-col gap-1.5 text-xs">
              <div className="flex items-center justify-between gap-3">
                <span className="font-medium text-[#CBD5E1] group-hover:text-[#F1F5F9] transition-colors flex flex-wrap items-center gap-1.5">
                  <span>{item.label || item.featureName}</span>
                  <span className="text-[#94A3B8] font-mono tabular-nums text-[11px]">
                    ({item.featureName} = <strong className="text-[#F1F5F9]">{item.featureValue}</strong>)
                  </span>
                </span>
                <span className={`font-mono tabular-nums font-bold text-xs shrink-0 ${isIncrease ? "text-[#F28B9C]" : "text-[#60B6DF]"}`}>
                  {isIncrease ? "+" : ""}{item.shapValue.toFixed(4)}
                </span>
              </div>

              <div className="w-full bg-[#182233] h-2.5 rounded-md overflow-hidden border border-[#243247]">
                <div
                  className={`h-full transition-all duration-300 ${
                    isIncrease ? "bg-[#F28B9C]" : "bg-[#60B6DF]"
                  }`}
                  style={{ width: `${Math.max(6, barWidthPercent)}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
