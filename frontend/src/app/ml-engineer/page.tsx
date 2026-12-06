"use client";

import "@/lib/suppress-hydration";
import React, { useEffect, useState, useCallback } from "react";
import {
  fetchDriftMetrics,
  fetchLatencyMetrics,
  fetchModelVersions,
  fetchShadowComparison,
  promoteModelVersion,
  rollbackModelVersion,
  toggleShadowMode,
} from "@/lib/api";
import { DriftMetrics, LatencyMetrics, ModelVersion, ShadowComparison } from "@/types/fraud.types";
import { formatModelStatus, TERM_TOOLTIPS } from "@/lib/terminology";
import { MlOpsTelemetryBar } from "@/components/MlOpsTelemetryBar";
import { PromoteConfirmModal } from "@/components/PromoteConfirmModal";
import { TermTooltip } from "@/components/TermTooltip";
import { useNotification } from "@/components/NotificationProvider";
import { useAuth } from "@/components/AuthProvider";
import { Cpu, Award, AlertTriangle, ArrowUpRight, Radio, Lock, Eye, RotateCcw, RefreshCw } from "lucide-react";

/**
 * {
 *   func   : MLEngineerPage
 *   desc   : Trang quan tri MLOps Model Registry, giam sat Drift/Latency/Shadow va dieu phoi Promote/Rollback
 *   input  : None
 *   output : JSX.Element
 *   loop   : 1 loop — hien thi bang doi sanh cac phien ban mo hinh
 * }
 */
