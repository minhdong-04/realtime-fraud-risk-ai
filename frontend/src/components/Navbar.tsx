"use client";

import React, { useState, useRef, useEffect } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useAuth, DEMO_MODE } from "@/components/AuthProvider";
import { useNotification } from "@/components/NotificationProvider";
import { useTheme } from "@/components/ThemeProvider";
import { PaySimSimulatorModal } from "@/components/PaySimSimulatorModal";
import { UserRole } from "@/types/fraud.types";
import {
  ShieldAlert,
  UserCheck,
  LogOut,
  ChevronDown,
  Zap,
  Sun,
  Moon,
  LogIn,
} from "lucide-react";

const NAV_ITEMS = [
  { label: "Hàng đợi rà soát", href: "/analyst" },
  { label: "Bảng điều hành", href: "/manager" },
  { label: "Quản lý mô hình", href: "/ml-engineer" },
];

const ROLE_OPTIONS: Array<{ role: UserRole; label: string; shortLabel: string; href: string }> = [
  { role: "ANALYST", label: "Chuyên viên rà soát", shortLabel: "Analyst", href: "/analyst" },
  { role: "MANAGER", label: "Quản lý rủi ro", shortLabel: "Manager", href: "/manager" },
  { role: "ML_ENGINEER", label: "Kỹ sư MLOps", shortLabel: "MLOps", href: "/ml-engineer" },
];

interface NavTabListProps {
  pathname: string;
  mobile?: boolean;
}

function NavTabList({ pathname, mobile = false }: NavTabListProps) {
  return (
    <nav
      aria-label={mobile ? "Điều hướng phân hệ di động" : "Điều hướng chính"}
      className={
        mobile
          ? "md:hidden border-t border-border-default flex items-center overflow-x-auto px-2"
          : "hidden md:flex items-center gap-1 h-full"
      }
    >
      {/* { loop-1: kết xuất 3 liên kết phân hệ với khớp tiền tố chặt } */}
      {NAV_ITEMS.map((item) => {
        const isActive = pathname === item.href || pathname.startsWith(`${item.href}/`);
        return (
          <Link
            key={item.href}
            href={item.href}
            aria-current={isActive ? "page" : undefined}
            className={`relative inline-flex items-center justify-center font-semibold transition-colors whitespace-nowrap ${
              mobile ? "flex-1 py-2.5 px-2 text-xs" : "h-full px-3 text-[13px]"
            } ${isActive ? "text-text-primary" : "text-text-muted hover:text-text-primary"}`}
          >
            {item.label}
            {isActive && (
              <span
                aria-hidden="true"
                className={`absolute bottom-0 h-0.5 bg-accent rounded-t ${mobile ? "inset-x-3" : "inset-x-2"}`}
              />
            )}
          </Link>
        );
      })}
    </nav>
  );
}

/**
 * Thanh điều hướng chính thích ứng desktop/mobile: liên kết 3 phân hệ, mô phỏng PaySim, chuyển Sáng/Tối và menu JWT RBAC.
 */
