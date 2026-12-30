import { useEffect, useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  Briefcase,
  Filter,
  History,
  LayoutDashboard,
  Moon,
  Play,
  Settings,
  Square,
  Sun,
  UserCheck,
  Wifi,
  WifiOff,
} from "lucide-react";
import { apiFetch } from "@/api/client";
import type { ActiveRunState, HealthStatus, RunLogEntry } from "@/types/api";
import { StatusBadge } from "./StatusBadge";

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

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/applications", label: "Applications", icon: Briefcase },
  { to: "/monitor", label: "Live Monitor & Logs", icon: Activity },
  { to: "/profile", label: "Profile & Resume", icon: UserCheck },
  { to: "/filters", label: "Filters & Keywords", icon: Filter },
  { to: "/settings", label: "Settings & .env", icon: Settings },
  { to: "/runs", label: "Runs History", icon: History },
];

export function Layout({ connected, currentNode, liveLogs, clearLiveLogs }: LayoutProps) {
  const queryClient = useQueryClient();
  const [dark, setDark] = useState(() => {
    const saved = localStorage.getItem("zozo-theme");
    return saved ? saved === "dark" : true;
  });

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.setItem("zozo-theme", dark ? "dark" : "light");
  }, [dark]);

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

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <aside className="sticky top-0 flex h-screen w-60 shrink-0 flex-col border-r border-slate-200 bg-white px-3 py-4 dark:border-slate-800 dark:bg-slate-900">
        <div className="mb-6 flex items-center gap-2.5 px-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-sm font-bold text-white">
            Z
          </div>
          <div>
            <div className="text-sm font-semibold tracking-tight">Zozo-bot</div>
            <div className="text-[11px] text-slate-500 dark:text-slate-400">
              Easy Apply Control Center
            </div>
          </div>
        </div>

        <nav className="flex-1 space-y-1">
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                  isActive
                    ? "bg-indigo-50 text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-100"
                }`
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="mt-auto border-t border-slate-200 pt-3 text-xs text-slate-500 dark:border-slate-800 dark:text-slate-400">
          <div className="flex items-center justify-between px-2 py-1">
            <span className="flex items-center gap-1.5">
              {connected ? (
                <Wifi className="h-3.5 w-3.5 text-emerald-500" />
              ) : (
                <WifiOff className="h-3.5 w-3.5 text-rose-500" />
              )}
              {connected ? "Live Stream" : "Reconnecting"}
            </span>
            <button
              type="button"
              onClick={() => setDark((d) => !d)}
              className="rounded-md p-1.5 hover:bg-slate-100 dark:hover:bg-slate-800"
              aria-label="Toggle theme"
            >
              {dark ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
            </button>
          </div>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <div className="sticky top-0 z-30">
          <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white/95 px-6 py-3 backdrop-blur dark:border-slate-800 dark:bg-slate-900/95">
          <div className="flex items-center gap-3">
            {activeRun ? (
              <div className="flex items-center gap-2">
                <StatusBadge status={activeRun.status} />
                <span className="text-xs text-slate-500 dark:text-slate-400">
                  Run #{activeRun.id}
                  {currentNode ? ` · ${currentNode}` : ""}
                </span>
              </div>
            ) : (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300">
                Bot Idle
              </span>
            )}

            {setupMissing && (
              <NavLink
                to="/settings"
                className="inline-flex items-center gap-1.5 rounded-full border border-amber-300 bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-800 hover:bg-amber-100 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-300"
              >
                <AlertTriangle className="h-3.5 w-3.5" />
                Setup incomplete ({health?.missing_credentials.join(", ")})
              </NavLink>
            )}
          </div>

          <div className="flex items-center gap-2">
            {activeRun ? (
              <button
                type="button"
                disabled={stopMut.isPending}
                onClick={() => stopMut.mutate(activeRun.id)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-rose-700 disabled:opacity-50"
              >
                <Square className="h-3.5 w-3.5" />
                Stop Run
              </button>
            ) : (
              <button
                type="button"
                disabled={startMut.isPending || setupMissing}
                onClick={() => startMut.mutate()}
                title={setupMissing ? "Configure credentials in Settings first" : "Start automation run"}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
              >
                <Play className="h-3.5 w-3.5" />
                {startMut.isPending ? "Starting..." : "Start Run"}
              </button>
            )}
          </div>
        </header>

        {startMut.isError && (
          <div className="border-b border-rose-200 bg-rose-50 px-6 py-2 text-xs text-rose-700 dark:border-rose-900 dark:bg-rose-950/50 dark:text-rose-300">
            Could not start run: {startMut.error.message}
          </div>
        )}

        {checkpoint && (
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-amber-300 bg-amber-50 px-6 py-3 shadow-sm dark:border-amber-800 dark:bg-amber-950/95">
            <div className="flex items-start gap-2.5">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
              <div className="text-sm">
                <div className="font-semibold text-amber-900 dark:text-amber-200">
                  Workflow Paused — Manual Intervention Required ({checkpoint.checkpoint_type.replace(/_/g, " ")})
                </div>
                <div className="text-xs text-amber-800 dark:text-amber-300">
                  {checkpoint.reason} — Fix the step in the Chromium window, then resume, skip this job, or finish execution.
                </div>
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                disabled={resolveMut.isPending}
                onClick={() => resolveMut.mutate({ id: checkpoint.id, action: "resume" })}
                className="rounded-md bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
              >
                Intervene Manually & Resume
              </button>
              <button
                type="button"
                disabled={resolveMut.isPending}
                onClick={() => resolveMut.mutate({ id: checkpoint.id, action: "skip_job" })}
                className="rounded-md bg-amber-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-amber-700 disabled:opacity-50"
              >
                Skip Job
              </button>
              <button
                type="button"
                disabled={resolveMut.isPending}
                onClick={() => resolveMut.mutate({ id: checkpoint.id, action: "exit" })}
                className="rounded-md bg-rose-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-rose-700 disabled:opacity-50"
              >
                Finish Execution
              </button>
            </div>
          </div>
        )}
        </div>

        <main className="flex-1 p-6">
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
        </main>
      </div>
    </div>
  );
}
