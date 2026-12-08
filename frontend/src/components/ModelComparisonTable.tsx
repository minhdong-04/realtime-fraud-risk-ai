"use client";

import React from "react";
import { ModelVersion } from "@/types/fraud.types";
import { formatModelStatus, formatUsd, formatViNumber, TERM_TOOLTIPS } from "@/lib/terminology";
import { TermTooltip } from "@/components/TermTooltip";
import { AlertTriangle, ArrowUpRight, Award, Lock, RefreshCw } from "lucide-react";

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
 * Bảng so sánh các phiên bản mô hình chuẩn vi-VN với công tắc Shadow và kích hoạt có xác nhận kiểm toán.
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
    <div className="surface-card rounded-xl">
      <div className="p-6 border-b border-[#243247]">
        <h2 className="text-base font-bold text-[#F1F5F9]">So sánh các phiên bản mô hình</h2>
        <p className="text-xs text-[#94A3B8] mt-0.5 tabular-nums">
          Đánh giá độc lập trên tập kiểm thử IEEE-CIS (118.108 giao dịch) • 20 đặc trưng online (Entity-Graph) • Ngưỡng tối ưu chi phí τ = 0,01
        </p>
      </div>

      {loading ? (
        <div className="p-6 space-y-3" aria-busy="true">
          {[1, 2, 3].map((row) => <div key={row} className="h-11 rounded-lg bg-[#182233] animate-pulse" />)}
          <p className="text-center text-xs text-[#94A3B8] pt-1">Đang tải danh sách phiên bản mô hình...</p>
        </div>
      ) : errorMsg ? (
        <div className="p-10 text-center space-y-4">
          <AlertTriangle className="w-6 h-6 text-[#F28B9C] mx-auto" strokeWidth={1.75} />
          <p className="text-sm text-[#F28B9C] font-semibold">{errorMsg}</p>
          <button type="button" onClick={onReload} className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#0E7490] hover:bg-[#155E75] text-white text-xs font-semibold transition-colors cursor-pointer">
            <RefreshCw className="w-3.5 h-3.5" strokeWidth={1.75} /> Thử tải lại
          </button>
        </div>
      ) : models.length === 0 ? (
        <div className="p-10 text-center space-y-3">
          <p className="text-sm text-[#94A3B8]">Chưa có phiên bản mô hình nào được đăng ký.</p>
          <button type="button" onClick={onReload} className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#182233] hover:bg-[#1E2B40] border border-[#5B7192] text-[#F1F5F9] text-xs font-semibold transition-colors cursor-pointer">
            <RefreshCw className="w-3.5 h-3.5" strokeWidth={1.75} /> Tải lại danh sách
          </button>
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm text-[#CBD5E1]">
            <thead className="bg-[#182233] text-xs text-[#94A3B8] font-semibold border-b border-[#243247] whitespace-nowrap">
              <tr>
                <th scope="col" className="px-4 py-3.5">Phiên bản</th>
                <th scope="col" className="px-4 py-3.5">Trạng thái</th>
                <th scope="col" className="px-4 py-3.5">PR-AUC</th>
                <th scope="col" className="px-4 py-3.5">Recall (τ=0,01)</th>
                <th scope="col" className="px-4 py-3.5">Precision</th>
                <th scope="col" className="px-4 py-3.5">Brier Score</th>
                <th scope="col" className="px-4 py-3.5">
                  <span className="inline-flex items-center gap-1.5">
                    <span>Chi phí kỳ vọng</span>
                    <TermTooltip text={TERM_TOOLTIPS.expectedCost} label="Giải thích chi phí kỳ vọng" align="right" placement="bottom" />
                  </span>
                </th>
                <th scope="col" className="px-4 py-3.5 text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#243247] text-xs">
              {/* { loop-1: hien thi tung phien ban mo hinh va cong tac Shadow / nut kich hoat } */}
              {models.map((m) => {
                const isProd = m.status === "PRODUCTION";
                const isRetired = m.status === "RETIRED";
                const isShadow = Boolean(m.isShadow || m.is_shadow);
                const rowBusy = busyVersion === m.version || promoting;
                const statusClass = isProd
                  ? "bg-[#047857]/20 text-[#4ADE9E] border-[#4ADE9E]/40"
                  : isShadow
                  ? "bg-[#1E3A5F]/45 text-[#93C5FD] border-[#60A5FA]/40"
                  : "bg-[#182233] text-[#94A3B8] border-[#243247]";

                return (
                  <tr key={m.id} className={`hover:bg-[#1E2B40] transition-colors ${isProd ? "bg-[#0E7490]/10" : ""}`}>
                    <td className="px-4 py-4 whitespace-nowrap">
                      <div className="flex items-center gap-2">
                        <span className="font-mono font-bold text-[#F1F5F9] tabular-nums">{m.version}</span>
                        {isProd && (
                          <span className="inline-flex items-center gap-1 text-[11px] px-2 py-0.5 rounded-md bg-[#047857]/20 text-[#4ADE9E] border border-[#4ADE9E]/40 font-semibold">
                            <Award className="w-3 h-3" strokeWidth={1.75} /> Champion
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-4 whitespace-nowrap">
                      <span className={`inline-block px-2.5 py-0.5 rounded-md text-[11px] font-semibold border ${statusClass}`}>
                        {formatModelStatus(m.status, isShadow)}
                      </span>
                    </td>
                    <td className="px-4 py-4 font-semibold text-[#60B6DF] tabular-nums whitespace-nowrap">{formatViNumber(m.prAuc ?? m.pr_auc ?? 0, 4, 4)}</td>
                    <td className="px-4 py-4 font-semibold text-[#F1F5F9] tabular-nums whitespace-nowrap">{formatViNumber(m.recall, 4, 4)}</td>
                    <td className="px-4 py-4 tabular-nums whitespace-nowrap">{formatViNumber(m.precision, 4, 4)}</td>
                    <td className="px-4 py-4 text-[#4ADE9E] font-semibold tabular-nums whitespace-nowrap">{formatViNumber(m.brierScore ?? m.brier_score ?? 0, 4, 4)}</td>
                    <td className="px-4 py-4 font-bold text-[#F1F5F9] tabular-nums whitespace-nowrap">{formatUsd(m.expectedCost ?? m.expected_cost ?? 0)}</td>
                    <td className="px-4 py-4 text-right whitespace-nowrap">
                      {!isProd && (
                        <div className="inline-flex items-center justify-end gap-3">
                          <button
                            type="button"
                            role="switch"
                            aria-checked={isShadow}
                            aria-label={`Chạy thử Shadow cho ${m.version}`}
                            disabled={!isMLEngineer || rowBusy}
                            onClick={() => onToggleShadow(m.version)}
                            className="inline-flex items-center gap-2 text-xs font-semibold text-[#CBD5E1] hover:text-[#F1F5F9] disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed"
                          >
                            <span>Chạy thử Shadow</span>
                            <span
                              className={`relative inline-flex h-5 w-9 items-center rounded-full border transition-colors ${
                                isShadow ? "bg-[#0E7490] border-[#60B6DF]" : "bg-[#182233] border-[#5B7192]"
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
                            className="px-3 py-1.5 rounded-lg bg-[#0E7490] hover:bg-[#155E75] text-white text-xs font-semibold whitespace-nowrap transition-colors inline-flex items-center gap-1 disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed"
                          >
                            {!isMLEngineer ? (
                              <><Lock className="w-3.5 h-3.5" strokeWidth={1.75} /> Khóa</>
                            ) : (
                              <>Kích hoạt <ArrowUpRight className="w-3.5 h-3.5" strokeWidth={1.75} /></>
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
    </div>
  );
}
