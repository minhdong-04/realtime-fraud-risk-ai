"use client";

import "@/lib/suppress-hydration";
import React, { useEffect, useState, useCallback, useRef } from "react";
import { fetchDashboardMetrics, getAuthHeaders, API_BASE_URL } from "@/lib/api";
import { DashboardMetrics } from "@/types/fraud.types";
import { formatRiskLevel } from "@/lib/terminology";
import { useNotification } from "@/components/NotificationProvider";
import {
  ResponsiveContainer, LineChart, Line, XAxis, YAxis, Tooltip, CartesianGrid, PieChart, Pie, Cell,
} from "recharts";
import {
  BarChart3, TrendingUp, AlertOctagon, CheckSquare, Download, Calendar, Activity, RefreshCw,
} from "lucide-react";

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

/**
 * {
 *   func   : ManagerDashboardPage
 *   desc   : Bang dieu khien thong ke KPI gian lan, xu huong 14 ngay va phan bo rui ro cho Risk Manager
 *   input  : None
 *   output : JSX.Element
 *   loop   : 2 loops — ve danh sach phan bo rui ro va cac lat cat bieu do tron
 * }
 */
export default function ManagerDashboardPage() {
  const [metrics, setMetrics] = useState<DashboardMetrics | null>(null);
  const metricsRef = useRef<DashboardMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const { showNotification } = useNotification();

  const loadMetrics = useCallback((silent = false) => {
    if (!silent) {
      setLoading(true);
      setErrorMsg(null);
    }
    fetchDashboardMetrics()
      .then((data) => {
        metricsRef.current = data;
        setMetrics(data);
        setErrorMsg(null);
      })
      .catch((err: unknown) => {
        const msg = err instanceof Error ? err.message : "Không thể tải dữ liệu KPI từ máy chủ API.";
        if (silent && metricsRef.current) {
          console.warn("Transient metrics refresh error:", msg);
          showNotification("warning", "Làm mới thất bại", "Không thể cập nhật số liệu mới nhất, đang hiển thị dữ liệu gần nhất.");
          return;
        }
        setErrorMsg(msg);
        if (!silent) showNotification("error", "Lỗi tải bảng điều hành", msg);
      })
      .finally(() => {
        if (!silent) setLoading(false);
      });
  }, [showNotification]);

  useEffect(() => {
    loadMetrics(false);
    const onPaySimUpdated = () => loadMetrics(true);
    window.addEventListener("sentinel:paysim-updated", onPaySimUpdated);
    return () => window.removeEventListener("sentinel:paysim-updated", onPaySimUpdated);
  }, [loadMetrics]);

  const handleExportCSV = async () => {
    setExporting(true);
    try {
      showNotification("info", "Đang xuất báo cáo", "Đang kết xuất dữ liệu thống kê tổng hợp sang định dạng CSV...");
      const res = await fetch(`${API_BASE_URL}/analytics/export`, { method: "POST", headers: getAuthHeaders() });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "fraud_summary_report.csv";
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
      showNotification("success", "Xuất tệp thành công", "Đã tải xuống tệp fraud_summary_report.csv.");
    } catch {
      showNotification("error", "Lỗi xuất tệp", "Không thể kết xuất dữ liệu báo cáo CSV.");
    } finally {
      setExporting(false);
    }
  };

  if (loading) {
    return (
      <div className="space-y-6 min-w-0" aria-busy="true" aria-label="Đang tải dữ liệu KPI Manager Dashboard">
        <div className="surface-card rounded-xl p-6 sm:p-7 flex flex-col sm:flex-row sm:items-center justify-between gap-4 min-w-0">
          <div className="space-y-2 min-w-0 w-full sm:w-auto">
            <div className="h-6 w-56 max-w-full rounded-lg bg-[#182233] animate-pulse" />
            <div className="h-4 w-80 max-w-full rounded-lg bg-[#182233] animate-pulse" />
          </div>
          <div className="h-9 w-36 max-w-full rounded-lg bg-[#182233] animate-pulse shrink-0" />
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-5">
          {[1, 2, 3].map((item) => (
            <div key={item} className="surface-card rounded-xl p-6 space-y-3 min-w-0">
              <div className="h-4 w-36 max-w-full rounded bg-[#182233] animate-pulse" />
              <div className="h-8 w-24 max-w-full rounded bg-[#182233] animate-pulse" />
              <div className="h-3 w-44 max-w-full rounded bg-[#182233] animate-pulse" />
            </div>
          ))}
        </div>
        <p className="text-center text-xs text-[#94A3B8]">Đang tải dữ liệu bảng điều hành...</p>
      </div>
    );
  }

  if (errorMsg || !metrics) {
    return (
      <div className="surface-card rounded-xl p-10 text-center space-y-4">
        <div className="w-11 h-11 rounded-lg bg-[#BE123C]/15 border border-[#F28B9C]/35 flex items-center justify-center mx-auto">
          <AlertOctagon className="w-5 h-5 text-[#F28B9C]" strokeWidth={1.75} />
        </div>
        <div className="space-y-1">
          <h1 className="text-lg font-bold text-[#F1F5F9]">Không thể tải bảng điều hành rủi ro</h1>
          <p className="text-sm text-[#F28B9C]">{errorMsg || "Không thể tải dữ liệu chỉ số từ máy chủ."}</p>
        </div>
        <button
          type="button"
          onClick={() => loadMetrics(false)}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#0E7490] hover:bg-[#155E75] text-white text-xs font-semibold transition-colors cursor-pointer"
        >
          <RefreshCw className="w-3.5 h-3.5" strokeWidth={1.75} /> Thử tải lại
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-6 min-w-0">
      <div className="surface-card rounded-xl p-6 sm:p-7 flex flex-col sm:flex-row sm:items-center justify-between gap-5 min-w-0">
        <div className="flex items-center gap-3.5 min-w-0">
          <div className="w-11 h-11 rounded-lg bg-[#182233] border border-[#243247] flex items-center justify-center shrink-0">
            <BarChart3 className="w-5 h-5 text-[#60B6DF]" strokeWidth={1.75} />
          </div>
          <div className="min-w-0">
            <h1 className="text-xl sm:text-2xl font-bold text-[#F1F5F9]">Bảng điều hành rủi ro</h1>
            <p className="text-xs sm:text-sm text-[#94A3B8] mt-0.5 tabular-nums">
              Thống kê tỷ lệ gian lận, hiệu suất thẩm định và xu hướng 14 ngày ({metrics.total_transactions.toLocaleString("vi-VN")} giao dịch)
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={handleExportCSV}
          disabled={exporting}
          className="inline-flex items-center gap-2 px-4 py-2.5 bg-[#0E7490] hover:bg-[#155E75] text-white rounded-lg text-xs font-semibold transition-colors disabled:opacity-50 cursor-pointer w-fit"
        >
          <Download className="w-4 h-4" strokeWidth={1.75} />
          {exporting ? "Đang xuất CSV..." : "Xuất báo cáo CSV"}
        </button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-5">
        <div className="surface-card rounded-xl p-6 space-y-2 min-w-0">
          <div className="flex items-center justify-between gap-2 text-[#94A3B8] text-xs font-semibold">
            <span>Tỷ lệ gian lận tổng thể</span>
            <AlertOctagon className="w-4 h-4 text-[#F28B9C] shrink-0" strokeWidth={1.75} />
          </div>
          <div className="text-3xl font-bold text-[#F1F5F9] font-sans tabular-nums">{metrics.fraud_rate}%</div>
          <div className="text-xs text-[#4ADE9E] flex items-center gap-1.5 font-semibold tabular-nums">
            <TrendingUp className="w-3.5 h-3.5 shrink-0" strokeWidth={1.75} /> Đạt mục tiêu kiểm soát ≤ 2.0%
          </div>
        </div>

        <div className="surface-card rounded-xl p-6 space-y-2 min-w-0">
          <div className="flex items-center justify-between gap-2 text-[#94A3B8] text-xs font-semibold">
            <span>Tỷ lệ cảnh báo sai (FPR)</span>
            <Activity className="w-4 h-4 text-[#60B6DF] shrink-0" strokeWidth={1.75} />
          </div>
          <div className="text-3xl font-bold text-[#60B6DF] font-sans tabular-nums">{metrics.fp_rate}%</div>
          <div className="text-xs text-[#94A3B8] font-medium tabular-nums">Mục tiêu ngân hàng: ≤ 8.0%</div>
        </div>

        <div className="surface-card rounded-xl p-6 space-y-2 min-w-0">
          <div className="flex items-center justify-between gap-2 text-[#94A3B8] text-xs font-semibold">
            <span>Vụ việc đã thẩm định hôm nay</span>
            <CheckSquare className="w-4 h-4 text-[#4ADE9E] shrink-0" strokeWidth={1.75} />
          </div>
          <div className="text-3xl font-bold text-[#F1F5F9] font-sans tabular-nums">
            {metrics.cases_reviewed_today.toLocaleString("vi-VN")}
          </div>
          <div className="text-xs text-[#94A3B8] font-medium tabular-nums">
            Tổng vụ việc: {metrics.total_cases.toLocaleString("vi-VN")} • SLA mục tiêu ≤ 5 phút/vụ việc
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="lg:col-span-2 surface-card rounded-xl p-6 space-y-4 min-w-0">
          <h2 className="text-sm font-bold text-[#F1F5F9] flex items-center gap-2 border-b border-[#243247] pb-3">
            <Calendar className="w-4 h-4 text-[#60B6DF] shrink-0" strokeWidth={1.75} />
            Xu hướng tỷ lệ gian lận và cảnh báo sai 14 ngày (%)
          </h2>
          {metrics.trend.length === 0 ? (
            <div className="h-64 flex items-center justify-center rounded-lg bg-[#182233] border border-[#243247] text-xs text-[#94A3B8]">
              Chưa có dữ liệu xu hướng 14 ngày để hiển thị.
            </div>
          ) : (
            <div className="h-64 w-full min-w-0 overflow-hidden pt-2">
              <ResponsiveContainer width="100%" height="100%" minWidth={0}>
                <LineChart data={metrics.trend}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#243247" />
                  <XAxis dataKey="date" stroke="#94A3B8" fontSize={11} tickLine={false} axisLine={{ stroke: "#243247" }} />
                  <YAxis stroke="#94A3B8" fontSize={11} tickLine={false} axisLine={{ stroke: "#243247" }} />
                  <Tooltip
                    contentStyle={TOOLTIP_STYLE}
                    itemStyle={{ color: "#F1F5F9", fontWeight: 600, fontSize: "12px" }}
                    labelStyle={{ color: "#60B6DF", fontWeight: 600, fontSize: "12px" }}
                  />
                  <Line type="monotone" dataKey="fraud_rate" stroke="#F28B9C" strokeWidth={2.5} dot={{ r: 3.5, fill: "#F28B9C" }} name="Tỷ lệ gian lận (%)" />
                  <Line type="monotone" dataKey="fp_rate" stroke="#60B6DF" strokeWidth={2.5} dot={{ r: 3.5, fill: "#60B6DF" }} name="Tỷ lệ cảnh báo sai (%)" />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="surface-card rounded-xl p-6 space-y-4 min-w-0">
          <h2 className="text-sm font-bold text-[#F1F5F9] border-b border-[#243247] pb-3">Phân bố mức rủi ro</h2>
          {metrics.risk_distribution.length === 0 ? (
            <div className="h-48 flex items-center justify-center rounded-lg bg-[#182233] border border-[#243247] text-xs text-[#94A3B8]">
              Chưa có dữ liệu phân bố rủi ro.
            </div>
          ) : (
            <>
              <div className="h-48 w-full min-w-0 overflow-hidden flex items-center justify-center">
                <ResponsiveContainer width="100%" height="100%" minWidth={0}>
                  <PieChart>
                    <Pie data={metrics.risk_distribution} dataKey="count" nameKey="level" cx="50%" cy="50%" innerRadius={48} outerRadius={72} paddingAngle={5}>
                      {/* { loop-1: to mau tung lat cat theo bang mau ngu nghia } */}
                      {metrics.risk_distribution.map((entry, index) => (
                        <Cell key={`cell-${entry.level}-${index}`} fill={DONUT_COLORS[entry.level] || entry.color} stroke="#121A27" strokeWidth={2} />
                      ))}
                    </Pie>
                    <Tooltip
                      contentStyle={TOOLTIP_STYLE}
                      itemStyle={{ color: "#F1F5F9", fontWeight: 600, fontSize: "12px" }}
                      labelStyle={{ color: "#60B6DF", fontWeight: 600, fontSize: "12px" }}
                      formatter={(val: unknown, name: unknown) => [`${val} vụ việc`, formatRiskLevel(String(name))]}
                    />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="space-y-2 text-xs">
                {/* { loop-2: hien thi chu giai so luong vu viec theo tung muc rui ro } */}
                {metrics.risk_distribution.map((item) => (
                  <div key={item.level} className="flex items-center justify-between gap-2 px-3 py-2 rounded-lg bg-[#182233] border border-[#243247] min-w-0">
                    <span className="flex items-center gap-2 text-[#CBD5E1] font-semibold">
                      <span className="w-2 h-2 rounded-full" style={{ backgroundColor: DONUT_COLORS[item.level] || item.color }} />
                      {formatRiskLevel(item.level)}
                    </span>
                    <span className="font-sans font-bold text-[#F1F5F9] tabular-nums">
                      {item.count.toLocaleString("vi-VN")} vụ việc
                    </span>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
