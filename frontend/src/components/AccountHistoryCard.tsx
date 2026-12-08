"use client";

import React from "react";
import { formatDateTimeShort, formatTxnStatus, formatVnd } from "@/lib/terminology";

interface HistoryItem {
  id: string;
  amount: number;
  currency: string;
  channel: string;
  status: string;
  createdAt?: string;
  created_at?: string;
}

/**
 * Bảng lịch sử giao dịch 30 ngày gần nhất của tài khoản nguồn với cột số tiền căn phải.
 */
export function AccountHistoryCard({ history }: { history: HistoryItem[] }) {
  return (
    <section aria-label="Lịch sử giao dịch tài khoản" className="surface-card rounded-lg overflow-hidden">
      <div className="px-5 py-3.5 border-b border-border-default flex items-center justify-between gap-2">
        <h2 className="text-sm font-bold text-text-primary">
          Lịch sử giao dịch tài khoản (30 ngày)
        </h2>
        <span className="text-xs font-mono tabular-nums text-text-muted">
          {history.length} giao dịch gần nhất
        </span>
      </div>

      {history.length === 0 ? (
        <p className="text-xs text-text-muted py-6 text-center">
          Chưa có giao dịch lịch sử trước đó của tài khoản này.
        </p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs text-text-secondary">
            <thead className="bg-inset text-[11px] uppercase tracking-wider text-text-muted border-b border-border-default">
              <tr>
                <th scope="col" className="py-2 px-4 font-semibold">Thời gian</th>
                <th scope="col" className="py-2 px-4 text-right font-semibold">Số tiền</th>
                <th scope="col" className="py-2 px-4 font-semibold">Kênh</th>
                <th scope="col" className="py-2 px-4 text-right font-semibold">Trạng thái</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border-default">
              {/* { loop-1: hiển thị tối đa 10 giao dịch lịch sử gần nhất } */}
              {history.slice(0, 10).map((item) => {
                const ts = item.createdAt || item.created_at;
                const formatted = formatDateTimeShort(ts);
                return (
                  <tr key={item.id} className="hover:bg-hover/60 transition-colors">
                    <td className="py-2 px-4 font-mono text-text-muted tabular-nums whitespace-nowrap" suppressHydrationWarning>
                      {formatted}
                    </td>
                    <td className="py-2 px-4 text-right font-mono font-semibold text-text-primary tabular-nums whitespace-nowrap" suppressHydrationWarning>
                      {formatVnd(Number(item.amount), item.currency)}
                    </td>
                    <td className="py-2 px-4 text-text-secondary font-medium">{item.channel}</td>
                    <td className="py-2 px-4 text-right text-text-secondary font-medium">
                      {formatTxnStatus(item.status)}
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
