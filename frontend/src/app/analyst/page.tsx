"use client";

import "@/lib/suppress-hydration";
import React, { useEffect, useState, useCallback, useRef } from "react";
import { fetchFraudCases } from "@/lib/api";
import { FraudCase } from "@/types/fraud.types";
import { useNotification } from "@/components/NotificationProvider";
import { FraudQueueTable } from "@/components/FraudQueueTable";
import { useFraudCasesWebSocket } from "@/hooks/useFraudCasesWebSocket";
import { formatCaseStatus, formatRiskFilter, formatRiskLevel } from "@/lib/terminology";
import { RefreshCw } from "lucide-react";

/**
 * Hàng đợi rà soát giao dịch rủi ro theo phân trang Keyset Cursor và cập nhật trực tiếp qua WebSocket.
 */
export default function AnalystQueuePage() {
  const [cases, setCases] = useState<FraudCase[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState("");
  const [levelFilter, setLevelFilter] = useState<string>("ALL");
  const [statusFilter, setStatusFilter] = useState<string>("OPEN");
  const [currentCursor, setCurrentCursor] = useState<string | null>(null);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [hasMore, setHasMore] = useState(false);
  const [cursorHistory, setCursorHistory] = useState<(string | null)[]>([]);
  const [totalCount, setTotalCount] = useState(0);
  const currentCursorRef = useRef<string | null>(null);

  const { showNotification } = useNotification();

  const loadData = useCallback(
    async (cursor: string | null = null, isManual = false) => {
      setLoading(true);
      setErrorMsg("");
      try {
        const res = await fetchFraudCases(levelFilter, statusFilter, cursor, 15);
        setCases(res.items);
        setNextCursor(res.next_cursor);
        setHasMore(res.has_more);
        setTotalCount(res.total_count || res.items.length);
        setCurrentCursor(cursor);
        currentCursorRef.current = cursor;
        if (isManual) {
          showNotification("info", "Đã đồng bộ hàng đợi", `Đã tải lại ${res.items.length} vụ việc rủi ro.`);
        }
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : "Không thể kết nối đến máy chủ API.";
        setErrorMsg(msg);
        showNotification("error", "Lỗi đồng bộ", msg);
      } finally {
        setLoading(false);
      }
    },
    [levelFilter, statusFilter, showNotification]
  );

  useEffect(() => {
    setCursorHistory([]);
    loadData(null, false);
  }, [levelFilter, statusFilter, loadData]);

  useEffect(() => {
    const handlePaySimUpdated = () => {
      setCursorHistory([]);
      loadData(null, false);
    };
    window.addEventListener("sentinel:paysim-updated", handlePaySimUpdated);
    return () => window.removeEventListener("sentinel:paysim-updated", handlePaySimUpdated);
  }, [loadData]);

  const handleWsCase = useCallback(
    (msg: { transaction_id?: string; risk_score?: number; risk_level?: string }) => {
      showNotification(
        "warning",
        "Vụ việc rủi ro mới",
        `Giao dịch ${msg.transaction_id} — ${formatRiskLevel(msg.risk_level)} · ${msg.risk_score}`
      );
      if (currentCursorRef.current === null) {
        loadData(null, false);
      }
    },
    [loadData, showNotification]
  );
  const wsLive = useFraudCasesWebSocket(handleWsCase);

  const handleNextPage = () => {
    if (!nextCursor || !hasMore) return;
    setCursorHistory((prev) => [...prev, currentCursor]);
    loadData(nextCursor, false);
  };

  const handlePrevPage = () => {
    if (cursorHistory.length === 0) return;
    const prevCursor = cursorHistory[cursorHistory.length - 1];
    setCursorHistory((prev) => prev.slice(0, prev.length - 1));
    loadData(prevCursor, false);
  };

  const handleResetCursor = () => {
    setCursorHistory([]);
    loadData(null, true);
  };

  const handleResetFilters = () => {
    setLevelFilter("ALL");
    setStatusFilter("ALL");
  };

  return (
    <div className="space-y-5" suppressHydrationWarning>
      <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-4 border-b border-border-default pb-4">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-xl font-bold text-text-primary">Hàng đợi rà soát</h1>
            <span className="inline-flex items-center gap-1.5 text-xs font-medium text-text-muted">
              <span
                aria-hidden="true"
                className={`w-2 h-2 rounded-full ${wsLive ? "bg-accent" : "bg-border-strong"}`}
              />
              {wsLive ? "Đang cập nhật trực tiếp" : "Ngoại tuyến"}
            </span>
          </div>
          <p className="text-xs text-text-muted tabular-nums">
            Khớp bộ lọc ({formatCaseStatus(statusFilter)}):{" "}
            <strong className="text-text-primary font-mono">{totalCount.toLocaleString("vi-VN")}</strong> vụ việc
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div
            role="group"
            aria-label="Lọc theo mức độ rủi ro"
            className="inline-flex items-center bg-inset p-0.5 rounded-md border border-border-default"
          >
            {/* { loop-1: bộ lọc mức độ rủi ro } */}
            {["ALL", "HIGH", "MEDIUM", "LOW"].map((lvl) => (
              <button
                key={lvl}
                type="button"
                aria-pressed={levelFilter === lvl}
                onClick={() => setLevelFilter(lvl)}
                className={`px-2.5 py-1 rounded text-xs font-semibold transition-colors cursor-pointer ${
                  levelFilter === lvl
                    ? "bg-accent text-white"
                    : "text-text-secondary hover:text-text-primary"
                }`}
              >
                {formatRiskFilter(lvl)}
              </button>
            ))}
          </div>

          <div
            role="group"
            aria-label="Lọc theo trạng thái vụ việc"
            className="inline-flex items-center bg-inset p-0.5 rounded-md border border-border-default"
          >
            {/* { loop-2: bộ lọc trạng thái xử lý } */}
            {["OPEN", "ASSIGNED", "UNDER_REVIEW", "CLOSED", "ALL"].map((st) => (
              <button
                key={st}
                type="button"
                aria-pressed={statusFilter === st}
                onClick={() => setStatusFilter(st)}
                className={`px-2.5 py-1 rounded text-xs font-semibold transition-colors cursor-pointer ${
                  statusFilter === st
                    ? "bg-accent text-white"
                    : "text-text-secondary hover:text-text-primary"
                }`}
              >
                {formatCaseStatus(st)}
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={handleResetCursor}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-surface hover:bg-hover text-text-primary border border-border-strong rounded-md text-xs font-semibold transition-colors disabled:opacity-50 cursor-pointer"
          >
            <RefreshCw className={`w-3.5 h-3.5 text-text-muted ${loading ? "animate-spin" : ""}`} strokeWidth={1.75} />
            Làm mới
          </button>
        </div>
      </div>

      <FraudQueueTable
        cases={cases}
        loading={loading}
        errorMsg={errorMsg}
        pageNumber={cursorHistory.length + 1}
        hasPrev={cursorHistory.length > 0}
        hasMore={hasMore}
        hasActiveFilters={levelFilter !== "ALL" || statusFilter !== "ALL"}
        onPrevPage={handlePrevPage}
        onNextPage={handleNextPage}
        onRetry={() => loadData(currentCursor, false)}
        onResetFilters={handleResetFilters}
      />
    </div>
  );
}
