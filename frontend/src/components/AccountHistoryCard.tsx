"use client";

import React from "react";
import { formatTxnStatus } from "@/lib/terminology";
import { History } from "lucide-react";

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
    <div className="bg-[#121A27] p-6 rounded-xl border border-[#243247] space-y-4 shadow-[0_1px_2px_rgba(0,0,0,0.3)]">
      <div className="flex items-center justify-between border-b border-[#243247] pb-3">
        <h2 className="text-sm font-bold text-[#F1F5F9] flex items-center gap-2">
          <History className="w-4 h-4 text-[#60B6DF]" strokeWidth={1.75} /> Lịch sử giao dịch tài khoản (30 ngày)
        </h2>
        <span className="text-xs font-mono tabular-nums text-[#94A3B8]">{history.length} giao dịch gần nhất</span>
      </div>

      {history.length === 0 ? (
        <p className="text-xs text-[#94A3B8] py-4 text-center">Chưa có giao dịch lịch sử trước đó của tài khoản này.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs text-[#CBD5E1]">
            <thead className="bg-[#182233] text-xs text-[#94A3B8] border-b border-[#243247]">
              <tr>
                <th scope="col" className="py-2.5 px-3 font-semibold">Thời gian</th>
                <th scope="col" className="py-2.5 px-3 font-semibold">Số tiền</th>
                <th scope="col" className="py-2.5 px-3 font-semibold">Kênh</th>
                <th scope="col" className="py-2.5 px-3 text-right font-semibold">Trạng thái</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#243247]">
              {history.slice(0, 10).map((item) => {
                const ts = item.createdAt || item.created_at;
                const formatted = ts && !isNaN(new Date(ts).getTime()) ? new Date(ts).toLocaleString("vi-VN") : "—";
                return (
                  <tr key={item.id} className="hover:bg-[#1E2B40]/60 transition-colors">
                    <td className="py-2.5 px-3 text-[#94A3B8] tabular-nums" suppressHydrationWarning>
                      <span>{formatted}</span>
                    </td>
                    <td className="py-2.5 px-3 font-semibold text-[#F1F5F9] tabular-nums" suppressHydrationWarning>
                      {Number(item.amount).toLocaleString("vi-VN")} {item.currency}
                    </td>
                    <td className="py-2.5 px-3 text-[#CBD5E1]">{item.channel}</td>
                    <td className="py-2.5 px-3 text-right">
                      <span className="inline-block px-2 py-0.5 rounded-md bg-[#182233] border border-[#243247] text-[11px] font-medium text-[#CBD5E1]">
                        {formatTxnStatus(item.status)}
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
