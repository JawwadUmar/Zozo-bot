import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";
import {
  ChevronLeft,
  ChevronRight,
  Download,
  ExternalLink,
  Plus,
  Search,
  Trash2,
  X,
} from "lucide-react";
import { apiFetch, buildQuery } from "@/api/client";
import type {
  ApplicationDetail,
  PaginatedApplications,
} from "@/types/api";
import { StatusBadge } from "@/components/StatusBadge";
import { EmptyState, PageHeader, SectionLabel } from "@/components/ui";

const ALL_STATUSES = [
  "",
  "submitted",
  "interview",
  "offer",
  "manual_review",
  "skipped",
  "rejected",
  "failed",
  "withdrawn",
];

const EDITABLE_STATUSES = [
  "submitted",
  "interview",
  "offer",
  "rejected",
  "withdrawn",
  "manual_review",
  "skipped",
];

export function ApplicationsPage() {
  const queryClient = useQueryClient();
  const [searchParams] = useSearchParams();
  const initialRunId = searchParams.get("bot_run_id") || "";

  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [source, setSource] = useState("");
  const [botRunId, setBotRunId] = useState(initialRunId);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [showAddModal, setShowAddModal] = useState(false);

  const [newForm, setNewForm] = useState({
    job_title: "",
    company_name: "",
    location: "",
    job_url: "",
    status: "submitted",
    job_description: "",
    notes: "",
  });

  const { data, isLoading } = useQuery({
    queryKey: ["applications", page, q, status, source, botRunId],
    queryFn: () =>
      apiFetch<PaginatedApplications>(
        `/applications${buildQuery({
          page,
          page_size: 20,
          q,
          status,
          source,
          bot_run_id: botRunId,
        })}`
      ),
  });

  const { data: detail } = useQuery({
    queryKey: ["applications", "detail", selectedId],
    queryFn: () => apiFetch<ApplicationDetail>(`/applications/${selectedId}`),
    enabled: selectedId !== null,
  });

  const createMut = useMutation({
    mutationFn: () =>
      apiFetch("/applications", {
        method: "POST",
        body: JSON.stringify(newForm),
      }),
    onSuccess: () => {
      setShowAddModal(false);
      setNewForm({
        job_title: "",
        company_name: "",
        location: "",
        job_url: "",
        status: "submitted",
        job_description: "",
        notes: "",
      });
      queryClient.invalidateQueries({ queryKey: ["applications"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });

  const updateMut = useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: Record<string, unknown> }) =>
      apiFetch(`/applications/${id}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["applications"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });

  const deleteMut = useMutation({
    mutationFn: (id: number) => apiFetch(`/applications/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      setSelectedId(null);
      queryClient.invalidateQueries({ queryKey: ["applications"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });

  const totalPages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return (
    <div className="space-y-5">
      <PageHeader
        tag="Ledger"
        title="Applications History"
        description="Search, inspect, export, and track every job application in one local ledger."
        actions={
          <>
            <a
              href={`/api/applications/export${buildQuery({ format: "csv", status, source })}`}
              className="btn-ghost"
            >
              <Download className="h-3.5 w-3.5" />
              Export CSV
            </a>
            <button
              type="button"
              onClick={() => setShowAddModal(true)}
              className="btn-solid"
            >
              <Plus className="h-3.5 w-3.5" />
              Add Manual
            </button>
          </>
        }
      />

      {/* Editorial status tab strip + search toolbar */}
      <div className="panel overflow-hidden">
        <div className="flex items-center justify-between gap-4 overflow-x-auto border-b border-[var(--line)] px-4">
          <div className="flex shrink-0 items-center gap-1">
            {ALL_STATUSES.map((s) => {
              const active = status === s;
              return (
                <button
                  key={s || "all"}
                  type="button"
                  onClick={() => {
                    setStatus(s);
                    setPage(1);
                  }}
                  className={`relative shrink-0 whitespace-nowrap px-2.5 py-3 text-[12.5px] capitalize transition-colors ${
                    active
                      ? "font-medium text-[var(--ink-strong)]"
                      : "text-[var(--ink-subtle)] hover:text-[var(--ink-strong)]"
                  }`}
                >
                  {s ? s.replace(/_/g, " ") : "All"}
                  {active && (
                    <span
                      aria-hidden="true"
                      className="absolute bottom-0 left-2 right-2 h-[2px] bg-[var(--coral)]"
                    />
                  )}
                </button>
              );
            })}
          </div>
          <span className="font-mono-ui hidden shrink-0 whitespace-nowrap text-[11px] uppercase tracking-[0.08em] text-[var(--ink-subtle)] tabular-nums sm:inline">
            {data?.total ?? 0} jobs
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-3 p-3.5">
          <div className="relative min-w-[220px] flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--ink-faint)]" />
            <input
              type="text"
              value={q}
              onChange={(e) => {
                setQ(e.target.value);
                setPage(1);
              }}
              placeholder="Search job title, company, description..."
              className="input-ui pl-9"
            />
          </div>

          <select
            value={status}
            aria-label="Filter by status"
            onChange={(e) => {
              setStatus(e.target.value);
              setPage(1);
            }}
            className="select-ui w-auto min-w-[148px] capitalize"
          >
            {ALL_STATUSES.map((s) => (
              <option key={s || "all"} value={s}>
                {s ? s.replace(/_/g, " ") : "All statuses"}
              </option>
            ))}
          </select>

          <select
            value={source}
            aria-label="Filter by source"
            onChange={(e) => {
              setSource(e.target.value);
              setPage(1);
            }}
            className="select-ui w-auto min-w-[132px]"
          >
            <option value="">All Sources</option>
            <option value="bot">Bot</option>
            <option value="manual">Manual</option>
          </select>

          {botRunId && (
            <button
              type="button"
              onClick={() => setBotRunId("")}
              className="font-mono-ui inline-flex h-9 items-center gap-1.5 rounded-[4px] border border-[var(--violet)]/35 bg-[var(--violet-soft)] px-2.5 text-[11px] font-medium uppercase tracking-[0.06em] text-[var(--violet)]"
            >
              Run #{botRunId}
              <X className="h-3 w-3" />
            </button>
          )}
        </div>
      </div>

      {/* Applications Ledger Table */}
      <div className="panel overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[780px] text-left text-[13.5px]">
            <thead className="border-b border-[var(--line-strong)] bg-[var(--surface-2)]">
              <tr>
                <th className="px-4 py-3 font-normal"><SectionLabel>Role &amp; Company</SectionLabel></th>
                <th className="px-4 py-3 font-normal"><SectionLabel>Status</SectionLabel></th>
                <th className="px-4 py-3 font-normal"><SectionLabel>Skip / Reason</SectionLabel></th>
                <th className="px-4 py-3 font-normal"><SectionLabel>Source</SectionLabel></th>
                <th className="px-4 py-3 font-normal"><SectionLabel>Date</SectionLabel></th>
                <th className="px-4 py-3 text-right font-normal"><SectionLabel>Link</SectionLabel></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--line)]">
              {isLoading ? (
                <tr>
                  <td colSpan={6} className="px-4 py-12 text-center text-[13px] text-[var(--ink-subtle)]">
                    Loading applications...
                  </td>
                </tr>
              ) : (data?.items.length ?? 0) === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-6">
                    <EmptyState message="No matching applications found." />
                  </td>
                </tr>
              ) : (
                data?.items.map((item) => (
                  <tr
                    key={item.id}
                    onClick={() => setSelectedId(item.id)}
                    className="group cursor-pointer transition-colors hover:bg-[var(--surface-2)]/70"
                  >
                    <td className="max-w-sm px-4 py-3.5">
                      <div className="flex items-center gap-3">
                        <span
                          aria-hidden="true"
                          className="h-8 w-[3px] shrink-0 rounded-full"
                          style={{
                            backgroundColor:
                              item.source === "bot" ? "var(--linkedin)" : "var(--violet)",
                          }}
                        />
                        <div className="min-w-0">
                          <div className="truncate font-medium text-[var(--ink-strong)] group-hover:text-[var(--coral)]">
                            {item.job_title}
                          </div>
                          <div className="mt-0.5 truncate text-[12px] text-[var(--ink-muted)]">
                            {item.company_name_raw || "—"}
                          </div>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3.5">
                      <StatusBadge status={item.status} />
                    </td>
                    <td className="max-w-[200px] truncate px-4 py-3.5 font-mono-ui text-[11px] capitalize text-[var(--ink-subtle)]">
                      {item.skip_reason ? item.skip_reason.replace(/_/g, " ") : "—"}
                    </td>
                    <td className="px-4 py-3.5">
                      <span className="font-mono-ui rounded-[2px] border border-[var(--line-strong)] bg-[var(--surface-2)] px-2 py-0.5 text-[10px] uppercase tracking-[0.08em] text-[var(--ink-muted)]">
                        {item.source}
                      </span>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3.5 font-mono-ui text-[11.5px] text-[var(--ink-subtle)] tabular-nums">
                      {(item.applied_at || item.discovered_at).slice(0, 10)}
                    </td>
                    <td
                      className="px-4 py-3.5 text-right"
                      onClick={(e) => e.stopPropagation()}
                    >
                      {item.job_url ? (
                        <a
                          href={item.job_url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex h-8 w-8 items-center justify-center rounded-[4px] border border-[var(--line-strong)] text-[var(--ink-muted)] transition-colors hover:border-[var(--line-hover)] hover:text-[var(--ink-strong)]"
                          aria-label="Open job posting"
                        >
                          <ExternalLink className="h-3.5 w-3.5" />
                        </a>
                      ) : (
                        <span className="text-[var(--ink-faint)]">—</span>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--line-strong)] bg-[var(--surface-2)]/50 px-4 py-3">
          <span className="font-mono-ui text-[11px] uppercase tracking-[0.06em] text-[var(--ink-subtle)] tabular-nums">
            Total: <strong className="text-[var(--ink-strong)]">{data?.total ?? 0}</strong>
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => setPage((p) => p - 1)}
              className="btn-ghost btn-sm"
            >
              <ChevronLeft className="h-3.5 w-3.5" />
              Prev
            </button>
            <span className="font-mono-ui px-2 text-[11px] text-[var(--ink-muted)] tabular-nums">
              Page {page} / {totalPages}
            </span>
            <button
              type="button"
              disabled={page >= totalPages}
              onClick={() => setPage((p) => p + 1)}
              className="btn-ghost btn-sm"
            >
              Next
              <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </div>

      {/* Slide-over Detail Drawer */}
      {selectedId !== null && detail && (
        <div
          className="fixed inset-0 z-50 flex justify-end bg-black/60 backdrop-blur-[2px]"
          onClick={() => setSelectedId(null)}
        >
          <div
            className="flex h-full w-full max-w-2xl flex-col border-l border-[var(--line-strong)] bg-[var(--surface)] shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between gap-4 border-b border-[var(--line-strong)] px-6 py-5">
              <div className="min-w-0 space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge status={detail.status} />
                  <span className="font-mono-ui text-[10.5px] uppercase tracking-[0.08em] text-[var(--ink-subtle)]">
                    {detail.source}
                  </span>
                </div>
                <h2 className="font-serif-display pt-1 text-[28px] leading-tight text-[var(--ink-strong)]">
                  {detail.job_title}
                </h2>
                <p className="text-[13px] text-[var(--ink-muted)]">
                  {detail.company_name_raw} · {detail.location || "Location N/A"}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setSelectedId(null)}
                className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-[4px] border border-[var(--line-strong)] text-[var(--ink-muted)] transition-colors hover:border-[var(--line-hover)] hover:text-[var(--ink-strong)]"
                aria-label="Close detail drawer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="flex-1 space-y-6 overflow-y-auto px-6 py-5 text-[13.5px]">
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-[4px] border border-[var(--line)] bg-[var(--surface-2)] p-3">
                <div className="flex items-center gap-2.5">
                  <SectionLabel>Status</SectionLabel>
                  <select
                    value={detail.status}
                    onChange={(e) =>
                      updateMut.mutate({ id: detail.id, payload: { status: e.target.value } })
                    }
                    className="select-ui h-8 w-auto min-w-[140px] capitalize"
                  >
                    {EDITABLE_STATUSES.map((s) => (
                      <option key={s} value={s}>
                        {s.replace(/_/g, " ")}
                      </option>
                    ))}
                  </select>
                </div>
                {detail.job_url && (
                  <a
                    href={detail.job_url}
                    target="_blank"
                    rel="noreferrer"
                    className="btn-ghost btn-sm"
                  >
                    Open on LinkedIn
                    <ExternalLink className="h-3 w-3" />
                  </a>
                )}
              </div>

              {detail.llm_reason && (
                <div
                  className="rounded-[4px] border border-[var(--line-strong)] border-l-[3px] bg-[var(--surface-2)] p-3.5 text-[12.5px]"
                  style={{
                    borderLeftColor: detail.llm_is_suitable ? "var(--ok)" : "var(--bad)",
                  }}
                >
                  <div className="font-mono-ui text-[10.5px] font-semibold uppercase tracking-[0.08em] text-[var(--ink-strong)]">
                    LLM Evaluation ({detail.llm_is_suitable ? "Suitable" : "Rejected"})
                  </div>
                  <p className="mt-1.5 leading-relaxed text-[var(--ink-muted)]">
                    {detail.llm_reason}
                  </p>
                </div>
              )}

              <div className="space-y-1.5">
                <SectionLabel>Notes</SectionLabel>
                <textarea
                  rows={3}
                  defaultValue={detail.notes ?? ""}
                  onBlur={(e) => {
                    if (e.target.value !== (detail.notes ?? "")) {
                      updateMut.mutate({
                        id: detail.id,
                        payload: { notes: e.target.value },
                      });
                    }
                  }}
                  placeholder="Add interview notes or follow-up reminders..."
                  className="textarea-ui text-[13px]"
                />
              </div>

              {detail.answers.length > 0 && (
                <div className="space-y-2">
                  <SectionLabel>Submitted Answers ({detail.answers.length})</SectionLabel>
                  <div className="divide-y divide-[var(--line)] rounded-[4px] border border-[var(--line-strong)] bg-[var(--surface-2)]/40">
                    {detail.answers.map((ans) => (
                      <div key={ans.id} className="space-y-1 px-3.5 py-2.5 text-[12.5px]">
                        <div className="font-medium text-[var(--ink-strong)]">
                          {ans.question_text}
                        </div>
                        <div className="font-mono-ui text-[12px] text-[var(--coral)]">
                          {ans.answer_text ||
                            (ans.selected_options_json?.join(", ") ?? "—")}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div className="space-y-1.5">
                <SectionLabel>Job Description</SectionLabel>
                <div className="max-h-72 overflow-y-auto whitespace-pre-wrap rounded-[4px] border border-[var(--line-strong)] bg-[var(--surface-2)] p-4 text-[12.5px] leading-relaxed text-[var(--ink-muted)]">
                  {detail.job_description || "No description captured."}
                </div>
              </div>
            </div>

            <div className="flex items-center justify-between border-t border-[var(--line-strong)] bg-[var(--surface-2)]/50 px-6 py-3.5">
              <span className="font-mono-ui text-[11px] uppercase tracking-[0.06em] text-[var(--ink-subtle)] tabular-nums">
                History events: {detail.status_history.length}
              </span>
              <button
                type="button"
                onClick={() => deleteMut.mutate(detail.id)}
                className="btn-danger btn-sm"
              >
                <Trash2 className="h-3.5 w-3.5" />
                Delete
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Manual Add Modal */}
      {showAddModal && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 p-4 backdrop-blur-[2px]"
          onClick={() => setShowAddModal(false)}
        >
          <div
            className="panel-featured w-full max-w-lg overflow-hidden"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b border-[var(--line)] px-5 py-4">
              <div>
                <SectionLabel>Manual Entry</SectionLabel>
                <h2 className="font-serif-display mt-0.5 text-[24px] leading-tight text-[var(--ink-strong)]">
                  Add Application
                </h2>
              </div>
              <button
                type="button"
                onClick={() => setShowAddModal(false)}
                className="inline-flex h-8 w-8 items-center justify-center rounded-[4px] border border-[var(--line-strong)] text-[var(--ink-muted)] hover:text-[var(--ink-strong)]"
                aria-label="Close modal"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form
              className="space-y-3.5 p-5 text-[13px]"
              onSubmit={(e) => {
                e.preventDefault();
                createMut.mutate();
              }}
            >
              <div className="space-y-1">
                <label className="font-mono-ui block text-[10.5px] uppercase tracking-[0.08em] text-[var(--ink-subtle)]">
                  Job Title *
                </label>
                <input
                  required
                  placeholder="Senior Backend Engineer"
                  value={newForm.job_title}
                  onChange={(e) => setNewForm({ ...newForm, job_title: e.target.value })}
                  className="input-ui"
                />
              </div>
              <div className="space-y-1">
                <label className="font-mono-ui block text-[10.5px] uppercase tracking-[0.08em] text-[var(--ink-subtle)]">
                  Company Name *
                </label>
                <input
                  required
                  placeholder="Acme Corp"
                  value={newForm.company_name}
                  onChange={(e) => setNewForm({ ...newForm, company_name: e.target.value })}
                  className="input-ui"
                />
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div className="space-y-1">
                  <label className="font-mono-ui block text-[10.5px] uppercase tracking-[0.08em] text-[var(--ink-subtle)]">
                    Location
                  </label>
                  <input
                    placeholder="Remote / Bengaluru"
                    value={newForm.location}
                    onChange={(e) => setNewForm({ ...newForm, location: e.target.value })}
                    className="input-ui"
                  />
                </div>
                <div className="space-y-1">
                  <label className="font-mono-ui block text-[10.5px] uppercase tracking-[0.08em] text-[var(--ink-subtle)]">
                    Status
                  </label>
                  <select
                    value={newForm.status}
                    onChange={(e) => setNewForm({ ...newForm, status: e.target.value })}
                    className="select-ui capitalize"
                  >
                    {EDITABLE_STATUSES.map((s) => (
                      <option key={s} value={s}>
                        {s.replace(/_/g, " ")}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              <div className="space-y-1">
                <label className="font-mono-ui block text-[10.5px] uppercase tracking-[0.08em] text-[var(--ink-subtle)]">
                  Job URL
                </label>
                <input
                  placeholder="https://www.linkedin.com/jobs/view/..."
                  value={newForm.job_url}
                  onChange={(e) => setNewForm({ ...newForm, job_url: e.target.value })}
                  className="input-ui"
                />
              </div>
              <div className="space-y-1">
                <label className="font-mono-ui block text-[10.5px] uppercase tracking-[0.08em] text-[var(--ink-subtle)]">
                  Job Description
                </label>
                <textarea
                  rows={3}
                  placeholder="Optional JD snippet..."
                  value={newForm.job_description}
                  onChange={(e) => setNewForm({ ...newForm, job_description: e.target.value })}
                  className="textarea-ui"
                />
              </div>
              <div className="flex justify-end gap-2 border-t border-[var(--line)] pt-4">
                <button
                  type="button"
                  onClick={() => setShowAddModal(false)}
                  className="btn-ghost btn-sm"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={createMut.isPending}
                  className="btn-solid btn-sm"
                >
                  {createMut.isPending ? "Saving..." : "Save Application"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
