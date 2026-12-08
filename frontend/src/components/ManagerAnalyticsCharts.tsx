"use client";

import React from "react";
import { DashboardMetrics } from "@/types/fraud.types";
import { formatRiskLevel, formatViNumber } from "@/lib/terminology";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  CartesianGrid,
  PieChart,
  Pie,
  Cell,
} from "recharts";

const DONUT_COLORS: Record<string, string> = {
  HIGH: "var(--risk-high-fill)",
  MEDIUM: "var(--risk-medium-fill)",
  LOW: "var(--risk-low-fill)",
};

const TOOLTIP_STYLE: React.CSSProperties = {
  backgroundColor: "var(--surface)",
  border: "1px solid var(--border-strong)",
  borderRadius: "6px",
  boxShadow: "var(--shadow-modal)",
  color: "var(--text)",
};

const formatShortDate = (iso: string): string => {
  const parts = String(iso).split("-");
  return parts.length === 3 ? `${parts[2]}/${parts[1]}` : String(iso);
};

const formatFullDate = (iso: string): string => {
  const parts = String(iso).split("-");
  return parts.length === 3 ? `${parts[2]}/${parts[1]}/${parts[0]}` : String(iso);
};

interface Props {
  trend: DashboardMetrics["trend"];
  riskDistribution: DashboardMetrics["risk_distribution"];
}

const MIN_DAILY_SAMPLE = 10;

/**
 * Hai biểu đồ phân tích của bảng điều hành: xu hướng 14 ngày (%) và phân bố mức rủi ro giao dịch.
 */
