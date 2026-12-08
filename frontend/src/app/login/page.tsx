"use client";

import "@/lib/suppress-hydration";
import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth, DEMO_MODE } from "@/components/AuthProvider";
import { useNotification } from "@/components/NotificationProvider";
import { UserRole } from "@/types/fraud.types";
import { Lock, Mail, ArrowRight, UserCheck, BarChart3, Cpu } from "lucide-react";

/**
 * {
 *   func   : LoginPage
 *   desc   : Trang xac thuc JWT va chon vai tro demo RBAC (chuan WCAG AA)
 *   input  : None
 *   output : JSX.Element
 *   loop   : 1 loop — duyet danh sach 3 vai tro demo
 * }
 */
export default function LoginPage() {
  const router = useRouter();
  const { login, quickLogin } = useAuth();
  const { showNotification } = useNotification();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");

  const handleManualLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email.trim() || !password) return;

    setLoading(true);
    setErrorMsg("");
    const success = await login(email.trim(), password);
    setLoading(false);

    if (success) {
      showNotification("success", "Đăng nhập thành công", `Chào mừng ${email.trim()}. Mã JWT đã được cấp.`);
      let role: UserRole | undefined;
      try {
        const saved = localStorage.getItem("sentinel_user");
        role = saved ? (JSON.parse(saved).role as UserRole) : undefined;
      } catch {
        role = undefined;
      }
      if (role === "MANAGER") router.push("/manager");
      else if (role === "ML_ENGINEER") router.push("/ml-engineer");
      else router.push("/analyst");
    } else {
      const msg = "Email hoặc mật khẩu không chính xác. Vui lòng kiểm tra lại thông tin.";
      setErrorMsg(msg);
      showNotification("error", "Đăng nhập thất bại", msg);
    }
  };

  const handleQuickRoleSelect = async (role: UserRole, targetRoute: string, roleName: string) => {
    setLoading(true);
    setErrorMsg("");
    const success = await quickLogin(role);
    setLoading(false);

    if (success) {
      showNotification("success", `Đã kích hoạt vai trò: ${roleName}`, "Đã tạo phiên làm việc JWT hợp lệ và cấp quyền RBAC.");
      router.push(targetRoute);
    } else {
      const msg = "Không thể tạo phiên làm việc JWT cho vai trò này.";
      setErrorMsg(msg);
      showNotification("error", "Lỗi cấp quyền", msg);
    }
  };

  const demoRoles = [
    {
      role: "ANALYST" as UserRole,
      title: "Chuyên viên rà soát",
      route: "/analyst",
      icon: UserCheck,
      accentText: "text-[#60B6DF]",
      btnClass: "bg-[#0E7490] hover:bg-[#155E75] text-white",
      desc: "Kiểm tra hàng đợi, rà soát vụ việc rủi ro, đồ thị liên kết thực thể và giải thích SHAP.",
    },
    {
      role: "MANAGER" as UserRole,
      title: "Quản lý rủi ro",
      route: "/manager",
      icon: BarChart3,
      accentText: "text-[#4ADE9E]",
      btnClass: "bg-[#047857] hover:bg-[#065F46] text-white",
      desc: "Theo dõi tỷ lệ gian lận, cảnh báo sai (FPR) và xuất báo cáo CSV.",
    },
    {
      role: "ML_ENGINEER" as UserRole,
      title: "Kỹ sư MLOps",
      route: "/ml-engineer",
      icon: Cpu,
      accentText: "text-[#A5B4FC]",
      btnClass: "bg-[#4338CA] hover:bg-[#3730A3] text-white",
      desc: "Quản lý phiên bản mô hình, đối sánh Shadow và quyết định nâng cấp.",
    },
  ];

  return (
    <div className="w-full min-w-0 min-h-[80vh] flex flex-col items-center justify-center py-6 px-0 sm:px-2 overflow-x-hidden">
      <div className="w-full max-w-4xl min-w-0 space-y-8">
        <div className="text-center space-y-2.5">
          <h1 className="text-2xl sm:text-3xl font-bold text-[#F1F5F9] tracking-tight">
            Đăng nhập cổng điều hành rủi ro
          </h1>
          <p className="text-sm text-[#94A3B8] max-w-lg mx-auto">
            Hệ thống xác thực bảo mật với phân quyền độc lập theo 3 vai trò nghiệp vụ
          </p>
        </div>

        {DEMO_MODE && (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-5 min-w-0">
            {/* { loop-1: duyet qua 3 vai tro demo } */}
            {demoRoles.map((item) => {
              const Icon = item.icon;
              return (
                <div
                  key={item.role}
                  className="surface-card w-full min-w-0 p-5 rounded-xl hover:border-[#334764] transition-colors flex flex-col justify-between space-y-4"
                >
                  <div className="space-y-2.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="p-2 rounded-lg bg-[#182233] border border-[#243247]">
                        <Icon className={`w-5 h-5 ${item.accentText}`} strokeWidth={1.75} />
                      </span>
                      <span className="text-[11px] font-mono uppercase px-2 py-0.5 rounded-md bg-[#182233] border border-[#243247] text-[#CBD5E1] font-semibold">
                        {item.role}
                      </span>
                    </div>
                    <h2 className="text-base font-bold text-[#F1F5F9]">{item.title}</h2>
                    <p className="text-xs text-[#94A3B8] leading-relaxed">{item.desc}</p>
                  </div>

                  <button
                    type="button"
                    disabled={loading}
                    onClick={() => handleQuickRoleSelect(item.role, item.route, item.title)}
                    className={`w-full py-2.5 px-4 rounded-lg text-xs font-semibold transition-colors flex items-center justify-center gap-2 disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed ${item.btnClass}`}
                  >
                    Đăng nhập nhanh <ArrowRight className="w-3.5 h-3.5" strokeWidth={1.75} />
                  </button>
                </div>
              );
            })}
          </div>
        )}

        <div className="surface-card w-full min-w-0 p-5 sm:p-8 rounded-xl max-w-md mx-auto space-y-5">
          <div className="border-b border-[#243247] pb-3 flex items-center gap-2 text-sm font-bold text-[#F1F5F9]">
            <Lock className="w-4 h-4 text-[#60B6DF]" strokeWidth={1.75} />
            <span>Đăng nhập bằng tài khoản</span>
          </div>

          <form onSubmit={handleManualLogin} className="space-y-4">
            <div className="space-y-1.5">
              <label htmlFor="login-email" className="block text-xs text-[#CBD5E1] font-semibold">
                Địa chỉ email
              </label>
              <div className="relative">
                <Mail className="w-4 h-4 text-[#94A3B8] absolute left-3.5 top-3 pointer-events-none" strokeWidth={1.75} />
                <input
                  id="login-email"
                  type="email"
                  name="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="analyst@fraud-platform.com"
                  autoComplete="email"
                  className="w-full min-w-0 bg-[#182233] border border-[#5B7192] rounded-lg py-2.5 pl-10 pr-4 text-sm text-[#F1F5F9] placeholder-[#94A3B8] focus:border-[#60B6DF] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#60B6DF] transition-colors"
                  required
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <label htmlFor="login-password" className="block text-xs text-[#CBD5E1] font-semibold">
                Mật khẩu xác thực
              </label>
              <div className="relative">
                <Lock className="w-4 h-4 text-[#94A3B8] absolute left-3.5 top-3 pointer-events-none" strokeWidth={1.75} />
                <input
                  id="login-password"
                  type="password"
                  name="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••••••"
                  autoComplete="current-password"
                  required
                  className="w-full min-w-0 bg-[#182233] border border-[#5B7192] rounded-lg py-2.5 pl-10 pr-4 text-sm text-[#F1F5F9] placeholder-[#94A3B8] focus:border-[#60B6DF] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#60B6DF] transition-colors"
                />
              </div>
            </div>

            {errorMsg && (
              <div
                role="alert"
                className="p-3 rounded-lg bg-[#BE123C]/15 border border-[#F28B9C]/40 text-[#F28B9C] text-xs font-medium"
              >
                {errorMsg}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 px-4 bg-[#0E7490] hover:bg-[#155E75] text-white rounded-lg text-sm font-semibold transition-colors flex items-center justify-center gap-2 disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed"
            >
              {loading ? "Đang xác thực..." : "Đăng nhập"}
              <ArrowRight className="w-4 h-4" strokeWidth={1.75} />
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
