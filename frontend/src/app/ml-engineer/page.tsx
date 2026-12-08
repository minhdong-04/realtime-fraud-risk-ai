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
import { Eye } from "lucide-react";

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
  const [pendingSwitch, setPendingSwitch] = useState<{ version: string; mode: "promote" | "rollback" } | null>(null);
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
      setTelemetryError(
        failedCount > 0 ? `Có ${failedCount} nguồn dữ liệu MLOps tạm thời không phản hồi; chỉ số hiển thị có thể chưa đầy đủ.` : null
      );
    } finally {
      setLoading(false);
    }
  }, [showNotification]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleActivateModel = async (version: string, mode: "promote" | "rollback", reason: string) => {
    if (!isMLEngineer) return showNotification("error", "Không đủ quyền thực hiện", "Chỉ kỹ sư MLOps mới có quyền kích hoạt mô hình.");
    setPromoting(true);
    try {
      if (mode === "rollback") {
        await rollbackModelVersion(version, reason);
      } else {
        await promoteModelVersion(version, reason);
      }
      showNotification("success", "Kích hoạt thành công", `Phiên bản ${version} đã chuyển sang vận hành chính và ghi nhật ký kiểm toán.`);
      setPendingSwitch(null);
      await loadAll();
    } catch (err: unknown) {
      showNotification("error", "Kích hoạt thất bại", err instanceof Error ? err.message : `Không thể kích hoạt mô hình ${version}.`);
    } finally {
      setPromoting(false);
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
      showNotification(
        "success",
        "Đã tạo phiên bản ứng viên mới",
        `${res.version} (PR-AUC ${res.pr_auc}, ${res.labels_used} nhãn phản hồi) đang bật Shadow.`
      );
      await loadAll();
    } catch (err: unknown) {
      showNotification("error", "Huấn luyện lại thất bại", err instanceof Error ? err.message : "Không thể huấn luyện từ nhãn phản hồi.");
    } finally {
      setRetraining(false);
    }
  };

  return (
    <div className="space-y-5">
      {!isMLEngineer && (
        <div className="px-4 py-2.5 rounded-md bg-accent-soft border border-accent-border flex flex-wrap items-center justify-between gap-2 text-xs text-text-primary">
          <span className="flex items-center gap-2 font-medium">
            <Eye className="w-4 h-4 text-accent-text shrink-0" strokeWidth={1.75} />
            Chế độ chỉ xem — Vai trò {user?.role}. Chỉ kỹ sư MLOps mới có quyền thay đổi mô hình vận hành, Shadow hoặc kích hoạt bản mới.
          </span>
          <span className="font-mono font-semibold text-accent-text">Chỉ xem</span>
        </div>
      )}

      <div className="border-b border-border-default pb-4 flex flex-col lg:flex-row lg:items-end justify-between gap-4">
        <div className="space-y-1">
          <h1 className="text-xl font-bold text-text-primary">Quản lý mô hình</h1>
          <p className="text-xs text-text-muted">
            Theo dõi dịch chuyển dữ liệu (PSI), độ trễ API, chạy thử Shadow và kích hoạt phiên bản có kiểm toán
          </p>
        </div>
        <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-md bg-surface border border-border-default text-xs font-mono tabular-nums text-text-secondary w-fit">
          <span>Champion: <strong className="text-text-primary">{shadow?.champion_version || "v1.0.0"}</strong></span>
          <span aria-hidden="true" className="text-border-strong">|</span>
          <span>Shadow: <strong className="text-accent-text">{shadow?.shadow_version || "Tắt"}</strong></span>
        </div>
      </div>

      {telemetryError && (
        <div role="alert" className="px-4 py-2.5 rounded-md bg-risk-high-soft border border-risk-high-border text-xs text-risk-high font-medium">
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
        onRequestActivate={(version, mode) => setPendingSwitch({ version, mode })}
      />
      <DynamicRulesPanel rules={rules} canEdit={canEditRules} onRefresh={loadAll} />
      <PromoteConfirmModal
        version={pendingSwitch?.version ?? null}
        mode={pendingSwitch?.mode ?? "promote"}
        promoting={promoting}
        onConfirm={handleActivateModel}
        onClose={() => setPendingSwitch(null)}
      />
    </div>
  );
}
