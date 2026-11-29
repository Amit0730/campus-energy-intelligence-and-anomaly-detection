"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  BatteryCharging,
  Bot,
  Box,
  ChevronLeft,
  ChevronRight,
  Cpu,
  Database,
  DollarSign,
  FileText,
  FlaskConical,
  Gauge,
  LayoutDashboard,
  Leaf,
  LogIn,
  LogOut,
  Menu,
  Moon,
  Network,
  OctagonAlert,
  Settings,
  ShieldAlert,
  ShieldOff,
  Sliders,
  Sun,
  TrendingUp,
  Wrench,
  X,
} from "lucide-react";
import { apiFetch, AuthSession, getStoredSession, setStoredSession } from "@/lib/api";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";

const NAV_GROUPS = [
  {
    title: "Operations",
    items: [
      { href: "/", label: "Campus Command Center", icon: LayoutDashboard },
      { href: "/assistant", label: "NEXUS AI Assistant", icon: Bot },
      { href: "/digital-twin", label: "3D Digital Twin", icon: Box },
      { href: "/monitoring", label: "Live Energy Monitoring", icon: Activity },
      { href: "/incidents", label: "Incident Management", icon: AlertTriangle },
    ],
  },
  {
    title: "Intelligence & Forecasting",
    items: [
      { href: "/forecasting", label: "Energy Forecasting", icon: TrendingUp },
      { href: "/anomalies", label: "Anomaly Intelligence", icon: ShieldAlert },
      { href: "/maintenance", label: "Predictive Maintenance", icon: Wrench },
      { href: "/solar", label: "Solar Intelligence", icon: Sun },
      { href: "/knowledge-graph", label: "Energy Knowledge Graph", icon: Network },
    ],
  },
  {
    title: "Optimization & Simulation",
    items: [
      { href: "/microgrid", label: "Smart Microgrid", icon: BatteryCharging },
      { href: "/optimization", label: "Energy Optimization", icon: Sliders },
      { href: "/simulation", label: "Simulation Laboratory", icon: FlaskConical },
      { href: "/sustainability", label: "Carbon and Sustainability", icon: Leaf },
      { href: "/finance", label: "Financial Intelligence", icon: DollarSign },
    ],
  },
  {
    title: "Governance & MLOps",
    items: [
      { href: "/mlops", label: "Model Intelligence and MLOps", icon: Cpu },
      { href: "/data-quality", label: "Data Quality and Drift", icon: Database },
      { href: "/reports", label: "Reports", icon: FileText },
      { href: "/system-health", label: "System Health", icon: Gauge },
      { href: "/settings", label: "Settings and Administration", icon: Settings },
    ],
  },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [dark, setDark] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [session, setSession] = useState<AuthSession | null>(null);
  const [loginOpen, setLoginOpen] = useState(false);
  const [username, setUsername] = useState("operator");
  const [password, setPassword] = useState("NexusLocal#2026");
  const [loginError, setLoginError] = useState("");
  const [health, setHealth] = useState<{
    status: string;
    emergency_stop_active: boolean;
    physical_control_enabled: boolean;
  } | null>(null);

  useEffect(() => {
    setSession(getStoredSession());
    try {
      const savedTheme = localStorage.getItem("campus_nexus_theme");
      if (savedTheme === "dark") setDark(true);
    } catch {
      // default light mode
    }
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(() => undefined);
    }
    apiFetch("/health")
      .then((h) => setHealth(h))
      .catch(() =>
        setHealth({ status: "offline", emergency_stop_active: false, physical_control_enabled: false })
      );
  }, []);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    try {
      localStorage.setItem("campus_nexus_theme", dark ? "dark" : "light");
    } catch {
      // ignore storage restrictions
    }
  }, [dark]);

  async function handleLogin(e: React.FormEvent) {
    e.preventDefault();
    setLoginError("");
    try {
      const res = await apiFetch<AuthSession>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ username, password }),
      });
      setStoredSession(res);
      setSession(res);
      setLoginOpen(false);
    } catch (err: any) {
      setLoginError(err.message || "Login failed");
    }
  }

  async function handleLogout() {
    try {
      await apiFetch("/auth/logout", { method: "POST" });
    } catch {
      // ignore if token already expired
    }
    setStoredSession(null);
    setSession(null);
  }

  async function toggleEmergencyStop() {
    if (!health) return;
    try {
      const res = await apiFetch<{ emergency_stop_active: boolean }>("/safety/emergency-stop", {
        method: "POST",
        body: JSON.stringify({
          active: !health.emergency_stop_active,
          reason: "Operator UI safety toggle",
        }),
      });
      setHealth({ ...health, emergency_stop_active: res.emergency_stop_active });
    } catch (err: any) {
      alert(err.message || "Operator or Administrator login required for Emergency Stop.");
    }
  }

  const renderSidebar = (isMobile = false) => {
    const isMini = !isMobile && collapsed;
    return (
      <div className="flex flex-col h-full bg-nx-sidebar">
        {/* Brand header */}
        <div className="h-16 px-4 border-b border-nx-border flex items-center justify-between gap-2 shrink-0">
          <Link href="/" className="flex items-center gap-2.5 min-w-0">
            <span className="w-8 h-8 rounded-sm bg-green-900 text-green-50 flex items-center justify-center shrink-0 shadow-xs">
              <BarChart3 className="w-4 h-4 text-green-300" />
            </span>
            {!isMini && (
              <div className="min-w-0">
                <div className="font-display text-sm font-bold tracking-tight text-green-900 dark:text-green-200 truncate">
                  CAMPUS NEXUS
                </div>
                <p className="text-2xs text-nx-text-muted font-medium truncate">
                  NEXUS AI Energy Intelligence
                </p>
              </div>
            )}
          </Link>

          {isMobile ? (
            <button
              aria-label="Close navigation"
              className="p-1.5 rounded-sm text-nx-text-2 hover:bg-nx-surface-2"
              onClick={() => setDrawerOpen(false)}
            >
              <X className="w-5 h-5" />
            </button>
          ) : (
            <button
              aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
              title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
              onClick={() => setCollapsed((c) => !c)}
              className="p-1.5 rounded-sm text-nx-text-muted hover:text-nx-text hover:bg-nx-surface-2 transition-colors"
            >
              {collapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
            </button>
          )}
        </div>

        {/* Grouped Navigation */}
        <nav className="flex-1 overflow-y-auto px-2.5 py-4 space-y-5" aria-label="Main Navigation">
          {NAV_GROUPS.map((group) => (
            <div key={group.title}>
              {!isMini && (
                <div className="px-2.5 mb-1.5 text-2xs font-bold uppercase tracking-wider text-nx-text-muted">
                  {group.title}
                </div>
              )}
              <div className="space-y-0.5">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  const active = pathname === item.href;
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      title={isMini ? item.label : undefined}
                      onClick={() => setDrawerOpen(false)}
                      className={[
                        "flex items-center gap-2.5 px-2.5 py-2 rounded-sm text-sm transition-colors",
                        isMini ? "justify-center" : "",
                        active
                          ? "bg-nx-sel-bg text-nx-sel-text font-semibold border-l-2 border-nx-action"
                          : "text-nx-text-2 font-medium hover:bg-nx-surface-2 hover:text-nx-text",
                      ]
                        .filter(Boolean)
                        .join(" ")}
                    >
                      <Icon
                        className={`w-4 h-4 shrink-0 ${
                          active ? "text-nx-action" : "text-nx-text-muted"
                        }`}
                      />
                      {!isMini && <span className="truncate">{item.label}</span>}
                    </Link>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        {/* Footer Safety & Provenance Box */}
        <div className="p-3 border-t border-nx-border bg-nx-surface-2 shrink-0">
          {isMini ? (
            <div className="flex justify-center" title="Physical Control: DISABLED">
              <ShieldOff className="w-4 h-4 text-nx-action" />
            </div>
          ) : (
            <div className="space-y-1 text-2xs">
              <div className="flex items-center gap-1.5 font-semibold text-nx-sel-text">
                <ShieldOff className="w-3.5 h-3.5 text-nx-action shrink-0" />
                <span>
                  Physical Control:{" "}
                  {health?.physical_control_enabled ? "ENABLED" : "DISABLED"}
                </span>
              </div>
              <div className="text-nx-text-muted">Local-First Open Source Stack</div>
            </div>
          )}
        </div>
      </div>
    );
  };

  return (
    <div className="flex min-h-screen bg-nx-bg text-nx-text">
      {/* Desktop Sidebar */}
      <aside
        className={`hidden lg:block shrink-0 border-r border-nx-border sticky top-0 h-screen transition-all duration-base ${
          collapsed ? "w-sidebar-sm" : "w-sidebar"
        }`}
      >
        {renderSidebar(false)}
      </aside>

      {/* Mobile Drawer */}
      {drawerOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="w-sidebar h-full border-r border-nx-border shadow-xl">
            {renderSidebar(true)}
          </div>
          <div
            className="flex-1 bg-black/45 backdrop-blur-[1px]"
            onClick={() => setDrawerOpen(false)}
          />
        </div>
      )}

      {/* Main Content Shell */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Utility Header (64px) */}
        <header className="sticky top-0 z-30 h-16 bg-nx-surface/95 backdrop-blur border-b border-nx-border px-4 lg:px-6 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <button
              aria-label="Open menu"
              className="lg:hidden p-2 rounded-sm border border-nx-border text-nx-text-2 hover:bg-nx-surface-2"
              onClick={() => setDrawerOpen(true)}
            >
              <Menu className="w-5 h-5" />
            </button>

            <div className="flex items-center gap-2 flex-wrap">
              <Badge
                intent={health?.status === "healthy" ? "success" : "warning"}
                dot
                size="md"
              >
                Backend: {health?.status || "checking..."}
              </Badge>

              {health?.emergency_stop_active && (
                <Badge intent="critical" dot size="md">
                  EMERGENCY STOP ACTIVE
                </Badge>
              )}
            </div>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            <Button
              variant={health?.emergency_stop_active ? "destructive" : "outline"}
              size="sm"
              leftIcon={<OctagonAlert className="w-3.5 h-3.5" />}
              onClick={toggleEmergencyStop}
              className={
                !health?.emergency_stop_active
                  ? "border-[var(--color-critical-border)] text-[var(--color-critical-text)] bg-[var(--color-critical-bg)] hover:opacity-90"
                  : ""
              }
            >
              {health?.emergency_stop_active ? "Clear E-Stop" : "E-Stop"}
            </Button>

            <button
              aria-label="Toggle color theme"
              title={dark ? "Switch to Eco Intelligence (Light)" : "Switch to Eco Command (Dark)"}
              onClick={() => setDark((d) => !d)}
              className="h-8 w-8 inline-flex items-center justify-center rounded-sm border border-nx-border bg-nx-surface-2 text-nx-text-2 hover:text-nx-text hover:bg-nx-surface-3 transition-colors"
            >
              {dark ? (
                <Sun className="w-4 h-4 text-[var(--chart-solar)]" />
              ) : (
                <Moon className="w-4 h-4 text-nx-text-2" />
              )}
            </button>

            {session ? (
              <div className="flex items-center gap-2.5 pl-2.5 border-l border-nx-border">
                <div className="hidden sm:block text-right leading-tight">
                  <div className="text-xs font-semibold text-nx-text">{session.username}</div>
                  <div className="text-2xs font-medium text-nx-action">{session.role}</div>
                </div>
                <Button
                  variant="ghost"
                  size="sm"
                  leftIcon={<LogOut className="w-3.5 h-3.5" />}
                  onClick={handleLogout}
                >
                  <span className="hidden sm:inline">Sign out</span>
                </Button>
              </div>
            ) : (
              <Button
                variant="primary"
                size="sm"
                leftIcon={<LogIn className="w-3.5 h-3.5" />}
                onClick={() => setLoginOpen(true)}
              >
                Sign in
              </Button>
            )}
          </div>
        </header>

        {/* Page Container */}
        <main className="flex-1 p-4 lg:p-6 max-w-7xl w-full mx-auto">{children}</main>
      </div>

      {/* RBAC Login Modal */}
      {loginOpen && (
        <div
          className="fixed inset-0 z-50 bg-black/50 backdrop-blur-[2px] flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="nexus-login-title"
        >
          <form
            onSubmit={handleLogin}
            className="bg-nx-surface border border-nx-border rounded-xl p-6 w-full max-w-sm space-y-4 shadow-xl"
          >
            <div className="flex items-center justify-between gap-2">
              <h2
                id="nexus-login-title"
                className="font-display text-lg font-bold text-nx-text"
              >
                Sign in to CAMPUS NEXUS
              </h2>
              <button
                type="button"
                aria-label="Close sign in dialog"
                onClick={() => setLoginOpen(false)}
                className="p-1 rounded-sm text-nx-text-muted hover:text-nx-text hover:bg-nx-surface-2"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <p className="text-xs text-nx-text-2 leading-relaxed">
              Local RBAC accounts: <code>admin</code>, <code>operator</code>, <code>engineer</code>,{" "}
              <code>researcher</code>, <code>viewer</code>.
            </p>

            <Input
              label="Username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
            />

            <Input
              label="Password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />

            {loginError && (
              <p className="text-xs text-[var(--color-critical)] font-medium">{loginError}</p>
            )}

            <Button type="submit" variant="primary" fullWidth>
              Authenticate
            </Button>
          </form>
        </div>
      )}
    </div>
  );
}
