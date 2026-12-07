"use client";

import React from "react";
import { DriftMetrics, LatencyMetrics, ShadowComparison } from "@/types/fraud.types";
import { formatViNumber, TERM_TOOLTIPS } from "@/lib/terminology";
import { TermTooltip } from "@/components/TermTooltip";
import { Activity, Gauge, GitCompare } from "lucide-react";

interface Props {
  drift: DriftMetrics | null;
  latency: LatencyMetrics | null;
  shadow: ShadowComparison | null;
}

/**
 * Thanh 3 thẻ theo dõi sức khỏe mô hình: độ lệch dữ liệu (PSI), thời gian phản hồi (P95) và đối sánh Champion/Shadow.
 */
export function MlOpsTelemetryBar({ drift, latency, shadow }: Props) {
  const driftOk = drift ? drift.status === "HEALTHY" : false;
  const targetP95 = latency?.target_p95_ms ?? 100;
  const p95 = latency?.p95_ms ?? 0;
  const latOk = latency ? latency.status === "NORMAL" && p95 <= targetP95 : false;
  const latSevere = Boolean(latency) && !latOk && p95 > targetP95 * 2;

  const latBadgeClass = !latency
    ? "bg-[#182233] text-[#94A3B8] border-[#243247]"
    : latOk
    ? "bg-[#047857]/20 text-[#4ADE9E] border-[#4ADE9E]/40"
    : latSevere
    ? "bg-[#BE123C]/20 text-[#F28B9C] border-[#F28B9C]/40"
    : "bg-[#F3C669]/15 text-[#F3C669] border-[#F3C669]/40";
  const latValueClass = !latency ? "text-[#94A3B8]" : latOk ? "text-[#4ADE9E]" : latSevere ? "text-[#F28B9C]" : "text-[#F3C669]";

  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
      <div className="bg-[#121A27] p-5 rounded-xl border border-[#243247] space-y-2 shadow-[0_1px_2px_rgba(0,0,0,0.3)]">
        <div className="flex items-center justify-between gap-2 text-xs text-[#94A3B8] font-semibold">
          <span className="flex items-center gap-1.5">
            <Activity className="w-4 h-4 text-[#60B6DF] shrink-0" strokeWidth={1.75} />
            <span>Độ lệch dữ liệu (PSI)</span>
            <TermTooltip text={TERM_TOOLTIPS.psi} label="Giải thích độ lệch dữ liệu PSI" align="left" />
          </span>
          <span
            className={`px-2 py-0.5 rounded-md text-[10px] font-bold border shrink-0 ${
              !drift
                ? "bg-[#182233] text-[#94A3B8] border-[#243247]"
                : driftOk
                ? "bg-[#047857]/20 text-[#4ADE9E] border-[#4ADE9E]/40"
                : "bg-[#BE123C]/20 text-[#F28B9C] border-[#F28B9C]/40"
            }`}
          >
            {!drift ? "Chưa có dữ liệu" : driftOk ? "Ổn định" : "Cảnh báo lệch"}
          </span>
        </div>
        <div className="text-2xl font-bold text-[#F1F5F9] tabular-nums">
          {drift ? formatViNumber(drift.overall_psi, 4, 4) : "—"}
        </div>
        <div className="text-[11px] text-[#94A3B8] tabular-nums">
          Ngưỡng cảnh báo: ≤ {formatViNumber(drift?.threshold ?? 0.2, 2)} • Số mẫu: {(drift?.sample_count ?? 0).toLocaleString("vi-VN")}
        </div>
      </div>

      <div className="bg-[#121A27] p-5 rounded-xl border border-[#243247] space-y-2 shadow-[0_1px_2px_rgba(0,0,0,0.3)]">
        <div className="flex items-center justify-between gap-2 text-xs text-[#94A3B8] font-semibold">
          <span className="flex items-center gap-1.5">
            <Gauge className={`w-4 h-4 shrink-0 ${latValueClass}`} strokeWidth={1.75} />
            <span>Thời gian phản hồi (P95)</span>
          </span>
          <span className={`px-2 py-0.5 rounded-md text-[10px] font-bold border shrink-0 ${latBadgeClass}`}>
            {!latency ? "Chưa có dữ liệu" : latOk ? "Bình thường" : "Vượt ngưỡng"}
          </span>
        </div>
        <div className={`text-2xl font-bold tabular-nums ${latValueClass}`}>
          {latency ? `${formatViNumber(p95, 1)} ms` : "—"}
        </div>
        <div className="text-[11px] text-[#94A3B8] tabular-nums">
          P50: {latency ? `${formatViNumber(latency.p50_ms, 1)} ms` : "—"} • P99: {latency ? `${formatViNumber(latency.p99_ms, 1)} ms` : "—"} • Mục tiêu &lt; {targetP95} ms
        </div>
      </div>

      <div className="bg-[#121A27] p-5 rounded-xl border border-[#243247] space-y-2 shadow-[0_1px_2px_rgba(0,0,0,0.3)]">
        <div className="flex items-center justify-between gap-2 text-xs text-[#94A3B8] font-semibold">
          <span className="flex items-center gap-1.5">
            <GitCompare className="w-4 h-4 text-[#A5B4FC] shrink-0" strokeWidth={1.75} />
            <span>Đối sánh Champion và Shadow</span>
            <TermTooltip text={TERM_TOOLTIPS.championShadow} label="Giải thích Champion và Shadow" align="right" />
          </span>
          <span className="px-2 py-0.5 rounded-md text-[10px] tabular-nums font-bold bg-[#4338CA]/25 text-[#A5B4FC] border border-[#A5B4FC]/40 shrink-0">
            {shadow?.compared_count ?? 0} giao dịch so sánh
          </span>
        </div>
        <div className="text-lg sm:text-xl font-bold text-[#F1F5F9] tabular-nums">
          Mức đồng thuận hai mô hình: {shadow ? `${formatViNumber(shadow.agreement_rate, 1)}%` : "—"}
        </div>
        <div className="text-[11px] text-[#94A3B8] tabular-nums">
          Chênh lệch điểm trung bình: {formatViNumber(shadow?.avg_score_diff ?? 0, 2)} • Số vụ việc rủi ro cao: Champion {shadow?.champion_high_count ?? 0}, Shadow {shadow?.shadow_high_count ?? 0}
        </div>
      </div>
    </div>
  );
}
