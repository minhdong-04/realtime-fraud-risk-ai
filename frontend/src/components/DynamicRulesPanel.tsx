"use client";

import React, { useState } from "react";
import { BusinessRule } from "@/types/fraud.types";
import { createBusinessRule, deleteBusinessRule, updateBusinessRule } from "@/lib/api";
import { useNotification } from "@/components/NotificationProvider";
import { Plus, Trash2 } from "lucide-react";

interface Props {
  rules: BusinessRule[];
  canEdit: boolean;
  onRefresh: () => Promise<void>;
}

const RULE_FIELDS = [
  { value: "amount", label: "Số tiền giao dịch (VND)" },
  { value: "txn_count_5m", label: "Số giao dịch trong 5 phút qua" },
  { value: "txn_count_1h", label: "Số giao dịch trong 1 giờ qua" },
  { value: "txn_count_24h", label: "Số giao dịch trong 24 giờ qua" },
  { value: "amount_sum_1h", label: "Tổng tiền giao dịch trong 1 giờ qua" },
  { value: "amount_ratio", label: "Số tiền so với trung bình 30 ngày" },
  { value: "new_device_flag", label: "Thiết bị mới (1 = có)" },
  { value: "new_merchant_flag", label: "Merchant mới (1 = có)" },
];

const FIELD_MAP = Object.fromEntries(RULE_FIELDS.map((f) => [f.value, f.label]));

/**
 * Bảng quản trị quy tắc rủi ro động (thêm, bật/tắt, xóa trực tiếp trên luồng chấm điểm).
 */
