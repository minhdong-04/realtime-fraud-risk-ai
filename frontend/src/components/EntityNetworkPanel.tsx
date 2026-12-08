"use client";

import React, { useEffect, useState } from "react";
import { Network, AlertTriangle, Smartphone, Store, Users } from "lucide-react";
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

/**
 * Hiển thị mạng lưới liên kết thực thể (Account - Device - Merchant - Peer Accounts) cho từng vụ việc gian lận.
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
      <div className="surface-card p-6 rounded-xl text-xs text-[#94A3B8]">
        Đang phân tích mạng lưới thực thể (Causal Entity-Graph)...
      </div>
    );
  }

  if (error || !graph) {
    return (
      <div className="surface-card p-6 rounded-xl text-xs text-[#F28B9C]">
        {error || "Không có dữ liệu đồ thị thực thể."}
      </div>
    );
  }

  const positions = layoutNodes(graph.nodes);
  const peers = graph.nodes.filter((n) => n.type === "PEER_ACCOUNT");
  const { summary } = graph;

  const nodeColor = (n: EntityGraphNode): { fill: string; stroke: string; text: string } => {
    if (n.type === "ACCOUNT") return { fill: "#0E7490", stroke: "#60B6DF", text: "#F8FAFC" };
    if (n.type === "DEVICE") return { fill: n.risk_flag ? "#9F1239" : "#1E293B", stroke: n.risk_flag ? "#F28B9C" : "#60B6DF", text: "#F1F5F9" };
    if (n.type === "MERCHANT") return { fill: "#1E293B", stroke: "#F3C669", text: "#F1F5F9" };
    return { fill: n.risk_flag ? "#7F1D1D" : "#182233", stroke: n.risk_flag ? "#F28B9C" : "#5B7192", text: "#F1F5F9" };
  };

  return (
    <section aria-label="Mạng lưới thực thể" className="surface-card p-6 rounded-xl space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#243247] pb-3">
        <h2 className="text-sm font-bold text-[#F1F5F9] flex items-center gap-2">
          <Network className="w-4 h-4 text-[#60B6DF]" strokeWidth={1.75} />
          Mạng lưới liên kết thực thể (Entity-Graph)
        </h2>
        {summary.ring_risk_flag ? (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-[#BE123C]/20 border border-[#F28B9C]/50 text-[#F28B9C] text-[11px] font-semibold">
            <AlertTriangle className="w-3.5 h-3.5" strokeWidth={1.75} /> Cảnh báo vòng gian lận (Shared Entity)
          </span>
        ) : (
          <span className="px-2.5 py-1 rounded-md bg-[#047857]/20 border border-[#4ADE9E]/40 text-[#4ADE9E] text-[11px] font-semibold">
            Chưa phát hiện chia sẻ thiết bị bất thường
          </span>
        )}
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
        <div className="p-3 rounded-lg bg-[#131D2E] border border-[#243247] flex items-center justify-between">
          <span className="text-[#94A3B8] flex items-center gap-1.5"><Smartphone className="w-3.5 h-3.5 text-[#60B6DF]" /> Dùng chung thiết bị (24h)</span>
          <span className={`font-mono font-bold tabular-nums ${summary.shared_device_accounts_24h > 0 ? "text-[#F28B9C]" : "text-[#F1F5F9]"}`}>{summary.shared_device_accounts_24h}</span>
        </div>
        <div className="p-3 rounded-lg bg-[#131D2E] border border-[#243247] flex items-center justify-between">
          <span className="text-[#94A3B8] flex items-center gap-1.5"><Users className="w-3.5 h-3.5 text-[#F3C669]" /> Tài khoản liên kết</span>
          <span className="font-mono font-bold tabular-nums text-[#F1F5F9]">{summary.connected_peer_accounts}</span>
        </div>
        <div className="p-3 rounded-lg bg-[#131D2E] border border-[#243247] flex items-center justify-between">
          <span className="text-[#94A3B8] flex items-center gap-1.5"><Store className="w-3.5 h-3.5 text-[#4ADE9E]" /> Khách tại Merchant (1h)</span>
          <span className="font-mono font-bold tabular-nums text-[#F1F5F9]">{summary.merchant_unique_accounts_1h}</span>
        </div>
      </div>

      {graph.nodes.length > 0 && (
        <div className="rounded-lg bg-[#0B1220] border border-[#243247] p-3 overflow-x-auto">
          <svg viewBox="0 0 580 240" className="w-full h-56 min-w-[460px]" role="img" aria-label="Sơ đồ liên kết tài khoản thiết bị và merchant">
            {/* { loop-1: vẽ các cạnh liên kết thực thể } */}
            {graph.edges.map((e, i) => {
              const s = positions.get(e.source);
              const t = positions.get(e.target);
              if (!s || !t) return null;
              const isSharedDev = e.relation === "SHARED_DEVICE";
              return (
                <line
                  key={`${e.source}-${e.target}-${i}`}
                  x1={s.x} y1={s.y} x2={t.x} y2={t.y}
                  stroke={isSharedDev ? "#F28B9C" : "#475569"}
                  strokeWidth={isSharedDev ? 2.2 : 1.5}
                  strokeDasharray={isSharedDev ? "5 3" : undefined}
                />
              );
            })}
            {/* { loop-2: vẽ các nút thực thể } */}
            {graph.nodes.map((n) => {
              const p = positions.get(n.id);
              if (!p) return null;
              const style = nodeColor(n);
              const w = n.type === "PEER_ACCOUNT" ? 132 : 122;
              return (
                <g key={n.id} transform={`translate(${p.x - w / 2}, ${p.y - 18})`}>
                  <rect width={w} height={36} rx={8} fill={style.fill} stroke={style.stroke} strokeWidth={1.6} />
                  <text x={w / 2} y={14} textAnchor="middle" fill="#F8FAFC" fontSize={8.5} fontWeight={600}>
                    {n.type === "ACCOUNT" ? "TÀI KHOẢN CHÍNH" : n.type === "DEVICE" ? "THIẾT BỊ" : n.type === "MERCHANT" ? "MERCHANT" : "TK LIÊN KẾT"}
                  </text>
                  <text x={w / 2} y={27} textAnchor="middle" fill={style.text} fontSize={9.5} fontFamily="monospace">
                    {n.label}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>
      )}

      {peers.length > 0 && (
        <div className="text-xs space-y-1.5">
          <span className="text-[#94A3B8] font-semibold block">Tài khoản dùng chung thực thể gần nhất:</span>
          <div className="flex flex-wrap gap-2">
            {peers.map((p) => (
              <span key={p.id} title={p.full_id} className={`px-2.5 py-1 rounded-md border font-mono text-[11px] ${p.risk_flag ? "bg-[#BE123C]/15 border-[#F28B9C]/40 text-[#F28B9C]" : "bg-[#182233] border-[#334155] text-[#CBD5E1]"}`}>
                {p.label} ({p.txn_count ?? 1} GD)
              </span>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
