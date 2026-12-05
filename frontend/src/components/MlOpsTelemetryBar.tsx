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
      <div className="glass-panel p-5 rounded-3xl border border-[#30adcd]/25 space-y-2 shadow-glow-blue">
        <div className="flex items-center justify-between text-xs text-slate-400 font-semibold">
          <span className="flex items-center gap-1.5">
            <Activity className="w-4 h-4 text-[#30adcd]" /> Data Drift (PSI)
          </span>
          <span className={`px-2 py-0.5 rounded-full text-[10px] font-mono font-bold border ${
            driftOk
              ? "bg-[#2cb285]/15 text-[#2cb285] border-[#2cb285]/40"
              : "bg-[#d1556c]/15 text-[#d1556c] border-[#d1556c]/40"
          }`}>
            {drift?.status || "HEALTHY"}
          </span>
        </div>
        <div className="text-2xl font-extrabold text-white font-mono">
          {drift ? drift.overall_psi.toFixed(4) : "0.0000"}
        </div>
        <div className="text-[11px] text-slate-400 font-mono">
          Ngưỡng cảnh báo: ≤ {drift?.threshold ?? 0.2} • Mẫu: {drift?.sample_count ?? 0}
        </div>
      </div>

      <div className="glass-panel p-5 rounded-3xl border border-[#30adcd]/25 space-y-2 shadow-glow-blue">
        <div className="flex items-center justify-between text-xs text-slate-400 font-semibold">
          <span className="flex items-center gap-1.5">
            <Gauge className="w-4 h-4 text-[#2cb285]" /> Inference Latency (SLA)
          </span>
          <span className={`px-2 py-0.5 rounded-full text-[10px] font-mono font-bold border ${
            latOk
              ? "bg-[#2cb285]/15 text-[#2cb285] border-[#2cb285]/40"
              : "bg-[#f4d4b2]/15 text-[#f4d4b2] border-[#b79f86]/40"
          }`}>
            {latency?.status || "NORMAL"}
          </span>
        </div>
        <div className="text-2xl font-extrabold text-[#2cb285] font-mono">
          P95: {latency ? `${latency.p95_ms} ms` : "0.0 ms"}
        </div>
        <div className="text-[11px] text-slate-400 font-mono">
          P50: {latency?.p50_ms ?? 0}ms • P99: {latency?.p99_ms ?? 0}ms • Mục tiêu &lt; {latency?.target_p95_ms ?? 100}ms
        </div>
      </div>

      <div className="glass-panel p-5 rounded-3xl border border-[#565ac4]/35 space-y-2 shadow-glow-purple">
        <div className="flex items-center justify-between text-xs text-slate-400 font-semibold">
          <span className="flex items-center gap-1.5">
            <GitCompare className="w-4 h-4 text-[#9b9eed]" /> Champion vs Shadow (BR-08)
          </span>
          <span className="px-2 py-0.5 rounded-full text-[10px] font-mono font-bold bg-[#565ac4]/25 text-[#eeeff9] border border-[#565ac4]/40">
            {shadow?.compared_count ?? 0} cặp
          </span>
        </div>
        <div className="text-2xl font-extrabold text-[#eeeff9] font-mono">
          Đồng thuận: {shadow ? `${shadow.agreement_rate}%` : "100%"}
        </div>
        <div className="text-[11px] text-slate-400 font-mono">
          Δ điểm TB: {shadow?.avg_score_diff ?? 0} • HIGH: {shadow?.champion_high_count ?? 0} vs {shadow?.shadow_high_count ?? 0}
        </div>
      </div>
    </div>
  );
}
