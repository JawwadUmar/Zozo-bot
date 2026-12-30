import { useEffect, useMemo, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useOutletContext, useSearchParams } from "react-router-dom";
import {
  Download,
  Pause,
  Play,
  RefreshCw,
  Search,
  Square,
  Trash2,
} from "lucide-react";
import { apiFetch, buildQuery } from "@/api/client";
import type { OutletContextValue } from "@/components/Layout";
import { StatusBadge } from "@/components/StatusBadge";
import { PageHeader, SectionLabel, TerminalDots } from "@/components/ui";
import type { BotRun, RunLogEntry } from "@/types/api";

const PIPELINE_STAGES = [
  { id: "initialize_browser", label: "Browser", match: ["initialize_browser", "load_resume_node"] },
  { id: "handle_login", label: "Login", match: ["handle_login"] },
  { id: "load_jobs_page", label: "Search Page", match: ["load_jobs_page", "next_page_node"] },
  { id: "extract_jobs_node", label: "Extract", match: ["extract_jobs_node"] },
  { id: "should_apply_node", label: "Evaluate", match: ["should_apply_node"] },
  { id: "click_easy_apply_node", label: "Easy Apply", match: ["click_job_node", "click_easy_apply_node"] },
  {
    id: "form_sections",
    label: "Form Fill",
    match: [
      "detect_application_section_node",
      "inspect_contact_info_node",
      "fill_contact_info_node",
      "handle_resume_section_node",
      "handle_work_experience_node",
      "inspect_additional_questions_node",
      "generate_question_answers_node",
      "handle_additional_questions_node",
      "click_next_node",
    ],
  },
  { id: "review_application_node", label: "Submit", match: ["review_application_node", "click_not_now_node"] },
  { id: "advance_job_node", label: "Advance", match: ["advance_job_node"] },
];

const LEVEL_STYLES: Record<string, string> = {
  ERROR: "text-[#f87171]",
  CRITICAL: "text-[#f87171] font-semibold",
  WARNING: "text-[#f5b14a]",
  INFO: "text-[#4ade80]",
  DEBUG: "text-white/45",
};

