const STATUS_STYLES: Record<string, { bg: string; fg: string; border: string; dot: string; pulse?: boolean }> = {
  submitted: { bg: "var(--ok-bg)", fg: "var(--ok)", border: "var(--ok-line)", dot: "var(--ok)" },
  completed: { bg: "var(--ok-bg)", fg: "var(--ok)", border: "var(--ok-line)", dot: "var(--ok)" },
  running: { bg: "var(--ok-bg)", fg: "var(--ok)", border: "var(--ok-line)", dot: "var(--ok)", pulse: true },
  interview: { bg: "var(--info-bg)", fg: "var(--info)", border: "var(--info-line)", dot: "var(--info)" },
  discovered: { bg: "var(--info-bg)", fg: "var(--info)", border: "var(--info-line)", dot: "var(--info)" },
  queued: { bg: "var(--info-bg)", fg: "var(--info)", border: "var(--info-line)", dot: "var(--info)", pulse: true },
  offer: { bg: "var(--violet-soft)", fg: "var(--violet)", border: "rgba(139,108,255,0.32)", dot: "var(--violet)" },
  in_progress: { bg: "var(--warn-bg)", fg: "var(--warn)", border: "var(--warn-line)", dot: "var(--warn)", pulse: true },
  manual_review: { bg: "var(--warn-bg)", fg: "var(--warn)", border: "var(--warn-line)", dot: "var(--warn)" },
  paused_hitl: { bg: "var(--warn-bg)", fg: "var(--warn)", border: "var(--warn-line)", dot: "var(--warn)", pulse: true },
  stopping: { bg: "var(--warn-bg)", fg: "var(--warn)", border: "var(--warn-line)", dot: "var(--warn)", pulse: true },
  rejected: { bg: "var(--bad-bg)", fg: "var(--bad)", border: "var(--bad-line)", dot: "var(--bad)" },
  failed: { bg: "var(--bad-bg)", fg: "var(--bad)", border: "var(--bad-line)", dot: "var(--bad)" },
  skipped: { bg: "var(--surface-2)", fg: "var(--ink-muted)", border: "var(--line-strong)", dot: "var(--ink-faint)" },
  stopped: { bg: "var(--surface-2)", fg: "var(--ink-muted)", border: "var(--line-strong)", dot: "var(--ink-faint)" },
  withdrawn: { bg: "var(--surface-2)", fg: "var(--ink-subtle)", border: "var(--line-strong)", dot: "var(--ink-faint)" },
};

const DEFAULT_STYLE = {
  bg: "var(--surface-2)",
  fg: "var(--ink-muted)",
  border: "var(--line-strong)",
  dot: "var(--ink-faint)",
};

export function StatusBadge({ status }: { status: string }) {
  const s = STATUS_STYLES[status] ?? DEFAULT_STYLE;
  return (
    <span
      style={{
        backgroundColor: s.bg,
        color: s.fg,
        borderColor: s.border,
      }}
      className="font-mono-ui inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-[3px] border px-2 py-[3px] text-[10px] font-medium uppercase leading-none tracking-[0.08em]"
    >
      <span
        style={{ backgroundColor: s.dot }}
        className={`h-1.5 w-1.5 shrink-0 rounded-full ${s.pulse ? "pulse-dot" : ""}`}
      />
      {status.replace(/_/g, " ")}
    </span>
  );
}
