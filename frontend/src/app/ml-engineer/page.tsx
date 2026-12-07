"use client";

import "@/lib/suppress-hydration";
import React, { useEffect, useState, useCallback } from "react";
import {
  fetchBusinessRules,
  fetchDriftMetrics,
  fetchFeedbackSummary,
  fetchLatencyMetrics,
  fetchModelVersions,
  fetchShadowComparison,
  promoteModelVersion,
  retrainModelFromFeedback,
  rollbackModelVersion,
  toggleShadowMode,
} from "@/lib/api";
import {
  BusinessRule,
  DriftMetrics,
  FeedbackSummary,
  LatencyMetrics,
  ModelVersion,
  ShadowComparison,
} from "@/types/fraud.types";
import { MlOpsTelemetryBar } from "@/components/MlOpsTelemetryBar";
import { FeedbackRetrainCard } from "@/components/FeedbackRetrainCard";
import { ModelComparisonTable } from "@/components/ModelComparisonTable";
import { DynamicRulesPanel } from "@/components/DynamicRulesPanel";
import { PromoteConfirmModal } from "@/components/PromoteConfirmModal";
import { useNotification } from "@/components/NotificationProvider";
import { useAuth } from "@/components/AuthProvider";
import { Cpu, Eye, Radio } from "lucide-react";

/**
 * Trang quản lý mô hình: theo dõi PSI/P95/Shadow, học lại từ phản hồi, đối sánh phiên bản và quy tắc rủi ro động.
 */
export default function MLEngineerPage() {
  const [models, setModels] = useState<ModelVersion[]>([]);
  const [drift, setDrift] = useState<DriftMetrics | null>(null);
  const [latency, setLatency] = useState<LatencyMetrics | null>(null);
  const [shadow, setShadow] = useState<ShadowComparison | null>(null);
  const [feedback, setFeedback] = useState<FeedbackSummary | null>(null);
  const [rules, setRules] = useState<BusinessRule[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [telemetryError, setTelemetryError] = useState<string | null>(null);
  const [confirmPromote, setConfirmPromote] = useState<string | null>(null);
  const [promoting, setPromoting] = useState(false);
  const [retraining, setRetraining] = useState(false);
  const [busyVersion, setBusyVersion] = useState<string | null>(null);
  const { showNotification } = useNotification();
  const { user } = useAuth();
  const isMLEngineer = user?.role === "ML_ENGINEER";
  const canEditRules = user?.role === "ML_ENGINEER" || user?.role === "MANAGER";

  const loadAll = useCallback(async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const [mRes, dRes, lRes, sRes, fRes, rRes] = await Promise.allSettled([
        fetchModelVersions(),
        fetchDriftMetrics(),
        fetchLatencyMetrics(),
        fetchShadowComparison(),
        fetchFeedbackSummary(),
        fetchBusinessRules(),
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
      if (fRes.status === "fulfilled") setFeedback(fRes.value);
      if (rRes.status === "fulfilled") setRules(rRes.value);
      const failedCount = [dRes, lRes, sRes, fRes, rRes].filter((r) => r.status === "rejected").length;
      setTelemetryError(failedCount > 0 ? `Có ${failedCount} nguồn dữ liệu MLOps tạm thời không phản hồi; chỉ số hiển thị có thể chưa đầy đủ.` : null);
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
    } catch (err: unknown) {
      showNotification("error", "Nâng cấp thất bại", err instanceof Error ? err.message : `Không thể nâng cấp mô hình ${version}.`);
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
    } catch (err: unknown) {
      showNotification("error", "Khôi phục thất bại", err instanceof Error ? err.message : `Không thể khôi phục mô hình ${version}.`);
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
    } catch (err: unknown) {
      showNotification("error", "Lỗi cập nhật", err instanceof Error ? err.message : "Chuyển đổi chế độ Shadow thất bại.");
    } finally {
      setBusyVersion(null);
    }
  };

  const handleRetrain = async () => {
    if (!isMLEngineer) return;
    setRetraining(true);
    try {
      const res = await retrainModelFromFeedback();
      showNotification("success", "Đã tạo phiên bản ứng viên mới", `${res.version} (PR-AUC ${res.pr_auc}, ${res.labels_used} nhãn phản hồi) đang bật Shadow.`);
      await loadAll();
    } catch (err: unknown) {
      showNotification("error", "Huấn luyện lại thất bại", err instanceof Error ? err.message : "Không thể huấn luyện từ nhãn phản hồi.");
    } finally {
      setRetraining(false);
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

      {telemetryError && (
        <div role="alert" className="px-4 py-3 rounded-xl bg-[#BE123C]/15 border border-[#F28B9C]/40 text-xs text-[#F28B9C] font-medium">
          {telemetryError}
        </div>
      )}

      <MlOpsTelemetryBar drift={drift} latency={latency} shadow={shadow} />
      <FeedbackRetrainCard summary={feedback} canRetrain={isMLEngineer} retraining={retraining} onRetrain={handleRetrain} />
      <ModelComparisonTable
        models={models}
        loading={loading}
        errorMsg={errorMsg}
        isMLEngineer={isMLEngineer}
        busyVersion={busyVersion}
        promoting={promoting}
        onReload={loadAll}
        onToggleShadow={handleToggleShadow}
        onRollback={handleRollback}
        onRequestPromote={setConfirmPromote}
      />
      <DynamicRulesPanel rules={rules} canEdit={canEditRules} onRefresh={loadAll} />
      <PromoteConfirmModal version={confirmPromote} promoting={promoting} onConfirm={handlePromote} onClose={() => setConfirmPromote(null)} />
    </div>
  );
}