export function MonitorPage() {
  const queryClient = useQueryClient();
  const [searchParams] = useSearchParams();
  const initialRunParam = searchParams.get("run_id") || "";
  const { connected, currentNode, liveLogs, clearLiveLogs, activeState } =
    useOutletContext<OutletContextValue>();

  const [searchUrl, setSearchUrl] = useState("");
  const [isDryRun, setIsDryRun] = useState(false);
  const [maxApps, setMaxApps] = useState("25");

  const [mode, setMode] = useState<"live" | "history">(initialRunParam ? "history" : "live");
  const [historyRunId, setHistoryRunId] = useState(initialRunParam);
  const [levelFilter, setLevelFilter] = useState("ALL");
  const [logSearch, setLogSearch] = useState("");
  const [autoScroll, setAutoScroll] = useState(true);
  const consoleRef = useRef<HTMLDivElement | null>(null);

  const { data: runs = [] } = useQuery({
    queryKey: ["runs", "list"],
    queryFn: () => apiFetch<BotRun[]>("/runs?limit=30"),
  });

  const { data: historicalLogs = [], refetch: refetchLogs } = useQuery({
    queryKey: ["logs", "history", historyRunId, levelFilter, logSearch],
    queryFn: () =>
      apiFetch<RunLogEntry[]>(
        `/logs${buildQuery({
          run_id: historyRunId || undefined,
          level: levelFilter !== "ALL" ? levelFilter : undefined,
          q: logSearch || undefined,
          limit: 500,
        })}`
      ),
    enabled: mode === "history",
  });

  const startMut = useMutation({
    mutationFn: () =>
      apiFetch<BotRun>("/runs", {
        method: "POST",
        body: JSON.stringify({
          search_url: searchUrl.trim() || null,
          is_dry_run: isDryRun,
          max_applications: maxApps ? Number(maxApps) : null,
        }),
      }),
    onSuccess: () => {
      setMode("live");
      queryClient.invalidateQueries({ queryKey: ["runs"] });
      queryClient.invalidateQueries({ queryKey: ["health"] });
    },
  });

  const stopMut = useMutation({
    mutationFn: (runId: number) => apiFetch(`/runs/${runId}/stop`, { method: "POST" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["runs"] });
    },
  });

  const displayedLogs = useMemo(() => {
    if (mode === "history") return historicalLogs;
    return liveLogs.filter((entry) => {
      if (levelFilter !== "ALL" && entry.level.toUpperCase() !== levelFilter) return false;
      if (
        logSearch.trim() &&
        !`${entry.message} ${entry.node_name ?? ""} ${entry.logger_name}`
          .toLowerCase()
          .includes(logSearch.toLowerCase())
      ) {
        return false;
      }
      return true;
    });
  }, [mode, historicalLogs, liveLogs, levelFilter, logSearch]);

  useEffect(() => {
    if (autoScroll && consoleRef.current) {
      consoleRef.current.scrollTop = consoleRef.current.scrollHeight;
    }
  }, [displayedLogs, autoScroll]);

  const activeRun = activeState?.active_run ?? null;

  return (
    <div className="space-y-6">
      <PageHeader
        tag="Live Run"
        title="Live Monitor & Logs"
        description="Launch automation runs, track the live LangGraph pipeline, and inspect real-time logs."
        actions={
          <span
            className="font-mono-ui inline-flex h-8 items-center gap-2 rounded-[3px] border px-3 text-[10.5px] font-medium uppercase tracking-[0.09em]"
            style={{
              backgroundColor: connected ? "var(--ok-bg)" : "var(--bad-bg)",
              color: connected ? "var(--ok)" : "var(--bad)",
              borderColor: connected ? "var(--ok-line)" : "var(--bad-line)",
            }}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${connected ? "pulse-dot" : ""}`}
              style={{ backgroundColor: connected ? "var(--ok)" : "var(--bad)" }}
            />
            {connected ? "WebSocket Connected" : "Disconnected"}
          </span>
        }
      />

      {/* Run Launch / Control Card */}
      <div className={`${activeRun ? "panel-featured" : "panel"} p-5`}>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-12 md:items-end">
          <div className="space-y-1.5 md:col-span-6">
            <label className="font-mono-ui block text-[10.5px] font-medium uppercase tracking-[0.09em] text-[var(--ink-subtle)]">
              LinkedIn Search URL Override (optional)
            </label>
            <input
              type="url"
              value={searchUrl}
              onChange={(e) => setSearchUrl(e.target.value)}
              placeholder="Uses configured LINKEDIN_JOB_LINK if blank"
              disabled={Boolean(activeRun)}
              className="input-ui"
            />
          </div>
          <div className="space-y-1.5 md:col-span-2">
            <label className="font-mono-ui block text-[10.5px] font-medium uppercase tracking-[0.09em] text-[var(--ink-subtle)]">
              Max Applications
            </label>
            <input
              type="number"
              min={1}
              max={500}
              value={maxApps}
              onChange={(e) => setMaxApps(e.target.value)}
              disabled={Boolean(activeRun)}
              className="input-ui tabular-nums"
            />
          </div>
          <div className="flex h-9 items-center gap-2.5 md:col-span-2">
            <input
              id="dry-run-toggle"
              type="checkbox"
              checked={isDryRun}
              onChange={(e) => setIsDryRun(e.target.checked)}
              disabled={Boolean(activeRun)}
              className="h-4 w-4 rounded accent-[var(--coral)]"
            />
            <label
              htmlFor="dry-run-toggle"
              className="cursor-pointer select-none whitespace-nowrap text-[13px] font-medium text-[var(--ink)]"
            >
              Dry-Run Mode
            </label>
          </div>
          <div className="md:col-span-2">
            {activeRun ? (
              <button
                type="button"
                disabled={stopMut.isPending}
                onClick={() => stopMut.mutate(activeRun.id)}
                className="btn-danger w-full"
              >
                <Square className="h-3.5 w-3.5 fill-current" />
                Stop Run
              </button>
            ) : (
              <button
                type="button"
                disabled={startMut.isPending}
                onClick={() => startMut.mutate()}
                className="btn-solid w-full"
              >
                <Play className="h-3.5 w-3.5 fill-current" />
                {startMut.isPending ? "Starting..." : "Start Run"}
              </button>
            )}
          </div>
        </div>

        {startMut.isError && (
          <p className="mt-3 text-[12px] text-[var(--bad)]">{startMut.error.message}</p>
        )}

        {activeRun && (
          <div className="mt-4 flex flex-wrap items-center gap-x-6 gap-y-2 border-t border-[var(--line)] pt-3.5">
            <div className="flex items-center gap-2.5">
              <StatusBadge status={activeRun.status} />
              <span className="font-mono-ui text-[12px] text-[var(--ink-strong)] tabular-nums">
                Run #{activeRun.id}
              </span>
            </div>
            <div className="font-mono-ui flex flex-wrap items-center gap-5 text-[11px] uppercase tracking-[0.06em] text-[var(--ink-subtle)] tabular-nums">
              <span>
                Discovered <strong className="ml-1 text-[var(--ink-strong)]">{activeRun.jobs_discovered}</strong>
              </span>
              <span>
                Submitted <strong className="ml-1 text-[var(--ok)]">{activeRun.jobs_submitted}</strong>
              </span>
              <span>
                Skipped <strong className="ml-1 text-[var(--ink-strong)]">{activeRun.jobs_skipped}</strong>
              </span>
              <span>
                Pages <strong className="ml-1 text-[var(--ink-strong)]">{activeRun.pages_scanned}</strong>
              </span>
            </div>
          </div>
        )}
      </div>

      {/* LangGraph Pipeline Stepper */}
      <div className="panel p-4 sm:p-5">
        <div className="mb-3 flex items-center justify-between gap-2">
          <SectionLabel>Automation Pipeline</SectionLabel>
          {currentNode && (
            <span className="font-mono-ui rounded-[2px] border border-[var(--coral)]/40 bg-[var(--coral-soft)] px-2 py-0.5 text-[10px] font-medium text-[var(--coral)]">
              {currentNode}
            </span>
          )}
        </div>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-9">
          {PIPELINE_STAGES.map((stage, idx) => {
            const isActive = currentNode ? stage.match.includes(currentNode) : false;
            return (
              <div
                key={stage.id}
                className={`relative flex flex-col justify-between rounded-[4px] border px-2.5 py-2 transition-all ${
                  isActive
                    ? "border-[var(--coral)] bg-[var(--coral-soft)] text-[var(--ink-strong)] shadow-[0_0_24px_-8px_rgba(240,131,75,0.6)]"
                    : "border-[var(--line)] bg-[var(--surface-2)]/70 text-[var(--ink-muted)]"
                }`}
              >
                <div className="flex items-center justify-between gap-1">
                  <span className="font-mono-ui text-[9.5px] tracking-[0.08em] text-[var(--ink-faint)] tabular-nums">
                    {String(idx + 1).padStart(2, "0")}
                  </span>
                  {isActive && (
                    <span className="h-1.5 w-1.5 rounded-full bg-[var(--coral)] pulse-dot" />
                  )}
                </div>
                <span className="font-mono-ui mt-1.5 truncate text-[11px] font-medium">
                  {stage.label}
                </span>
              </div>
            );
          })}
        </div>
      </div>

      {/* Framed Terminal Log Console */}
      <div className="dither-aura rounded-[6px] border border-[var(--line-strong)] p-2.5 sm:p-4">
        <div className="console-window">
          <div className="console-bar flex flex-wrap items-center justify-between gap-2 px-3.5 py-2.5">
            <div className="flex flex-wrap items-center gap-2">
              <TerminalDots />

              <div className="ml-0.5 inline-flex rounded-[3px] border border-white/10 bg-white/[0.04] p-0.5 text-[11px]">
                <button
                  type="button"
                  onClick={() => setMode("live")}
                  className={`font-mono-ui rounded-[2px] px-2 py-1 text-[10px] font-medium uppercase tracking-[0.06em] transition-colors ${
                    mode === "live"
                      ? "bg-white text-black"
                      : "text-white/55 hover:text-white"
                  }`}
                >
                  Live
                </button>
                <button
                  type="button"
                  onClick={() => setMode("history")}
                  className={`font-mono-ui rounded-[2px] px-2 py-1 text-[10px] font-medium uppercase tracking-[0.06em] transition-colors ${
                    mode === "history"
                      ? "bg-white text-black"
                      : "text-white/55 hover:text-white"
                  }`}
                >
                  History
                </button>
              </div>

              {mode === "history" && (
                <select
                  value={historyRunId}
                  onChange={(e) => setHistoryRunId(e.target.value)}
                  className="font-mono-ui h-7 rounded-[3px] border border-white/15 bg-[#0c0c10] px-2 text-[11px] text-white/85 outline-none focus:border-[#8b6cff]"
                >
                  <option value="">All runs</option>
                  {runs.map((r) => (
                    <option key={r.id} value={r.id}>
                      Run #{r.id} ({r.status})
                    </option>
                  ))}
                </select>
              )}

              <select
                value={levelFilter}
                onChange={(e) => setLevelFilter(e.target.value)}
                className="font-mono-ui h-7 rounded-[3px] border border-white/15 bg-[#0c0c10] px-2 text-[11px] text-white/85 outline-none focus:border-[#8b6cff]"
              >
                <option value="ALL">All Levels</option>
                <option value="INFO">INFO</option>
                <option value="WARNING">WARNING</option>
                <option value="ERROR">ERROR</option>
              </select>

              <div className="relative">
                <Search className="pointer-events-none absolute left-2 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-white/40" />
                <input
                  type="text"
                  value={logSearch}
                  onChange={(e) => setLogSearch(e.target.value)}
                  placeholder="Filter logs..."
                  className="font-mono-ui h-7 w-36 rounded-[3px] border border-white/15 bg-[#0c0c10] pl-7 pr-2 text-[11px] text-white placeholder:text-white/35 outline-none focus:border-[#8b6cff]"
                />
              </div>
            </div>

            <div className="font-mono-ui flex flex-wrap items-center gap-1.5 text-[10.5px] uppercase tracking-[0.06em]">
              <button
                type="button"
                onClick={() => setAutoScroll((s) => !s)}
                className={`inline-flex h-7 items-center gap-1.5 rounded-[3px] border px-2.5 transition-colors ${
                  autoScroll
                    ? "border-[#4ade80]/30 bg-[#4ade80]/10 text-[#4ade80]"
                    : "border-white/15 bg-white/[0.03] text-white/60 hover:text-white"
                }`}
              >
                <Pause className="h-3 w-3" />
                {autoScroll ? "Auto-scroll On" : "Paused"}
              </button>
              {mode === "history" ? (
                <button
                  type="button"
                  onClick={() => refetchLogs()}
                  className="inline-flex h-7 items-center gap-1.5 rounded-[3px] border border-white/15 bg-white/[0.03] px-2.5 text-white/75 transition-colors hover:border-white/30 hover:text-white"
                >
                  <RefreshCw className="h-3 w-3" />
                  Refresh
                </button>
              ) : (
                <button
                  type="button"
                  onClick={clearLiveLogs}
                  className="inline-flex h-7 items-center gap-1.5 rounded-[3px] border border-white/15 bg-white/[0.03] px-2.5 text-white/75 transition-colors hover:border-white/30 hover:text-white"
                >
                  <Trash2 className="h-3 w-3" />
                  Clear
                </button>
              )}
              <a
                href={`/api/logs/download${buildQuery({
                  run_id: historyRunId || undefined,
                  level: levelFilter !== "ALL" ? levelFilter : undefined,
                })}`}
                className="inline-flex h-7 items-center gap-1.5 rounded-[3px] border border-white/15 bg-white/[0.03] px-2.5 text-white/75 transition-colors hover:border-white/30 hover:text-white"
              >
                <Download className="h-3 w-3" />
                JSONL
              </a>
            </div>
          </div>

          <div
            ref={consoleRef}
            className="console-scroll font-mono-ui h-[460px] overflow-y-auto p-4 text-[12px] leading-relaxed"
          >
            {displayedLogs.length === 0 ? (
              <div className="flex h-full items-center justify-center text-white/40">
                {mode === "live"
                  ? "Waiting for live worker events..."
                  : "No historical logs match the current filter."}
              </div>
            ) : (
              displayedLogs.map((log, idx) => (
                <div
                  key={log.id ?? idx}
                  className="flex items-start gap-2.5 rounded-[2px] px-1.5 py-[3px] transition-colors hover:bg-white/[0.04]"
                >
                  <span className="shrink-0 text-white/35 tabular-nums">
                    {log.timestamp.replace("T", " ").slice(11, 19)}
                  </span>
                  <span
                    className={`w-[72px] shrink-0 font-medium ${
                      LEVEL_STYLES[log.level] || "text-white/70"
                    }`}
                  >
                    [{log.level}]
                  </span>
                  {log.node_name && (
                    <span className="shrink-0 rounded-[2px] border border-[#8b6cff]/30 bg-[#8b6cff]/15 px-1.5 py-[1px] text-[10px] text-[#c7b6ff]">
                      {log.node_name}
                    </span>
                  )}
                  <span className="min-w-0 break-words text-white/85">{log.message}</span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
