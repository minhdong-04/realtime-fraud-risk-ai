"use client";

import React from "react";
import { DriftMetrics, LatencyMetrics, ShadowComparison } from "@/types/fraud.types";
import { formatViNumber, TERM_TOOLTIPS } from "@/lib/terminology";
import { TermTooltip } from "@/components/TermTooltip";

const MIN_PSI_SAMPLES = 1000;

interface Props {
  drift: DriftMetrics | null;
  latency: LatencyMetrics | null;
  shadow: ShadowComparison | null;
}

/**
 * Dải 3 chỉ số theo dõi sức khỏe mô hình: dịch chuyển dữ liệu (PSI), độ trễ API đầu-cuối (P95) và đối sánh Champion/Shadow.
 */
export function MlOpsTelemetryBar({ drift, latency, shadow }: Props) {
  const sampleCount = drift?.sample_count ?? 0;
  const psiReady = Boolean(drift) && sampleCount >= MIN_PSI_SAMPLES;
  const driftOk = psiReady && drift?.status === "HEALTHY";

  const targetP95 = latency?.target_p95_ms ?? 100;
  const p95 = latency?.p95_ms ?? 0;
  const latOk = latency ? latency.status === "NORMAL" && p95 <= targetP95 : false;
  const latSevere = Boolean(latency) && !latOk && p95 > targetP95 * 2;

  const psiBadgeClass = !psiReady
    ? "bg-inset text-text-secondary border-border-default"
    : driftOk
    ? "bg-risk-low-soft text-risk-low border-risk-low-border"
    : "bg-risk-high-soft text-risk-high border-risk-high-border";

  const latBadgeClass = !latency
    ? "bg-inset text-text-muted border-border-default"
    : latOk
    ? "bg-risk-low-soft text-risk-low border-risk-low-border"
    : latSevere
    ? "bg-risk-high-soft text-risk-high border-risk-high-border"
    : "bg-risk-medium-soft text-risk-medium border-risk-medium-border";

  const latValueClass = !latency
    ? "text-text-muted"
    : latOk
    ? "text-text-primary"
    : latSevere
    ? "text-risk-high"
    : "text-risk-medium";

  return (
    <div className="surface-card rounded-lg grid grid-cols-1 md:grid-cols-3 divide-y md:divide-y-0 md:divide-x divide-border-default">
      <div className="p-5 space-y-1.5 min-w-0">
        <div className="flex items-center justify-between gap-2 text-xs text-text-muted font-semibold">
          <span className="flex items-center gap-1.5">
            <span>Dịch chuyển dữ liệu (PSI)</span>
            <TermTooltip text={TERM_TOOLTIPS.psi} label="Giải thích dịch chuyển dữ liệu PSI" align="left" />
          </span>
          <span className={`px-2 py-0.5 rounded text-[11px] font-semibold border shrink-0 ${psiBadgeClass}`}>
            {!drift ? "Chưa có dữ liệu" : !psiReady ? "Chưa đủ mẫu" : driftOk ? "Ổn định" : "Cảnh báo"}
          </span>
        </div>
        <div className="text-2xl font-bold font-sans text-text-primary tabular-nums">
          {psiReady && drift ? formatViNumber(drift.overall_psi, 4, 4) : "—"}
        </div>
        <div className="text-xs text-text-muted tabular-nums">
          Ngưỡng cảnh báo ≤ {formatViNumber(drift?.threshold ?? 0.2, 2, 2)} · Mẫu:{" "}
          <span className="font-mono text-text-secondary">{sampleCount.toLocaleString("vi-VN")}</span>
        </div>
      </div>

      <div className="p-5 space-y-1.5 min-w-0">
        <div className="flex items-center justify-between gap-2 text-xs text-text-muted font-semibold">
          <span>Độ trễ API đầu-cuối (P95)</span>
          <span className={`px-2 py-0.5 rounded text-[11px] font-semibold border shrink-0 ${latBadgeClass}`}>
            {!latency ? "Chưa có dữ liệu" : latOk ? "Bình thường" : "Vượt ngưỡng"}
          </span>
        </div>
        <div className={`text-2xl font-bold font-sans tabular-nums ${latValueClass}`}>
          {latency ? `${formatViNumber(p95, 1, 1)} ms` : "—"}
        </div>
        <div className="text-xs text-text-muted tabular-nums">
          P50: {latency ? `${formatViNumber(latency.p50_ms, 1, 1)} ms` : "—"} · P99: {latency ? `${formatViNumber(latency.p99_ms, 1, 1)} ms` : "—"} · Mục tiêu &lt; {targetP95} ms
        </div>
      </div>

      <div className="p-5 space-y-1.5 min-w-0">
        <div className="flex items-center justify-between gap-2 text-xs text-text-muted font-semibold">
          <span>Đối sánh Champion và Shadow</span>
          <span className="px-2 py-0.5 rounded text-[11px] font-mono tabular-nums font-semibold bg-accent-soft text-accent-text border border-accent-border shrink-0">
            {(shadow?.compared_count ?? 0).toLocaleString("vi-VN")} GD
          </span>
        </div>
        <div className="text-2xl font-bold font-sans text-text-primary tabular-nums">
          {shadow ? `${formatViNumber(shadow.agreement_rate, 1, 1)}%` : "—"}{" "}
          <span className="text-xs font-sans font-medium text-text-muted">đồng thuận</span>
        </div>
        <div className="text-xs text-text-muted tabular-nums">
          Chênh điểm TB: <span className="font-mono text-text-secondary">{formatViNumber(shadow?.avg_score_diff ?? 0, 2, 2)}</span> · Rủi ro cao: C {shadow?.champion_high_count ?? 0} / S {shadow?.shadow_high_count ?? 0}
        </div>
      </div>
    </div>
  );
}
