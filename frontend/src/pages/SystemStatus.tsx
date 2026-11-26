import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, AlertTriangle, CheckCircle2, Clock3, RefreshCw, Server, XCircle } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import axios from "axios";

import { api, errorMessage } from "../lib/api";
import { Card, EmptyState, ErrorState, LoadingState, PageHeader } from "../components/ui";

type CheckStatus = "passed" | "warning" | "failed" | "unknown";
type OverallStatus = "Healthy" | "Warning" | "Critical" | "Unknown";
type Check = {
  name: string; component: string; status: CheckStatus; actual: unknown; expected: string;
  severity: string; timestamp: string; duration_ms: number; message: string; recommended_action: string | null;
};
type LogEntry = { source: string; timestamp: string; level: "error" | "warning" | "info"; message: string };
type Report = {
  id: string; initiated_by: string; started_at: string; completed_at: string; duration_ms: number;
  overall_status: OverallStatus; passed_count: number; warning_count: number; failed_count: number;
  checks: Check[]; logs?: LogEntry[];
};
type LogPage = { run_id: string | null; generated_at: string | null; items: LogEntry[]; total: number; limit: number };
type HistoryPage = { items: Report[]; total: number; page: number; page_size: number };

const isSystemHealthReport = (value: unknown): value is Report => {
  if (!value || typeof value !== "object") return false;
  const report = value as Partial<Report>;
  return typeof report.id === "string" && typeof report.completed_at === "string"
    && typeof report.duration_ms === "number" && Array.isArray(report.checks)
    && ["Healthy", "Warning", "Critical", "Unknown"].includes(report.overall_status ?? "");
};

const statusStyles: Record<OverallStatus | CheckStatus, string> = {
  Healthy: "border-success/30 bg-success/5 text-success", passed: "text-success",
  Warning: "border-warning/30 bg-warning/5 text-warning", warning: "text-warning",
  Critical: "border-danger/30 bg-danger/5 text-danger", failed: "text-danger",
  Unknown: "border-line bg-surface-alt text-ink-muted", unknown: "text-ink-muted",
};
const statusIcon = (status: OverallStatus | CheckStatus) => status === "Healthy" || status === "passed"
  ? <CheckCircle2 size={16} aria-hidden />
  : status === "Critical" || status === "failed" ? <XCircle size={16} aria-hidden />
    : status === "Warning" || status === "warning" ? <AlertTriangle size={16} aria-hidden /> : <Activity size={16} aria-hidden />;
const formatTime = (value: string) => new Date(value).toLocaleString();
const renderActual = (value: unknown) => typeof value === "string" ? value : value == null ? "Unavailable" : JSON.stringify(value);

