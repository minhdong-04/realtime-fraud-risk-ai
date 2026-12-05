"use client";

import React from "react";
import { Clock, History } from "lucide-react";

interface HistoryItem {
  id: string;
  amount: number;
  currency: string;
  channel: string;
  status: string;
  createdAt?: string;
  created_at?: string;
}

export function AccountHistoryCard({ history }: { history: HistoryItem[] }) {
  return (
    <div className="glass-panel p-6 rounded-3xl border border-[#30adcd]/25 space-y-4 shadow-glow-blue">
      <div className="flex items-center justify-between border-b border-[#30adcd]/20 pb-3">
        <h2 className="text-sm font-bold text-white flex items-center gap-2">
          <History className="w-4 h-4 text-[#30adcd]" /> Lịch Sử Giao Dịch Tài Khoản (30 Ngày — US-09)
        </h2>
        <span className="text-[11px] font-mono text-slate-400">{history.length} giao dịch gần nhất</span>
      </div>

      {history.length === 0 ? (
        <p className="text-xs text-slate-400 py-4 text-center">Chưa có giao dịch lịch sử trước đó của tài khoản này.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs text-slate-300 font-mono">
            <thead className="text-[11px] uppercase text-[#30adcd] border-b border-[#113d48]/70 font-sans">
              <tr>
                <th className="py-2 pr-4">Thời Gian</th>
                <th className="py-2 pr-4">Số Tiền</th>
                <th className="py-2 pr-4">Kênh</th>
                <th className="py-2 text-right">Trạng Thái</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#113d48]/50">
              {history.slice(0, 10).map((item) => {
                const ts = item.createdAt || item.created_at;
                const formatted = ts && !isNaN(new Date(ts).getTime()) ? new Date(ts).toLocaleString("vi-VN") : "—";
                return (
                  <tr key={item.id} className="hover:bg-[#30adcd]/5">
                    <td className="py-2.5 pr-4 text-slate-400 flex items-center gap-1.5" suppressHydrationWarning>
                      <Clock className="w-3 h-3 text-[#30adcd]/70" /> {formatted}
                    </td>
                    <td className="py-2.5 pr-4 font-bold text-white" suppressHydrationWarning>
                      {Number(item.amount).toLocaleString("vi-VN")} {item.currency}
                    </td>
                    <td className="py-2.5 pr-4 text-slate-300">{item.channel}</td>
                    <td className="py-2.5 text-right">
                      <span className="px-2 py-0.5 rounded-full bg-[#080C14] border border-[#30adcd]/25 text-[10px] text-[#30adcd]">
                        {item.status}
                      </span>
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
