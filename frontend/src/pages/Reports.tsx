import { Download } from "lucide-react";
import { useState } from "react";

import { ErrorState, PageHeader, inputClass } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { useAuth } from "../lib/auth";

export default function Reports() {
  const { can } = useAuth();
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [report, setReport] = useState("fraud_category");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const download = async (kind?: string) => {
    setError("");
    if (from && to && from > to) { setError("Start date must not be after end date."); return; }
    setBusy(true);
    try {
      const response = await api.get<Blob>(kind ? "/reports/summary.csv" : "/reports/incidents.csv", {
        params: { ...(kind ? { group_by: kind } : {}), ...(from ? { [kind ? "start_date" : "date_from"]: from } : {}), ...(to ? { [kind ? "end_date" : "date_to"]: to } : {}) },
        responseType: "blob",
      });
      const url = URL.createObjectURL(response.data);
      const link = document.createElement("a");
      link.href = url;
      link.download = kind ? `efm-${kind}-report.csv` : "efm-incident-register.csv";
      link.click();
      URL.revokeObjectURL(url);
    } catch (e) { setError(errorMessage(e)); } finally { setBusy(false); }
  };
  return <div>
    <PageHeader title="Reports & Analytics" description="Export the authorized incident register using the selected detection date range." />
    {error && <div className="mb-4"><ErrorState message={error} onRetry={() => setError("")} /></div>}
    <section className="max-w-3xl rounded-lg border border-line bg-white p-5">
      <h2 className="text-base font-semibold text-ink-strong">Incident register export</h2>
      <p className="mt-1 text-sm text-ink-muted">Excel-compatible CSV. Restricted customer and evidence fields are excluded. Export activity is audited.</p>
      <div className="mt-4 grid gap-4 sm:grid-cols-2">
        <label className="text-sm font-medium text-ink-muted">Detection date from<input type="date" className={`${inputClass} mt-1`} value={from} onChange={(e) => setFrom(e.target.value)} /></label>
        <label className="text-sm font-medium text-ink-muted">Detection date to<input type="date" className={`${inputClass} mt-1`} value={to} onChange={(e) => setTo(e.target.value)} /></label>
      </div>
      {can("export.records") ? <div className="mt-5 flex flex-wrap items-end gap-3"><button type="button" disabled={busy} onClick={() => void download()} className="inline-flex items-center gap-2 rounded-md border border-line px-4 py-2 text-sm font-medium text-ink disabled:opacity-50"><Download size={16} />Incident register CSV</button><label className="text-sm font-medium text-ink-muted">Grouped report<select className={`${inputClass} mt-1`} value={report} onChange={(e) => setReport(e.target.value)}><option value="fraud_category">Fraud category</option><option value="fraud_type">Fraud type</option><option value="severity">Severity</option><option value="status">Status</option><option value="financial">Financial loss and recovery by currency</option><option value="monthly_trend">Monthly incident trend</option><option value="monthly_financial">Monthly financial loss by currency</option></select></label><button type="button" disabled={busy} onClick={() => void download(report)} className="inline-flex items-center gap-2 rounded-md bg-brand px-4 py-2 text-sm font-semibold text-ink-strong disabled:opacity-50"><Download size={16} />{busy ? "Preparing export" : "Download report CSV"}</button></div> : <p className="mt-5 text-sm text-ink-muted">Your role has report viewing access but does not include incident export permission.</p>}
    </section>
  </div>;
}
