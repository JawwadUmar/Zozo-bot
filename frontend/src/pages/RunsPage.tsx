import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { apiFetch } from "@/api/client";
import type { BotRun } from "@/types/api";
import { StatusBadge } from "@/components/StatusBadge";
import { EmptyState, PageHeader, SectionLabel } from "@/components/ui";

export function RunsPage() {
  const { data: runs = [], isLoading } = useQuery({
    queryKey: ["runs", "list"],
    queryFn: () => apiFetch<BotRun[]>("/runs?limit=50"),
    refetchInterval: 10000,
  });

  const totals = runs.reduce(
    (acc, r) => {
      acc.submitted += r.jobs_submitted;
      acc.skipped += r.jobs_skipped;
      acc.live += r.is_dry_run ? 0 : 1;
      acc.dry += r.is_dry_run ? 1 : 0;
      return acc;
    },
    { submitted: 0, skipped: 0, live: 0, dry: 0 }
  );

  return (
    <div className="space-y-6">
      <PageHeader
        tag="Audit Log"
        title="Runs History"
        description="Complete execution history of every bot run, scanned pages, and outcomes."
      />

      {/* Compact Run Telemetry Strip */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <div className="panel p-4">
          <SectionLabel>Total Runs</SectionLabel>
          <div className="font-serif-display mt-2 text-[34px] leading-none text-[var(--ink-strong)] tabular-nums">
            {runs.length}
          </div>
        </div>
        <div className="panel p-4">
          <SectionLabel>Live / Dry-Run</SectionLabel>
          <div className="font-serif-display mt-2 text-[34px] leading-none text-[var(--ink-strong)] tabular-nums">
            {totals.live}{" "}
            <span className="font-mono-ui text-[14px] text-[var(--ink-subtle)]">
              / {totals.dry}
            </span>
          </div>
        </div>
        <div className="panel p-4">
          <SectionLabel>Total Submitted</SectionLabel>
          <div className="font-serif-display mt-2 text-[34px] leading-none text-[var(--ok)] tabular-nums">
            {totals.submitted}
          </div>
        </div>
        <div className="panel p-4">
          <SectionLabel>Total Skipped</SectionLabel>
          <div className="font-serif-display mt-2 text-[34px] leading-none text-[var(--ink-muted)] tabular-nums">
            {totals.skipped}
          </div>
        </div>
      </div>

      <div className="panel overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[860px] text-left text-[13.5px]">
            <thead className="border-b border-[var(--line-strong)] bg-[var(--surface-2)]">
              <tr>
                <th className="px-4 py-3 font-normal"><SectionLabel>Run</SectionLabel></th>
                <th className="px-4 py-3 font-normal"><SectionLabel>Status</SectionLabel></th>
                <th className="px-4 py-3 font-normal"><SectionLabel>Mode</SectionLabel></th>
                <th className="px-4 py-3 font-normal"><SectionLabel>Discovered</SectionLabel></th>
                <th className="px-4 py-3 font-normal"><SectionLabel>Submitted</SectionLabel></th>
                <th className="px-4 py-3 font-normal"><SectionLabel>Skipped</SectionLabel></th>
                <th className="px-4 py-3 font-normal"><SectionLabel>Started</SectionLabel></th>
                <th className="px-4 py-3 font-normal"><SectionLabel>Exit Reason</SectionLabel></th>
                <th className="px-4 py-3 text-right font-normal"><SectionLabel>Inspect</SectionLabel></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--line)]">
              {isLoading ? (
                <tr>
                  <td colSpan={9} className="px-4 py-12 text-center text-[13px] text-[var(--ink-subtle)]">
                    Loading runs...
                  </td>
                </tr>
              ) : runs.length === 0 ? (
                <tr>
                  <td colSpan={9} className="px-4 py-6">
                    <EmptyState message="No runs executed yet." />
                  </td>
                </tr>
              ) : (
                runs.map((r) => (
                  <tr
                    key={r.id}
                    className="transition-colors hover:bg-[var(--surface-2)]/70"
                  >
                    <td className="font-mono-ui px-4 py-3.5 font-medium text-[var(--ink-strong)] tabular-nums">
                      #{r.id}
                    </td>
                    <td className="px-4 py-3.5">
                      <StatusBadge status={r.status} />
                    </td>
                    <td className="px-4 py-3.5">
                      <span
                        className="font-mono-ui rounded-[2px] border px-2 py-0.5 text-[10px] uppercase tracking-[0.08em]"
                        style={
                          r.is_dry_run
                            ? {
                                backgroundColor: "var(--warn-bg)",
                                color: "var(--warn)",
                                borderColor: "var(--warn-line)",
                              }
                            : {
                                backgroundColor: "var(--surface-2)",
                                color: "var(--ink-muted)",
                                borderColor: "var(--line-strong)",
                              }
                        }
                      >
                        {r.is_dry_run ? "Dry-Run" : "Live"}
                      </span>
                    </td>
                    <td className="font-mono-ui px-4 py-3.5 text-[12.5px] tabular-nums">
                      {r.jobs_discovered}
                    </td>
                    <td className="font-mono-ui px-4 py-3.5 text-[12.5px] font-medium text-[var(--ok)] tabular-nums">
                      {r.jobs_submitted}
                    </td>
                    <td className="font-mono-ui px-4 py-3.5 text-[12.5px] text-[var(--ink-muted)] tabular-nums">
                      {r.jobs_skipped}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3.5 font-mono-ui text-[11.5px] text-[var(--ink-subtle)] tabular-nums">
                      {r.started_at.replace("T", " ").slice(0, 19)}
                    </td>
                    <td className="max-w-[220px] truncate px-4 py-3.5 text-[12px] text-[var(--ink-muted)]">
                      {r.exit_reason || "—"}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3.5 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <Link
                          to={`/applications?bot_run_id=${r.id}`}
                          className="btn-ghost btn-sm"
                        >
                          Jobs
                        </Link>
                        <Link
                          to={`/monitor?run_id=${r.id}`}
                          className="btn-ghost btn-sm"
                        >
                          Logs
                        </Link>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
