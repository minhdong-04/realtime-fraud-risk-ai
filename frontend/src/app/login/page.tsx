"use client";

import "@/lib/suppress-hydration";
import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth, DEMO_MODE } from "@/components/AuthProvider";
import { useNotification } from "@/components/NotificationProvider";
import { useTheme } from "@/components/ThemeProvider";
import { UserRole } from "@/types/fraud.types";
import { Lock, Mail, ArrowRight, ShieldAlert, Sun, Moon } from "lucide-react";

const DEMO_ROLES = [
  {
    role: "ANALYST" as UserRole,
    title: "Chuyên viên rà soát",
    route: "/analyst",
    desc: "Kiểm tra hàng đợi, rà soát vụ việc rủi ro, đồ thị liên kết thực thể và giải thích SHAP.",
  },
  {
    role: "MANAGER" as UserRole,
    title: "Quản lý rủi ro",
    route: "/manager",
    desc: "Theo dõi tỷ lệ gian lận, cảnh báo sai (FPR) và xuất báo cáo CSV.",
  },
  {
    role: "ML_ENGINEER" as UserRole,
    title: "Kỹ sư MLOps",
    route: "/ml-engineer",
    desc: "Quản lý phiên bản mô hình, đối sánh Shadow và kích hoạt mô hình có kiểm toán.",
  },
];

/**
 * Trang đăng nhập xác thực JWT và chọn nhanh 3 vai trò demo RBAC.
 */
export default function LoginPage() {
  const router = useRouter();
  const { login, quickLogin } = useAuth();
  const { showNotification } = useNotification();
  const { theme, toggleTheme } = useTheme();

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

  return (
    <div className="w-full min-w-0 min-h-[82vh] flex flex-col items-center justify-center py-4 relative">
      <div className="w-full max-w-4xl flex items-center justify-between mb-6">
        <div className="flex items-center gap-2">
          <span className="w-6 h-6 rounded bg-accent text-white flex items-center justify-center">
            <ShieldAlert className="w-3.5 h-3.5" strokeWidth={2} />
          </span>
          <span className="text-sm font-bold text-text-primary">SentinelRisk AI</span>
        </div>
        <button
          type="button"
          onClick={toggleTheme}
          aria-label={theme === "dark" ? "Chuyển sang giao diện sáng" : "Chuyển sang giao diện tối"}
          className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-md bg-surface hover:bg-hover border border-border-strong text-xs font-semibold text-text-secondary hover:text-text-primary transition-colors cursor-pointer"
        >
          {theme === "dark" ? <Sun className="w-3.5 h-3.5" strokeWidth={1.75} /> : <Moon className="w-3.5 h-3.5" strokeWidth={1.75} />}
          <span>{theme === "dark" ? "Giao diện sáng" : "Giao diện tối"}</span>
        </button>
      </div>

      <div className="w-full max-w-4xl min-w-0 space-y-6">
        <div className="space-y-1">
          <h1 className="text-2xl font-bold text-text-primary tracking-tight">
            Đăng nhập cổng điều hành rủi ro
          </h1>
          <p className="text-sm text-text-muted">
            Hệ thống xác thực JWT với phân quyền độc lập theo 3 vai trò nghiệp vụ
          </p>
        </div>

        {DEMO_MODE && (
          <div className="surface-card rounded-lg grid grid-cols-1 md:grid-cols-3 divide-y md:divide-y-0 md:divide-x divide-border-default">
            {/* { loop-1: chọn nhanh 3 vai trò demo RBAC } */}
            {DEMO_ROLES.map((item) => (
              <div key={item.role} className="p-5 flex flex-col justify-between gap-4">
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between gap-2">
                    <h2 className="text-sm font-bold text-text-primary">{item.title}</h2>
                    <span className="text-[11px] font-mono text-text-muted">{item.role}</span>
                  </div>
                  <p className="text-xs text-text-secondary leading-relaxed">{item.desc}</p>
                </div>

                <button
                  type="button"
                  disabled={loading}
                  onClick={() => handleQuickRoleSelect(item.role, item.route, item.title)}
                  className="w-full py-2 px-3 rounded-md bg-surface hover:bg-hover border border-border-strong text-text-primary text-xs font-semibold transition-colors flex items-center justify-center gap-1.5 disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed"
                >
                  Đăng nhập nhanh <ArrowRight className="w-3.5 h-3.5 text-accent-text" strokeWidth={1.75} />
                </button>
              </div>
            ))}
          </div>
        )}

        <div className="surface-card w-full min-w-0 p-6 rounded-lg max-w-md mx-auto space-y-4">
          <div className="border-b border-border-default pb-3 text-sm font-bold text-text-primary">
            Đăng nhập bằng tài khoản
          </div>

          <form onSubmit={handleManualLogin} className="space-y-4">
            <div className="space-y-1.5">
              <label htmlFor="login-email" className="block text-xs text-text-secondary font-semibold">
                Địa chỉ email
              </label>
              <div className="relative">
                <Mail className="w-4 h-4 text-text-muted absolute left-3 top-2.5 pointer-events-none" strokeWidth={1.75} />
                <input
                  id="login-email"
                  type="email"
                  name="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="analyst@fraud-platform.com"
                  autoComplete="email"
                  className="w-full min-w-0 bg-surface border border-border-strong rounded-md py-2 pl-9 pr-3 text-sm text-text-primary placeholder:text-text-muted focus:border-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent transition-colors"
                  required
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <label htmlFor="login-password" className="block text-xs text-text-secondary font-semibold">
                Mật khẩu xác thực
              </label>
              <div className="relative">
                <Lock className="w-4 h-4 text-text-muted absolute left-3 top-2.5 pointer-events-none" strokeWidth={1.75} />
                <input
                  id="login-password"
                  type="password"
                  name="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••••••"
                  autoComplete="current-password"
                  required
                  className="w-full min-w-0 bg-surface border border-border-strong rounded-md py-2 pl-9 pr-3 text-sm text-text-primary placeholder:text-text-muted focus:border-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent transition-colors"
                />
              </div>
            </div>

            {errorMsg && (
              <div role="alert" className="p-2.5 rounded-md bg-risk-high-soft border border-risk-high-border text-risk-high text-xs font-medium">
                {errorMsg}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 px-4 bg-accent hover:bg-accent-hover text-white rounded-md text-xs font-semibold transition-colors flex items-center justify-center gap-1.5 disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed"
            >
              {loading ? "Đang xác thực..." : "Đăng nhập"}
              <ArrowRight className="w-3.5 h-3.5" strokeWidth={1.75} />
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
