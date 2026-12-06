"use client";

import "@/lib/suppress-hydration";
import React, { useState, useEffect } from "react";
import { simulatePaySimTransactions } from "@/lib/api";
import { useNotification } from "@/components/NotificationProvider";
import { formatRiskLevel } from "@/lib/terminology";
import { RiskLevel } from "@/types/fraud.types";
import {
  Zap, X, Play, RefreshCw, CheckCircle2, AlertTriangle, ShieldCheck
} from "lucide-react";

interface PaySimSimulatorModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess?: () => void;
}

interface PaySimResultItem {
  transaction_id: string;
  channel: string;
  amount: number;
  is_fraud_label: number;
  ground_truth: string;
  risk_level: RiskLevel | string;
  risk_score: number;
  is_correct: boolean;
}

interface PaySimResponse {
  processed_count: number;
  accuracy_percentage?: number;
  correct_count?: number;
  transactions?: PaySimResultItem[];
}

/**
 * {
 *   func   : PaySimSimulatorModal
 *   desc   : Modal ban dong giao dich PaySim, cham diem AI va kiem thu do chinh xac so voi Ground Truth
 *   input  : isOpen (boolean), onClose (function), onSuccess (function)
 *   output : JSX.Element
 *   loop   : 1 loop — duyet danh sach ket qua giao dich vua ban
 * }
 */
