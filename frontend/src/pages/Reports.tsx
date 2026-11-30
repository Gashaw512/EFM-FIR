import { Download } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { EmptyState, ErrorState, inputClass, LoadingState, PageHeader } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { useAuth } from "../lib/auth";

interface Ref { id: string; name: string }
const EMPTY_FILTERS = { from: "", to: "", categoryId: "", subtypeId: "", branchId: "", statusId: "", severity: "", channel: "", currency: "" };
const HISTORY_REPORTS = ["victim", "entity", "indicator", "cross_incident"] as const;

function reportTimestamp(value?: string) {
  const parsed = value ? new Date(value) : new Date();
  const valid = Number.isNaN(parsed.getTime()) ? new Date() : parsed;
  return { date: valid, file: valid.toISOString().replace(/:/g, "-").replace(/\.\d{3}Z$/, "Z") };
}

export default function Reports() {
  const { can } = useAuth();
  const [searchParams] = useSearchParams();
  const requestedHistory = searchParams.get("history");
  const [filters, setFilters] = useState(EMPTY_FILTERS);
  const [coordinationPeriod, setCoordinationPeriod] = useState({ from: "", to: "" });
  const [report, setReport] = useState("fraud_category");
  const [historyReport, setHistoryReport] = useState(() => HISTORY_REPORTS.includes(requestedHistory as (typeof HISTORY_REPORTS)[number]) ? requestedHistory! : "victim");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [busy, setBusy] = useState(false);
  const categories = useQuery({ queryKey: ["report-categories"], queryFn: async () => (await api.get<Ref[]>("/reference/fraud-types")).data });
  const subtypes = useQuery({ queryKey: ["report-subtypes", filters.categoryId], enabled: !!filters.categoryId,
    queryFn: async () => (await api.get<Ref[]>("/reference/fraud-subtypes", { params: { fraud_type_id: filters.categoryId } })).data });
  const branches = useQuery({ queryKey: ["report-branches"], queryFn: async () => (await api.get<Ref[]>("/reference/branches")).data });
  const statuses = useQuery({ queryKey: ["report-statuses"], queryFn: async () => (await api.get<Ref[]>("/reference/statuses")).data });
  const channels = useQuery({ queryKey: ["report-channels"], queryFn: async () => (await api.get<string[]>("/reference/channels")).data });
  const currencies = useQuery({ queryKey: ["report-currencies"], queryFn: async () => (await api.get<{ financial_totals_by_currency: { currency: string }[] }>("/dashboard/summary")).data.financial_totals_by_currency.map((item) => item.currency) });

  const update = (key: keyof typeof EMPTY_FILTERS) => (event: { target: { value: string } }) =>
    setFilters((current) => ({ ...current, [key]: event.target.value }));
  const reset = () => setFilters(EMPTY_FILTERS);
  const download = async (kind?: string) => {
    setError(""); setSuccess("");
    if (filters.from && filters.to && filters.from > filters.to) { setError("Start date must not be after end date."); return; }
    setBusy(true);
    const summary = Boolean(kind);
    const params: Record<string, string> = {};
    if (kind) params.group_by = kind;
    if (filters.from) params[summary ? "start_date" : "date_from"] = filters.from;
    if (filters.to) params[summary ? "end_date" : "date_to"] = filters.to;
    if (filters.categoryId) params[summary ? "fraud_type_id" : "category_id"] = filters.categoryId;
    if (filters.subtypeId) params[summary ? "subtype_id" : "type_id"] = filters.subtypeId;
    if (filters.statusId) params.status_id = filters.statusId;
    if (filters.channel) params.channel = filters.channel;
    if (filters.severity) params.severity = filters.severity;
    if (filters.currency) params.currency = filters.currency;
    if (filters.branchId === "__unassigned") params.branch_unassigned = "true";
    else if (filters.branchId) params.branch_id = filters.branchId;
    try {
      const response = await api.get<Blob>(summary ? "/reports/summary.csv" : "/reports/incidents.csv", { params, responseType: "blob" });
      const generated = reportTimestamp(response.headers["x-report-generated-at"] as string | undefined);
      const url = URL.createObjectURL(response.data);
      const link = document.createElement("a");
      link.href = url;
      link.download = `${kind ? `efm-${kind}-report` : "efm-incident-register"}_${generated.file}.csv`;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      setSuccess(`${kind ? "Report" : "Incident register"} generated ${generated.date.toLocaleString(undefined, { timeZone: "UTC" })} UTC and prepared for download. The activity is recorded in the audit trail.`);
    } catch (e) { setError(errorMessage(e)); } finally { setBusy(false); }
  };

  const downloadHistory = async () => {
    setError(""); setSuccess("");
    if (filters.from && filters.to && filters.from > filters.to) { setError("Start date must not be after end date."); return; }
    setBusy(true);
    const params: Record<string, string> = { report: historyReport };
    if (filters.from) params.date_from = filters.from;
    if (filters.to) params.date_to = filters.to;
    if (filters.categoryId) params.category_id = filters.categoryId;
    if (filters.subtypeId) params.subtype_id = filters.subtypeId;
    if (filters.statusId) params.status_id = filters.statusId;
    if (filters.channel) params.channel = filters.channel;
    if (filters.severity) params.severity = filters.severity;
    if (filters.currency) params.currency = filters.currency;
    if (filters.branchId === "__unassigned") params.branch_unassigned = "true";
    else if (filters.branchId) params.branch_id = filters.branchId;
    try {
      const response = await api.get<Blob>("/reports/history.csv", { params, responseType: "blob" });
      const generated = reportTimestamp(response.headers["x-report-generated-at"] as string | undefined);
      const url = URL.createObjectURL(response.data);
      const link = document.createElement("a");
      link.href = url;
      link.download = `efm-${historyReport}-history_${generated.file}.csv`;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      setSuccess(`Historical relationship export generated ${generated.date.toLocaleString(undefined, { timeZone: "UTC" })} UTC. Personal fields are excluded and indicator values are masked.`);
    } catch (e) { setError(errorMessage(e)); } finally { setBusy(false); }
  };

  const downloadCoordination = async () => {
    setError(""); setSuccess("");
    if (coordinationPeriod.from && coordinationPeriod.to && coordinationPeriod.from > coordinationPeriod.to) { setError("Request start date must not be after request end date."); return; }
    setBusy(true);
    try {
      const params: Record<string, string> = {};
      if (coordinationPeriod.from) params.start_date = coordinationPeriod.from;
      if (coordinationPeriod.to) params.end_date = coordinationPeriod.to;
      const response = await api.get<Blob>("/reports/coordination.csv", { params, responseType: "blob" });
      const generated = reportTimestamp(response.headers["x-report-generated-at"] as string | undefined);
      const url = URL.createObjectURL(response.data);
      const link = document.createElement("a"); link.href = url;
      link.download = `efm-coordination-summary_${generated.file}.csv`; link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      setSuccess(`Scoped departmental request report generated ${generated.date.toLocaleString(undefined, { timeZone: "UTC" })} UTC. Request and incident counts are shown separately; export activity is audited.`);
    } catch (e) { setError(errorMessage(e)); } finally { setBusy(false); }
  };

  const refError = categories.error ?? branches.error ?? statuses.error ?? channels.error ?? currencies.error;
  if (categories.isLoading || branches.isLoading || statuses.isLoading || channels.isLoading || currencies.isLoading) return <LoadingState label="Loading report filters" />;
  if (refError) return <ErrorState message={errorMessage(refError)} onRetry={() => { void categories.refetch(); void branches.refetch(); void statuses.refetch(); void channels.refetch(); void currencies.refetch(); }} />;
  const canExport = can("export.records");
  const invalidRange = Boolean(filters.from && filters.to && filters.from > filters.to);

  return <div>
    <PageHeader title="Reports & Analytics" description="Review and export incident summaries using consistent date and reference filters."
      actions={(can("incident.view") || can("incident.oversight.view")) ? <Link className="rounded-md border border-line px-3 py-2 text-sm font-medium text-ink hover:bg-surface-alt" to="/efm-intelligence">Open synthetic intelligence demo</Link> : undefined} />
    {error && <div className="mb-4"><ErrorState message={error} /></div>}
    {success && <p role="status" className="mb-4 rounded-md border border-success/30 bg-success/5 p-3 text-sm text-success">{success}</p>}
    <section className="rounded-lg border border-line bg-white">
      <div className="border-b border-line px-5 py-4">
        <h2 className="text-base font-semibold text-ink-strong">Incident reports</h2>
        <p className="mt-1 text-sm text-ink-muted">Exports contain approved incident fields only. Different currencies are reported separately. Every export is audited.</p>
      </div>
      <div className="grid gap-4 p-5 sm:grid-cols-2 lg:grid-cols-4">
        <label className="text-sm font-medium text-ink">Detection date from<input type="date" className={`${inputClass} mt-1`} value={filters.from} onChange={update("from")} /></label>
        <label className="text-sm font-medium text-ink">Detection date to<input type="date" className={`${inputClass} mt-1`} value={filters.to} onChange={update("to")} /></label>
        <label className="text-sm font-medium text-ink">Fraud incident type<select className={`${inputClass} mt-1`} value={filters.categoryId} onChange={(e) => setFilters((f) => ({ ...f, categoryId: e.target.value, subtypeId: "" }))}><option value="">All types</option>{categories.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
        <label className="text-sm font-medium text-ink">Fraud subtype<select className={`${inputClass} mt-1`} value={filters.subtypeId} onChange={update("subtypeId")} disabled={!filters.categoryId || subtypes.isLoading}><option value="">All subtypes</option>{subtypes.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
        <label className="text-sm font-medium text-ink">Responsible branch<select className={`${inputClass} mt-1`} value={filters.branchId} onChange={update("branchId")}><option value="">All branches</option><option value="__unassigned">Not specified</option>{branches.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
        <label className="text-sm font-medium text-ink">Incident status<select className={`${inputClass} mt-1`} value={filters.statusId} onChange={update("statusId")}><option value="">All statuses</option>{statuses.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
        <label className="text-sm font-medium text-ink">Severity<select className={`${inputClass} mt-1`} value={filters.severity} onChange={update("severity")}><option value="">All levels</option>{["Low", "Medium", "High", "Critical"].map((value) => <option key={value}>{value}</option>)}</select></label>
        <label className="text-sm font-medium text-ink">Reporting channel<select className={`${inputClass} mt-1`} value={filters.channel} onChange={update("channel")}><option value="">All channels</option>{channels.data?.map((value) => <option key={value}>{value}</option>)}</select></label>
        <label className="text-sm font-medium text-ink">Currency<select className={`${inputClass} mt-1`} value={filters.currency} onChange={update("currency")}><option value="">All currencies (separate totals)</option>{currencies.data?.map((value) => <option key={value}>{value}</option>)}</select></label>
      </div>
      {invalidRange && <p role="alert" className="px-5 pb-3 text-sm text-danger">The start date must be on or before the end date.</p>}
      {subtypes.error && <div className="px-5 pb-3"><ErrorState message={errorMessage(subtypes.error)} onRetry={() => void subtypes.refetch()} /></div>}
      <div className="flex flex-wrap items-end justify-between gap-4 border-t border-line px-5 py-4">
        <div className="flex flex-wrap items-end gap-3">
          <label className="text-sm font-medium text-ink">Summary report<select className={`${inputClass} mt-1 min-w-64`} value={report} onChange={(e) => setReport(e.target.value)}><option value="fraud_category">Fraud category</option><option value="fraud_type">Fraud subtype</option><option value="branch">Responsible branch</option><option value="severity">Severity</option><option value="status">Incident status</option><option value="financial">Financial impact by currency</option><option value="monthly_trend">Monthly incident trend</option><option value="monthly_financial">Monthly financial loss by currency</option><option value="monthly_recovery">Monthly recovery by currency</option></select></label>
          <button type="button" onClick={reset} className="rounded-md border border-line px-4 py-2 text-sm font-medium text-ink">Reset filters</button>
        </div>
        {canExport ? <div className="flex flex-wrap gap-2"><button type="button" disabled={busy || invalidRange} onClick={() => void download()} className="inline-flex items-center gap-2 rounded-md border border-line px-4 py-2 text-sm font-medium text-ink disabled:opacity-50"><Download size={16} />Incident register CSV</button><button type="button" disabled={busy || invalidRange} onClick={() => void download(report)} className="inline-flex items-center gap-2 rounded-md bg-brand px-4 py-2 text-sm font-semibold text-ink-strong disabled:opacity-50"><Download size={16} />{busy ? "Preparing export" : "Download summary"}</button></div> : <p className="text-sm text-ink-muted">Your role can view reports but does not include export permission.</p>}
      </div>
    </section>
    <section className="mt-4 rounded-lg border border-line bg-white">
      <div className="border-b border-line px-5 py-4">
        <h2 className="text-base font-semibold text-ink-strong">Historical relationship reports</h2>
        <p className="mt-1 text-sm text-ink-muted">These reports show recorded links, not findings of wrongdoing. They use the filters above and omit personal identifiers.</p>
      </div>
      <div className="flex flex-wrap items-end justify-between gap-4 p-5">
        <label className="text-sm font-medium text-ink">Report type<select className={`${inputClass} mt-1 min-w-72`} value={historyReport} onChange={(event) => setHistoryReport(event.target.value)}>
          <option value="victim">Victim history</option><option value="entity">People and organization history</option>
          <option value="indicator">Identifier and indicator history</option><option value="cross_incident">Shared historical records</option>
        </select></label>
        {canExport ? <button type="button" disabled={busy || invalidRange} onClick={() => void downloadHistory()} className="inline-flex items-center gap-2 rounded-md bg-brand px-4 py-2 text-sm font-semibold text-ink-strong disabled:opacity-50"><Download size={16} />{busy ? "Preparing export" : "Download history CSV"}</button> : <p className="text-sm text-ink-muted">Your role can view reports but does not include export permission.</p>}
      </div>
    </section>
    {can("coordination.request.view") && can("report.view") && <section className="mt-4 rounded-lg border border-line bg-white">
      <div className="border-b border-line px-5 py-4"><h2 className="text-base font-semibold text-ink-strong">Departmental coordination</h2><p className="mt-1 text-sm text-ink-muted">Request workload and calendar turnaround measures use request creation dates and the current user's authorized request scope. Request counts are distinct from incident counts.</p></div>
      <div className="flex flex-wrap items-end justify-between gap-3 p-5"><div className="flex flex-wrap gap-3"><label className="text-sm font-medium text-ink">Request created from<input type="date" className={`${inputClass} mt-1`} value={coordinationPeriod.from} onChange={(event) => setCoordinationPeriod((current) => ({ ...current, from: event.target.value }))} /></label><label className="text-sm font-medium text-ink">Request created to<input type="date" className={`${inputClass} mt-1`} value={coordinationPeriod.to} onChange={(event) => setCoordinationPeriod((current) => ({ ...current, to: event.target.value }))} /></label><p className="max-w-md self-center text-sm text-ink-muted">Includes status queues, overdue requests, current department workload, reassignments and average response/closure time where recorded.</p></div>{canExport ? <button type="button" disabled={busy || Boolean(coordinationPeriod.from && coordinationPeriod.to && coordinationPeriod.from > coordinationPeriod.to)} onClick={() => void downloadCoordination()} className="inline-flex items-center gap-2 rounded-md bg-brand px-4 py-2 text-sm font-semibold text-ink-strong disabled:opacity-50"><Download size={16} />{busy ? "Preparing export" : "Download coordination CSV"}</button> : <p className="text-sm text-ink-muted">Your role can view reports but does not include export permission.</p>}</div>
    </section>}
    <div className="mt-4 rounded-md bg-surface-alt p-4 text-sm text-ink-muted">
      <p className="font-medium text-ink-strong">Report coverage</p>
      <p className="mt-1">Incident, category, subtype, branch, severity, status, financial, trend, victim history, people and organization history, indicator history, and shared-record reports are available to roles with the required report and export permissions.</p>
    </div>
    {!canExport && !can("report.view") && <EmptyState title="Reports are unavailable" description="Your account does not have report access." />}
  </div>;
}
