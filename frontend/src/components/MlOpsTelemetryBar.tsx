"use client";

import React from "react";
import { DriftMetrics, LatencyMetrics, ShadowComparison } from "@/types/fraud.types";
import { Activity, Gauge, GitCompare } from "lucide-react";

interface Props {
  drift: DriftMetrics | null;
  latency: LatencyMetrics | null;
  shadow: ShadowComparison | null;
}

export function MlOpsTelemetryBar({ drift, latency, shadow }: Props) {
  const driftOk = !drift || drift.status === "HEALTHY";
  const latOk = !latency || latency.status === "NORMAL";

  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
      <div className="bg-[#121A27] p-5 rounded-xl border border-[#243247] space-y-2 shadow-[0_1px_2px_rgba(0,0,0,0.3)]">
        <div className="flex items-center justify-between text-xs text-[#94A3B8] font-semibold">
          <span className="flex items-center gap-1.5">
            <Activity className="w-4 h-4 text-[#60B6DF]" strokeWidth={1.75} /> Độ lệch dữ liệu (PSI)
          </span>
          <span
            className={`px-2 py-0.5 rounded-md text-[10px] tabular-nums font-bold border ${
              driftOk
                ? "bg-[#047857]/20 text-[#4ADE9E] border-[#4ADE9E]/40"
                : "bg-[#BE123C]/20 text-[#F28B9C] border-[#F28B9C]/40"
            }`}
          >
            {driftOk ? "Ổn định" : "Cảnh báo lệch"}
          </span>
        </div>
        <div className="text-2xl font-bold text-[#F1F5F9] tabular-nums">
          {drift ? drift.overall_psi.toFixed(4) : "0.0000"}
        </div>
        <div className="text-[11px] text-[#94A3B8] tabular-nums">
          Ngưỡng cảnh báo: ≤ {drift?.threshold ?? 0.2} • Mẫu: {drift?.sample_count ?? 0}
        </div>
      </div>

      <div className="bg-[#121A27] p-5 rounded-xl border border-[#243247] space-y-2 shadow-[0_1px_2px_rgba(0,0,0,0.3)]">
        <div className="flex items-center justify-between text-xs text-[#94A3B8] font-semibold">
          <span className="flex items-center gap-1.5">
            <Gauge className="w-4 h-4 text-[#4ADE9E]" strokeWidth={1.75} /> Độ trễ suy luận (SLA)
          </span>
          <span
            className={`px-2 py-0.5 rounded-md text-[10px] tabular-nums font-bold border ${
              latOk
                ? "bg-[#047857]/20 text-[#4ADE9E] border-[#4ADE9E]/40"
                : "bg-[#F3C669]/15 text-[#F3C669] border-[#F3C669]/40"
            }`}
          >
            {latOk ? "Bình thường" : "Vượt ngưỡng"}
          </span>
        </div>
        <div className="text-2xl font-bold text-[#4ADE9E] tabular-nums">
          P95: {latency ? `${latency.p95_ms} ms` : "0.0 ms"}
        </div>
        <div className="text-[11px] text-[#94A3B8] tabular-nums">
          P50: {latency?.p50_ms ?? 0}ms • P99: {latency?.p99_ms ?? 0}ms • Mục tiêu &lt; {latency?.target_p95_ms ?? 100}ms
        </div>
      </div>

      <div className="bg-[#121A27] p-5 rounded-xl border border-[#243247] space-y-2 shadow-[0_1px_2px_rgba(0,0,0,0.3)]">
        <div className="flex items-center justify-between text-xs text-[#94A3B8] font-semibold">
          <span className="flex items-center gap-1.5">
            <GitCompare className="w-4 h-4 text-[#A5B4FC]" strokeWidth={1.75} /> Đối sánh Champion và Shadow
          </span>
          <span className="px-2 py-0.5 rounded-md text-[10px] font-mono tabular-nums font-bold bg-[#4338CA]/25 text-[#A5B4FC] border border-[#A5B4FC]/40">
            {shadow?.compared_count ?? 0} cặp
          </span>
        </div>
        <div className="text-2xl font-bold text-[#F1F5F9] tabular-nums">
          Đồng thuận: {shadow ? `${shadow.agreement_rate}%` : "100%"}
        </div>
        <div className="text-[11px] text-[#94A3B8] tabular-nums">
          Chênh lệch điểm trung bình: {shadow?.avg_score_diff ?? 0} • Rủi ro cao: {shadow?.champion_high_count ?? 0} so với {shadow?.shadow_high_count ?? 0}
        </div>
      </div>
    </div>
  );
}
