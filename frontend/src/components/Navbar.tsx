"use client";

import React, { useState, useRef, useEffect } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useAuth, DEMO_MODE } from "@/components/AuthProvider";
import { useNotification } from "@/components/NotificationProvider";
import { PaySimSimulatorModal } from "@/components/PaySimSimulatorModal";
import { UserRole } from "@/types/fraud.types";
import {
  ShieldAlert, BarChart3, Cpu, UserCheck, LogOut, ChevronDown, Key, Shield, Zap
} from "lucide-react";

/**
 * {
 *   func   : Navbar
 *   desc   : Thanh dieu huong tich hop Auth Context, Nut Ban PaySim va Switcher JWT
 *   input  : None
 *   output : JSX.Element
 *   loop   : 2 loops — duyet cac muc dieu huong & danh sach vai tro
 * }
 */
export const Navbar: React.FC = () => {
  const pathname = usePathname();
  const router = useRouter();
  const { user, quickLogin, logout } = useAuth();
  const { showNotification } = useNotification();
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [simulatorOpen, setSimulatorOpen] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setDropdownOpen(false);
      }
    };
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setDropdownOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, []);

  const navItems = [
    { label: "Hàng đợi rà soát", href: "/analyst", icon: ShieldAlert },
    { label: "Bảng điều hành", href: "/manager", icon: BarChart3 },
    { label: "Quản lý mô hình", href: "/ml-engineer", icon: Cpu },
  ];

  const roleOptions: Array<{ role: UserRole; label: string; href: string; color: string; dotColor: string }> = [
    { role: "ANALYST", label: "Chuyên viên rà soát", href: "/analyst", color: "text-[#60B6DF]", dotColor: "bg-[#60B6DF]" },
    { role: "MANAGER", label: "Quản lý rủi ro", href: "/manager", color: "text-[#4ADE9E]", dotColor: "bg-[#4ADE9E]" },
    { role: "ML_ENGINEER", label: "Kỹ sư MLOps", href: "/ml-engineer", color: "text-[#A5B4FC]", dotColor: "bg-[#A5B4FC]" },
  ];

  const handleRoleSwitch = async (role: UserRole, targetHref: string, label: string) => {
    setDropdownOpen(false);
    const success = await quickLogin(role);
    if (success) {
      showNotification("success", `Đã chuyển quyền: ${label}`, "Đã cấp mới mã JWT tương ứng với quyền RBAC.");
      router.push(targetHref);
    }
  };

  const handleLogout = () => {
    setDropdownOpen(false);
    logout();
    showNotification("info", "Đã đăng xuất", "Mã JWT đã được thu hồi.");
    router.push("/login");
  };

  if (pathname === "/login") return null;

  const currentRole = roleOptions.find((r) => r.role === user?.role) || roleOptions[0];

  return (
    <>
      <header className="sticky top-0 z-40 border-b border-[#243247] bg-[#0B111B]">
        <div className="max-w-7xl mx-auto px-3 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between gap-2 sm:gap-4 h-16">
            {/* Logo & Thuong Hieu */}
            <Link
              href="/"
              className="flex items-center gap-2 sm:gap-3 min-w-0 group rounded-lg focus-visible:ring-2 focus-visible:ring-[#60B6DF] focus-visible:ring-offset-2 focus-visible:ring-offset-[#0B111B]"
            >
              <div className="w-8 h-8 sm:w-9 sm:h-9 shrink-0 rounded-lg bg-[#121A27] border border-[#243247] group-hover:border-[#334764] flex items-center justify-center transition-colors">
                <ShieldAlert className="w-4 h-4 sm:w-5 sm:h-5 text-[#60B6DF]" strokeWidth={1.75} />
              </div>
              <div className="min-w-0">
                <span className="block text-sm sm:text-base font-bold tracking-tight text-[#F1F5F9] truncate">
                  SentinelRisk AI
                </span>
                <span className="hidden sm:block text-[11px] font-medium text-[#94A3B8]">
                  Giám sát rủi ro giao dịch
                </span>
              </div>
            </Link>

            {/* Cac lien ket dieu huong */}
            <nav aria-label="Điều hướng chính" className="flex items-center gap-1 sm:gap-1.5 shrink-0">
              {/* { loop-1: duyet qua cac duong dan dieu huong } */}
              {navItems.map((item) => {
                const Icon = item.icon;
                const isActive = pathname.startsWith(item.href);
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    aria-label={item.label}
                    title={item.label}
                    aria-current={isActive ? "page" : undefined}
                    className={`flex items-center gap-2 p-1.5 sm:px-3 sm:py-2 rounded-lg text-xs sm:text-sm font-semibold transition-colors ${
                      isActive
                        ? "bg-[#182233] text-[#F1F5F9] border border-[#334764]"
                        : "text-[#94A3B8] hover:text-[#F1F5F9] hover:bg-[#1E2B40] border border-transparent"
                    }`}
                  >
                    <Icon className={`w-4 h-4 ${isActive ? "text-[#60B6DF]" : "text-[#94A3B8]"}`} strokeWidth={1.75} />
                    <span className="hidden md:inline">{item.label}</span>
                  </Link>
                );
              })}
            </nav>

            {/* Simulator Trigger & Role Switcher */}
            <div className="flex items-center gap-1.5 sm:gap-2.5 relative shrink-0" ref={dropdownRef}>
              <button
                type="button"
                onClick={() => setSimulatorOpen(true)}
                aria-label="Mở trình mô phỏng PaySim"
                className="flex items-center gap-1 sm:gap-1.5 px-2.5 py-1.5 sm:px-3 sm:py-2 rounded-lg bg-[#121A27] hover:bg-[#1E2B40] border border-[#334764] hover:border-[#60B6DF] text-[#CBD5E1] hover:text-[#F1F5F9] text-xs sm:text-sm font-semibold transition-colors cursor-pointer"
              >
                <Zap className="w-3.5 h-3.5 text-[#60B6DF] shrink-0" strokeWidth={1.75} />
                <span className="hidden sm:inline">Mô phỏng PaySim</span>
                <span className="sm:hidden">Demo</span>
              </button>

              <div className="relative">
                <button
                  type="button"
                  onClick={() => setDropdownOpen((prev) => !prev)}
                  aria-expanded={dropdownOpen}
                  aria-haspopup="menu"
                  aria-label="Chuyển đổi vai trò người dùng"
                  className="flex items-center gap-1.5 sm:gap-2 bg-[#121A27] border border-[#5B7192] hover:bg-[#1E2B40] hover:border-[#334764] px-2 py-1.5 sm:px-3 sm:py-2 rounded-lg text-xs font-semibold text-[#F1F5F9] transition-colors cursor-pointer"
                >
                  <Key className="w-3.5 h-3.5 text-[#60B6DF] shrink-0" strokeWidth={1.75} />
                  <span className={`hidden sm:inline ${currentRole.color}`}>{currentRole.label}</span>
                  <ChevronDown className="w-3.5 h-3.5 text-[#94A3B8] shrink-0" strokeWidth={1.75} />
                </button>

                {dropdownOpen && (
                  <div
                    role="menu"
                    aria-label="Menu vai trò JWT"
                    className="absolute right-0 mt-2 w-64 bg-[#121A27] border border-[#334764] rounded-xl p-2 shadow-[0_12px_28px_-6px_rgba(0,0,0,0.55)] z-50 space-y-1"
                  >
                    <div className="px-3 py-2 text-xs font-semibold text-[#94A3B8] border-b border-[#243247] flex items-center justify-between">
                      <span>Chuyển quyền JWT nhanh</span>
                      <Shield className="w-3.5 h-3.5 text-[#60B6DF]" strokeWidth={1.75} />
                    </div>

                    {/* { loop-2: danh sach cac vai tro (chi o che do demo) } */}
                    {DEMO_MODE && roleOptions.map((opt) => (
                      <button
                        key={opt.role}
                        type="button"
                        role="menuitem"
                        onClick={() => handleRoleSwitch(opt.role, opt.href, opt.label)}
                        className={`w-full text-left px-3 py-2 rounded-lg text-xs font-semibold flex items-center justify-between transition-colors cursor-pointer ${
                          user?.role === opt.role
                            ? "bg-[#182233] text-[#F1F5F9] border border-[#334764]"
                            : "text-[#CBD5E1] hover:bg-[#1E2B40] hover:text-[#F1F5F9]"
                        }`}
                      >
                        <span className={`flex items-center gap-2 ${opt.color}`}>
                          <span className={`w-2 h-2 rounded-full ${opt.dotColor}`} />
                          {opt.label}
                        </span>
                        {user?.role === opt.role && <UserCheck className="w-4 h-4 text-[#60B6DF]" strokeWidth={1.75} />}
                      </button>
                    ))}

                    <div className="border-t border-[#243247] pt-1 mt-1">
                      <button
                        type="button"
                        role="menuitem"
                        onClick={handleLogout}
                        className="w-full text-left px-3 py-2 rounded-lg text-xs font-semibold text-[#F28B9C] hover:bg-[#BE123C]/15 flex items-center gap-2 transition-colors cursor-pointer"
                      >
                        <LogOut className="w-3.5 h-3.5 text-[#F28B9C]" strokeWidth={1.75} /> Đăng xuất và về trang đăng nhập
                      </button>
                    </div>
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      </header>

      <PaySimSimulatorModal
        isOpen={simulatorOpen}
        onClose={() => setSimulatorOpen(false)}
        onSuccess={() => {
          window.dispatchEvent(new CustomEvent("sentinel:paysim-updated"));
        }}
      />
    </>
  );
};