export const Navbar: React.FC = () => {
  const pathname = usePathname();
  const router = useRouter();
  const { user, quickLogin, logout } = useAuth();
  const { showNotification } = useNotification();
  const { theme, toggleTheme } = useTheme();
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [switchingRole, setSwitchingRole] = useState<UserRole | null>(null);
  const [simulatorOpen, setSimulatorOpen] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!dropdownOpen) return;
    const handleClickOutside = (event: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setDropdownOpen(false);
      }
    };
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setDropdownOpen(false);
        triggerRef.current?.focus();
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [dropdownOpen]);

  const handleRoleSwitch = async (role: UserRole, targetHref: string, label: string) => {
    if (switchingRole) return;
    setSwitchingRole(role);
    try {
      const success = await quickLogin(role);
      if (success) {
        setDropdownOpen(false);
        showNotification("success", `Đã chuyển quyền: ${label}`, "Đã cấp mới mã JWT tương ứng với quyền RBAC.");
        router.push(targetHref);
      } else {
        showNotification("error", "Không thể chuyển vai trò", "Máy chủ từ chối cấp mã JWT mới hoặc chế độ demo chưa sẵn sàng.");
      }
    } finally {
      setSwitchingRole(null);
    }
  };

  const handleLogout = () => {
    setDropdownOpen(false);
    logout();
    showNotification("info", "Đã đăng xuất", "Mã JWT đã được thu hồi.");
    router.push("/login");
  };

  if (pathname === "/login") return null;

  const currentRole = user ? ROLE_OPTIONS.find((r) => r.role === user.role) || null : null;

  return (
    <>
      <header className="sticky top-0 z-40 border-b border-border-default bg-surface">
        <div className="max-w-7xl mx-auto px-3 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between gap-2 sm:gap-4 h-14">
            <div className="flex items-center gap-6 min-w-0 h-full">
              <Link
                href="/"
                className="flex items-center gap-2 min-w-0 shrink-0 rounded focus-visible:ring-2 focus-visible:ring-accent"
              >
                <span className="w-6 h-6 rounded bg-accent text-white flex items-center justify-center shrink-0">
                  <ShieldAlert className="w-3.5 h-3.5" strokeWidth={2} />
                </span>
                <span className="text-sm sm:text-[15px] font-bold tracking-tight text-text-primary truncate">
                  SentinelRisk AI
                </span>
              </Link>

              <NavTabList pathname={pathname} />
            </div>

            <div className="flex items-center gap-1.5 sm:gap-2 relative shrink-0" ref={dropdownRef}>
              {user && (
                <button
                  type="button"
                  onClick={() => setSimulatorOpen(true)}
                  aria-label="Mở trình mô phỏng PaySim"
                  className="inline-flex items-center gap-1.5 px-2 sm:px-2.5 py-1.5 rounded-md bg-surface hover:bg-hover border border-border-strong text-text-secondary hover:text-text-primary text-xs font-semibold transition-colors cursor-pointer"
                >
                  <Zap className="w-3.5 h-3.5 text-text-muted shrink-0" strokeWidth={1.75} />
                  <span className="hidden sm:inline">Mô phỏng PaySim</span>
                  <span className="sm:hidden">Demo</span>
                </button>
              )}

              <button
                type="button"
                onClick={toggleTheme}
                aria-label={theme === "dark" ? "Chuyển sang giao diện sáng" : "Chuyển sang giao diện tối"}
                title={theme === "dark" ? "Giao diện sáng" : "Giao diện tối"}
                className="inline-flex items-center justify-center w-8 h-8 rounded-md bg-surface hover:bg-hover border border-border-strong text-text-secondary hover:text-text-primary transition-colors cursor-pointer"
              >
                {theme === "dark" ? (
                  <Sun className="w-4 h-4" strokeWidth={1.75} />
                ) : (
                  <Moon className="w-4 h-4" strokeWidth={1.75} />
                )}
              </button>

              {user ? (
                <div className="relative">
                  <button
                    ref={triggerRef}
                    type="button"
                    onClick={() => setDropdownOpen((prev) => !prev)}
                    aria-expanded={dropdownOpen}
                    aria-haspopup="menu"
                    aria-controls="navbar-role-menu"
                    aria-label="Tài khoản và chuyển đổi vai trò"
                    className="inline-flex items-center gap-1.5 bg-surface hover:bg-hover border border-border-strong px-2 sm:px-2.5 py-1.5 rounded-md text-xs font-semibold text-text-primary transition-colors cursor-pointer"
                  >
                    <span className="hidden sm:inline">{currentRole?.label || user.role}</span>
                    <span className="sm:hidden">{currentRole?.shortLabel || user.role}</span>
                    <ChevronDown className="w-3.5 h-3.5 text-text-muted shrink-0" strokeWidth={1.75} />
                  </button>

                  {dropdownOpen && (
                    <div
                      id="navbar-role-menu"
                      role="menu"
                      aria-label="Menu tài khoản và vai trò JWT"
                      className="absolute right-0 mt-1.5 w-64 bg-surface border border-border-strong rounded-lg p-1.5 shadow-modal z-50 space-y-1"
                    >
                      <div className="px-2.5 py-1.5 border-b border-border-default">
                        <div className="text-xs font-semibold text-text-primary truncate">
                          {currentRole?.label || user.role}
                        </div>
                        <div className="text-[11px] font-mono text-text-muted truncate">{user.email}</div>
                      </div>

                      {DEMO_MODE && (
                        <div className="space-y-0.5 pt-0.5">
                          <div className="px-2.5 py-1 text-[11px] font-semibold text-text-muted">
                            Chuyển quyền JWT nhanh
                          </div>
                          {/* { loop-2: danh sách vai trò trong chế độ demo } */}
                          {ROLE_OPTIONS.map((opt) => (
                            <button
                              key={opt.role}
                              type="button"
                              role="menuitem"
                              disabled={switchingRole !== null}
                              onClick={() => handleRoleSwitch(opt.role, opt.href, opt.label)}
                              className={`w-full text-left px-2.5 py-2 rounded-md text-xs font-medium flex items-center justify-between transition-colors cursor-pointer disabled:opacity-50 ${
                                user.role === opt.role
                                  ? "bg-accent-soft text-accent-text font-semibold"
                                  : "text-text-secondary hover:bg-hover hover:text-text-primary"
                              }`}
                            >
                              <span>{switchingRole === opt.role ? "Đang chuyển..." : opt.label}</span>
                              {user.role === opt.role && <UserCheck className="w-3.5 h-3.5 text-accent-text" strokeWidth={2} />}
                            </button>
                          ))}
                        </div>
                      )}

                      <div className="border-t border-border-default pt-1">
                        <button
                          type="button"
                          role="menuitem"
                          onClick={handleLogout}
                          className="w-full text-left px-2.5 py-2 rounded-md text-xs font-medium text-risk-high hover:bg-risk-high-soft flex items-center gap-2 transition-colors cursor-pointer"
                        >
                          <LogOut className="w-3.5 h-3.5" strokeWidth={1.75} /> Đăng xuất
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              ) : (
                <Link
                  href="/login"
                  className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-md bg-accent hover:bg-accent-hover text-white text-xs font-semibold transition-colors"
                >
                  <LogIn className="w-3.5 h-3.5 shrink-0" strokeWidth={1.75} />
                  <span>Đăng nhập</span>
                </Link>
              )}
            </div>
          </div>
        </div>

        <NavTabList pathname={pathname} mobile />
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