export function ManagerAnalyticsCharts({ trend, riskDistribution }: Props) {
  const totalDist = riskDistribution.reduce((sum, item) => sum + item.count, 0);
  const volumeByDate = new Map(trend.map((d) => [d.date, d.volume]));
  const chartTrend = trend.map((d) => ({
    ...d,
    fraud_rate: d.volume >= MIN_DAILY_SAMPLE ? d.fraud_rate : null,
    fp_rate: d.volume >= MIN_DAILY_SAMPLE ? d.fp_rate : null,
  }));
  const hasAnyValidDay = chartTrend.some((d) => d.fraud_rate !== null);

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
      <section aria-label="Xu hướng 14 ngày" className="lg:col-span-2 surface-card rounded-lg p-5 space-y-4 min-w-0">
        <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-border-default pb-3">
          <h2 className="text-sm font-bold text-text-primary">
            Xu hướng 14 ngày: tỷ lệ gian lận và cảnh báo sai FPR (%)
          </h2>
          <span className="text-[11px] text-text-muted tabular-nums">
            Ẩn ngày có n &lt; {MIN_DAILY_SAMPLE} giao dịch
          </span>
        </div>

        {!hasAnyValidDay ? (
          <div className="h-64 flex items-center justify-center rounded-md bg-inset text-xs text-text-muted">
            Chưa đủ mẫu giao dịch theo ngày (cần n ≥ {MIN_DAILY_SAMPLE}/ngày) để vẽ xu hướng 14 ngày.
          </div>
        ) : (
          <div className="h-64 w-full min-w-0 overflow-hidden pt-1">
            <ResponsiveContainer width="100%" height="100%" minWidth={0}>
              <LineChart data={chartTrend}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--chart-grid)" />
                <XAxis
                  dataKey="date"
                  stroke="var(--chart-axis)"
                  fontSize={11}
                  tickLine={false}
                  axisLine={{ stroke: "var(--chart-grid)" }}
                  tickFormatter={formatShortDate}
                />
                <YAxis
                  stroke="var(--chart-axis)"
                  fontSize={11}
                  tickLine={false}
                  axisLine={{ stroke: "var(--chart-grid)" }}
                  tickFormatter={(v) => `${formatViNumber(Number(v), 1)}%`}
                />
                <Tooltip
                  contentStyle={TOOLTIP_STYLE}
                  itemStyle={{ color: "var(--text)", fontWeight: 600, fontSize: "12px" }}
                  labelStyle={{ color: "var(--accent-text)", fontWeight: 600, fontSize: "12px" }}
                  labelFormatter={(label: unknown) => {
                    const key = String(label ?? "");
                    const n = volumeByDate.get(key) ?? 0;
                    return `Ngày ${formatFullDate(key)} (n = ${n.toLocaleString("vi-VN")} giao dịch)`;
                  }}
                  formatter={(val: unknown, name: unknown) => [`${formatViNumber(Number(val ?? 0), 2)}%`, String(name)]}
                />
                <Legend wrapperStyle={{ fontSize: "12px", paddingTop: "8px", color: "var(--text-secondary)" }} />
                <Line
                  type="monotone"
                  dataKey="fraud_rate"
                  connectNulls={false}
                  stroke="var(--shap-pos)"
                  strokeWidth={2.25}
                  dot={{ r: 3, fill: "var(--shap-pos)" }}
                  name="Tỷ lệ gian lận (%)"
                />
                <Line
                  type="monotone"
                  dataKey="fp_rate"
                  connectNulls={false}
                  stroke="var(--accent)"
                  strokeWidth={2.25}
                  dot={{ r: 3, fill: "var(--accent)" }}
                  name="Tỷ lệ cảnh báo sai FPR (%)"
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </section>

      <section aria-label="Phân bố mức rủi ro" className="surface-card rounded-lg p-5 space-y-4 min-w-0">
        <div className="border-b border-border-default pb-3">
          <h2 className="text-sm font-bold text-text-primary">Phân bố mức rủi ro giao dịch</h2>
          <p className="text-[11px] text-text-muted mt-0.5 tabular-nums">
            Tổng {totalDist.toLocaleString("vi-VN")} giao dịch đã chấm điểm
          </p>
        </div>

        {riskDistribution.length === 0 ? (
          <div className="h-48 flex items-center justify-center rounded-md bg-inset text-xs text-text-muted">
            Chưa có dữ liệu phân bố rủi ro.
          </div>
        ) : (
          <>
            <div className="h-48 w-full min-w-0 overflow-hidden flex items-center justify-center">
              <ResponsiveContainer width="100%" height="100%" minWidth={0}>
                <PieChart>
                  <Pie
                    data={riskDistribution}
                    dataKey="count"
                    nameKey="level"
                    cx="50%"
                    cy="50%"
                    innerRadius={42}
                    outerRadius={66}
                    paddingAngle={3}
                    label={({ percent }) => (percent && percent >= 0.05 ? `${formatViNumber(percent * 100, 1)}%` : "")}
                    labelLine={{ stroke: "var(--border-strong)" }}
                  >
                    {/* { loop-1: tô màu từng lát cắt theo mức rủi ro } */}
                    {riskDistribution.map((entry, index) => (
                      <Cell
                        key={`cell-${entry.level}-${index}`}
                        fill={DONUT_COLORS[entry.level] || entry.color}
                        stroke="var(--surface)"
                        strokeWidth={2}
                      />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={TOOLTIP_STYLE}
                    itemStyle={{ color: "var(--text)", fontWeight: 600, fontSize: "12px" }}
                    labelStyle={{ color: "var(--accent-text)", fontWeight: 600, fontSize: "12px" }}
                    formatter={(val: unknown, name: unknown) => {
                      const n = Number(val ?? 0);
                      const pct = totalDist > 0 ? formatViNumber((n / totalDist) * 100, 1) : "0";
                      return [`${n.toLocaleString("vi-VN")} giao dịch (${pct}%)`, formatRiskLevel(String(name))];
                    }}
                  />
                </PieChart>
              </ResponsiveContainer>
            </div>

            <div className="divide-y divide-border-default border-t border-border-default text-xs">
              {/* { loop-2: chú giải số lượng và tỷ lệ % theo mức rủi ro } */}
              {riskDistribution.map((item) => {
                const pct = totalDist > 0 ? (item.count / totalDist) * 100 : 0;
                return (
                  <div key={item.level} className="flex items-center justify-between gap-2 py-2 min-w-0">
                    <span className="flex items-center gap-2 text-text-secondary font-medium">
                      <span
                        className="w-2.5 h-2.5 rounded-sm shrink-0"
                        style={{ backgroundColor: DONUT_COLORS[item.level] || item.color }}
                      />
                      {formatRiskLevel(item.level)}
                    </span>
                    <span className="font-mono font-semibold text-text-primary tabular-nums text-right">
                      {item.count.toLocaleString("vi-VN")}{" "}
                      <span className="text-text-muted font-normal">({formatViNumber(pct, 1)}%)</span>
                    </span>
                  </div>
                );
              })}
            </div>
          </>
        )}
      </section>
    </div>
  );
}
