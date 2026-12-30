import type { ReactNode } from "react";

export function BrandMark({ className = "h-5 w-5" }: { className?: string }) {
  return (
    <svg viewBox="0 0 64 64" className={className} aria-hidden="true">
      <path
        d="M12 18 H38 L13 46 H37"
        fill="none"
        stroke="currentColor"
        strokeWidth="7.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M36 41 L43 48 L56 29"
        fill="none"
        stroke="var(--coral)"
        strokeWidth="7.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function TerminalDots() {
  return (
    <span className="inline-flex shrink-0 items-center gap-1.5" aria-hidden="true">
      <i className="h-2.5 w-2.5 rounded-full bg-[#ff5f57]" />
      <i className="h-2.5 w-2.5 rounded-full bg-[#febc2e]" />
      <i className="h-2.5 w-2.5 rounded-full bg-[#28c840]" />
    </span>
  );
}

interface PageHeaderProps {
  tag?: string;
  title: string;
  description: string;
  actions?: ReactNode;
}

export function PageHeader({ tag, title, description, actions }: PageHeaderProps) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[var(--line-strong)] pb-5">
      <div className="min-w-0 space-y-1.5">
        {tag && (
          <div className="flex items-center gap-2">
            <span className="tag-mono">{tag}</span>
          </div>
        )}
        <h1 className="font-serif-display text-[32px] leading-[1.06] text-[var(--ink-strong)] sm:text-[38px]">
          {title}
        </h1>
        <p className="max-w-2xl text-[13.5px] leading-relaxed text-[var(--ink-muted)]">
          {description}
        </p>
      </div>
      {actions && (
        <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>
      )}
    </div>
  );
}

export function SectionLabel({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <span
      className={`font-mono-ui text-[10.5px] font-medium uppercase tracking-[0.14em] text-[var(--ink-subtle)] ${className}`}
    >
      {children}
    </span>
  );
}

export function EmptyState({
  icon,
  message,
  hint,
}: {
  icon?: ReactNode;
  message: string;
  hint?: string;
}) {
  return (
    <div className="flex flex-col items-center justify-center px-4 py-10 text-center">
      {icon && <div className="mb-2.5 text-[var(--ink-faint)]">{icon}</div>}
      <p className="text-[13px] font-medium text-[var(--ink-muted)]">{message}</p>
      {hint && (
        <p className="mt-1 max-w-sm text-[12px] text-[var(--ink-subtle)]">{hint}</p>
      )}
    </div>
  );
}
