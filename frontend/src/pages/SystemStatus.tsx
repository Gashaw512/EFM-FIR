import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, XCircle } from "lucide-react";

import { api, type DbHealth } from "../lib/api";

function StatusRow({ label, ok, loading, detail }: { label: string; ok: boolean; loading: boolean; detail: string }) {
  return (
    <div className="flex items-center justify-between border-b border-line py-3 last:border-0">
      <span className="text-sm font-medium text-ink">{label}</span>
      <span className={`flex items-center gap-2 text-sm ${loading ? "text-ink-muted" : ok ? "text-success" : "text-danger"}`}>
        {loading ? null : ok ? <CheckCircle2 size={16} aria-hidden /> : <XCircle size={16} aria-hidden />}
        {loading ? "Checking" : detail}
      </span>
    </div>
  );
}

export default function SystemStatus() {
  const api_ = useQuery({ queryKey: ["health"], queryFn: async () => (await api.get<{ status: string }>("/health")).data });
  const db = useQuery({ queryKey: ["health-db"], queryFn: async () => (await api.get<DbHealth>("/health/db")).data });

  return (
    <div className="max-w-xl">
      <h1 className="text-xl font-semibold text-ink-strong">System Status</h1>
      <p className="mb-4 mt-1 text-sm text-ink-muted">
        Connectivity checks for the Phase 1 foundation. The dashboard is delivered in Phase 2.
      </p>
      <div className="rounded-lg border border-line bg-white px-5">
        <StatusRow label="FastAPI backend" loading={api_.isLoading} ok={api_.isSuccess} detail={api_.isSuccess ? "Reachable" : "Unreachable"} />
        <StatusRow label="PostgreSQL database" loading={db.isLoading} ok={db.isSuccess} detail={db.isSuccess ? "Connected" : "Not connected"} />
      </div>
    </div>
  );
}