function StatusBadge({ status }: { status: OverallStatus | CheckStatus }) {
  return <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-semibold ${statusStyles[status]}`}>
    {statusIcon(status)}{status[0].toUpperCase() + status.slice(1)}
  </span>;
}

export default function SystemStatus() {
  const queryClient = useQueryClient();
  const [logSource, setLogSource] = useState("");
  const [logLevel, setLogLevel] = useState("");
  const [logWindow, setLogWindow] = useState("1440");
  const [retryAfter, setRetryAfter] = useState(0);
  useEffect(() => {
    if (retryAfter <= 0) return;
    const timer = window.setTimeout(() => setRetryAfter((remaining) => Math.max(0, remaining - 1)), 1000);
    return () => window.clearTimeout(timer);
  }, [retryAfter]);
  const latest = useQuery({
    queryKey: ["system-health-latest"],
    queryFn: async () => (await api.get<Report | null>("/admin/system-health")).data,
    retry: false,
  });
  const history = useQuery({
    queryKey: ["system-health-history"],
    queryFn: async () => (await api.get<HistoryPage>("/admin/system-health/history", { params: { page: 1, page_size: 10 } })).data,
    retry: false,
  });
  const run = useMutation({
    mutationFn: async () => {
      const response = await api.post<Report>("/admin/system-health/run", undefined, { timeout: 130_000 });
      if (!isSystemHealthReport(response.data)) {
        throw new Error("The server returned an incomplete health report. The previous report was kept.");
      }
      return response.data;
    },
    onError: (error) => {
      if (axios.isAxiosError(error)) {
        const seconds = Number(error.response?.headers?.["retry-after"]);
        if (error.response?.status === 429 && Number.isFinite(seconds) && seconds > 0) setRetryAfter(seconds);
      }
    },
    onSuccess: async (report) => {
      queryClient.setQueryData(["system-health-latest"], report);
    },
    // Query mutations always settle after success, HTTP errors, and timeouts. Refresh
    // persisted state without ever replacing the previous report with malformed data.
    onSettled: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["system-health-latest"] }),
        queryClient.invalidateQueries({ queryKey: ["system-health-history"] }),
        queryClient.invalidateQueries({ queryKey: ["system-health-logs"] }),
      ]);
    },
  });
  const logQuery = useQuery({
    queryKey: ["system-health-logs", latest.data?.id, logSource, logLevel, logWindow],
    queryFn: async () => (await api.get<LogPage>("/admin/system-health/logs", { params: {
      source: logSource || undefined, level: logLevel || undefined,
      since_minutes: logWindow ? Number(logWindow) : undefined, limit: 100,
    } })).data,
    enabled: Boolean(latest.data), retry: false,
  });
  const grouped = useMemo(() => (latest.data?.checks ?? []).reduce<Record<string, Check[]>>((out, check) => {
    (out[check.component] ??= []).push(check);
    return out;
  }, {}), [latest.data?.checks]);

  const refresh = () => {
    void latest.refetch();
    void history.refetch();
    if (latest.data) void logQuery.refetch();
  };

  return <div className="mx-auto max-w-6xl">
    <PageHeader title="System Status" description="Run and review read-only diagnostics for EFM-FIR services and its Linux host."
      actions={<div className="flex flex-wrap gap-2">
        <button type="button" onClick={refresh} disabled={latest.isFetching || history.isFetching || run.isPending}
          className="inline-flex items-center gap-2 rounded-md border border-line bg-white px-3 py-2 text-sm font-medium text-ink hover:bg-surface-alt disabled:opacity-60">
          <RefreshCw size={16} aria-hidden /> Refresh report
        </button>
        <button type="button" onClick={() => run.mutate()} disabled={run.isPending || retryAfter > 0}
          className="inline-flex items-center gap-2 rounded-md bg-brand-accent px-4 py-2 text-sm font-semibold text-white hover:brightness-95 disabled:cursor-wait disabled:opacity-70">
          {run.isPending ? <RefreshCw size={16} className="animate-spin" aria-hidden /> : <Activity size={16} aria-hidden />}
          {run.isPending ? "Running system check…" : retryAfter > 0 ? `Try again in ${retryAfter}s` : "Run Full System Check"}
        </button>
      </div>} />

    {run.isError && <div className="mb-4"><ErrorState message={run.error instanceof Error && !axios.isAxiosError(run.error)
      ? run.error.message : errorMessage(run.error)} /></div>}
    {latest.isError && <div className="mb-4"><ErrorState message={errorMessage(latest.error)} onRetry={() => void latest.refetch()} /></div>}
    {run.isPending && <div className="mb-4 rounded-md border border-line bg-surface-alt px-4 py-3"><LoadingState label="Checking application services, database, network, and host resources" /></div>}

    {latest.isLoading ? <LoadingState label="Loading the latest system health report" /> : latest.data ? <>
      <section className={`mb-5 rounded-lg border p-4 sm:flex sm:items-center sm:justify-between ${statusStyles[latest.data.overall_status]}`} aria-live="polite">
        <div className="flex items-start gap-3">
          <Server size={21} className="mt-0.5 shrink-0" aria-hidden />
          <div>
            <div className="flex flex-wrap items-center gap-2"><h2 className="font-semibold text-ink-strong">Overall system health</h2><StatusBadge status={latest.data.overall_status} /></div>
            <p className="mt-1 text-sm text-ink-muted">Checked {formatTime(latest.data.completed_at)} by {latest.data.initiated_by}; duration {(latest.data.duration_ms / 1000).toFixed(1)} seconds.</p>
          </div>
        </div>
        <div className="mt-3 flex flex-wrap gap-4 text-sm sm:mt-0">
          <span><strong className="text-success">{latest.data.passed_count}</strong> passed</span>
          <span><strong className="text-warning">{latest.data.warning_count}</strong> warnings</span>
          <span><strong className="text-danger">{latest.data.failed_count}</strong> failed</span>
        </div>
      </section>

      <div className="grid gap-4 lg:grid-cols-[minmax(0,1.5fr)_minmax(300px,1fr)]">
        <div className="space-y-4">
          {Object.entries(grouped).map(([component, checks]) => <Card key={component} title={component}>
            <div className="divide-y divide-line">
              {checks.map((check) => <details key={`${check.component}-${check.name}`} className="group py-3 first:pt-0 last:pb-0">
                <summary className="flex cursor-pointer list-none flex-wrap items-center justify-between gap-2 [&::-webkit-details-marker]:hidden">
                  <span className="text-sm font-medium text-ink">{check.name}</span>
                  <StatusBadge status={check.status} />
                </summary>
                <div className="mt-3 grid gap-2 rounded-md bg-surface-alt p-3 text-xs sm:grid-cols-2">
                  <div><span className="font-semibold text-ink-muted">Actual</span><p className="mt-1 break-words text-ink">{renderActual(check.actual)}</p></div>
                  <div><span className="font-semibold text-ink-muted">Expected</span><p className="mt-1 text-ink">{check.expected}</p></div>
                  <div><span className="font-semibold text-ink-muted">Checked</span><p className="mt-1 text-ink">{formatTime(check.timestamp)} · {check.duration_ms} ms</p></div>
                  <div><span className="font-semibold text-ink-muted">Result</span><p className="mt-1 text-ink">{check.message}</p></div>
                  {check.recommended_action && <div className="sm:col-span-2"><span className="font-semibold text-ink-muted">Suggested action</span><p className="mt-1 text-ink">{check.recommended_action}</p></div>}
                </div>
              </details>)}
            </div>
          </Card>)}
        </div>

        <div className="space-y-4">
          <Card title="Recent EFM-FIR logs">
            <div className="mb-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2">
              <label className="text-xs font-medium text-ink-muted">Source
                <select value={logSource} onChange={(event) => setLogSource(event.target.value)} className="mt-1 w-full rounded border border-line bg-white px-2 py-2 text-sm text-ink">
                  <option value="">All available</option><option value="backend">Backend</option><option value="nginx_error">Nginx errors</option><option value="nginx_access">Nginx access</option><option value="postgresql">PostgreSQL (EFM-FIR matches)</option>
                </select>
              </label>
              <label className="text-xs font-medium text-ink-muted">Level
                <select value={logLevel} onChange={(event) => setLogLevel(event.target.value)} className="mt-1 w-full rounded border border-line bg-white px-2 py-2 text-sm text-ink">
                  <option value="">All levels</option><option value="error">Error</option><option value="warning">Warning</option><option value="info">Information</option>
                </select>
              </label>
              <label className="text-xs font-medium text-ink-muted sm:col-span-2 lg:col-span-1 xl:col-span-2">Time range
                <select value={logWindow} onChange={(event) => setLogWindow(event.target.value)} className="mt-1 w-full rounded border border-line bg-white px-2 py-2 text-sm text-ink">
                  <option value="60">Last hour</option><option value="1440">Last 24 hours</option><option value="10080">Last 7 days</option><option value="">All captured log times</option>
                </select>
              </label>
            </div>
            {logQuery.isLoading ? <LoadingState label="Loading recent logs" /> : logQuery.isError ? <ErrorState message={errorMessage(logQuery.error)} onRetry={() => void logQuery.refetch()} /> : logQuery.data?.items.length ? <>
              <p className="mb-2 text-xs text-ink-muted">Showing {logQuery.data.items.length} of {logQuery.data.total} captured lines · {logQuery.data.generated_at ? `captured ${formatTime(logQuery.data.generated_at)}` : "not captured"}</p>
              <ul className="max-h-[32rem] divide-y divide-line overflow-auto">
                {logQuery.data.items.map((entry, index) => <li key={`${entry.source}-${entry.timestamp}-${index}`} className="py-2">
                  <div className="flex flex-wrap items-center justify-between gap-1 text-[11px] text-ink-muted"><span>{entry.source.replace(/_/g, " ")} · {entry.level}</span><time>{formatTime(entry.timestamp)}</time></div>
                  <p className="mt-1 break-all font-mono text-xs text-ink">{entry.message}</p>
                </li>)}
              </ul>
            </> : <EmptyState title="No matching logs" description="Run a system check to capture recent EFM-FIR diagnostic logs. Shared host logs are not displayed." />}
          </Card>

          <Card title="Previous checks">
            {history.isLoading ? <LoadingState label="Loading check history" /> : history.isError ? <ErrorState message={errorMessage(history.error)} onRetry={() => void history.refetch()} /> : history.data?.items.length ? <ul className="divide-y divide-line">
              {history.data.items.slice(1).map((item) => <li key={item.id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm">
                <span className="flex items-center gap-2"><StatusBadge status={item.overall_status} /><span>{formatTime(item.completed_at)}</span></span>
                <span className="text-xs text-ink-muted">{item.initiated_by} · {item.failed_count} failed</span>
              </li>)}
              {history.data.items.length <= 1 && <li className="py-2 text-sm text-ink-muted">No previous checks yet.</li>}
            </ul> : <EmptyState title="No health-check history" description="Run the first system check to create an administrator audit record." />}
          </Card>
        </div>
      </div>
    </> : <Card><EmptyState title="No health check has been run" description="Run a full check to collect live service, connectivity, Linux resource, configuration, and log results." /></Card>}
    <p className="mt-4 flex items-center gap-2 text-xs text-ink-muted"><Clock3 size={14} aria-hidden /> Diagnostic history is retained for 90 days. Checks do not change services or application configuration.</p>
  </div>;
}
