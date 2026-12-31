import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle2,
  Database,
  Eye,
  KeyRound,
  RefreshCw,
  Save,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { apiFetch } from "@/api/client";
import type { SettingItem } from "@/types/api";
import { PageHeader, SectionLabel, TerminalDots } from "@/components/ui";

const CATEGORY_ORDER = ["linkedin", "llm", "automation", "logging", "database"];

const CATEGORY_LABELS: Record<string, string> = {
  linkedin: "LinkedIn",
  llm: "LLM Provider",
  automation: "Automation",
  logging: "Logging",
  database: "Database",
};

const LLM_FIELD_ORDER = [
  "llm_provider",
  "groq_api_key",
  "groq_model",
  "gemini_api_key",
  "gemini_model",
  "groq_temperature",
  "enable_llm_job_evaluation",
];

export function SettingsPage() {
  const queryClient = useQueryClient();
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [activeCategory, setActiveCategory] = useState<string>("linkedin");
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [previewDiff, setPreviewDiff] = useState<{
    unified_diff: string;
    has_changes: boolean;
  } | null>(null);

  const { data: settings = [] } = useQuery({
    queryKey: ["settings"],
    queryFn: () => apiFetch<SettingItem[]>("/settings"),
  });

  useEffect(() => {
    const init: Record<string, string> = {};
    for (const s of settings) {
      init[s.key] = s.is_secret ? "" : (s.value ?? "");
    }
    setDrafts(init);
  }, [settings]);

  const saveMut = useMutation({
    mutationFn: () =>
      apiFetch<{ updated_keys: string[]; restart_required: boolean; env_changes: number }>(
        "/settings",
        {
          method: "PUT",
          body: JSON.stringify({ updates: drafts, sync_env: true }),
        }
      ),
    onSuccess: (res) => {
      setStatusMsg(
        `Saved ${res.updated_keys.length} settings and synced ${res.env_changes} .env change(s).${
          res.restart_required ? " Restart backend to apply port/host changes." : ""
        }`
      );
      queryClient.invalidateQueries({ queryKey: ["settings"] });
      queryClient.invalidateQueries({ queryKey: ["health"] });
    },
  });

  const previewMut = useMutation({
    mutationFn: () =>
      apiFetch<{ unified_diff: string; has_changes: boolean }>("/settings/sync-env/preview", {
        method: "POST",
      }),
    onSuccess: (data) => setPreviewDiff(data),
  });

  const applySyncMut = useMutation({
    mutationFn: () => apiFetch("/settings/sync-env/apply", { method: "POST" }),
    onSuccess: () => {
      setPreviewDiff(null);
      setStatusMsg(".env and configuration files synced.");
      queryClient.invalidateQueries({ queryKey: ["settings"] });
    },
  });

  const testDbMut = useMutation({
    mutationFn: () => apiFetch<{ ok: boolean; detail: string }>("/settings/test-db", { method: "POST" }),
  });

  const testLlmMut = useMutation({
    mutationFn: () => apiFetch<{ ok: boolean; detail: string }>("/settings/test-llm", { method: "POST" }),
  });

  const pruneLogsMut = useMutation({
    mutationFn: () => apiFetch<{ deleted_count: number }>("/logs/prune", { method: "POST" }),
    onSuccess: (res) => setStatusMsg(`Pruned ${res.deleted_count} old log entries.`),
  });

  const grouped = CATEGORY_ORDER.map((cat) => {
    const items = settings.filter((s) => s.category === cat);
    if (cat === "llm") {
      items.sort((a, b) => {
        const ai = LLM_FIELD_ORDER.indexOf(a.key);
        const bi = LLM_FIELD_ORDER.indexOf(b.key);
        return (ai === -1 ? 999 : ai) - (bi === -1 ? 999 : bi);
      });
    }
    return { category: cat, items };
  }).filter((g) => g.items.length > 0);

  const scrollToCategory = (cat: string) => {
    setActiveCategory(cat);
    const el = document.getElementById(`settings-${cat}`);
    if (el) {
      el.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        tag="Configuration"
        title="Settings & Environment"
        description="Configure LinkedIn credentials, LLM provider (Groq / Gemini), automation limits, and atomic .env sync."
        actions={
          <>
            <button
              type="button"
              onClick={() => previewMut.mutate()}
              className="btn-ghost"
            >
              <Eye className="h-3.5 w-3.5" />
              Preview .env Diff
            </button>
            <button
              type="button"
              disabled={saveMut.isPending}
              onClick={() => saveMut.mutate()}
              className="btn-solid"
            >
              <Save className="h-3.5 w-3.5" />
              {saveMut.isPending ? "Saving..." : "Save & Sync .env"}
            </button>
          </>
        }
      />

      {statusMsg && (
        <div
          className="flex items-center gap-2 rounded-[4px] border px-4 py-2.5 text-[12.5px]"
          style={{
            backgroundColor: "var(--ok-bg)",
            borderColor: "var(--ok-line)",
            color: "var(--ok)",
          }}
        >
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          {statusMsg}
        </div>
      )}

      {/* Diagnostics Strip */}
      <div className="panel flex flex-wrap items-center gap-2.5 p-3.5">
        <SectionLabel className="mr-1 px-1">Diagnostics</SectionLabel>
        <button
          type="button"
          onClick={() => testDbMut.mutate()}
          className="btn-ghost btn-sm"
        >
          <Database className="h-3.5 w-3.5 text-[var(--linkedin)]" />
          Test Database
        </button>
        <button
          type="button"
          onClick={() => testLlmMut.mutate()}
          className="btn-ghost btn-sm"
        >
          <Sparkles className="h-3.5 w-3.5 text-[var(--coral)]" />
          Test LLM
        </button>
        <button
          type="button"
          onClick={() => pruneLogsMut.mutate()}
          className="btn-ghost btn-sm"
        >
          <Trash2 className="h-3.5 w-3.5 text-[var(--ink-subtle)]" />
          Prune Old Logs
        </button>

        {testDbMut.data && (
          <span
            className="font-mono-ui rounded-[3px] border px-2.5 py-1 text-[11px]"
            style={
              testDbMut.data.ok
                ? { backgroundColor: "var(--ok-bg)", borderColor: "var(--ok-line)", color: "var(--ok)" }
                : { backgroundColor: "var(--bad-bg)", borderColor: "var(--bad-line)", color: "var(--bad)" }
            }
          >
            {testDbMut.data.detail}
          </span>
        )}
        {testLlmMut.data && (
          <span
            className="font-mono-ui rounded-[3px] border px-2.5 py-1 text-[11px]"
            style={
              testLlmMut.data.ok
                ? { backgroundColor: "var(--ok-bg)", borderColor: "var(--ok-line)", color: "var(--ok)" }
                : { backgroundColor: "var(--bad-bg)", borderColor: "var(--bad-line)", color: "var(--bad)" }
            }
          >
            {testLlmMut.data.detail}
          </span>
        )}
      </div>

      {/* Left category rail + stacked settings cards */}
      <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-[200px_1fr]">
        <nav
          aria-label="Settings sections"
          className="panel hidden p-2 lg:sticky lg:top-20 lg:block"
        >
          <div className="space-y-0.5">
            {grouped.map(({ category, items }) => {
              const active = activeCategory === category;
              return (
                <button
                  key={category}
                  type="button"
                  onClick={() => scrollToCategory(category)}
                  className={`relative flex w-full items-center justify-between rounded-[3px] px-3 py-2 text-left text-[13px] transition-colors ${
                    active
                      ? "bg-[var(--surface-2)] font-medium text-[var(--ink-strong)]"
                      : "text-[var(--ink-muted)] hover:bg-[var(--surface-2)]/60 hover:text-[var(--ink-strong)]"
                  }`}
                >
                  {active && (
                    <span
                      aria-hidden="true"
                      className="absolute bottom-1.5 left-0 top-1.5 w-[2px] rounded-full bg-[var(--coral)]"
                    />
                  )}
                  <span>{CATEGORY_LABELS[category] ?? category}</span>
                  <span className="font-mono-ui text-[10px] text-[var(--ink-faint)] tabular-nums">
                    {items.length}
                  </span>
                </button>
              );
            })}
          </div>
        </nav>

        <div className="min-w-0 space-y-5">
          {grouped.map(({ category, items }) => (
            <section
              key={category}
              id={`settings-${category}`}
              className="panel scroll-mt-24 overflow-hidden"
            >
              <div className="flex items-center justify-between border-b border-[var(--line)] bg-[var(--surface-2)]/50 px-5 py-3.5">
                <h2 className="font-serif-display text-[22px] leading-none text-[var(--ink-strong)]">
                  {CATEGORY_LABELS[category] ?? category}
                </h2>
                <SectionLabel>
                  {items.length} {items.length === 1 ? "field" : "fields"}
                </SectionLabel>
              </div>
              <div className="grid grid-cols-1 gap-5 p-5 md:grid-cols-2">
                {items.map((item) => (
                  <div
                    key={item.key}
                    className={`space-y-1.5 ${
                      item.value_type === "template" || item.value_type === "url"
                        ? "md:col-span-2"
                        : ""
                    }`}
                  >
                    <label className="flex flex-wrap items-center gap-1.5">
                      <span className="font-mono-ui text-[11px] font-medium text-[var(--ink-strong)]">
                        {item.env_var_name || item.key}
                      </span>
                      {item.is_secret && (
                        <span
                          className="font-mono-ui inline-flex items-center gap-1 rounded-[2px] border px-1.5 py-[1px] text-[9.5px] font-medium uppercase tracking-[0.06em]"
                          style={
                            item.is_set
                              ? {
                                  backgroundColor: "var(--ok-bg)",
                                  borderColor: "var(--ok-line)",
                                  color: "var(--ok)",
                                }
                              : {
                                  backgroundColor: "var(--warn-bg)",
                                  borderColor: "var(--warn-line)",
                                  color: "var(--warn)",
                                }
                          }
                        >
                          <KeyRound className="h-2.5 w-2.5" />
                          {item.is_set ? `Set (${item.masked_hint})` : "Unset"}
                        </span>
                      )}
                      {item.requires_restart && (
                        <span className="font-mono-ui rounded-[2px] border border-[var(--line-strong)] bg-[var(--surface-2)] px-1.5 py-[1px] text-[9.5px] uppercase tracking-[0.06em] text-[var(--ink-subtle)]">
                          Restart required
                        </span>
                      )}
                    </label>

                    {item.key === "llm_provider" ? (
                      <select
                        value={(drafts[item.key] ?? "groq").toLowerCase()}
                        onChange={(e) => setDrafts({ ...drafts, [item.key]: e.target.value })}
                        className="select-ui"
                      >
                        <option value="groq">groq (Groq)</option>
                        <option value="gemini">gemini (Google Gemini)</option>
                      </select>
                    ) : item.value_type === "bool" ? (
                      <select
                        value={(drafts[item.key] ?? "false").toLowerCase()}
                        onChange={(e) => setDrafts({ ...drafts, [item.key]: e.target.value })}
                        className="select-ui"
                      >
                        <option value="true">true</option>
                        <option value="false">false</option>
                      </select>
                    ) : (
                      <input
                        type={item.is_secret ? "password" : "text"}
                        value={drafts[item.key] ?? ""}
                        placeholder={
                          item.is_secret
                            ? item.is_set
                              ? "Leave blank to keep existing secret"
                              : "Enter secret..."
                            : ""
                        }
                        onChange={(e) => setDrafts({ ...drafts, [item.key]: e.target.value })}
                        className="input-ui"
                      />
                    )}
                    <p className="text-[11.5px] leading-snug text-[var(--ink-subtle)]">
                      {item.description}
                    </p>
                  </div>
                ))}
              </div>
            </section>
          ))}
        </div>
      </div>

      {/* Masked .env Diff Modal */}
      {previewDiff && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 p-4 backdrop-blur-[2px]"
          onClick={() => setPreviewDiff(null)}
        >
          <div
            className="panel-featured w-full max-w-2xl overflow-hidden"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b border-[var(--line)] px-5 py-4">
              <div>
                <SectionLabel>Atomic Sync</SectionLabel>
                <h2 className="font-serif-display mt-0.5 text-[24px] leading-tight text-[var(--ink-strong)]">
                  .env Sync Preview (Secrets Masked)
                </h2>
              </div>
              <button
                type="button"
                onClick={() => setPreviewDiff(null)}
                className="inline-flex h-8 w-8 items-center justify-center rounded-[4px] border border-[var(--line-strong)] text-[var(--ink-muted)] hover:text-[var(--ink-strong)]"
                aria-label="Close diff preview"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="p-5">
              <div className="console-window">
                <div className="console-bar flex items-center gap-2.5 px-4 py-2.5">
                  <TerminalDots />
                  <span className="font-mono-ui ml-1 text-[11px] text-white/60">
                    .env — unified diff
                  </span>
                </div>
                <pre className="console-scroll font-mono-ui max-h-80 overflow-y-auto p-4 text-[12px] leading-relaxed text-white/80">
                  {previewDiff.has_changes
                    ? previewDiff.unified_diff.split("\n").map((line, i) => {
                        const cls = line.startsWith("+")
                          ? "text-[#4ade80]"
                          : line.startsWith("-")
                            ? "text-[#f87171]"
                            : line.startsWith("@@")
                              ? "text-[#c7b6ff]"
                              : "text-white/65";
                        return (
                          <div key={i} className={cls}>
                            {line || " "}
                          </div>
                        );
                      })
                    : "No pending .env changes — database and .env are in sync."}
                </pre>
              </div>
              <div className="mt-4 flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setPreviewDiff(null)}
                  className="btn-ghost btn-sm"
                >
                  Close
                </button>
                {previewDiff.has_changes && (
                  <button
                    type="button"
                    onClick={() => applySyncMut.mutate()}
                    className="btn-solid btn-sm"
                  >
                    <RefreshCw className="h-3.5 w-3.5" />
                    Apply Sync
                  </button>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
