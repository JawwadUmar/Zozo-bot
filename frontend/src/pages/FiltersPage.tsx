import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, FlaskConical, Plus, Trash2, XCircle } from "lucide-react";
import { apiFetch, buildQuery } from "@/api/client";
import type { FilterRule } from "@/types/api";
import { EmptyState, PageHeader, SectionLabel } from "@/components/ui";

const RULE_TABS = [
  { key: "excluded_company", label: "Excluded Companies" },
  { key: "excluded_title_keyword", label: "Excluded Titles" },
  { key: "excluded_description_keyword", label: "Excluded Descriptions" },
  { key: "required_keyword", label: "Required Keywords" },
  { key: "preferred_keyword", label: "Preferred Keywords" },
];

export function FiltersPage() {
  const queryClient = useQueryClient();
  const [activeType, setActiveType] = useState("excluded_company");
  const [pattern, setPattern] = useState("");
  const [matchMode, setMatchMode] = useState("contains");
  const [bulkText, setBulkText] = useState("");
  const [showBulk, setShowBulk] = useState(false);

  const [testInput, setTestInput] = useState({
    title: "Senior Backend Python Engineer",
    company_name: "Acme Corp",
    description: "Build scalable Python & FastAPI services.",
  });

  const { data: rules = [] } = useQuery({
    queryKey: ["filters", activeType],
    queryFn: () => apiFetch<FilterRule[]>(`/filters${buildQuery({ rule_type: activeType })}`),
  });

  const addMut = useMutation({
    mutationFn: () =>
      apiFetch<FilterRule>("/filters", {
        method: "POST",
        body: JSON.stringify({
          rule_type: activeType,
          pattern,
          match_mode: matchMode,
        }),
      }),
    onSuccess: () => {
      setPattern("");
      queryClient.invalidateQueries({ queryKey: ["filters"] });
    },
  });

  const bulkMut = useMutation({
    mutationFn: () =>
      apiFetch("/filters/bulk", {
        method: "POST",
        body: JSON.stringify({
          rule_type: activeType,
          patterns: bulkText.split(/\r?\n/).map((s) => s.trim()).filter(Boolean),
          match_mode: matchMode,
        }),
      }),
    onSuccess: () => {
      setBulkText("");
      setShowBulk(false);
      queryClient.invalidateQueries({ queryKey: ["filters"] });
    },
  });

  const toggleMut = useMutation({
    mutationFn: (r: FilterRule) =>
      apiFetch(`/filters/${r.id}`, {
        method: "PATCH",
        body: JSON.stringify({ is_active: !r.is_active }),
      }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["filters"] }),
  });

  const deleteMut = useMutation({
    mutationFn: (id: number) => apiFetch(`/filters/${id}`, { method: "DELETE" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["filters"] }),
  });

  const testMut = useMutation({
    mutationFn: () =>
      apiFetch<{
        allowed: boolean;
        skip_reason: string | null;
        matched_pattern: string | null;
        preferred_matches: string[];
      }>("/filters/test", {
        method: "POST",
        body: JSON.stringify(testInput),
      }),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        tag="Rules"
        title="Filters & Keywords"
        description="Control excluded companies, excluded job titles, required keywords, and preferred matches."
      />

      <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-12">
        <div className="panel overflow-hidden lg:col-span-8">
          <div className="flex overflow-x-auto border-b border-[var(--line-strong)] bg-[var(--surface-2)]/40 px-3">
            {RULE_TABS.map((t) => {
              const active = activeType === t.key;
              return (
                <button
                  key={t.key}
                  type="button"
                  onClick={() => setActiveType(t.key)}
                  className={`relative shrink-0 whitespace-nowrap px-3 py-3 text-[12.5px] transition-colors ${
                    active
                      ? "font-medium text-[var(--ink-strong)]"
                      : "text-[var(--ink-subtle)] hover:text-[var(--ink-strong)]"
                  }`}
                >
                  {t.label}
                  {active && (
                    <span
                      aria-hidden="true"
                      className="absolute bottom-0 left-2.5 right-2.5 h-[2px] bg-[var(--coral)]"
                    />
                  )}
                </button>
              );
            })}
          </div>

          <div className="space-y-4 p-5">
            <form
              className="flex flex-wrap items-center gap-2"
              onSubmit={(e) => {
                e.preventDefault();
                if (pattern.trim()) addMut.mutate();
              }}
            >
              <input
                value={pattern}
                onChange={(e) => setPattern(e.target.value)}
                placeholder="Add pattern or keyword..."
                className="input-ui min-w-[200px] flex-1"
              />
              <select
                value={matchMode}
                aria-label="Match mode"
                onChange={(e) => setMatchMode(e.target.value)}
                className="select-ui w-auto min-w-[116px]"
              >
                <option value="contains">Contains</option>
                <option value="exact">Exact</option>
                <option value="regex">Regex</option>
              </select>
              <button
                type="submit"
                disabled={addMut.isPending}
                className="btn-solid"
              >
                <Plus className="h-3.5 w-3.5" /> Add
              </button>
              <button
                type="button"
                onClick={() => setShowBulk((v) => !v)}
                className="btn-ghost"
              >
                Bulk Paste
              </button>
            </form>

            {addMut.isError && (
              <p className="text-[12px] text-[var(--bad)]">{addMut.error.message}</p>
            )}

            {showBulk && (
              <div className="space-y-2.5 rounded-[4px] border border-[var(--line-strong)] bg-[var(--surface-2)] p-3.5">
                <SectionLabel>Bulk Import (one pattern per line)</SectionLabel>
                <textarea
                  rows={4}
                  value={bulkText}
                  onChange={(e) => setBulkText(e.target.value)}
                  placeholder="One pattern per line..."
                  className="textarea-ui font-mono-ui text-[12px]"
                />
                <div className="flex justify-end gap-2">
                  <button
                    type="button"
                    onClick={() => setShowBulk(false)}
                    className="btn-ghost btn-sm"
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    onClick={() => bulkMut.mutate()}
                    className="btn-solid btn-sm"
                  >
                    Import Lines
                  </button>
                </div>
              </div>
            )}

            <div className="divide-y divide-[var(--line)] border-t border-[var(--line)]">
              {rules.length === 0 ? (
                <EmptyState message="No rules configured in this category." />
              ) : (
                rules.map((r) => (
                  <div
                    key={r.id}
                    className="flex items-center justify-between gap-3 py-2.5 text-[13.5px]"
                  >
                    <div className="flex min-w-0 items-center gap-3">
                      <input
                        type="checkbox"
                        checked={r.is_active}
                        onChange={() => toggleMut.mutate(r)}
                        className="h-4 w-4 shrink-0 rounded accent-[var(--coral)]"
                      />
                      <span
                        className={`truncate ${
                          r.is_active
                            ? "text-[var(--ink-strong)]"
                            : "text-[var(--ink-faint)] line-through"
                        }`}
                      >
                        {r.pattern}
                      </span>
                      <span className="font-mono-ui shrink-0 rounded-[2px] border border-[var(--line-strong)] bg-[var(--surface-2)] px-1.5 py-[1px] text-[9.5px] uppercase tracking-[0.08em] text-[var(--ink-subtle)]">
                        {r.match_mode}
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={() => deleteMut.mutate(r.id)}
                      className="shrink-0 rounded-[4px] p-1.5 text-[var(--ink-faint)] transition-colors hover:bg-[var(--bad-bg)] hover:text-[var(--bad)]"
                      aria-label={`Delete rule ${r.pattern}`}
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>

        {/* Sticky Live Filter Tester */}
        <div className="panel-featured p-5 lg:sticky lg:top-20 lg:col-span-4">
          <div className="mb-4 flex items-center gap-2 border-b border-[var(--line)] pb-3">
            <FlaskConical className="h-4 w-4 text-[var(--coral)]" />
            <div>
              <h2 className="text-[14px] font-medium text-[var(--ink-strong)]">
                Live Filter Tester
              </h2>
              <p className="font-mono-ui text-[10px] uppercase tracking-[0.08em] text-[var(--ink-subtle)]">
                Dry-check sample postings
              </p>
            </div>
          </div>

          <div className="space-y-3">
            <div className="space-y-1">
              <label className="font-mono-ui block text-[10px] uppercase tracking-[0.08em] text-[var(--ink-subtle)]">
                Sample Job Title
              </label>
              <input
                placeholder="Sample Job Title"
                value={testInput.title}
                onChange={(e) => setTestInput({ ...testInput, title: e.target.value })}
                className="input-ui"
              />
            </div>
            <div className="space-y-1">
              <label className="font-mono-ui block text-[10px] uppercase tracking-[0.08em] text-[var(--ink-subtle)]">
                Sample Company Name
              </label>
              <input
                placeholder="Sample Company Name"
                value={testInput.company_name}
                onChange={(e) => setTestInput({ ...testInput, company_name: e.target.value })}
                className="input-ui"
              />
            </div>
            <div className="space-y-1">
              <label className="font-mono-ui block text-[10px] uppercase tracking-[0.08em] text-[var(--ink-subtle)]">
                Sample Job Description
              </label>
              <textarea
                rows={4}
                placeholder="Sample Job Description"
                value={testInput.description}
                onChange={(e) => setTestInput({ ...testInput, description: e.target.value })}
                className="textarea-ui text-[12.5px]"
              />
            </div>
            <button
              type="button"
              onClick={() => testMut.mutate()}
              className="btn-solid w-full"
            >
              Test Against Active Rules
            </button>

            {testMut.data && (
              <div
                className="rounded-[4px] border p-3.5 text-[12.5px]"
                style={
                  testMut.data.allowed
                    ? {
                        backgroundColor: "var(--ok-bg)",
                        borderColor: "var(--ok-line)",
                        color: "var(--ok)",
                      }
                    : {
                        backgroundColor: "var(--bad-bg)",
                        borderColor: "var(--bad-line)",
                        color: "var(--bad)",
                      }
                }
              >
                <div className="font-mono-ui flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.06em]">
                  {testMut.data.allowed ? (
                    <>
                      <CheckCircle2 className="h-4 w-4 shrink-0" /> Allowed
                    </>
                  ) : (
                    <>
                      <XCircle className="h-4 w-4 shrink-0" /> Skipped ({testMut.data.skip_reason})
                    </>
                  )}
                </div>
                {testMut.data.matched_pattern && (
                  <div className="mt-1.5 text-[12px] opacity-90">
                    Matched rule: <strong className="font-mono-ui">{testMut.data.matched_pattern}</strong>
                  </div>
                )}
                {testMut.data.preferred_matches.length > 0 && (
                  <div className="mt-1 text-[12px] opacity-90">
                    Preferred matches: {testMut.data.preferred_matches.join(", ")}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
