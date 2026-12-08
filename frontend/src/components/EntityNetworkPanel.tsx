"use client";

import React, { useEffect, useState } from "react";
import { AlertTriangle } from "lucide-react";
import { fetchFraudCaseEntityGraph } from "@/lib/api";
import { CaseEntityGraph, EntityGraphNode } from "@/types/fraud.types";

interface NodePos {
  readonly node: EntityGraphNode;
  readonly x: number;
  readonly y: number;
}

function layoutNodes(nodes: EntityGraphNode[]): Map<string, NodePos> {
  const map = new Map<string, NodePos>();
  const focal = nodes.find((n) => n.type === "ACCOUNT");
  const device = nodes.find((n) => n.type === "DEVICE");
  const merchant = nodes.find((n) => n.type === "MERCHANT");
  const peers = nodes.filter((n) => n.type === "PEER_ACCOUNT");

  if (focal) map.set(focal.id, { node: focal, x: 96, y: 120 });
  if (device) map.set(device.id, { node: device, x: 270, y: merchant ? 64 : 120 });
  if (merchant) map.set(merchant.id, { node: merchant, x: 270, y: device ? 176 : 120 });

  const step = peers.length > 1 ? 184 / (peers.length - 1) : 0;
  peers.forEach((peer, idx) => {
    const y = peers.length === 1 ? 120 : 28 + idx * step;
    map.set(peer.id, { node: peer, x: 468, y });
  });
  return map;
}

interface NodeStyle {
  fill: string;
  stroke: string;
  eyebrow: string;
  text: string;
}

function getNodeStyle(n: EntityGraphNode): NodeStyle {
  if (n.type === "ACCOUNT") {
    return {
      fill: "var(--graph-node-focal-fill)",
      stroke: "var(--graph-node-focal-stroke)",
      eyebrow: "#FFFFFF",
      text: "#FFFFFF",
    };
  }
  if (n.type === "DEVICE") {
    if (n.risk_flag) {
      return {
        fill: "var(--graph-node-risk-fill)",
        stroke: "var(--graph-node-risk-stroke)",
        eyebrow: "#FFFFFF",
        text: "#FFFFFF",
      };
    }
    return {
      fill: "var(--graph-node-neutral-fill)",
      stroke: "var(--graph-node-neutral-stroke)",
      eyebrow: "var(--graph-node-neutral-eyebrow)",
      text: "var(--graph-node-neutral-text)",
    };
  }
  if (n.type === "MERCHANT") {
    return {
      fill: "var(--graph-node-merchant-fill)",
      stroke: "var(--graph-node-merchant-stroke)",
      eyebrow: "var(--graph-node-merchant-text)",
      text: "var(--graph-node-merchant-text)",
    };
  }
  if (n.risk_flag) {
    return {
      fill: "var(--graph-node-risk-fill)",
      stroke: "var(--graph-node-risk-stroke)",
      eyebrow: "#FFFFFF",
      text: "#FFFFFF",
    };
  }
  return {
    fill: "var(--graph-node-neutral-fill)",
    stroke: "var(--graph-node-neutral-stroke)",
    eyebrow: "var(--graph-node-neutral-eyebrow)",
    text: "var(--graph-node-neutral-text)",
  };
}

/**
 * Hiển thị mạng lưới liên kết thực thể (Account - Device - Merchant - Peer Accounts) thích ứng cả giao diện Sáng và Tối.
 */
