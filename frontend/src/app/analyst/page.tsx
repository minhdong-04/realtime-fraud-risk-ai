"use client";

import "@/lib/suppress-hydration";
import React, { useEffect, useState, useCallback, useRef } from "react";
import { fetchFraudCases } from "@/lib/api";
import { FraudCase } from "@/types/fraud.types";
import { useNotification } from "@/components/NotificationProvider";
import { PaySimSimulatorModal } from "@/components/PaySimSimulatorModal";
import { FraudQueueTable } from "@/components/FraudQueueTable";
import { useFraudCasesWebSocket } from "@/hooks/useFraudCasesWebSocket";
import { formatCaseStatus, formatRiskFilter, formatRiskLevel } from "@/lib/terminology";
import { RefreshCw, ShieldAlert, Filter, Zap, Wifi } from "lucide-react";

/**
 * {
 *   func   : AnalystQueuePage
 *   desc   : Hang doi tham dinh giao dich rui ro cho Chuyen vien (Cursor Keyset & Live WebSocket)
 *   input  : None
 *   output : JSX.Element
 *   loop   : 2 loops — danh sach bo loc muc rui ro & trang thai
 * }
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
  const [simulatorOpen, setSimulatorOpen] = useState(false);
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
    <div className="space-y-6" suppressHydrationWarning>
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-5 surface-card p-6 rounded-xl">
        <div className="flex items-start sm:items-center gap-3.5">
          <div className="w-10 h-10 rounded-lg bg-[#182233] border border-[#243247] flex items-center justify-center shrink-0">
            <ShieldAlert className="w-5 h-5 text-[#60B6DF]" strokeWidth={1.75} />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="text-xl sm:text-2xl font-bold text-[#F1F5F9]">Hàng đợi thẩm định</h1>
              <span
                className={`inline-flex items-center gap-1.5 text-[11px] font-medium px-2.5 py-0.5 rounded-md border ${
                  wsLive
                    ? "bg-[#047857]/20 text-[#4ADE9E] border-[#4ADE9E]/40"
                    : "bg-[#182233] text-[#94A3B8] border-[#243247]"
                }`}
              >
                <Wifi className="w-3 h-3" strokeWidth={1.75} />
                {wsLive ? "Kết nối trực tiếp" : "Ngoại tuyến"}
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-2.5 mt-1.5 text-xs text-[#94A3B8] tabular-nums">
              <span className="font-mono text-[11px] font-semibold text-[#4ADE9E] bg-[#047857]/15 px-2 py-0.5 rounded-md border border-[#4ADE9E]/30">
                Cursor Keyset O(1)
              </span>
              <span>
                Tổng số: <strong className="text-[#F1F5F9]">{totalCount}</strong> vụ việc trong cơ sở dữ liệu
              </span>
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <div
            role="group"
            aria-label="Lọc theo mức độ rủi ro"
            className="flex items-center bg-[#182233] p-1 rounded-lg border border-[#243247]"
          >
            <Filter className="w-3.5 h-3.5 text-[#60B6DF] ml-2 mr-1.5" strokeWidth={1.75} />
            {/* { loop-1: bo loc muc do rui ro } */}
            {["ALL", "HIGH", "MEDIUM", "LOW"].map((lvl) => (
              <button
                key={lvl}
                type="button"
                aria-pressed={levelFilter === lvl}
                onClick={() => setLevelFilter(lvl)}
                className={`px-2.5 py-1 rounded-md text-xs font-semibold transition-colors cursor-pointer ${
                  levelFilter === lvl
                    ? "bg-[#0E7490] text-white"
                    : "text-[#94A3B8] hover:text-[#F1F5F9]"
                }`}
              >
                {formatRiskFilter(lvl)}
              </button>
            ))}
          </div>

          <div
            role="group"
            aria-label="Lọc theo trạng thái vụ việc"
            className="flex items-center bg-[#182233] p-1 rounded-lg border border-[#243247]"
          >
            {/* { loop-2: bo loc trang thai xu ly } */}
            {["OPEN", "UNDER_REVIEW", "CLOSED", "ALL"].map((st) => (
              <button
                key={st}
                type="button"
                aria-pressed={statusFilter === st}
                onClick={() => setStatusFilter(st)}
                className={`px-2.5 py-1 rounded-md text-xs font-semibold transition-colors cursor-pointer ${
                  statusFilter === st
                    ? "bg-[#4338CA] text-white"
                    : "text-[#94A3B8] hover:text-[#F1F5F9]"
                }`}
              >
                {formatCaseStatus(st)}
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={() => setSimulatorOpen(true)}
            className="flex items-center gap-1.5 px-3.5 py-2 bg-[#0E7490] hover:bg-[#155E75] text-white rounded-lg text-xs font-semibold transition-colors cursor-pointer"
          >
            <Zap className="w-3.5 h-3.5" strokeWidth={1.75} /> Chạy mô phỏng PaySim
          </button>

          <button
            type="button"
            onClick={handleResetCursor}
            disabled={loading}
            className="flex items-center gap-1.5 px-3.5 py-2 bg-[#182233] hover:bg-[#1E2B40] text-[#F1F5F9] border border-[#5B7192] rounded-lg text-xs font-semibold transition-colors disabled:opacity-50 cursor-pointer"
          >
            <RefreshCw className={`w-3.5 h-3.5 text-[#60B6DF] ${loading ? "animate-spin" : ""}`} strokeWidth={1.75} />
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

      <PaySimSimulatorModal
        isOpen={simulatorOpen}
        onClose={() => setSimulatorOpen(false)}
        onSuccess={() => handleResetCursor()}
      />
    </div>
  );
}
