import { AlertCircle, ChevronLeft, ChevronRight, Inbox, Loader2 } from "lucide-react";
import type { ReactNode } from "react";

export function PageHeader({ title, description, actions }: { title: string; description?: string; actions?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-start justify-between gap-3">
      <div>
        <h1 className="text-xl font-semibold text-ink-strong">{title}</h1>
        {description && <p className="mt-1 text-sm text-ink-muted">{description}</p>}
      </div>
      {actions}
    </div>
  );
}

export function LoadingState({ label = "Loading" }: { label?: string }) {
  return (
    <div role="status" className="flex items-center justify-center gap-2 py-12 text-sm text-ink-muted">
      <Loader2 size={16} className="animate-spin" aria-hidden />
      {label}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex items-start gap-3 rounded-lg border border-danger/30 bg-white p-4 text-sm">
      <AlertCircle size={18} className="mt-0.5 shrink-0 text-danger" aria-hidden />
      <div>
        <p className="text-ink">{message}</p>
        {onRetry && (
          <button type="button" onClick={onRetry} className="mt-2 font-medium text-ink-strong underline">
            Try again
          </button>
        )}
      </div>
    </div>
  );
}

export function EmptyState({ title, description }: { title: string; description?: string }) {
  return (
    <div className="flex flex-col items-center justify-center py-10 text-center">
      <Inbox size={28} className="text-ink-muted" aria-hidden />
      <p className="mt-2 text-sm font-medium text-ink">{title}</p>
      {description && <p className="mt-1 max-w-sm text-xs text-ink-muted">{description}</p>}
    </div>
  );
}

export function Card({ title, children, className = "", actions }: { title?: string; children: ReactNode; className?: string; actions?: ReactNode }) {
  return (
    <section className={`rounded-lg border border-line bg-white ${className}`}>
      {(title || actions) && <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-3"><h2 className="text-sm font-semibold text-ink-strong">{title}</h2>{actions}</div>}
      <div className="p-4">{children}</div>
    </section>
  );
}

export function Pagination({ page, pageSize, total, onChange }: { page: number; pageSize: number; total: number; onChange: (p: number) => void }) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  const from = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const to = Math.min(page * pageSize, total);
  return (
    <div className="flex items-center justify-between border-t border-line px-4 py-3 text-xs text-ink-muted">
      <span>
        {from}-{to} of {total}
      </span>
      <div className="flex items-center gap-2">
        <button type="button" aria-label="Previous page" disabled={page <= 1} onClick={() => onChange(page - 1)} className="rounded border border-line p-1 disabled:opacity-40">
          <ChevronLeft size={16} />
        </button>
        <span>
          Page {page} of {pages}
        </span>
        <button type="button" aria-label="Next page" disabled={page >= pages} onClick={() => onChange(page + 1)} className="rounded border border-line p-1 disabled:opacity-40">
          <ChevronRight size={16} />
        </button>
      </div>
    </div>
  );
}

const STATUS_STYLES: Record<string, string> = {
  Closed: "bg-success/10 text-success",
  Active: "bg-success/10 text-success",
  Enabled: "bg-success/10 text-success",
  available: "bg-success/10 text-success",
  sent: "bg-success/10 text-success",
  connected: "bg-success/10 text-success",
  Connected: "bg-success/10 text-success",
  clean: "bg-success/10 text-success",
  complete: "bg-success/10 text-success",
  completed: "bg-success/10 text-success",
  Rejected: "bg-danger/10 text-danger",
  failed: "bg-danger/10 text-danger",
  rejected: "bg-danger/10 text-danger",
  overdue: "bg-danger/10 text-danger",
  "Under Investigation": "bg-info/10 text-info",
  pending: "bg-warning/10 text-warning",
  processing: "bg-warning/10 text-warning",
  unavailable: "bg-warning/10 text-warning",
  "Not connected": "bg-warning/10 text-warning",
  "Not tested": "bg-surface-alt text-ink-muted",
  "Checking": "bg-surface-alt text-ink-muted",
  "Needs attention": "bg-warning/10 text-warning",
  "Needs attention · memory requirement": "bg-warning/10 text-warning",
  "Needs attention · check connection": "bg-warning/10 text-warning",
  "Model unavailable": "bg-warning/10 text-warning",
  Disabled: "bg-surface-alt text-ink-muted",
  "not configured": "bg-surface-alt text-ink-muted",
  disabled: "bg-surface-alt text-ink-muted",
  skipped: "bg-surface-alt text-ink-muted",
  "Under Review": "bg-warning/10 text-warning",
  "Pending Approval": "bg-warning/10 text-warning",
};

export function StatusBadge({ status }: { status: string }) {
  return <span className={`inline-block rounded px-2 py-0.5 text-xs font-medium ${STATUS_STYLES[status] ?? "bg-surface-alt text-ink"}`}>{status}</span>;
}

export const inputClass =
  "w-full rounded-md border border-line bg-white px-3 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-brand focus:outline-none focus:ring-1 focus:ring-brand";
export const buttonPrimary =
  "inline-flex items-center justify-center gap-2 rounded-md bg-brand px-4 py-2 text-sm font-semibold text-ink-strong hover:bg-brand/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand focus-visible:ring-offset-2 disabled:opacity-50";
export const buttonSecondary =
  "inline-flex items-center justify-center gap-2 rounded-md border border-line bg-white px-4 py-2 text-sm font-medium text-ink hover:bg-surface-alt disabled:opacity-50";