export function EntityNetworkPanel({ caseId }: { readonly caseId: string }) {
  const [graph, setGraph] = useState<CaseEntityGraph | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    setLoading(true);
    fetchFraudCaseEntityGraph(caseId)
      .then((data) => {
        if (active) {
          setGraph(data);
          setError("");
        }
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Không thể tải đồ thị thực thể.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [caseId]);

  if (loading) {
    return (
      <div className="surface-card p-5 rounded-lg text-xs text-text-muted">
        Đang phân tích mạng lưới thực thể (Causal Entity-Graph)...
      </div>
    );
  }

  if (error || !graph) {
    return (
      <div className="surface-card p-5 rounded-lg text-xs text-risk-high">
        {error || "Không có dữ liệu đồ thị thực thể."}
      </div>
    );
  }

  const positions = layoutNodes(graph.nodes);
  const peers = graph.nodes.filter((n) => n.type === "PEER_ACCOUNT");
  const { summary } = graph;

  return (
    <section aria-label="Mạng lưới thực thể" className="surface-card rounded-lg overflow-hidden">
      <div className="px-5 py-4 border-b border-border-default flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-bold text-text-primary">
          Mạng lưới liên kết thực thể (Entity-Graph)
        </h2>
        {summary.ring_risk_flag ? (
          <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded bg-risk-high-soft border border-risk-high-border text-risk-high text-[11px] font-semibold">
            <AlertTriangle className="w-3.5 h-3.5 shrink-0" strokeWidth={1.75} /> Cảnh báo vòng gian lận (Shared Entity)
          </span>
        ) : (
          <span className="text-xs text-text-muted font-medium">
            Chưa phát hiện chia sẻ thiết bị bất thường
          </span>
        )}
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 divide-y sm:divide-y-0 sm:divide-x divide-border-default border-b border-border-default text-xs bg-inset/40">
        <div className="px-5 py-3 flex items-center justify-between gap-2">
          <span className="text-text-muted">Dùng chung thiết bị (24h)</span>
          <span className={`font-mono font-bold tabular-nums ${summary.shared_device_accounts_24h > 0 ? "text-risk-high" : "text-text-primary"}`}>
            {summary.shared_device_accounts_24h}
          </span>
        </div>
        <div className="px-5 py-3 flex items-center justify-between gap-2">
          <span className="text-text-muted">Tài khoản liên kết</span>
          <span className="font-mono font-bold tabular-nums text-text-primary">
            {summary.connected_peer_accounts}
          </span>
        </div>
        <div className="px-5 py-3 flex items-center justify-between gap-2">
          <span className="text-text-muted">Khách tại Merchant (1h)</span>
          <span className="font-mono font-bold tabular-nums text-text-primary">
            {summary.merchant_unique_accounts_1h}
          </span>
        </div>
      </div>

      {graph.nodes.length > 0 && (
        <div className="p-4 overflow-x-auto" style={{ backgroundColor: "var(--graph-bg)" }}>
          <svg
            viewBox="0 0 580 240"
            className="w-full h-56 min-w-[460px]"
            role="img"
            aria-label="Sơ đồ liên kết tài khoản thiết bị và merchant"
          >
            {/* { loop-1: vẽ các cạnh liên kết thực thể } */}
            {graph.edges.map((e, i) => {
              const s = positions.get(e.source);
              const t = positions.get(e.target);
              if (!s || !t) return null;
              const isSharedDev = e.relation === "SHARED_DEVICE";
              return (
                <line
                  key={`${e.source}-${e.target}-${i}`}
                  x1={s.x}
                  y1={s.y}
                  x2={t.x}
                  y2={t.y}
                  stroke={isSharedDev ? "var(--shap-pos)" : "var(--graph-edge)"}
                  strokeWidth={isSharedDev ? 2 : 1.4}
                  strokeDasharray={isSharedDev ? "5 3" : undefined}
                />
              );
            })}
            {/* { loop-2: vẽ các nút thực thể với tương phản WCAG AA } */}
            {graph.nodes.map((n) => {
              const p = positions.get(n.id);
              if (!p) return null;
              const style = getNodeStyle(n);
              const w = n.type === "PEER_ACCOUNT" ? 132 : 122;
              return (
                <g key={n.id} transform={`translate(${p.x - w / 2}, ${p.y - 18})`}>
                  <rect width={w} height={36} rx={6} fill={style.fill} stroke={style.stroke} strokeWidth={1.4} />
                  <text x={w / 2} y={14} textAnchor="middle" fill={style.eyebrow} fontSize={8.5} fontWeight={600}>
                    {n.type === "ACCOUNT" ? "TÀI KHOẢN CHÍNH" : n.type === "DEVICE" ? "THIẾT BỊ" : n.type === "MERCHANT" ? "MERCHANT" : "TK LIÊN KẾT"}
                  </text>
                  <text x={w / 2} y={27} textAnchor="middle" fill={style.text} fontSize={9.5} fontFamily="monospace" fontWeight={600}>
                    {n.label}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>
      )}

      {peers.length > 0 && (
        <div className="px-5 py-3 border-t border-border-default text-xs flex flex-wrap items-center gap-2">
          <span className="text-text-muted font-medium">Tài khoản dùng chung thực thể:</span>
          {peers.map((p) => (
            <span
              key={p.id}
              title={p.full_id}
              className={`px-2 py-0.5 rounded border font-mono text-[11px] font-semibold ${
                p.risk_flag
                  ? "bg-risk-high-soft border-risk-high-border text-risk-high"
                  : "bg-inset border-border-default text-text-secondary"
              }`}
            >
              {p.label} ({p.txn_count ?? 1} GD)
            </span>
          ))}
        </div>
      )}
    </section>
  );
}
