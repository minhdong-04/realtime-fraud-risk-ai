"use client";

import "@/lib/suppress-hydration";
import React from "react";
import Link from "next/link";
import {
  ShieldAlert,
  BarChart3,
  Cpu,
  ArrowRight,
  Zap,
  Database,
  Lock,
  Layers,
  CheckCircle2,
} from "lucide-react";

/**
 * {
 *   func   : HomePage
 *   desc   : Cong dieu hanh kien truc tong the SentinelRisk AI cho van hanh va bao ve do an
 *   input  : None
 *   output : JSX.Element
 *   loop   : 2 loops — duyet qua 3 cong vai tro & 4 tang kien truc
 * }
 */
export default function HomePage() {
  const roleGateways = [
    {
      title: "Chuyên viên rà soát",
      role: "ANALYST",
      href: "/analyst",
      icon: ShieldAlert,
      accentText: "text-[#60B6DF]",
      btnClass: "bg-[#0E7490] hover:bg-[#155E75] text-white",
      badge: "Tác nghiệp tuyến 1",
      desc: "Hàng đợi phân loại rủi ro Keyset Cursor O(1), đồ thị liên kết thực thể (Entity-Graph) và giải thích SHAP TreeExplainer.",
    },
    {
      title: "Quản lý rủi ro",
      role: "MANAGER",
      href: "/manager",
      icon: BarChart3,
      accentText: "text-[#4ADE9E]",
      btnClass: "bg-[#047857] hover:bg-[#065F46] text-white",
      badge: "Giám sát chiến lược",
      desc: "Theo dõi KPI thời gian thực, kiểm soát tỷ lệ gian lận ≤ 2,0%, cảnh báo sai FPR ≤ 8,0% và xuất báo cáo CSV.",
    },
    {
      title: "Kỹ sư MLOps",
      role: "ML_ENGINEER",
      href: "/ml-engineer",
      icon: Cpu,
      accentText: "text-[#A5B4FC]",
      btnClass: "bg-[#4338CA] hover:bg-[#3730A3] text-white",
      badge: "Hạ tầng kỹ thuật AI",
      desc: "Quản lý phiên bản mô hình, đối sánh Champion vs Shadow, dịch chuyển dữ liệu PSI và kích hoạt có kiểm toán.",
    },
  ];

  const architectureLayers = [
    {
      stage: "Tầng 1",
      title: "Data Streaming Ingestion",
      desc: "FastAPI + Apache Kafka tiếp nhận luồng giao dịch, đảm bảo idempotency và outbox tin cậy.",
      icon: Zap,
    },
    {
      stage: "Tầng 2",
      title: "Causal 20-Feature Store",
      desc: "16 đặc trưng cửa sổ thời gian + 4 đặc trưng đồ thị thực thể nhân quả (không rò rỉ dữ liệu).",
      icon: Database,
    },
    {
      stage: "Tầng 3",
      title: "Calibrated Risk Engine",
      desc: "XGBoost + Platt (kênh chính) kèm kênh dị thường zero-day Isolation Forest và quy tắc động.",
      icon: Cpu,
    },
    {
      stage: "Tầng 4",
      title: "HITL & MLOps Governance",
      desc: "Hàng đợi rà soát Human-in-the-Loop, Conditional SHAP, Entity-Graph và vòng lặp học lại.",
      icon: Layers,
    },
  ];

  const systemHighlights = [
    { value: "3,65M", label: "Giao dịch kiểm chuẩn (3 tập dữ liệu)", color: "text-[#60B6DF]" },
    { value: "0,89 ms", label: "Suy luận mô hình CPU (P95)", color: "text-[#4ADE9E]" },
    { value: "0,1537", label: "PR-AUC IEEE-CIS (+14,6% Entity-Graph)", color: "text-[#A5B4FC]" },
    { value: "138,8 TPS", label: "Tải thật Docker 4 workers (0,0% lỗi)", color: "text-[#F3C669]" },
  ];

  return (
    <div className="space-y-10 pb-8">
      {/* Hero Operational Header */}
      <section className="surface-card rounded-xl p-6 sm:p-10 space-y-6">
        <div className="max-w-3xl space-y-4">
          <h1 className="text-3xl sm:text-4xl font-bold text-[#F1F5F9] tracking-tight leading-tight">
            Nền tảng phát hiện gian lận thời gian thực &amp; MLOps v3.0
          </h1>

          <p className="text-sm sm:text-base text-[#CBD5E1] max-w-2xl leading-relaxed">
            Kiến trúc 20 đặc trưng nhân quả (Causal Entity-Graph) kết hợp Conditional SHAP, đồ thị vòng gian lận, giám sát dịch chuyển dữ liệu PSI/Page-Hinkley và phân quyền 3 vai trò chuẩn ngân hàng.
          </p>

          <div className="flex flex-wrap items-center gap-3 pt-1">
            <Link
              href="/analyst"
              className="px-5 py-2.5 rounded-lg bg-[#0E7490] hover:bg-[#155E75] text-white font-semibold text-sm transition-colors inline-flex items-center gap-2"
            >
              Vào hàng đợi rà soát <ArrowRight className="w-4 h-4" strokeWidth={1.75} />
            </Link>
            <Link
              href="/login"
              className="px-5 py-2.5 rounded-lg bg-[#182233] hover:bg-[#1E2B40] border border-[#5B7192] text-[#F1F5F9] font-semibold text-sm transition-colors inline-flex items-center gap-2"
            >
              <Lock className="w-4 h-4 text-[#60B6DF]" strokeWidth={1.75} /> Cổng Đăng Nhập JWT
            </Link>
          </div>
        </div>

        {/* Metrics Strip */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 pt-4 border-t border-[#243247]">
          {systemHighlights.map((stat) => (
            <div key={stat.label} className="surface-inset rounded-lg p-4 space-y-1">
              <div className={`text-xl sm:text-2xl font-bold font-sans tabular-nums ${stat.color}`}>
                {stat.value}
              </div>
              <div className="text-xs text-[#94A3B8] font-medium">{stat.label}</div>
            </div>
          ))}
        </div>
      </section>

      {/* 3 Role Gateways */}
      <section className="space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-2">
          <div>
            <h2 className="text-xl font-bold text-[#F1F5F9]">3 Cổng Tác Nghiệp Phân Quyền (RBAC)</h2>
            <p className="text-sm text-[#94A3B8] mt-1">
              Chọn vai trò phù hợp để trực tiếp trải nghiệm quy trình vận hành kiểm soát rủi ro
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
          {/* { loop-1: duyet qua 3 the cong vai tro } */}
          {roleGateways.map((item) => {
            const Icon = item.icon;
            return (
              <div
                key={item.role}
                className="surface-card rounded-xl p-6 flex flex-col justify-between space-y-5 hover:border-[#334764] transition-colors"
              >
                <div className="space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="p-2.5 rounded-lg bg-[#182233] border border-[#243247]">
                      <Icon className={`w-5 h-5 ${item.accentText}`} strokeWidth={1.75} />
                    </span>
                    <span className="text-xs font-semibold px-2.5 py-1 rounded-md bg-[#182233] border border-[#243247] text-[#CBD5E1]">
                      {item.badge}
                    </span>
                  </div>
                  <div>
                    <h3 className="text-base font-bold text-[#F1F5F9]">{item.title}</h3>
                    <span className={`text-xs font-mono font-semibold block mt-0.5 ${item.accentText}`}>
                      {item.role}
                    </span>
                  </div>
                  <p className="text-xs sm:text-sm text-[#94A3B8] leading-relaxed">{item.desc}</p>
                </div>

                <Link
                  href={item.href}
                  className={`w-full py-2.5 px-4 rounded-lg text-xs sm:text-sm font-semibold transition-colors flex items-center justify-center gap-2 ${item.btnClass}`}
                >
                  Truy Cập Cổng Điều Hành <ArrowRight className="w-4 h-4" strokeWidth={1.75} />
                </Link>
              </div>
            );
          })}
        </div>
      </section>

      {/* 4-Layer Architecture Pipeline Overview */}
      <section className="surface-card p-6 sm:p-8 rounded-xl space-y-6">
        <div className="border-b border-[#243247] pb-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-bold text-[#F1F5F9] flex items-center gap-2">
              <Layers className="w-5 h-5 text-[#60B6DF]" strokeWidth={1.75} />
              Kiến Trúc Xử Lý 4 Tầng (Clean Architecture)
            </h2>
            <p className="text-xs sm:text-sm text-[#94A3B8] mt-1">
              Từ dữ liệu dòng tốc độ cao đến phán quyết có trách nhiệm và giải thích AI
            </p>
          </div>
          <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#4ADE9E] bg-[#047857]/20 px-3 py-1.5 rounded-md border border-[#4ADE9E]/40 w-fit">
            <CheckCircle2 className="w-3.5 h-3.5" strokeWidth={1.75} /> Chuẩn MLOps Quốc Tế
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {/* { loop-2: duyet qua 4 tang kien truc } */}
          {architectureLayers.map((layer) => {
            const Icon = layer.icon;
            return (
              <div
                key={layer.stage}
                className="surface-inset p-5 rounded-lg space-y-3 hover:border-[#334764] transition-colors"
              >
                <div className="flex items-center justify-between">
                  <div className="w-8 h-8 rounded-lg bg-[#121A27] border border-[#243247] flex items-center justify-center">
                    <Icon className="w-4 h-4 text-[#60B6DF]" strokeWidth={1.75} />
                  </div>
                  <span className="text-xs font-mono tabular-nums font-semibold text-[#94A3B8]">
                    {layer.stage}
                  </span>
                </div>
                <h3 className="text-sm font-bold text-[#F1F5F9]">{layer.title}</h3>
                <p className="text-xs text-[#94A3B8] leading-relaxed">{layer.desc}</p>
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}
