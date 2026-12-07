"use client";

import "@/lib/suppress-hydration";
import React, { useEffect, useState, useCallback, useRef } from "react";
import { exportAnalyticsCsv, fetchDashboardMetrics } from "@/lib/api";
import { useAuth } from "@/components/AuthProvider";
import { DashboardMetrics } from "@/types/fraud.types";
import { formatViNumber, TERM_TOOLTIPS } from "@/lib/terminology";
import { TermTooltip } from "@/components/TermTooltip";
import { ManagerAnalyticsCharts } from "@/components/ManagerAnalyticsCharts";
import { useNotification } from "@/components/NotificationProvider";
import { BarChart3, TrendingUp, AlertOctagon, CheckSquare, Download, Activity, RefreshCw } from "lucide-react";

/**
 * {
 *   func   : ManagerDashboardPage
 *   desc   : Bang dieu hanh thong ke KPI gian lan, xu huong 14 ngay (%) va phan bo muc rui ro (%)
 *   input  : None
 *   output : JSX.Element
 *   loop   : 1 loop — khung tai trang skeleton 3 the KPI
 * }
 */
export default function ManagerDashboardPage() {
  const [metrics, setMetrics] = useState<DashboardMetrics | null>(null);
  const metricsRef = useRef<DashboardMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const { showNotification } = useNotification();
  const { user } = useAuth();
  const canExportCsv = user?.role === "MANAGER" || user?.role === "ML_ENGINEER";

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
        const msg = err instanceof Error ? err.message : "Không thể tải dữ liệu từ máy chủ API.";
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
    if (!canExportCsv) return;
    setExporting(true);
    try {
      showNotification("info", "Đang xuất báo cáo", "Đang kết xuất dữ liệu thống kê tổng hợp sang định dạng CSV...");
      const blob = await exportAnalyticsCsv(30);
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "fraud_summary_report.csv";
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
      showNotification("success", "Xuất tệp thành công", "Đã tải xuống tệp fraud_summary_report.csv.");
    } catch (err: unknown) {
      showNotification("error", "Lỗi xuất tệp", err instanceof Error ? err.message : "Không thể kết xuất dữ liệu báo cáo CSV.");
    } finally {
      setExporting(false);
    }
  };

  if (loading) {
    return (
      <div className="space-y-6 min-w-0" aria-busy="true" aria-label="Đang tải dữ liệu bảng điều hành">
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

  const fraudOk = metrics.fraud_rate <= 2.0;
  const fpOk = metrics.fp_rate <= 8.0;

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
              Thống kê 14 ngày gần nhất: tỷ lệ gian lận, hiệu suất thẩm định ({metrics.total_transactions.toLocaleString("vi-VN")} giao dịch)
            </p>
          </div>
        </div>

        {canExportCsv && (
          <button
            type="button"
            onClick={handleExportCSV}
            disabled={exporting}
            className="inline-flex items-center gap-2 px-4 py-2.5 bg-[#0E7490] hover:bg-[#155E75] text-white rounded-lg text-xs font-semibold transition-colors disabled:opacity-50 cursor-pointer w-fit"
          >
            <Download className="w-4 h-4" strokeWidth={1.75} />
            {exporting ? "Đang xuất CSV..." : "Xuất báo cáo CSV"}
          </button>
        )}
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-5">
        <div className="surface-card rounded-xl p-6 space-y-2 min-w-0">
          <div className="flex items-center justify-between gap-2 text-[#94A3B8] text-xs font-semibold">
            <span>Tỷ lệ gian lận tổng thể</span>
            <AlertOctagon className="w-4 h-4 text-[#F28B9C] shrink-0" strokeWidth={1.75} />
          </div>
          <div className={`text-3xl font-bold font-sans tabular-nums ${fraudOk ? "text-[#F1F5F9]" : "text-[#F28B9C]"}`}>
            {formatViNumber(metrics.fraud_rate, 2)}%
          </div>
          <div className={`text-xs flex items-center gap-1.5 font-semibold tabular-nums ${fraudOk ? "text-[#4ADE9E]" : "text-[#F28B9C]"}`}>
            <TrendingUp className="w-3.5 h-3.5 shrink-0" strokeWidth={1.75} />
            {fraudOk ? "Đạt mục tiêu: ≤ 2,0%" : "Vượt mục tiêu: ≤ 2,0%"}
          </div>
        </div>

        <div className="surface-card rounded-xl p-6 space-y-2 min-w-0">
          <div className="flex items-center justify-between gap-2 text-[#94A3B8] text-xs font-semibold">
            <span className="flex items-center gap-1.5">
              <span>Tỷ lệ cảnh báo sai (FPR)</span>
              <TermTooltip text={TERM_TOOLTIPS.fpr} label="Giải thích tỷ lệ cảnh báo sai" align="left" />
            </span>
            <Activity className={`w-4 h-4 shrink-0 ${fpOk ? "text-[#60B6DF]" : "text-[#F28B9C]"}`} strokeWidth={1.75} />
          </div>
          <div className={`text-3xl font-bold font-sans tabular-nums ${fpOk ? "text-[#4ADE9E]" : "text-[#F28B9C]"}`}>
            {formatViNumber(metrics.fp_rate, 2)}%
          </div>
          <div className={`text-xs font-semibold tabular-nums ${fpOk ? "text-[#4ADE9E]" : "text-[#F28B9C]"}`}>
            {fpOk ? "Đạt mục tiêu: ≤ 8,0%" : "Vượt mục tiêu: ≤ 8,0%"}
          </div>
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
            Tổng vụ việc: {metrics.total_cases.toLocaleString("vi-VN")} • Mục tiêu xử lý: ≤ 5 phút/vụ việc
          </div>
        </div>
      </div>

      <ManagerAnalyticsCharts trend={metrics.trend} riskDistribution={metrics.risk_distribution} />
    </div>
  );
}
