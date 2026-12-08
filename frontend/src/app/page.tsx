"use client";

import "@/lib/suppress-hydration";
import React from "react";
import Link from "next/link";
import { ArrowRight, Lock } from "lucide-react";

const ROLE_GATEWAYS = [
  {
    title: "Chuyên viên rà soát",
    role: "ANALYST",
    href: "/analyst",
    desc: "Hàng đợi phân loại rủi ro Keyset Cursor O(1), đồ thị liên kết thực thể (Entity-Graph) và giải thích SHAP TreeExplainer.",
  },
  {
    title: "Quản lý rủi ro",
    role: "MANAGER",
    href: "/manager",
    desc: "Theo dõi KPI 14 ngày, kiểm soát tỷ lệ gian lận ≤ 2,0%, cảnh báo sai FPR ≤ 8,0% và xuất báo cáo CSV.",
  },
  {
    title: "Kỹ sư MLOps",
    role: "ML_ENGINEER",
    href: "/ml-engineer",
    desc: "Quản lý phiên bản mô hình, đối sánh Champion vs Shadow, dịch chuyển dữ liệu PSI và kích hoạt có kiểm toán.",
  },
];

const ARCHITECTURE_LAYERS = [
  {
    stage: "Tầng 1",
    title: "Data Streaming Ingestion",
    desc: "FastAPI + Apache Kafka tiếp nhận luồng giao dịch, đảm bảo idempotency và outbox tin cậy.",
  },
  {
    stage: "Tầng 2",
    title: "Causal 20-Feature Store",
    desc: "16 đặc trưng cửa sổ thời gian + 4 đặc trưng đồ thị thực thể nhân quả (không rò rỉ dữ liệu).",
  },
  {
    stage: "Tầng 3",
    title: "Calibrated Risk Engine",
    desc: "XGBoost + Platt (kênh chính) kèm kênh dị thường zero-day Isolation Forest và quy tắc động.",
  },
  {
    stage: "Tầng 4",
    title: "HITL & MLOps Governance",
    desc: "Hàng đợi rà soát Human-in-the-Loop, Conditional SHAP, Entity-Graph và vòng lặp học lại.",
  },
];

const SYSTEM_HIGHLIGHTS = [
  { value: "3,65M", label: "Giao dịch kiểm chuẩn (3 tập dữ liệu)" },
  { value: "0,89 ms", label: "Suy luận mô hình CPU (P95)" },
  { value: "0,1537", label: "PR-AUC IEEE-CIS (+14,6% Entity-Graph)" },
  { value: "138,8 TPS", label: "Tải thật Docker 4 workers (0,0% lỗi)" },
];

/**
 * Cổng tổng quan kiến trúc và điều hướng 3 phân hệ phân quyền RBAC của SentinelRisk AI.
 */
export default function HomePage() {
  return (
    <div className="space-y-8 pb-8">
      <section className="border-b border-border-default pb-6 space-y-5">
        <div className="max-w-3xl space-y-3">
          <h1 className="text-2xl sm:text-3xl font-bold text-text-primary tracking-tight leading-tight">
            Nền tảng phát hiện gian lận thời gian thực &amp; MLOps v3.0
          </h1>

          <p className="text-sm text-text-secondary max-w-2xl leading-relaxed">
            Kiến trúc 20 đặc trưng nhân quả (Causal Entity-Graph) kết hợp Conditional SHAP, đồ thị vòng gian lận, giám sát dịch chuyển dữ liệu PSI/Page-Hinkley và phân quyền 3 vai trò chuẩn ngân hàng.
          </p>

          <div className="flex flex-wrap items-center gap-2.5 pt-1">
            <Link
              href="/analyst"
              className="px-4 py-2 rounded-md bg-accent hover:bg-accent-hover text-white font-semibold text-xs transition-colors inline-flex items-center gap-1.5"
            >
              Vào hàng đợi rà soát <ArrowRight className="w-3.5 h-3.5" strokeWidth={1.75} />
            </Link>
            <Link
              href="/login"
              className="px-4 py-2 rounded-md bg-surface hover:bg-hover border border-border-strong text-text-primary font-semibold text-xs transition-colors inline-flex items-center gap-1.5"
            >
              <Lock className="w-3.5 h-3.5 text-text-muted" strokeWidth={1.75} /> Cổng đăng nhập JWT
            </Link>
          </div>
        </div>

        <div className="surface-card rounded-lg grid grid-cols-2 lg:grid-cols-4 divide-y lg:divide-y-0 lg:divide-x divide-border-default">
          {/* { loop-1: dải chỉ số kiểm chuẩn hệ thống } */}
          {SYSTEM_HIGHLIGHTS.map((stat) => (
            <div key={stat.label} className="px-4 py-3.5 space-y-0.5">
              <div className="text-lg sm:text-xl font-bold font-sans tabular-nums text-text-primary">
                {stat.value}
              </div>
              <div className="text-xs text-text-muted">{stat.label}</div>
            </div>
          ))}
        </div>
      </section>

      <section className="space-y-3">
        <div>
          <h2 className="text-base font-bold text-text-primary">3 cổng tác nghiệp phân quyền (RBAC)</h2>
          <p className="text-xs text-text-muted mt-0.5">
            Chọn vai trò để truy cập trực tiếp quy trình vận hành kiểm soát rủi ro
          </p>
        </div>

        <div className="surface-card rounded-lg grid grid-cols-1 md:grid-cols-3 divide-y md:divide-y-0 md:divide-x divide-border-default">
          {/* { loop-2: 3 phân hệ theo vai trò RBAC } */}
          {ROLE_GATEWAYS.map((item) => (
            <div key={item.role} className="p-5 flex flex-col justify-between gap-4">
              <div className="space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="text-sm font-bold text-text-primary">{item.title}</h3>
                  <span className="text-[11px] font-mono text-text-muted">{item.role}</span>
                </div>
                <p className="text-xs text-text-secondary leading-relaxed">{item.desc}</p>
              </div>

              <Link
                href={item.href}
                className="inline-flex items-center gap-1 text-xs font-semibold text-accent-text hover:underline w-fit"
              >
                Mở phân hệ <ArrowRight className="w-3.5 h-3.5" strokeWidth={1.75} />
              </Link>
            </div>
          ))}
        </div>
      </section>

      <section className="space-y-3">
        <div>
          <h2 className="text-base font-bold text-text-primary">Kiến trúc xử lý 4 tầng (Clean Architecture)</h2>
          <p className="text-xs text-text-muted mt-0.5">
            Từ tiếp nhận dòng giao dịch tốc độ cao đến phán quyết có giải thích SHAP và kiểm toán
          </p>
        </div>

        <div className="surface-card rounded-lg grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 divide-y sm:divide-y-0 sm:divide-x divide-border-default">
          {/* { loop-3: 4 tầng kiến trúc xử lý } */}
          {ARCHITECTURE_LAYERS.map((layer) => (
            <div key={layer.stage} className="p-5 space-y-1.5">
              <span className="text-[11px] font-mono font-semibold text-text-muted block">{layer.stage}</span>
              <h3 className="text-sm font-bold text-text-primary">{layer.title}</h3>
              <p className="text-xs text-text-secondary leading-relaxed">{layer.desc}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
