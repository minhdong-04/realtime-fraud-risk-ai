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
import { AlertOctagon, Download, RefreshCw } from "lucide-react";

/**
 * Bảng điều hành KPI gian lận 14 ngày gần nhất, tỷ lệ cảnh báo sai FPR và phân bố rủi ro giao dịch.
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
      <div className="space-y-5 min-w-0" aria-busy="true" aria-label="Đang tải dữ liệu bảng điều hành">
        <div className="border-b border-border-default pb-4 flex items-center justify-between gap-4">
          <div className="space-y-2">
            <div className="h-6 w-52 rounded bg-inset animate-pulse" />
            <div className="h-4 w-72 rounded bg-inset animate-pulse" />
          </div>
          <div className="h-9 w-36 rounded bg-inset animate-pulse shrink-0" />
        </div>
        <div className="surface-card rounded-lg grid grid-cols-1 sm:grid-cols-3 divide-y sm:divide-y-0 sm:divide-x divide-border-default">
          {/* { loop-1: khung xương tải 3 chỉ số KPI } */}
          {[1, 2, 3].map((item) => (
            <div key={item} className="p-5 space-y-2.5">
              <div className="h-3.5 w-32 rounded bg-inset animate-pulse" />
              <div className="h-8 w-24 rounded bg-inset animate-pulse" />
              <div className="h-3 w-40 rounded bg-inset animate-pulse" />
            </div>
          ))}
        </div>
        <p className="text-center text-xs text-text-muted">Đang tải dữ liệu bảng điều hành...</p>
      </div>
    );
  }

  if (errorMsg || !metrics) {
    return (
      <div className="surface-card rounded-lg p-8 text-center space-y-4 max-w-lg mx-auto">
        <AlertOctagon className="w-7 h-7 text-risk-high mx-auto" strokeWidth={1.75} />
        <div className="space-y-1">
          <h1 className="text-base font-bold text-text-primary">Không thể tải bảng điều hành rủi ro</h1>
          <p className="text-sm text-risk-high">{errorMsg || "Không thể tải dữ liệu chỉ số từ máy chủ."}</p>
        </div>
        <button
          type="button"
          onClick={() => loadMetrics(false)}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md bg-accent hover:bg-accent-hover text-white text-xs font-semibold transition-colors cursor-pointer"
        >
          <RefreshCw className="w-3.5 h-3.5" strokeWidth={1.75} /> Thử tải lại
        </button>
      </div>
    );
  }

  const fraudOk = metrics.fraud_rate <= 2.0;
  const fpOk = metrics.fp_rate <= 8.0;

  return (
    <div className="space-y-5 min-w-0">
      <div className="border-b border-border-default pb-4 flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div className="space-y-1 min-w-0">
          <h1 className="text-xl font-bold text-text-primary">Bảng điều hành rủi ro</h1>
          <p className="text-xs text-text-muted tabular-nums">
            Thống kê 14 ngày gần nhất ·{" "}
            <strong className="font-mono text-text-primary">{metrics.total_transactions.toLocaleString("vi-VN")}</strong> giao dịch đã chấm điểm
          </p>
        </div>

        {canExportCsv && (
          <button
            type="button"
            onClick={handleExportCSV}
            disabled={exporting}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-accent hover:bg-accent-hover text-white rounded-md text-xs font-semibold transition-colors disabled:opacity-50 cursor-pointer w-fit"
          >
            <Download className="w-3.5 h-3.5" strokeWidth={1.75} />
            {exporting ? "Đang xuất CSV..." : "Xuất báo cáo CSV"}
          </button>
        )}
      </div>

      <div className="surface-card rounded-lg grid grid-cols-1 sm:grid-cols-3 divide-y sm:divide-y-0 sm:divide-x divide-border-default">
        <div className="p-5 space-y-1.5 min-w-0">
          <div className="text-xs font-semibold text-text-muted">Tỷ lệ gian lận tổng thể</div>
          <div className="text-3xl font-bold font-sans tabular-nums text-text-primary">
            {formatViNumber(metrics.fraud_rate, 2)}%
          </div>
          <div className={`text-xs font-medium tabular-nums ${fraudOk ? "text-risk-low" : "text-risk-medium"}`}>
            {fraudOk ? "Đạt mục tiêu (≤ 2,0%)" : "Cao hơn mục tiêu (≤ 2,0%)"}
          </div>
        </div>

        <div className="p-5 space-y-1.5 min-w-0">
          <div className="text-xs font-semibold text-text-muted flex items-center gap-1.5">
            <span>Tỷ lệ cảnh báo sai (FPR)</span>
            <TermTooltip text={TERM_TOOLTIPS.fpr} label="Giải thích tỷ lệ cảnh báo sai FPR" align="left" />
          </div>
          <div className={`text-3xl font-bold font-sans tabular-nums ${fpOk ? "text-text-primary" : "text-risk-medium"}`}>
            {formatViNumber(metrics.fp_rate, 2)}%
          </div>
          <div className={`text-xs font-medium tabular-nums ${fpOk ? "text-risk-low" : "text-risk-medium"}`}>
            {fpOk ? "Đạt mục tiêu (≤ 8,0%)" : "Cao hơn mục tiêu (≤ 8,0%)"}
          </div>
        </div>

        <div className="p-5 space-y-1.5 min-w-0">
          <div className="text-xs font-semibold text-text-muted">Vụ việc đã rà soát hôm nay</div>
          <div className="text-3xl font-bold font-sans tabular-nums text-text-primary">
            {metrics.cases_reviewed_today.toLocaleString("vi-VN")}
          </div>
          <div className="text-xs text-text-muted tabular-nums">
            Tổng vụ việc cần rà soát: <strong className="font-mono text-text-secondary">{metrics.total_cases.toLocaleString("vi-VN")}</strong> · Mục tiêu ≤ 5 phút/vụ
          </div>
        </div>
      </div>

      <ManagerAnalyticsCharts trend={metrics.trend} riskDistribution={metrics.risk_distribution} />
    </div>
  );
}