export function PaySimSimulatorModal({ isOpen, onClose, onSuccess }: PaySimSimulatorModalProps) {
  const [count, setCount] = useState<number>(5);
  const [fraudOnly, setFraudOnly] = useState<boolean>(false);
  const [loading, setLoading] = useState<boolean>(false);
  const [results, setResults] = useState<PaySimResultItem[]>([]);
  const [accuracy, setAccuracy] = useState<number | null>(null);
  const [correctCount, setCorrectCount] = useState<number>(0);

  const { showNotification } = useNotification();

  useEffect(() => {
    if (!isOpen) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !loading) onClose();
    };
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, loading, onClose]);

  if (!isOpen) return null;

  const handleSimulate = async () => {
    setLoading(true);
    setResults([]);
    setAccuracy(null);
    try {
      const data = (await simulatePaySimTransactions(count, fraudOnly)) as PaySimResponse;
      const items = data.transactions || [];
      const hasValidAccuracy = typeof data.accuracy_percentage === "number";
      const accuracyLabel = hasValidAccuracy ? `${data.accuracy_percentage}%` : "N/A";
      setResults(items);
      setAccuracy(hasValidAccuracy ? data.accuracy_percentage! : null);
      setCorrectCount(data.correct_count ?? items.length);
      showNotification("success", "Hoàn tất mô phỏng PaySim", `Đã tạo ${data.processed_count} giao dịch. Độ chính xác mô hình: ${accuracyLabel}.`);
      if (onSuccess) onSuccess();
    } catch (err: unknown) {
      showNotification("error", "Lỗi mô phỏng", err instanceof Error ? err.message : "Không thể tải dữ liệu PaySim.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#0B111B]/80"
      onClick={(e) => { if (e.target === e.currentTarget && !loading) onClose(); }}
      suppressHydrationWarning
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="paysim-modal-title"
        className="relative w-full max-w-2xl bg-[#121A27] border border-[#334764] rounded-xl p-6 sm:p-7 shadow-[0_12px_28px_-6px_rgba(0,0,0,0.55)] space-y-5 overflow-hidden max-h-[90vh] flex flex-col"
      >
        {/* Header */}
        <div className="flex items-center justify-between border-b border-[#243247] pb-4">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-[#182233] border border-[#243247] flex items-center justify-center">
              <Zap className="w-5 h-5 text-[#60B6DF]" strokeWidth={1.75} />
            </div>
            <div>
              <h2 id="paysim-modal-title" className="text-lg font-bold text-[#F1F5F9]">Mô phỏng và kiểm thử PaySim</h2>
              <p className="text-xs text-[#94A3B8]">Tạo giao dịch mẫu từ tập PaySim (2,77 triệu giao dịch) và đối chiếu nhãn thực tế</p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => { if (!loading) onClose(); }}
            disabled={loading}
            aria-label="Đóng hộp thoại"
            className="p-2 rounded-lg bg-[#182233] hover:bg-[#1E2B40] border border-[#5B7192] text-[#94A3B8] hover:text-[#F1F5F9] transition-colors cursor-pointer disabled:opacity-50"
          >
            <X className="w-4 h-4" strokeWidth={1.75} />
          </button>
        </div>

        {/* Controls */}
        <div className="space-y-4 text-xs">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="space-y-2">
              <span className="block font-semibold text-[#CBD5E1]">Số lượng giao dịch mô phỏng:</span>
              <div className="flex gap-2">
                {[1, 5, 10, 20].map((num) => (
                  <button
                    key={num}
                    type="button"
                    disabled={loading}
                    aria-pressed={count === num}
                    onClick={() => setCount(num)}
                    className={`flex-1 py-2 rounded-lg font-semibold tabular-nums border transition-colors cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed ${
                      count === num
                        ? "bg-[#0E7490] border-[#60B6DF]/50 text-white"
                        : "bg-[#182233] border-[#5B7192] text-[#CBD5E1] hover:bg-[#1E2B40] hover:text-[#F1F5F9]"
                    }`}
                  >
                    {num} GD
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-2">
              <span className="block font-semibold text-[#CBD5E1]">Chế độ mẫu dữ liệu PaySim:</span>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={loading}
                  aria-pressed={!fraudOnly}
                  onClick={() => setFraudOnly(false)}
                  className={`flex-1 py-2 rounded-lg font-semibold border transition-colors cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed ${
                    !fraudOnly
                      ? "bg-[#4338CA] border-[#A5B4FC]/40 text-white"
                      : "bg-[#182233] border-[#5B7192] text-[#CBD5E1] hover:bg-[#1E2B40] hover:text-[#F1F5F9]"
                  }`}
                >
                  Ngẫu nhiên
                </button>
                <button
                  type="button"
                  disabled={loading}
                  aria-pressed={fraudOnly}
                  onClick={() => setFraudOnly(true)}
                  className={`flex-1 py-2 rounded-lg font-semibold border transition-colors cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed ${
                    fraudOnly
                      ? "bg-[#BE123C] border-[#F28B9C]/40 text-white"
                      : "bg-[#182233] border-[#5B7192] text-[#CBD5E1] hover:bg-[#1E2B40] hover:text-[#F1F5F9]"
                  }`}
                >
                  Chỉ gian lận
                </button>
              </div>
            </div>
          </div>

          <button
            type="button"
            onClick={handleSimulate}
            disabled={loading}
            className="w-full py-3 rounded-lg bg-[#0E7490] hover:bg-[#155E75] text-white font-semibold text-xs transition-colors flex items-center justify-center gap-2 disabled:opacity-50 cursor-pointer"
          >
            {loading ? (
              <><RefreshCw className="w-4 h-4 animate-spin" strokeWidth={1.75} /> Đang chạy mô phỏng PaySim và chấm điểm AI...</>
            ) : (
              <><Play className="w-4 h-4" strokeWidth={1.75} /> Chạy mô phỏng {count} giao dịch PaySim</>
            )}
          </button>
        </div>

        {/* Results Stream Area */}
        {results.length > 0 && (
          <div className="space-y-3 overflow-y-auto flex-1 pr-1">
            <div className="p-3.5 rounded-xl bg-[#047857]/15 border border-[#4ADE9E]/35 flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <ShieldCheck className="w-5 h-5 text-[#4ADE9E]" strokeWidth={1.75} />
                <div>
                  <div className="text-xs font-bold text-[#F1F5F9]">Độ chính xác mô hình trong đợt kiểm thử này:</div>
                  <div className="text-[11px] text-[#CBD5E1] tabular-nums">
                    Dự đoán đúng <strong className="text-[#4ADE9E]">{correctCount}/{results.length}</strong> giao dịch PaySim
                  </div>
                </div>
              </div>
              <div className="text-lg font-bold text-[#4ADE9E] tabular-nums">
                {typeof accuracy === "number" ? `${accuracy}%` : "N/A"}
              </div>
            </div>

            <div className="space-y-2">
              {/* { loop-1: duyet danh sach ket qua } */}
              {results.map((item, idx) => {
                const riskClass =
                  item.risk_level === "HIGH"
                    ? "bg-[#BE123C]/20 text-[#F28B9C] border-[#F28B9C]/40"
                    : item.risk_level === "MEDIUM"
                    ? "bg-[#F3C669]/15 text-[#F3C669] border-[#F3C669]/40"
                    : "bg-[#047857]/20 text-[#4ADE9E] border-[#4ADE9E]/40";
                return (
                  <div key={item.transaction_id || idx} className="p-3.5 rounded-lg bg-[#182233] border border-[#243247] space-y-2 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2 min-w-0">
                        <strong className="text-[#F1F5F9] font-mono tabular-nums truncate">{item.transaction_id}</strong>
                        <span className="px-2 py-0.5 rounded-md bg-[#121A27] border border-[#243247] text-[11px] text-[#CBD5E1]">
                          {item.channel}
                        </span>
                      </div>
                      <span className="text-[#60B6DF] font-semibold tabular-nums shrink-0">
                        {(item.amount || 0).toLocaleString("vi-VN")} VND
                      </span>
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-[#243247]">
                      <div className="flex items-center gap-1.5 text-[11px]">
                        <span className="text-[#94A3B8]">Nhãn gốc:</span>
                        <strong className={item.is_fraud_label === 1 ? "text-[#F28B9C]" : "text-[#4ADE9E]"}>
                          {item.ground_truth}
                        </strong>
                      </div>

                      <div className="flex items-center gap-1.5">
                        <span className="text-[#94A3B8] text-[11px]">AI dự đoán:</span>
                        <span className={`px-2 py-0.5 rounded-md text-[11px] font-semibold tabular-nums border ${riskClass}`}>
                          {formatRiskLevel(String(item.risk_level))} · {item.risk_score}
                        </span>
                      </div>

                      <div className="text-[11px]">
                        {item.is_correct ? (
                          <span className="text-[#4ADE9E] font-semibold flex items-center gap-1">
                            <CheckCircle2 className="w-3.5 h-3.5" strokeWidth={1.75} /> Đúng
                          </span>
                        ) : (
                          <span className="text-[#F28B9C] font-semibold flex items-center gap-1">
                            <AlertTriangle className="w-3.5 h-3.5" strokeWidth={1.75} /> Lệch
                          </span>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
