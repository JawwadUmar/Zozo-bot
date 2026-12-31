import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useOutletContext } from "react-router-dom";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  ArrowUpRight,
  Briefcase,
  Check,
  CheckCircle2,
  Sparkles,
  Target,
  TrendingUp,
  X,
} from "lucide-react";
import { apiFetch, buildQuery } from "@/api/client";
import type { OutletContextValue } from "@/components/Layout";
import type { DailyTrendPoint, DashboardBreakdowns, DashboardSummary } from "@/types/api";
import { StatusBadge } from "@/components/StatusBadge";
import { EmptyState, PageHeader, SectionLabel } from "@/components/ui";

const PIE_COLORS = ["#4ade80", "#8b6cff", "#5aa9f0", "#f0834b", "#f5b14a", "#f87171"];

interface TooltipPayloadItem {
  name?: string;
  value?: number | string;
  color?: string;
}

interface CustomTooltipProps {
  active?: boolean;
  payload?: TooltipPayloadItem[];
  label?: string;
}

function ChartTooltip({ active, payload, label }: CustomTooltipProps) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-[4px] border border-[var(--line-strong)] bg-[var(--surface)] px-3 py-2 shadow-xl">
      {label && (
        <div className="font-mono-ui mb-1.5 border-b border-[var(--line)] pb-1 text-[10px] uppercase tracking-[0.08em] text-[var(--ink-subtle)]">
          {label}
        </div>
      )}
      <div className="space-y-1">
        {payload.map((entry, idx) => (
          <div
            key={`${entry.name ?? idx}`}
            className="flex items-center justify-between gap-4 text-[12px]"
          >
            <span className="flex items-center gap-1.5 capitalize text-[var(--ink-muted)]">
              <span
                className="h-2 w-2 shrink-0 rounded-full"
                style={{ backgroundColor: entry.color || "var(--violet)" }}
              />
              {String(entry.name ?? "").replace(/_/g, " ")}
            </span>
            <span className="font-mono-ui font-semibold text-[var(--ink-strong)] tabular-nums">
              {entry.value}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

export function DashboardPage() {
  const [days, setDays] = useState(30);
  const { health } = useOutletContext<OutletContextValue>();

  const { data: summary } = useQuery({
    queryKey: ["dashboard", "summary", days],
    queryFn: () => apiFetch<DashboardSummary>(`/dashboard/summary${buildQuery({ days })}`),
  });

  const { data: trends = [] } = useQuery({
    queryKey: ["dashboard", "trends", days],
    queryFn: () => apiFetch<DailyTrendPoint[]>(`/dashboard/daily-trends${buildQuery({ days })}`),
  });

  const { data: breakdowns } = useQuery({
    queryKey: ["dashboard", "breakdowns", days],
    queryFn: () => apiFetch<DashboardBreakdowns>(`/dashboard/breakdowns${buildQuery({ days })}`),
  });

  const totalBreakdown = (breakdowns?.status_breakdown ?? []).reduce(
    (sum, item) => sum + item.count,
    0
  );

  const kpis = [
    {
      label: "Applied Today",
      value: summary?.applied_today ?? 0,
      sub: `Goal: ${summary?.daily_goal ?? 15} (${summary?.daily_goal_progress_pct ?? 0}%)`,
      icon: Target,
      accent: "var(--coral)",
      progress: summary?.daily_goal_progress_pct ?? 0,
    },
    {
      label: "Total Submitted",
      value: summary?.total_submitted ?? 0,
      sub: `${summary?.avg_daily_7d ?? 0}/day (7d avg)`,
      icon: CheckCircle2,
      accent: "var(--ok)",
    },
    {
      label: "Acceptance Rate",
      value: `${summary?.acceptance_rate_pct ?? 0}%`,
      sub: `${summary?.skipped_total ?? 0} skipped · ${summary?.failed_total ?? 0} failed`,
      icon: TrendingUp,
      accent: "var(--violet)",
    },
    {
      label: "Interviews & Offers",
      value: (summary?.interviews_total ?? 0) + (summary?.offers_total ?? 0),
      sub: `${summary?.interviews_total ?? 0} interviews · ${summary?.offers_total ?? 0} offers`,
      icon: Sparkles,
      accent: "var(--linkedin)",
    },
  ];

  const activeProviderLabel =
    health?.llm_provider === "gemini" ? "Gemini API Key" : "Groq API Key";

  const readinessChecks = [
    { label: "Database", ok: Boolean(health?.db_connected), to: "/settings" },
    { label: "LinkedIn Credentials", ok: Boolean(health?.has_linkedin_credentials), to: "/settings" },
    {
      label: activeProviderLabel,
      ok: Boolean(health?.has_llm_api_key ?? health?.has_groq_api_key),
      to: "/settings",
    },
    { label: "Active Resume", ok: Boolean(health?.has_active_resume), to: "/profile" },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        tag="Control Center"
        title="Overview Dashboard"
        description="Daily job application trends, funnel health, and recent ledger activity."
        actions={
          <div
            className="inline-flex items-center rounded-[4px] border border-[var(--line-strong)] bg-[var(--surface)] p-0.5"
            role="group"
            aria-label="Date range"
          >
            {[7, 14, 30, 90].map((d) => (
              <button
                key={d}
                type="button"
                onClick={() => setDays(d)}
                className={`font-mono-ui rounded-[3px] px-3 py-1.5 text-[11px] font-medium uppercase tracking-[0.04em] transition-colors ${
                  days === d
                    ? "bg-[var(--btn-solid-bg)] text-[var(--btn-solid-fg)]"
                    : "text-[var(--ink-muted)] hover:text-[var(--ink-strong)]"
                }`}
              >
                {d}d
              </button>
            ))}
          </div>
        }
      />

      {/* Compact readiness strip */}
      {health && (
        <div className="panel flex flex-wrap items-center justify-between gap-3 px-4 py-2.5">
          <SectionLabel>System Checklist</SectionLabel>
          <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
            {readinessChecks.map((check) => (
              <Link
                key={check.label}
                to={check.to}
                className="font-mono-ui inline-flex items-center gap-1.5 text-[11px] transition-opacity hover:opacity-80"
              >
                {check.ok ? (
                  <Check className="h-3.5 w-3.5 text-[var(--ok)]" />
                ) : (
                  <X className="h-3.5 w-3.5 text-[var(--warn)]" />
                )}
                <span className={check.ok ? "text-[var(--ink-muted)]" : "text-[var(--warn)]"}>
                  {check.label}
                </span>
              </Link>
            ))}
          </div>
        </div>
      )}

      {/* KPI Strip */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {kpis.map(({ label, value, sub, icon: Icon, accent, progress }) => (
          <div
            key={label}
            className="panel relative flex flex-col justify-between overflow-hidden p-5"
          >
            <span
              aria-hidden="true"
              className="absolute bottom-0 left-0 top-0 w-[2px]"
              style={{ backgroundColor: accent }}
            />
            <div className="flex items-center justify-between gap-2">
              <SectionLabel>{label}</SectionLabel>
              <Icon className="h-4 w-4 shrink-0" style={{ color: accent }} />
            </div>
            <div className="mt-3 flex items-baseline gap-2">
              <span className="font-serif-display text-[40px] leading-none text-[var(--ink-strong)] tabular-nums">
                {value}
              </span>
            </div>
            <div className="font-mono-ui mt-2 truncate text-[11px] text-[var(--ink-subtle)]">
              {sub}
            </div>
            {progress !== undefined && (
              <div className="mt-3.5 h-[3px] w-full overflow-hidden rounded-full bg-[var(--surface-3)]">
                <div
                  className="h-full rounded-full transition-all duration-500"
                  style={{
                    width: `${Math.min(100, Math.max(0, progress))}%`,
                    backgroundColor: accent,
                  }}
                />
              </div>
            )}
          </div>
        ))}
      </div>

      {/* Primary Charts */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <div className="panel flex min-w-0 flex-col p-5 lg:col-span-2">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-[14px] font-medium text-[var(--ink-strong)]">
                Daily Application Trend
              </h2>
              <p className="font-mono-ui mt-0.5 text-[10.5px] uppercase tracking-[0.08em] text-[var(--ink-subtle)]">
                Last {days} days
              </p>
            </div>
            <div className="font-mono-ui flex flex-wrap items-center gap-3 text-[10.5px] uppercase tracking-[0.06em] text-[var(--ink-muted)]">
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full bg-[#4ade80]" /> Bot
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full bg-[#8b6cff]" /> Manual
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full bg-[#94a3b8]" /> Skipped
              </span>
            </div>
          </div>

          <div className="h-72 w-full min-w-0">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={trends} margin={{ top: 8, right: 18, left: -16, bottom: 2 }}>
                <defs>
                  <linearGradient id="zozoGradSubmitted" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#4ade80" stopOpacity={0.32} />
                    <stop offset="95%" stopColor="#4ade80" stopOpacity={0.0} />
                  </linearGradient>
                  <linearGradient id="zozoGradManual" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#8b6cff" stopOpacity={0.3} />
                    <stop offset="95%" stopColor="#8b6cff" stopOpacity={0.0} />
                  </linearGradient>
                  <linearGradient id="zozoGradSkipped" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#94a3b8" stopOpacity={0.22} />
                    <stop offset="95%" stopColor="#94a3b8" stopOpacity={0.0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--line-strong)" vertical={false} />
                <XAxis
                  dataKey="date"
                  axisLine={false}
                  tickLine={false}
                  minTickGap={26}
                  tickMargin={8}
                  tick={{ fontSize: 10.5, fill: "var(--ink-subtle)", fontFamily: "var(--font-mono)" }}
                  tickFormatter={(v: string) => v.slice(5)}
                />
                <YAxis
                  allowDecimals={false}
                  axisLine={false}
                  tickLine={false}
                  tick={{ fontSize: 10.5, fill: "var(--ink-subtle)", fontFamily: "var(--font-mono)" }}
                />
                <Tooltip content={<ChartTooltip />} />
                <Area
                  type="monotone"
                  dataKey="submitted"
                  name="Bot Submitted"
                  stackId="1"
                  stroke="#4ade80"
                  strokeWidth={2}
                  fill="url(#zozoGradSubmitted)"
                />
                <Area
                  type="monotone"
                  dataKey="manual"
                  name="Manual Added"
                  stackId="1"
                  stroke="#8b6cff"
                  strokeWidth={2}
                  fill="url(#zozoGradManual)"
                />
                <Area
                  type="monotone"
                  dataKey="skipped"
                  name="Skipped"
                  stackId="2"
                  stroke="#94a3b8"
                  strokeWidth={1.5}
                  strokeDasharray="3 3"
                  fill="url(#zozoGradSkipped)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="panel flex min-w-0 flex-col p-5">
          <div className="mb-4 flex items-center justify-between gap-2">
            <div>
              <h2 className="text-[14px] font-medium text-[var(--ink-strong)]">
                Status Breakdown
              </h2>
              <p className="font-mono-ui mt-0.5 text-[10.5px] uppercase tracking-[0.08em] text-[var(--ink-subtle)]">
                Distribution
              </p>
            </div>
            <span className="font-mono-ui text-[11px] text-[var(--ink-subtle)] tabular-nums">
              {totalBreakdown} total
            </span>
          </div>

          <div className="relative h-52 w-full min-w-0">
            {(breakdowns?.status_breakdown?.length ?? 0) === 0 ? (
              <EmptyState message="No application data yet." />
            ) : (
              <>
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={breakdowns?.status_breakdown ?? []}
                      dataKey="count"
                      nameKey="status"
                      innerRadius={52}
                      outerRadius={80}
                      paddingAngle={2}
                      stroke="var(--surface)"
                      strokeWidth={2}
                    >
                      {(breakdowns?.status_breakdown ?? []).map((entry, idx) => (
                        <Cell key={entry.status} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip content={<ChartTooltip />} />
                  </PieChart>
                </ResponsiveContainer>
                <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
                  <span className="font-serif-display text-[30px] leading-none text-[var(--ink-strong)] tabular-nums">
                    {totalBreakdown}
                  </span>
                  <span className="font-mono-ui mt-1 text-[9.5px] uppercase tracking-[0.12em] text-[var(--ink-subtle)]">
                    Jobs
                  </span>
                </div>
              </>
            )}
          </div>

          <div className="mt-3 space-y-1.5 border-t border-[var(--line)] pt-3">
            {(breakdowns?.status_breakdown ?? []).map((item, idx) => (
              <div
                key={item.status}
                className="flex items-center justify-between gap-2 text-[12px]"
              >
                <span className="flex min-w-0 items-center gap-2 capitalize text-[var(--ink-muted)]">
                  <span
                    className="h-2 w-2 shrink-0 rounded-full"
                    style={{ backgroundColor: PIE_COLORS[idx % PIE_COLORS.length] }}
                  />
                  <span className="truncate">{item.status.replace(/_/g, " ")}</span>
                </span>
                <span className="font-mono-ui font-medium text-[var(--ink-strong)] tabular-nums">
                  {item.count}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Secondary Row */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div className="panel flex min-w-0 flex-col p-5">
          <div className="mb-4 flex items-center justify-between gap-2">
            <div>
              <h2 className="text-[14px] font-medium text-[var(--ink-strong)]">
                Skip Reasons ({days}d)
              </h2>
              <p className="font-mono-ui mt-0.5 text-[10.5px] uppercase tracking-[0.08em] text-[var(--ink-subtle)]">
                Filter &amp; evaluation outcomes
              </p>
            </div>
          </div>

          <div className="h-60 w-full min-w-0">
            {(breakdowns?.skip_reasons?.length ?? 0) === 0 ? (
              <EmptyState message="No skipped jobs in this window." />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={breakdowns?.skip_reasons ?? []}
                  layout="vertical"
                  margin={{ top: 4, right: 16, left: 4, bottom: 0 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--line-strong)" horizontal={false} />
                  <XAxis
                    type="number"
                    allowDecimals={false}
                    axisLine={false}
                    tickLine={false}
                    tick={{ fontSize: 10.5, fill: "var(--ink-subtle)", fontFamily: "var(--font-mono)" }}
                  />
                  <YAxis
                    type="category"
                    dataKey="reason"
                    width={136}
                    axisLine={false}
                    tickLine={false}
                    tick={{ fontSize: 11, fill: "var(--ink-muted)", fontFamily: "var(--font-mono)" }}
                  />
                  <Tooltip content={<ChartTooltip />} cursor={{ fill: "var(--surface-2)" }} />
                  <Bar dataKey="count" name="Skipped" fill="#8b6cff" radius={[0, 3, 3, 0]} barSize={18} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        <div className="panel flex min-w-0 flex-col p-5">
          <div className="mb-4 flex items-center justify-between gap-2">
            <div>
              <h2 className="text-[14px] font-medium text-[var(--ink-strong)]">
                Recent Applications
              </h2>
              <p className="font-mono-ui mt-0.5 text-[10.5px] uppercase tracking-[0.08em] text-[var(--ink-subtle)]">
                Latest ledger entries
              </p>
            </div>
            <Link
              to="/applications"
              className="font-mono-ui inline-flex items-center gap-1 text-[11px] uppercase tracking-[0.06em] text-[var(--ink-muted)] transition-colors hover:text-[var(--ink-strong)]"
            >
              View all
              <ArrowUpRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          <div className="flex-1 divide-y divide-[var(--line)]">
            {(breakdowns?.recent_applications?.length ?? 0) === 0 ? (
              <EmptyState
                icon={<Briefcase className="h-6 w-6" />}
                message="No applications recorded yet."
                hint="Start a run from the top bar or add an application manually."
              />
            ) : (
              breakdowns?.recent_applications.map((item) => (
                <div
                  key={item.id}
                  className="flex items-center justify-between gap-3 py-3 transition-colors"
                >
                  <div className="flex min-w-0 items-center gap-3">
                    <span
                      aria-hidden="true"
                      className="h-7 w-[3px] shrink-0 rounded-full"
                      style={{
                        backgroundColor:
                          item.source === "bot" ? "var(--linkedin)" : "var(--violet)",
                      }}
                    />
                    <div className="min-w-0">
                      <div className="truncate text-[13.5px] font-medium text-[var(--ink-strong)]">
                        {item.job_title}
                      </div>
                      <div className="font-mono-ui mt-0.5 truncate text-[10.5px] uppercase tracking-[0.05em] text-[var(--ink-subtle)]">
                        {item.company_name_raw || "Unknown company"} · {item.source}
                      </div>
                    </div>
                  </div>
                  <StatusBadge status={item.status} />
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
