import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  Briefcase,
  Filter,
  History,
  LayoutDashboard,
  Menu,
  Moon,
  Play,
  Settings,
  Square,
  Sun,
  UserCheck,
  Wifi,
  WifiOff,
  X,
} from "lucide-react";
import { apiFetch } from "@/api/client";
import type { ActiveRunState, HealthStatus, RunLogEntry } from "@/types/api";
import { StatusBadge } from "./StatusBadge";
import { BrandMark, SectionLabel } from "./ui";

export interface OutletContextValue {
  connected: boolean;
  currentNode: string | null;
  liveLogs: RunLogEntry[];
  clearLiveLogs: () => void;
  health: HealthStatus | undefined;
  activeState: ActiveRunState | undefined;
}

interface LayoutProps {
  connected: boolean;
  currentNode: string | null;
  liveLogs: RunLogEntry[];
  clearLiveLogs: () => void;
}

const NAV_GROUPS = [
  {
    label: "Workspace",
    items: [
      { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
      { to: "/applications", label: "Applications", icon: Briefcase },
      { to: "/monitor", label: "Live Monitor & Logs", icon: Activity },
      { to: "/runs", label: "Runs History", icon: History },
    ],
  },
  {
    label: "Configuration",
    items: [
      { to: "/profile", label: "Profile & Resume", icon: UserCheck },
      { to: "/filters", label: "Filters & Keywords", icon: Filter },
      { to: "/settings", label: "Settings & .env", icon: Settings },
    ],
  },
];

export function Layout({ connected, currentNode, liveLogs, clearLiveLogs }: LayoutProps) {
  const queryClient = useQueryClient();
  const location = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [dark, setDark] = useState(() => {
    const saved = localStorage.getItem("zozo-theme");
    return saved ? saved === "dark" : true;
  });

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.setItem("zozo-theme", dark ? "dark" : "light");
  }, [dark]);

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  const { data: health } = useQuery({
    queryKey: ["health"],
    queryFn: () => apiFetch<HealthStatus>("/health"),
    refetchInterval: 15000,
  });

  const { data: activeState } = useQuery({
    queryKey: ["runs", "active"],
    queryFn: () => apiFetch<ActiveRunState>("/runs/active"),
    refetchInterval: 5000,
  });

  const startMut = useMutation({
    mutationFn: () => apiFetch("/runs", { method: "POST", body: JSON.stringify({}) }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["runs"] });
      queryClient.invalidateQueries({ queryKey: ["health"] });
    },
  });

  const stopMut = useMutation({
    mutationFn: (runId: number) =>
      apiFetch(`/runs/${runId}/stop`, { method: "POST" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["runs"] });
      queryClient.invalidateQueries({ queryKey: ["health"] });
    },
  });

  const resolveMut = useMutation({
    mutationFn: ({ id, action }: { id: number; action: "resume" | "skip_job" | "exit" }) =>
      apiFetch(`/checkpoints/${id}/resolve`, {
        method: "POST",
        body: JSON.stringify({ action }),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["runs"] });
    },
  });

  const activeRun = activeState?.active_run ?? null;
  const checkpoint = activeState?.pending_checkpoint ?? null;
  const setupMissing = (health?.missing_credentials?.length ?? 0) > 0;

  const sidebarContent = (
    <>
      <div className="flex h-14 shrink-0 items-center justify-between border-b border-[var(--line)] px-4">
        <NavLink to="/" className="flex items-center gap-2.5 text-[var(--ink-strong)]">
          <BrandMark className="h-6 w-6 shrink-0" />
          <div className="min-w-0 leading-none">
            <div className="font-mono-ui text-[13px] font-semibold uppercase tracking-[0.1em]">
              Zozo-bot
            </div>
            <div className="mt-1 font-mono-ui text-[9.5px] uppercase tracking-[0.12em] text-[var(--ink-subtle)]">
              Easy Apply Control
            </div>
          </div>
        </NavLink>
        <button
          type="button"
          onClick={() => setMobileOpen(false)}
          className="rounded p-1 text-[var(--ink-subtle)] hover:text-[var(--ink-strong)] lg:hidden"
          aria-label="Close navigation"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-5" aria-label="Primary">
        <div className="space-y-6">
          {NAV_GROUPS.map((group) => (
            <div key={group.label} className="space-y-1.5">
              <div className="px-2.5 pb-1">
                <SectionLabel>{group.label}</SectionLabel>
              </div>
              {group.items.map(({ to, label, icon: Icon, end }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={end}
                  className={({ isActive }) =>
                    `relative flex items-center gap-2.5 rounded-[4px] px-2.5 py-2 text-[13px] transition-colors ${
                      isActive
                        ? "bg-[var(--surface-2)] font-medium text-[var(--ink-strong)]"
                        : "text-[var(--ink-muted)] hover:bg-[var(--surface-2)]/60 hover:text-[var(--ink-strong)]"
                    }`
                  }
                >
                  {({ isActive }) => (
                    <>
                      {isActive && (
                        <span
                          aria-hidden="true"
                          className="absolute bottom-1.5 left-0 top-1.5 w-[2px] rounded-full bg-[var(--coral)]"
                        />
                      )}
                      <Icon
                        className={`h-4 w-4 shrink-0 ${
                          isActive ? "text-[var(--coral)]" : "text-[var(--ink-subtle)]"
                        }`}
                      />
                      <span className="truncate">{label}</span>
                    </>
                  )}
                </NavLink>
              ))}
            </div>
          ))}
        </div>
      </nav>

      <div className="mt-auto shrink-0 space-y-2.5 border-t border-[var(--line)] p-3">
        <div className="flex items-center justify-between rounded-[4px] border border-[var(--line)] bg-[var(--surface-2)] px-2.5 py-2">
          <span className="font-mono-ui flex items-center gap-2 text-[10.5px] uppercase tracking-[0.08em] text-[var(--ink-muted)]">
            {connected ? (
              <>
                <span className="h-1.5 w-1.5 rounded-full bg-[var(--ok)] pulse-dot" />
                <Wifi className="h-3.5 w-3.5 text-[var(--ok)]" />
                Live Stream
              </>
            ) : (
              <>
                <span className="h-1.5 w-1.5 rounded-full bg-[var(--bad)]" />
                <WifiOff className="h-3.5 w-3.5 text-[var(--bad)]" />
                Reconnecting
              </>
            )}
          </span>
        </div>

        <div className="flex items-center justify-between px-1">
          <span className="font-mono-ui text-[10px] uppercase tracking-[0.12em] text-[var(--ink-faint)]">
            Local · SQLite
          </span>
          <button
            type="button"
            onClick={() => setDark((d) => !d)}
            className="font-mono-ui inline-flex items-center gap-1.5 rounded-[4px] border border-[var(--line-strong)] bg-[var(--surface)] px-2 py-1 text-[10px] uppercase tracking-[0.08em] text-[var(--ink-muted)] transition-colors hover:border-[var(--line-hover)] hover:text-[var(--ink-strong)]"
            aria-label="Toggle theme"
          >
            {dark ? (
              <>
                <Sun className="h-3 w-3 text-[var(--coral)]" />
                Light
              </>
            ) : (
              <>
                <Moon className="h-3 w-3 text-[var(--violet)]" />
                Dark
              </>
            )}
          </button>
        </div>
      </div>
    </>
  );

  return (
    <div className="flex min-h-screen bg-[var(--bg)] text-[var(--ink)]">
      {/* Desktop sidebar */}
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col border-r border-[var(--line-strong)] bg-[var(--surface)] lg:flex">
        {sidebarContent}
      </aside>

      {/* Mobile sidebar drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/60 backdrop-blur-[2px]"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-10 flex h-full w-64 max-w-[82vw] flex-col border-r border-[var(--line-strong)] bg-[var(--surface)] shadow-2xl">
            {sidebarContent}
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        {/* Sticky frosted top command bar */}
        <div className="sticky top-0 z-30">
          <header className="flex min-h-14 flex-wrap items-center justify-between gap-3 border-b border-[var(--line-strong)] bg-[var(--surface-glass)] px-4 py-2 backdrop-blur-md sm:px-6 lg:px-8">
            <div className="flex min-w-0 flex-wrap items-center gap-2.5">
              <button
                type="button"
                onClick={() => setMobileOpen(true)}
                className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-[4px] border border-[var(--line-strong)] bg-[var(--surface)] text-[var(--ink)] lg:hidden"
                aria-label="Open navigation menu"
              >
                <Menu className="h-4 w-4" />
              </button>

              {activeRun ? (
                <div className="flex min-w-0 items-center gap-2.5">
                  <StatusBadge status={activeRun.status} />
                  <span className="font-mono-ui truncate text-[11px] text-[var(--ink-muted)] tabular-nums">
                    Run #{activeRun.id}
                    {currentNode ? ` · ${currentNode}` : ""}
                  </span>
                </div>
              ) : (
                <span className="font-mono-ui inline-flex items-center gap-1.5 rounded-[3px] border border-[var(--line-strong)] bg-[var(--surface)] px-2.5 py-1 text-[10.5px] uppercase tracking-[0.09em] text-[var(--ink-muted)]">
                  <span className="h-1.5 w-1.5 rounded-full bg-[var(--ink-faint)]" />
                  Bot Idle
                </span>
              )}

              {setupMissing && (
                <NavLink
                  to="/settings"
                  className="font-mono-ui inline-flex max-w-full items-center gap-1.5 rounded-[3px] border border-[var(--warn-line)] bg-[var(--warn-bg)] px-2.5 py-1 text-[10.5px] tracking-[0.03em] text-[var(--warn)] transition-opacity hover:opacity-85"
                >
                  <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                  <span className="truncate">
                    Setup incomplete ({health?.missing_credentials.join(", ")})
                  </span>
                </NavLink>
              )}
            </div>

            <div className="flex shrink-0 items-center gap-2">
              {activeRun ? (
                <>
                  <NavLink to="/monitor" className="btn-ghost btn-sm hidden sm:inline-flex">
                    <Activity className="h-3.5 w-3.5" />
                    Monitor
                  </NavLink>
                  <button
                    type="button"
                    disabled={stopMut.isPending}
                    onClick={() => stopMut.mutate(activeRun.id)}
                    className="btn-danger btn-sm"
                  >
                    <Square className="h-3 w-3 fill-current" />
                    Stop Run
                  </button>
                </>
              ) : (
                <button
                  type="button"
                  disabled={startMut.isPending || setupMissing}
                  onClick={() => startMut.mutate()}
                  title={
                    setupMissing
                      ? "Configure credentials in Settings first"
                      : "Start automation run"
                  }
                  className="btn-solid btn-sm"
                >
                  <Play className="h-3 w-3 fill-current" />
                  {startMut.isPending ? "Starting..." : "Start Run"}
                </button>
              )}
            </div>
          </header>

          {startMut.isError && (
            <div className="border-b border-[var(--bad-line)] bg-[var(--bad-bg)] px-4 py-2 text-[12px] text-[var(--bad)] sm:px-6 lg:px-8">
              Could not start run: {startMut.error.message}
            </div>
          )}

          {checkpoint && (
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--warn-line)] border-l-[3px] border-l-[var(--warn)] bg-[var(--surface)] px-4 py-3 shadow-sm sm:px-6 lg:px-8">
              <div className="flex min-w-0 items-start gap-2.5">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[var(--warn)]" />
                <div className="min-w-0 text-sm">
                  <div className="font-mono-ui text-[11.5px] font-semibold uppercase tracking-[0.06em] text-[var(--warn)]">
                    Workflow Paused — Manual Intervention Required (
                    {checkpoint.checkpoint_type.replace(/_/g, " ")})
                  </div>
                  <div className="mt-0.5 text-[12.5px] text-[var(--ink-muted)]">
                    {checkpoint.reason} — Fix the step in the Chromium window, then resume, skip
                    this job, or finish execution.
                  </div>
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  disabled={resolveMut.isPending}
                  onClick={() => resolveMut.mutate({ id: checkpoint.id, action: "resume" })}
                  className="font-mono-ui rounded-[4px] border border-[var(--ok-line)] bg-[var(--ok-bg)] px-3 py-1.5 text-[11px] font-semibold uppercase tracking-[0.05em] text-[var(--ok)] transition-colors hover:bg-[var(--ok)] hover:text-black disabled:opacity-50"
                >
                  Intervene Manually &amp; Resume
                </button>
                <button
                  type="button"
                  disabled={resolveMut.isPending}
                  onClick={() => resolveMut.mutate({ id: checkpoint.id, action: "skip_job" })}
                  className="font-mono-ui rounded-[4px] border border-[var(--warn-line)] bg-[var(--warn-bg)] px-3 py-1.5 text-[11px] font-semibold uppercase tracking-[0.05em] text-[var(--warn)] transition-colors hover:bg-[var(--warn)] hover:text-black disabled:opacity-50"
                >
                  Skip Job
                </button>
                <button
                  type="button"
                  disabled={resolveMut.isPending}
                  onClick={() => resolveMut.mutate({ id: checkpoint.id, action: "exit" })}
                  className="btn-danger btn-sm"
                >
                  Finish Execution
                </button>
              </div>
            </div>
          )}
        </div>

        <main className="workspace-top-glow flex-1">
          <div className="mx-auto w-full max-w-[1440px] px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
            <Outlet
              context={
                {
                  connected,
                  currentNode,
                  liveLogs,
                  clearLiveLogs,
                  health,
                  activeState,
                } satisfies OutletContextValue
              }
            />
          </div>
        </main>
      </div>
    </div>
  );
}