export default function MLEngineerPage() {
  const [models, setModels] = useState<ModelVersion[]>([]);
  const [drift, setDrift] = useState<DriftMetrics | null>(null);
  const [latency, setLatency] = useState<LatencyMetrics | null>(null);
  const [shadow, setShadow] = useState<ShadowComparison | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [confirmPromote, setConfirmPromote] = useState<string | null>(null);
  const [promoting, setPromoting] = useState(false);
  const [busyVersion, setBusyVersion] = useState<string | null>(null);
  const { showNotification } = useNotification();
  const { user } = useAuth();
  const isMLEngineer = user?.role === "ML_ENGINEER";

  const loadAll = useCallback(async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const [mRes, dRes, lRes, sRes] = await Promise.allSettled([
        fetchModelVersions(),
        fetchDriftMetrics(),
        fetchLatencyMetrics(),
        fetchShadowComparison(),
      ]);
      if (mRes.status === "fulfilled") {
        setModels(mRes.value);
      } else {
        const msg = mRes.reason instanceof Error ? mRes.reason.message : "Không thể lấy danh sách mô hình từ máy chủ.";
        setErrorMsg(msg);
        showNotification("error", "Lỗi tải danh sách mô hình", msg);
      }
      if (dRes.status === "fulfilled") setDrift(dRes.value);
      if (lRes.status === "fulfilled") setLatency(lRes.value);
      if (sRes.status === "fulfilled") setShadow(sRes.value);
    } finally {
      setLoading(false);
    }
  }, [showNotification]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handlePromote = async (version: string) => {
    if (!isMLEngineer) return showNotification("error", "Không đủ quyền thực hiện", "Chỉ kỹ sư MLOps mới có quyền nâng cấp mô hình.");
    setPromoting(true);
    try {
      await promoteModelVersion(version);
      showNotification("success", "Nâng cấp thành công", `Phiên bản ${version} đã chuyển sang trạng thái đang vận hành.`);
      setConfirmPromote(null);
      await loadAll();
    } catch {
      showNotification("error", "Nâng cấp thất bại", `Không thể nâng cấp mô hình ${version}.`);
    } finally {
      setPromoting(false);
    }
  };

  const handleRollback = async (version: string) => {
    if (!isMLEngineer) return showNotification("error", "Không đủ quyền thực hiện", "Chỉ kỹ sư MLOps mới có quyền khôi phục mô hình.");
    setBusyVersion(version);
    try {
      await rollbackModelVersion(version);
      showNotification("success", "Khôi phục thành công", `Đã khôi phục phiên bản ${version} làm mô hình vận hành chính.`);
      await loadAll();
    } catch {
      showNotification("error", "Khôi phục thất bại", `Không thể khôi phục mô hình ${version}.`);
    } finally {
      setBusyVersion(null);
    }
  };

  const handleToggleShadow = async (version: string) => {
    if (!isMLEngineer) return showNotification("error", "Không đủ quyền thực hiện", "Chỉ kỹ sư MLOps mới có quyền bật hoặc tắt chế độ Shadow.");
    setBusyVersion(version);
    try {
      await toggleShadowMode(version);
      showNotification("info", "Chế độ Shadow", `Đã chuyển đổi trạng thái Shadow cho phiên bản ${version}.`);
      await loadAll();
    } catch {
      showNotification("error", "Lỗi cập nhật", "Chuyển đổi chế độ Shadow thất bại.");
    } finally {
      setBusyVersion(null);
    }
  };

  return (
    <div className="space-y-6">
      {!isMLEngineer && (
        <div className="px-4 py-3 rounded-xl bg-[#4338CA]/15 border border-[#A5B4FC]/35 flex flex-wrap items-center justify-between gap-2 text-xs text-[#F1F5F9]">
          <span className="flex items-center gap-2 font-semibold">
            <Eye className="w-4 h-4 text-[#A5B4FC]" strokeWidth={1.75} />
            Chế độ chỉ xem — Vai trò {user?.role}. Chỉ kỹ sư MLOps mới có quyền thay đổi mô hình vận hành, Shadow hoặc khôi phục.
          </span>
          <span className="px-2.5 py-0.5 rounded-md bg-[#4338CA]/30 border border-[#A5B4FC]/40 text-[#A5B4FC] font-mono font-semibold">
            Chỉ xem
          </span>
        </div>
      )}

      <div className="surface-card rounded-xl p-6 sm:p-7 flex flex-col lg:flex-row lg:items-center justify-between gap-5">
        <div className="flex items-center gap-3.5">
          <div className="w-11 h-11 rounded-lg bg-[#182233] border border-[#243247] flex items-center justify-center shrink-0">
            <Cpu className="w-5 h-5 text-[#60B6DF]" strokeWidth={1.75} />
          </div>
          <div>
            <h1 className="text-xl sm:text-2xl font-bold text-[#F1F5F9]">Quản lý mô hình</h1>
            <p className="text-xs sm:text-sm text-[#94A3B8] mt-0.5">
              Theo dõi độ lệch dữ liệu, độ trễ, chạy thử mô hình mới (Shadow) và quyết định nâng cấp hoặc khôi phục
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2 px-3.5 py-2 rounded-lg bg-[#182233] border border-[#243247] text-xs font-mono tabular-nums text-[#CBD5E1] w-fit">
          <Radio className="w-4 h-4 text-[#60B6DF]" strokeWidth={1.75} />
          <span>Champion: {shadow?.champion_version || "v1.0.0"}</span>
          <span className="text-[#5B7192]">|</span>
          <span>Shadow: {shadow?.shadow_version || "Tắt"}</span>
        </div>
      </div>

      <MlOpsTelemetryBar drift={drift} latency={latency} shadow={shadow} />

      <div className="surface-card rounded-xl">
        <div className="p-6 border-b border-[#243247]">
          <h2 className="text-base font-bold text-[#F1F5F9]">
            So sánh các phiên bản mô hình
          </h2>
          <p className="text-xs text-[#94A3B8] mt-0.5 tabular-nums">
            Đánh giá độc lập trên tập kiểm thử IEEE-CIS (118.108 giao dịch) • 16 đặc trưng online và hiệu chỉnh Platt
          </p>
        </div>

        {loading ? (
          <div className="p-6 space-y-3" aria-busy="true">
            {[1, 2, 3].map((row) => <div key={row} className="h-11 rounded-lg bg-[#182233] animate-pulse" />)}
            <p className="text-center text-xs text-[#94A3B8] pt-1">Đang tải danh sách phiên bản mô hình...</p>
          </div>
        ) : errorMsg ? (
          <div className="p-10 text-center space-y-4">
            <AlertTriangle className="w-6 h-6 text-[#F28B9C] mx-auto" strokeWidth={1.75} />
            <p className="text-sm text-[#F28B9C] font-semibold">{errorMsg}</p>
            <button type="button" onClick={loadAll} className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#0E7490] hover:bg-[#155E75] text-white text-xs font-semibold transition-colors cursor-pointer">
              <RefreshCw className="w-3.5 h-3.5" strokeWidth={1.75} /> Thử tải lại
            </button>
          </div>
        ) : models.length === 0 ? (
          <div className="p-10 text-center space-y-3">
            <p className="text-sm text-[#94A3B8]">Chưa có phiên bản mô hình nào được đăng ký.</p>
            <button type="button" onClick={loadAll} className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#182233] hover:bg-[#1E2B40] border border-[#5B7192] text-[#F1F5F9] text-xs font-semibold transition-colors cursor-pointer">
              <RefreshCw className="w-3.5 h-3.5" strokeWidth={1.75} /> Tải lại danh sách
            </button>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-[#CBD5E1]">
              <thead className="bg-[#182233] text-xs text-[#94A3B8] font-semibold border-b border-[#243247] whitespace-nowrap">
                <tr>
                  <th scope="col" className="px-4 py-3.5">Phiên bản</th>
                  <th scope="col" className="px-4 py-3.5">Trạng thái</th>
                  <th scope="col" className="px-4 py-3.5">PR-AUC</th>
                  <th scope="col" className="px-4 py-3.5">Recall</th>
                  <th scope="col" className="px-4 py-3.5">Precision</th>
                  <th scope="col" className="px-4 py-3.5">Brier Score</th>
                  <th scope="col" className="px-4 py-3.5">
                    <span className="inline-flex items-center gap-1.5">
                      <span>Chi phí kỳ vọng</span>
                      <TermTooltip text={TERM_TOOLTIPS.expectedCost} label="Giải thích chi phí kỳ vọng" align="right" placement="bottom" />
                    </span>
                  </th>
                  <th scope="col" className="px-4 py-3.5 text-right">Thao tác</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#243247] text-xs">
                {/* { loop-1: hien thi tung phien ban mo hinh va thao tac promote/rollback/shadow } */}
                {models.map((m) => {
                  const isProd = m.status === "PRODUCTION";
                  const isRetired = m.status === "RETIRED";
                  const isShadow = Boolean(m.isShadow || m.is_shadow);
                  const rowBusy = busyVersion === m.version || promoting;
                  const statusClass = isProd
                    ? "bg-[#047857]/20 text-[#4ADE9E] border-[#4ADE9E]/40"
                    : isRetired
                    ? "bg-[#182233] text-[#94A3B8] border-[#243247]"
                    : "bg-[#F3C669]/15 text-[#F3C669] border-[#F3C669]/40";

                  return (
                    <tr key={m.id} className={`hover:bg-[#1E2B40] transition-colors ${isProd ? "bg-[#0E7490]/10" : ""}`}>
                      <td className="px-4 py-4 whitespace-nowrap">
                        <div className="flex items-center gap-2">
                          <span className="font-mono font-bold text-[#F1F5F9] tabular-nums">{m.version}</span>
                          {isProd && (
                            <span className="inline-flex items-center gap-1 text-[11px] px-2 py-0.5 rounded-md bg-[#047857]/20 text-[#4ADE9E] border border-[#4ADE9E]/40 font-semibold">
                              <Award className="w-3 h-3" strokeWidth={1.75} /> Champion
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="px-4 py-4 whitespace-nowrap">
                        <span className={`inline-block px-2.5 py-0.5 rounded-md text-[11px] font-semibold border ${statusClass}`}>{formatModelStatus(m.status)}</span>
                      </td>
                      <td className="px-4 py-4 font-semibold text-[#60B6DF] tabular-nums whitespace-nowrap">{m.prAuc ?? m.pr_auc ?? 0}</td>
                      <td className="px-4 py-4 font-semibold text-[#F1F5F9] tabular-nums whitespace-nowrap">{m.recall}</td>
                      <td className="px-4 py-4 tabular-nums whitespace-nowrap">{m.precision}</td>
                      <td className="px-4 py-4 text-[#4ADE9E] font-semibold tabular-nums whitespace-nowrap">{m.brierScore ?? m.brier_score ?? 0}</td>
                      <td className="px-4 py-4 font-bold text-[#F1F5F9] tabular-nums whitespace-nowrap">${(m.expectedCost ?? m.expected_cost ?? 0).toLocaleString("en-US")}</td>
                      <td className="px-4 py-4 text-right whitespace-nowrap">
                        {!isProd && (
                          <div className="inline-flex items-center justify-end gap-2">
                            <button
                              type="button"
                              disabled={!isMLEngineer || rowBusy}
                              onClick={() => handleToggleShadow(m.version)}
                              className={`px-3 py-1.5 rounded-lg text-xs font-semibold border whitespace-nowrap transition-colors disabled:opacity-50 cursor-pointer ${
                                isShadow ? "bg-[#4338CA]/25 text-[#A5B4FC] border-[#A5B4FC]/40" : "bg-[#182233] text-[#CBD5E1] border-[#5B7192] hover:bg-[#1E2B40] hover:text-[#F1F5F9]"
                              }`}
                            >
                              Chạy thử (Shadow): {isShadow ? "Bật" : "Tắt"}
                            </button>
                            {isRetired ? (
                              <button
                                type="button"
                                disabled={!isMLEngineer || rowBusy}
                                onClick={() => handleRollback(m.version)}
                                className="px-3 py-1.5 rounded-lg bg-[#F3C669]/15 hover:bg-[#F3C669]/25 text-[#F3C669] border border-[#F3C669]/40 text-xs font-semibold whitespace-nowrap transition-colors inline-flex items-center gap-1 disabled:opacity-50 cursor-pointer"
                              >
                                <RotateCcw className="w-3.5 h-3.5" strokeWidth={1.75} /> Khôi phục
                              </button>
                            ) : (
                              <button
                                type="button"
                                disabled={!isMLEngineer || rowBusy}
                                onClick={() => setConfirmPromote(m.version)}
                                className="px-3 py-1.5 rounded-lg bg-[#0E7490] hover:bg-[#155E75] text-white text-xs font-semibold whitespace-nowrap transition-colors inline-flex items-center gap-1 disabled:opacity-50 cursor-pointer"
                              >
                                {!isMLEngineer ? <><Lock className="w-3.5 h-3.5" strokeWidth={1.75} /> Khóa</> : <>Nâng cấp <ArrowUpRight className="w-3.5 h-3.5" strokeWidth={1.75} /></>}
                              </button>
                            )}
                          </div>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <PromoteConfirmModal version={confirmPromote} promoting={promoting} onConfirm={handlePromote} onClose={() => setConfirmPromote(null)} />
    </div>
  );
}
