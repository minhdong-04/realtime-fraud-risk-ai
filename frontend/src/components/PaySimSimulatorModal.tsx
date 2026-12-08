"use client";

import "@/lib/suppress-hydration";
import React, { useState, useEffect } from "react";
import { simulatePaySimTransactions } from "@/lib/api";
import { useNotification } from "@/components/NotificationProvider";
import { formatRiskLevel, formatVnd } from "@/lib/terminology";
import { RiskLevel } from "@/types/fraud.types";
import { X, Play, RefreshCw, CheckCircle2, AlertTriangle, ShieldCheck } from "lucide-react";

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
 * Hộp thoại mô phỏng dòng giao dịch PaySim, chấm điểm thời gian thực và đối chiếu nhãn gốc.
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
      showNotification(
        "success",
        "Hoàn tất mô phỏng PaySim",
        `Đã tạo ${data.processed_count} giao dịch. Độ chính xác mô hình: ${accuracyLabel}.`
      );
      if (onSuccess) onSuccess();
    } catch (err: unknown) {
      showNotification("error", "Lỗi mô phỏng", err instanceof Error ? err.message : "Không thể tải dữ liệu PaySim.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
      style={{ backgroundColor: "var(--overlay-bg)" }}
      onClick={(e) => { if (e.target === e.currentTarget && !loading) onClose(); }}
      suppressHydrationWarning
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="paysim-modal-title"
        className="relative w-full max-w-2xl bg-surface border border-border-strong rounded-lg p-6 shadow-modal space-y-5 overflow-hidden max-h-[90vh] flex flex-col"
      >
        <div className="flex items-start justify-between gap-4 border-b border-border-default pb-4">
          <div>
            <h2 id="paysim-modal-title" className="text-base font-bold text-text-primary">
              Mô phỏng và kiểm thử PaySim
            </h2>
            <p className="text-xs text-text-muted mt-0.5">
              Tạo giao dịch mẫu từ tập PaySim (2,77 triệu giao dịch) và đối chiếu nhãn thực tế
            </p>
          </div>
          <button
            type="button"
            onClick={() => { if (!loading) onClose(); }}
            disabled={loading}
            aria-label="Đóng hộp thoại"
            className="p-1.5 rounded-md hover:bg-hover text-text-muted hover:text-text-primary transition-colors cursor-pointer disabled:opacity-50"
          >
            <X className="w-4 h-4" strokeWidth={1.75} />
          </button>
        </div>

        <div className="space-y-4 text-xs">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="space-y-1.5">
              <span className="block font-semibold text-text-secondary">Số lượng giao dịch mô phỏng</span>
              <div className="flex gap-1.5">
                {[1, 5, 10, 20].map((num) => (
                  <button
                    key={num}
                    type="button"
                    disabled={loading}
                    aria-pressed={count === num}
                    onClick={() => setCount(num)}
                    className={`flex-1 py-1.5 rounded-md font-semibold font-mono tabular-nums border transition-colors cursor-pointer disabled:opacity-50 ${
                      count === num
                        ? "bg-accent border-accent text-white"
                        : "bg-inset border-border-default text-text-secondary hover:bg-hover hover:text-text-primary"
                    }`}
                  >
                    {num}
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-1.5">
              <span className="block font-semibold text-text-secondary">Chế độ mẫu dữ liệu</span>
              <div className="flex gap-1.5">
                <button
                  type="button"
                  disabled={loading}
                  aria-pressed={!fraudOnly}
                  onClick={() => setFraudOnly(false)}
                  className={`flex-1 py-1.5 rounded-md font-semibold border transition-colors cursor-pointer disabled:opacity-50 ${
                    !fraudOnly
                      ? "bg-accent border-accent text-white"
                      : "bg-inset border-border-default text-text-secondary hover:bg-hover hover:text-text-primary"
                  }`}
                >
                  Ngẫu nhiên
                </button>
                <button
                  type="button"
                  disabled={loading}
                  aria-pressed={fraudOnly}
                  onClick={() => setFraudOnly(true)}
                  className={`flex-1 py-1.5 rounded-md font-semibold border transition-colors cursor-pointer disabled:opacity-50 ${
                    fraudOnly
                      ? "bg-risk-high-fill border-risk-high-fill text-white"
                      : "bg-inset border-border-default text-text-secondary hover:bg-hover hover:text-text-primary"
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
            className="w-full py-2.5 rounded-md bg-accent hover:bg-accent-hover text-white font-semibold text-xs transition-colors flex items-center justify-center gap-2 disabled:opacity-50 cursor-pointer"
          >
            {loading ? (
              <><RefreshCw className="w-3.5 h-3.5 animate-spin" strokeWidth={1.75} /> Đang chạy mô phỏng PaySim...</>
            ) : (
              <><Play className="w-3.5 h-3.5" strokeWidth={1.75} /> Chạy mô phỏng {count} giao dịch PaySim</>
            )}
          </button>
        </div>

        {results.length > 0 && (
          <div className="space-y-3 overflow-y-auto flex-1 pr-1">
            <div className="px-3.5 py-2.5 rounded-md bg-risk-low-soft border border-risk-low-border flex items-center justify-between">
              <div className="flex items-center gap-2">
                <ShieldCheck className="w-4 h-4 text-risk-low shrink-0" strokeWidth={1.75} />
                <span className="text-xs text-text-primary">
                  Dự đoán đúng <strong className="font-mono tabular-nums text-risk-low">{correctCount}/{results.length}</strong> giao dịch PaySim
                </span>
              </div>
              <span className="text-sm font-bold font-mono text-risk-low tabular-nums">
                {typeof accuracy === "number" ? `${accuracy}%` : "N/A"}
              </span>
            </div>

            <div className="border border-border-default rounded-md divide-y divide-border-default">
              {/* { loop-1: kết xuất danh sách kết quả đối chiếu PaySim } */}
              {results.map((item, idx) => {
                const riskClass =
                  item.risk_level === "HIGH"
                    ? "bg-risk-high-soft text-risk-high border-risk-high-border"
                    : item.risk_level === "MEDIUM"
                    ? "bg-risk-medium-soft text-risk-medium border-risk-medium-border"
                    : "bg-risk-low-soft text-risk-low border-risk-low-border";
                return (
                  <div key={item.transaction_id || idx} className="px-3.5 py-2.5 space-y-1.5 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2 min-w-0">
                        <strong className="text-text-primary font-mono tabular-nums truncate">{item.transaction_id}</strong>
                        <span className="px-1.5 py-0.5 rounded bg-inset text-[11px] font-medium text-text-secondary">
                          {item.channel}
                        </span>
                      </div>
                      <span className="text-text-primary font-mono font-semibold tabular-nums shrink-0">
                        {formatVnd(item.amount || 0)}
                      </span>
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                      <span className="text-text-muted">
                        Nhãn gốc:{" "}
                        <strong className={item.is_fraud_label === 1 ? "text-risk-high" : "text-risk-low"}>
                          {item.ground_truth}
                        </strong>
                      </span>
                      <span className={`px-2 py-0.5 rounded font-semibold tabular-nums border ${riskClass}`}>
                        {formatRiskLevel(String(item.risk_level))} · {item.risk_score}
                      </span>
                      {item.is_correct ? (
                        <span className="text-risk-low font-semibold inline-flex items-center gap-1">
                          <CheckCircle2 className="w-3.5 h-3.5" strokeWidth={1.75} /> Đúng
                        </span>
                      ) : (
                        <span className="text-risk-high font-semibold inline-flex items-center gap-1">
                          <AlertTriangle className="w-3.5 h-3.5" strokeWidth={1.75} /> Lệch
                        </span>
                      )}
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