export function DynamicRulesPanel({ rules, canEdit, onRefresh }: Props) {
  const { showNotification } = useNotification();
  const [name, setName] = useState("");
  const [field, setField] = useState("amount");
  const [operator, setOperator] = useState(">");
  const [threshold, setThreshold] = useState("25000000");
  const [action, setAction] = useState<"FORCE_HIGH" | "ADD_SCORE">("FORCE_HIGH");
  const [scoreDelta, setScoreDelta] = useState("20");
  const [busyId, setBusyId] = useState<string | null>(null);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!canEdit || name.trim().length < 3) return;
    setBusyId("create");
    try {
      await createBusinessRule({
        name: name.trim(),
        field,
        operator,
        threshold: Number(threshold),
        action,
        score_delta: action === "ADD_SCORE" ? Number(scoreDelta) : 0,
        enabled: true,
      });
      setName("");
      showNotification("success", "Đã thêm quy tắc mới", "Quy tắc đang có hiệu lực ngay trên luồng chấm điểm.");
      await onRefresh();
    } catch (err: unknown) {
      showNotification("error", "Không thể thêm quy tắc", err instanceof Error ? err.message : "Dữ liệu không hợp lệ.");
    } finally {
      setBusyId(null);
    }
  };

  const handleToggle = async (rule: BusinessRule) => {
    if (!canEdit) return;
    setBusyId(rule.id);
    try {
      await updateBusinessRule(rule.id, { enabled: !rule.enabled });
      await onRefresh();
    } catch (err: unknown) {
      showNotification("error", "Lỗi cập nhật", err instanceof Error ? err.message : "Không thể đổi trạng thái quy tắc.");
    } finally {
      setBusyId(null);
    }
  };

  const handleDelete = async (rule: BusinessRule) => {
    if (!canEdit) return;
    setBusyId(rule.id);
    try {
      await deleteBusinessRule(rule.id);
      showNotification("info", "Đã xóa quy tắc", `Đã gỡ quy tắc "${rule.name}".`);
      await onRefresh();
    } catch (err: unknown) {
      showNotification("error", "Lỗi xóa quy tắc", err instanceof Error ? err.message : "Không thể xóa quy tắc này.");
    } finally {
      setBusyId(null);
    }
  };

  const inputClass =
    "px-2.5 py-1.5 rounded-md bg-surface border border-border-strong text-text-primary placeholder:text-text-muted focus:border-accent focus:outline-none";

  return (
    <section aria-label="Quy tắc rủi ro động" className="surface-card rounded-lg overflow-hidden">
      <div className="px-5 py-4 border-b border-border-default flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-bold text-text-primary">Quy tắc rủi ro động</h2>
          <p className="text-xs text-text-muted mt-0.5 tabular-nums">
            Áp dụng song song với mô hình AI và ghi nhật ký kiểm toán · Đang bật{" "}
            <strong className="font-mono text-text-primary">
              {rules.filter((r) => r.enabled).length}/{rules.length}
            </strong>{" "}
            quy tắc
          </p>
        </div>
      </div>

      {canEdit && (
        <form
          onSubmit={handleAdd}
          className="px-5 py-3.5 border-b border-border-default bg-inset/50 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-2.5 text-xs"
        >
          <input
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Tên quy tắc (VD: Giao dịch > 25 triệu)"
            required
            minLength={3}
            className={`lg:col-span-2 ${inputClass}`}
          />
          <select value={field} onChange={(e) => setField(e.target.value)} aria-label="Trường kiểm tra" className={inputClass}>
            {RULE_FIELDS.map((f) => <option key={f.value} value={f.value}>{f.label}</option>)}
          </select>
          <div className="flex gap-2">
            <select value={operator} onChange={(e) => setOperator(e.target.value)} aria-label="Điều kiện so sánh" className={`w-16 font-mono ${inputClass}`}>
              {[">", ">=", "<", "<=", "=="].map((op) => <option key={op} value={op}>{op}</option>)}
            </select>
            <input
              type="number"
              step="any"
              value={threshold}
              onChange={(e) => setThreshold(e.target.value)}
              aria-label="Ngưỡng áp dụng"
              required
              className={`flex-1 min-w-0 font-mono tabular-nums ${inputClass}`}
            />
          </div>
          <div className="flex gap-2">
            <select
              value={action}
              onChange={(e) => setAction(e.target.value as "FORCE_HIGH" | "ADD_SCORE")}
              aria-label="Hành động"
              className={`flex-1 min-w-0 ${inputClass}`}
            >
              <option value="FORCE_HIGH">Nâng rủi ro cao</option>
              <option value="ADD_SCORE">Cộng điểm rủi ro</option>
            </select>
            {action === "ADD_SCORE" && (
              <input
                type="number"
                min={-50}
                max={50}
                step={1}
                required
                value={scoreDelta}
                onChange={(e) => setScoreDelta(e.target.value)}
                aria-label="Điểm cộng"
                className={`w-16 font-mono tabular-nums ${inputClass}`}
              />
            )}
          </div>
          <button
            type="submit"
            disabled={busyId === "create"}
            className="inline-flex items-center justify-center gap-1.5 px-3 py-1.5 rounded-md bg-accent hover:bg-accent-hover text-white font-semibold whitespace-nowrap transition-colors disabled:opacity-50 cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5" strokeWidth={1.75} /> Thêm quy tắc
          </button>
        </form>
      )}

      <div className="divide-y divide-border-default text-xs">
        {rules.length === 0 ? (
          <div className="p-6 text-center text-text-muted">Chưa có quy tắc rủi ro động nào.</div>
        ) : (
          /* { loop-1: kết xuất từng quy tắc rủi ro động } */
          rules.map((rule) => (
            <div key={rule.id} className="px-5 py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3 hover:bg-hover/60 transition-colors">
              <div className="space-y-0.5 min-w-0">
                <div className="font-semibold text-text-primary flex flex-wrap items-center gap-2">
                  <span>{rule.name}</span>
                  <span
                    className={`px-2 py-0.5 rounded text-[11px] font-semibold border whitespace-nowrap ${
                      rule.action === "FORCE_HIGH"
                        ? "bg-risk-high-soft text-risk-high border-risk-high-border"
                        : "bg-risk-medium-soft text-risk-medium border-risk-medium-border"
                    }`}
                  >
                    {rule.action === "FORCE_HIGH" ? "Nâng lên rủi ro cao" : `Cộng ${rule.score_delta >= 0 ? "+" : ""}${rule.score_delta} điểm`}
                  </span>
                </div>
                <div className="text-text-muted font-mono tabular-nums text-[11px]">
                  {FIELD_MAP[rule.field] || rule.field} ({rule.field}){" "}
                  <strong className="text-text-secondary">
                    {rule.operator} {rule.threshold.toLocaleString("vi-VN")}
                  </strong>
                </div>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <button
                  type="button"
                  disabled={!canEdit || busyId === rule.id}
                  onClick={() => handleToggle(rule)}
                  className={`px-2.5 py-1 rounded-md text-xs font-semibold border whitespace-nowrap transition-colors disabled:opacity-50 cursor-pointer ${
                    rule.enabled
                      ? "bg-accent-soft text-accent-text border-accent-border"
                      : "bg-inset text-text-muted border-border-default"
                  }`}
                >
                  {rule.enabled ? "Đang bật" : "Đang tắt"}
                </button>
                {canEdit && (
                  <button
                    type="button"
                    disabled={busyId === rule.id}
                    onClick={() => handleDelete(rule)}
                    aria-label={`Xóa quy tắc ${rule.name}`}
                    className="p-1.5 rounded-md hover:bg-risk-high-soft text-text-muted hover:text-risk-high border border-border-default transition-colors disabled:opacity-50 cursor-pointer"
                  >
                    <Trash2 className="w-3.5 h-3.5" strokeWidth={1.75} />
                  </button>
                )}
              </div>
            </div>
          ))
        )}
      </div>
    </section>
  );
}
