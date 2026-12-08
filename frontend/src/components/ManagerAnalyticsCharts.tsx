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
import { Calendar } from "lucide-react";

const DONUT_COLORS: Record<string, string> = {
  HIGH: "#F28B9C",
  MEDIUM: "#F3C669",
  LOW: "#4ADE9E",
};

const TOOLTIP_STYLE: React.CSSProperties = {
  backgroundColor: "#121A27",
  border: "1px solid #243247",
  borderRadius: "8px",
  boxShadow: "0 12px 28px -6px rgba(0, 0, 0, 0.55)",
  color: "#F1F5F9",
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
 * Hai biểu đồ phân tích của bảng điều hành: xu hướng 14 ngày (%) có lọc mẫu nhỏ và phân bố mức rủi ro theo giao dịch.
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
      <div className="lg:col-span-2 surface-card rounded-xl p-6 space-y-4 min-w-0">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#243247] pb-3">
          <h2 className="text-sm font-bold text-[#F1F5F9] flex items-center gap-2">
            <Calendar className="w-4 h-4 text-[#60B6DF] shrink-0" strokeWidth={1.75} />
            Xu hướng 14 ngày: tỷ lệ gian lận và cảnh báo sai FPR (%)
          </h2>
          <span className="text-[11px] text-[#94A3B8] tabular-nums">Ẩn ngày có n &lt; {MIN_DAILY_SAMPLE} giao dịch</span>
        </div>
        {!hasAnyValidDay ? (
          <div className="h-64 flex items-center justify-center rounded-lg bg-[#182233] border border-[#243247] text-xs text-[#94A3B8]">
            Chưa đủ mẫu giao dịch theo ngày (cần n ≥ {MIN_DAILY_SAMPLE}/ngày) để vẽ xu hướng 14 ngày.
          </div>
        ) : (
          <div className="h-64 w-full min-w-0 overflow-hidden pt-2">
            <ResponsiveContainer width="100%" height="100%" minWidth={0}>
              <LineChart data={chartTrend}>
                <CartesianGrid strokeDasharray="3 3" stroke="#243247" />
                <XAxis dataKey="date" stroke="#94A3B8" fontSize={11} tickLine={false} axisLine={{ stroke: "#243247" }} tickFormatter={formatShortDate} />
                <YAxis stroke="#94A3B8" fontSize={11} tickLine={false} axisLine={{ stroke: "#243247" }} tickFormatter={(v) => `${formatViNumber(Number(v), 1)}%`} />
                <Tooltip
                  contentStyle={TOOLTIP_STYLE}
                  itemStyle={{ color: "#F1F5F9", fontWeight: 600, fontSize: "12px" }}
                  labelStyle={{ color: "#60B6DF", fontWeight: 600, fontSize: "12px" }}
                  labelFormatter={(label: unknown) => {
                    const key = String(label ?? "");
                    const n = volumeByDate.get(key) ?? 0;
                    return `Ngày ${formatFullDate(key)} (n = ${n.toLocaleString("vi-VN")} giao dịch)`;
                  }}
                  formatter={(val: unknown, name: unknown) => [`${formatViNumber(Number(val ?? 0), 2)}%`, String(name)]}
                />
                <Legend wrapperStyle={{ fontSize: "12px", paddingTop: "8px" }} />
                <Line type="monotone" dataKey="fraud_rate" connectNulls={false} stroke="#F28B9C" strokeWidth={2.5} dot={{ r: 3.5, fill: "#F28B9C" }} name="Tỷ lệ gian lận (%)" />
                <Line type="monotone" dataKey="fp_rate" connectNulls={false} stroke="#60B6DF" strokeWidth={2.5} dot={{ r: 3.5, fill: "#60B6DF" }} name="Tỷ lệ cảnh báo sai FPR (%)" />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>

      <div className="surface-card rounded-xl p-6 space-y-4 min-w-0">
        <div className="border-b border-[#243247] pb-3">
          <h2 className="text-sm font-bold text-[#F1F5F9]">Phân bố mức rủi ro giao dịch (%)</h2>
          <p className="text-[11px] text-[#94A3B8] mt-0.5 tabular-nums">Tổng {totalDist.toLocaleString("vi-VN")} giao dịch đã chấm điểm</p>
        </div>
        {riskDistribution.length === 0 ? (
          <div className="h-48 flex items-center justify-center rounded-lg bg-[#182233] border border-[#243247] text-xs text-[#94A3B8]">
            Chưa có dữ liệu phân bố rủi ro.
          </div>
        ) : (
          <>
            <div className="h-52 w-full min-w-0 overflow-hidden flex items-center justify-center">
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
                    paddingAngle={4}
                    label={({ percent }) => (percent && percent >= 0.05 ? `${formatViNumber(percent * 100, 1)}%` : "")}
                    labelLine={{ stroke: "#5B7192" }}
                  >
                    {/* { loop-1: to mau tung lat cat theo bang mau ngu nghia } */}
                    {riskDistribution.map((entry, index) => (
                      <Cell key={`cell-${entry.level}-${index}`} fill={DONUT_COLORS[entry.level] || entry.color} stroke="#121A27" strokeWidth={2} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={TOOLTIP_STYLE}
                    itemStyle={{ color: "#F1F5F9", fontWeight: 600, fontSize: "12px" }}
                    labelStyle={{ color: "#60B6DF", fontWeight: 600, fontSize: "12px" }}
                    formatter={(val: unknown, name: unknown) => {
                      const n = Number(val ?? 0);
                      const pct = totalDist > 0 ? formatViNumber((n / totalDist) * 100, 1) : "0";
                      return [`${n.toLocaleString("vi-VN")} giao dịch (${pct}%)`, formatRiskLevel(String(name))];
                    }}
                  />
                </PieChart>
              </ResponsiveContainer>
            </div>
            <div className="space-y-2 text-xs">
              {/* { loop-2: hien thi chu giai so luong va ty le % vu viec theo tung muc rui ro } */}
              {riskDistribution.map((item) => {
                const pct = totalDist > 0 ? (item.count / totalDist) * 100 : 0;
                return (
                  <div key={item.level} className="flex items-center justify-between gap-2 px-3 py-2 rounded-lg bg-[#182233] border border-[#243247] min-w-0">
                    <span className="flex items-center gap-2 text-[#CBD5E1] font-semibold">
                      <span className="w-2 h-2 rounded-full" style={{ backgroundColor: DONUT_COLORS[item.level] || item.color }} />
                      {formatRiskLevel(item.level)}
                    </span>
                    <span className="font-sans font-bold text-[#F1F5F9] tabular-nums">
                      {item.count.toLocaleString("vi-VN")} giao dịch{" "}
                      <span className="text-[#94A3B8] font-semibold">({formatViNumber(pct, 1)}%)</span>
                    </span>
                  </div>
                );
              })}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
