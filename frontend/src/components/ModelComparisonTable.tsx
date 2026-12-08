"use client";

import React from "react";
import { ModelVersion } from "@/types/fraud.types";
import { formatModelStatus, formatUsd, formatViNumber, TERM_TOOLTIPS } from "@/lib/terminology";
import { TermTooltip } from "@/components/TermTooltip";
import { AlertTriangle, ArrowUpRight, Lock, RefreshCw } from "lucide-react";

interface Props {
  models: ModelVersion[];
  loading: boolean;
  errorMsg: string | null;
  isMLEngineer: boolean;
  busyVersion: string | null;
  promoting: boolean;
  onReload: () => void;
  onToggleShadow: (version: string) => void;
  onRequestActivate: (version: string, mode: "promote" | "rollback") => void;
}

/**
 * Bảng so sánh phiên bản mô hình với các cột số căn phải dạng monospace, công tắc Shadow và nút kích hoạt có kiểm toán.
 */
export function ModelComparisonTable({
  models,
  loading,
  errorMsg,
  isMLEngineer,
  busyVersion,
  promoting,
  onReload,
  onToggleShadow,
  onRequestActivate,
}: Props) {
  return (
    <section aria-label="So sánh phiên bản mô hình" className="surface-card rounded-lg overflow-hidden">
      <div className="px-5 py-4 border-b border-border-default">
        <h2 className="text-sm font-bold text-text-primary">So sánh các phiên bản mô hình</h2>
        <p className="text-xs text-text-muted mt-0.5 tabular-nums">
          Tập kiểm thử IEEE-CIS (118.108 giao dịch) · 20 đặc trưng online (Entity-Graph) · Ngưỡng tối ưu chi phí τ = 0,01
        </p>
      </div>

      {loading ? (
        <div className="p-5 space-y-2.5" aria-busy="true">
          {[1, 2, 3].map((row) => <div key={row} className="h-10 rounded bg-inset animate-pulse" />)}
          <p className="text-center text-xs text-text-muted pt-1">Đang tải danh sách phiên bản mô hình...</p>
        </div>
      ) : errorMsg ? (
        <div className="p-8 text-center space-y-3">
          <AlertTriangle className="w-5 h-5 text-risk-high mx-auto" strokeWidth={1.75} />
          <p className="text-sm text-risk-high font-semibold">{errorMsg}</p>
          <button
            type="button"
            onClick={onReload}
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-md bg-accent hover:bg-accent-hover text-white text-xs font-semibold transition-colors cursor-pointer"
          >
            <RefreshCw className="w-3.5 h-3.5" strokeWidth={1.75} /> Thử tải lại
          </button>
        </div>
      ) : models.length === 0 ? (
        <div className="p-8 text-center space-y-3">
          <p className="text-sm text-text-muted">Chưa có phiên bản mô hình nào được đăng ký.</p>
          <button
            type="button"
            onClick={onReload}
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-md bg-surface hover:bg-hover border border-border-strong text-text-primary text-xs font-semibold transition-colors cursor-pointer"
          >
            <RefreshCw className="w-3.5 h-3.5" strokeWidth={1.75} /> Tải lại danh sách
          </button>
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs text-text-secondary">
            <thead className="bg-inset text-[11px] uppercase tracking-wider text-text-muted font-semibold border-b border-border-default whitespace-nowrap">
              <tr>
                <th scope="col" className="px-4 py-2.5">Phiên bản</th>
                <th scope="col" className="px-4 py-2.5">Trạng thái</th>
                <th scope="col" className="px-4 py-2.5 text-right">PR-AUC</th>
                <th scope="col" className="px-4 py-2.5 text-right">
                  Recall <span className="normal-case">(τ=0,01)</span>
                </th>
                <th scope="col" className="px-4 py-2.5 text-right">Precision</th>
                <th scope="col" className="px-4 py-2.5 text-right">Brier Score</th>
                <th scope="col" className="px-4 py-2.5 text-right">
                  <span className="inline-flex items-center justify-end gap-1 normal-case tracking-normal">
                    <span className="uppercase tracking-wider">Chi phí kỳ vọng</span>
                    <TermTooltip text={TERM_TOOLTIPS.expectedCost} label="Giải thích chi phí kỳ vọng" align="right" placement="bottom" />
                  </span>
                </th>
                <th scope="col" className="px-4 py-2.5 text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border-default text-[13px]">
              {/* { loop-1: kết xuất từng phiên bản mô hình } */}
              {models.map((m) => {
                const isProd = m.status === "PRODUCTION";
                const isRetired = m.status === "RETIRED";
                const isShadow = Boolean(m.isShadow || m.is_shadow);
                const rowBusy = busyVersion === m.version || promoting;
                const statusClass = isProd
                  ? "bg-risk-low-soft text-risk-low border-risk-low-border"
                  : isShadow
                  ? "bg-accent-soft text-accent-text border-accent-border"
                  : "bg-inset text-text-muted border-border-default";

                return (
                  <tr key={m.id} className={`hover:bg-hover/70 transition-colors ${isProd ? "bg-accent-soft/35" : ""}`}>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xs font-bold text-text-primary tabular-nums">{m.version}</span>
                        {isProd && (
                          <span className="text-[11px] px-1.5 py-0.5 rounded bg-risk-low-soft text-risk-low border border-risk-low-border font-semibold">
                            Champion
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <span className={`inline-block px-2 py-0.5 rounded text-[11px] font-semibold border ${statusClass}`}>
                        {formatModelStatus(m.status, isShadow)}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-xs font-semibold text-accent-text tabular-nums whitespace-nowrap">
                      {formatViNumber(m.prAuc ?? m.pr_auc ?? 0, 4, 4)}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-xs font-semibold text-text-primary tabular-nums whitespace-nowrap">
                      {formatViNumber(m.recall, 4, 4)}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-xs text-text-secondary tabular-nums whitespace-nowrap">
                      {formatViNumber(m.precision, 4, 4)}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-xs text-text-secondary tabular-nums whitespace-nowrap">
                      {formatViNumber(m.brierScore ?? m.brier_score ?? 0, 4, 4)}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-xs font-bold text-text-primary tabular-nums whitespace-nowrap">
                      {formatUsd(m.expectedCost ?? m.expected_cost ?? 0)}
                    </td>
                    <td className="px-4 py-3 text-right whitespace-nowrap">
                      {!isProd && (
                        <div className="inline-flex items-center justify-end gap-3">
                          <button
                            type="button"
                            role="switch"
                            aria-checked={isShadow}
                            aria-label={`Chạy thử Shadow cho ${m.version}`}
                            disabled={!isMLEngineer || rowBusy}
                            onClick={() => onToggleShadow(m.version)}
                            className="inline-flex items-center gap-2 text-xs font-medium text-text-secondary hover:text-text-primary disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed"
                          >
                            <span>Chạy thử Shadow</span>
                            <span
                              className={`relative inline-flex h-5 w-9 items-center rounded-full border transition-colors ${
                                isShadow ? "bg-accent border-accent" : "bg-inset border-border-strong"
                              }`}
                            >
                              <span
                                className={`inline-block h-3.5 w-3.5 rounded-full bg-white transition-transform ${
                                  isShadow ? "translate-x-4" : "translate-x-0.5"
                                }`}
                              />
                            </span>
                          </button>

                          <button
                            type="button"
                            disabled={!isMLEngineer || rowBusy}
                            onClick={() => onRequestActivate(m.version, isRetired ? "rollback" : "promote")}
                            className="px-2.5 py-1 rounded-md bg-surface hover:bg-hover border border-border-strong text-text-primary text-xs font-semibold whitespace-nowrap transition-colors inline-flex items-center gap-1 disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed"
                          >
                            {!isMLEngineer ? (
                              <><Lock className="w-3 h-3" strokeWidth={1.75} /> Khóa</>
                            ) : (
                              <>Kích hoạt <ArrowUpRight className="w-3.5 h-3.5 text-accent-text" strokeWidth={1.75} /></>
                            )}
                          </button>
                        </div>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
