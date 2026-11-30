import { useQuery } from "@tanstack/react-query";
import { ChevronDown } from "lucide-react";
import { lazy, Suspense, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { Card, EmptyState, ErrorState, inputClass, LoadingState, PageHeader, Pagination, StatusBadge, buttonSecondary } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { dateText, monthText, moneyText } from "../lib/incidents";
import { useAuth } from "../lib/auth";

const CountChart = lazy(() => import("../components/DashboardCountChart"));

interface Summary {
  total_incidents: number;
  submitted_incidents: number;
  under_review_incidents: number;
  under_investigation_incidents: number;
  closed_incidents: number;
  confirmed_incidents: number;
  new_incidents: number;
  open_incidents: number;
  pending_approval_incidents: number;
  rejected_incidents: number;
  high_critical_incidents: number;
  awaiting_review_incidents: number;
  requiring_follow_up_incidents: number;
  total_linked_victims: number;
  affected_branches: number;
  financial_totals_by_currency: {
    currency: string | null;
    total_financial_exposure: string | null;
    financial_loss: string | null;
    amount_recovered: string | null;
    outstanding_loss: string | null;
    recovery_rate: string | null;
    incomplete_amount_records: number;
  }[];
}
interface Point {
  label: string;
  count: number;
}
interface Charts {
  monthly: Point[];
  by_fraud_type: Point[];
  by_fraud_subtype: Point[];
  by_severity: Point[];
  by_status: Point[];
  by_source: Point[];
  by_channel: Point[];
  by_branch: Point[];
  monthly_financial_loss_by_currency: { month: string; currency: string | null; financial_loss: string | null }[];
  monthly_recovery_by_currency: { month: string; currency: string | null; amount_recovered: string | null }[];
}
interface Recent {
  id: string;
  incident_ref: string;
  date_detected: string | null;
  fraud_type: string | null;
  brief_description: string | null;
  financial_loss: string | null;
  currency: string | null;
  status: string | null;
  registered_by: string;
}
interface RecentPage {
  items: Recent[];
  total: number;
  page: number;
  page_size: number;
}
interface WorkQueues { high_critical: Recent[]; awaiting_review: Recent[]; requiring_follow_up: Recent[] }
interface CoordinationSummary { generated_at: string; period_start: string | null; period_end: string | null; request_count: number; incident_count: number; open_request_count: number; overdue_request_count: number; awaiting_department_response_count: number; awaiting_efm_review_count: number; clarification_count: number; closed_request_count: number; reassigned_request_count: number; average_first_response_days: string | null; average_closure_days: string | null; by_department: { department: string; request_count: number; overdue_count: number }[] }
interface RefItem {
  id: string;
  name: string;
}
interface Filters {
  start_date: string;
  end_date: string;
  fraud_type_id: string;
  subtype_id: string;
  status_id: string;
  channel: string;
  severity: string;
  branch_id: string;
}

const EMPTY: Filters = { start_date: "", end_date: "", fraud_type_id: "", subtype_id: "", status_id: "", channel: "", severity: "", branch_id: "" };
const PAGE_SIZE = 10;
function clean(f: Filters) {
  const result = Object.fromEntries(Object.entries(f).filter(([, v]) => v !== "" && v !== "__unassigned"));
  if (f.branch_id === "__unassigned") result.branch_unassigned = "true";
  return result;
}

function Kpi({ label, value, tone, to }: { label: string; value: string; tone?: "accent"; to?: string }) {
  const content = <>
    <div className="text-xs font-medium uppercase tracking-wide text-ink-muted">{label}</div>
    <div className="mt-2 text-2xl font-semibold text-ink-strong">{value}</div>
    {to && <div className="mt-2 text-xs font-medium text-brand">View matching incidents</div>}
  </>;
  return (
    to ? <Link to={to} className={`block rounded-lg border border-line bg-white p-4 hover:border-brand focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand ${tone === "accent" ? "border-l-4 border-l-brand-accent" : ""}`}>{content}</Link>
      : <div className={`rounded-lg border border-line bg-white p-4 ${tone === "accent" ? "border-l-4 border-l-brand-accent" : ""}`}>{content}</div>
  );
}

function CompactMetric({ label, value, to }: { label: string; value: string; to?: string }) {
  return <div><dt className="text-xs text-ink-muted">{label}</dt><dd className="mt-1 text-lg font-semibold text-ink-strong">{to ? <Link className="underline decoration-transparent underline-offset-2 hover:decoration-current focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand" to={to}>{value}<span className="sr-only">, view matching incidents</span></Link> : value}</dd></div>;
}

export default function Dashboard() {
  const { can } = useAuth();
  const navigate = useNavigate();
  const [draft, setDraft] = useState<Filters>(EMPTY);
  const [applied, setApplied] = useState<Filters>(EMPTY);
  const [page, setPage] = useState(1);
  const params = clean(applied);

  const types = useQuery({ queryKey: ["ref-types"], queryFn: async () => (await api.get<RefItem[]>("/reference/fraud-types")).data });
  const subtypes = useQuery({
    queryKey: ["dashboard-subtypes", draft.fraud_type_id],
    queryFn: async () => (await api.get<RefItem[]>("/reference/fraud-subtypes", { params: { fraud_type_id: draft.fraud_type_id } })).data,
    enabled: !!draft.fraud_type_id,
  });
  const statuses = useQuery({ queryKey: ["ref-statuses"], queryFn: async () => (await api.get<RefItem[]>("/reference/statuses")).data });
  const channels = useQuery({ queryKey: ["ref-channels"], queryFn: async () => (await api.get<string[]>("/reference/channels")).data });
  const branches = useQuery({ queryKey: ["ref-branches"], queryFn: async () => (await api.get<RefItem[]>("/reference/branches")).data });
  const summary = useQuery({ queryKey: ["dash-summary", applied], queryFn: async () => (await api.get<Summary>("/dashboard/summary", { params })).data });
  const charts = useQuery({ queryKey: ["dash-charts", applied], queryFn: async () => (await api.get<Charts>("/dashboard/charts", { params })).data });
  const recent = useQuery({
    queryKey: ["dash-recent", applied, page],
    queryFn: async () => (await api.get<RecentPage>("/dashboard/recent-incidents", { params: { ...params, page, page_size: PAGE_SIZE } })).data,
  });
  const workQueues = useQuery({
    queryKey: ["dash-work-queues", applied],
    queryFn: async () => (await api.get<WorkQueues>("/dashboard/work-queues", { params })).data,
  });
  const coordination = useQuery({ queryKey: ["dashboard-coordination-summary"], enabled: can("coordination.request.view"),
    queryFn: async () => (await api.get<CoordinationSummary>("/coordination/requests/summary")).data });

  const invalidRange = draft.start_date !== "" && draft.end_date !== "" && draft.start_date > draft.end_date;
  const apply = () => {
    if (invalidRange) return;
    setApplied(draft);
    setPage(1);
  };
  const reset = () => {
    setDraft(EMPTY);
    setApplied(EMPTY);
    setPage(1);
  };
  const set = (k: keyof Filters) => (e: { target: { value: string } }) => setDraft((d) => ({ ...d, [k]: e.target.value }));

  const s = summary.data;
  const loadError = types.error ?? subtypes.error ?? statuses.error ?? channels.error ?? branches.error ?? summary.error ?? charts.error ?? recent.error ?? workQueues.error;
  const activeFilterCount = Object.values(applied).filter(Boolean).length;
  const incidentRegistryLink = (statusName?: string, extra: Record<string, string> = {}) => {
    const statusId = statusName ? statuses.data?.find((item) => item.name === statusName)?.id : undefined;
    if (statusName && !statusId) return undefined;
    const params = new URLSearchParams();
    if (applied.start_date) params.set("date_from", applied.start_date);
    if (applied.end_date) params.set("date_to", applied.end_date);
    if (applied.fraud_type_id) params.set("category_id", applied.fraud_type_id);
    if (applied.subtype_id) params.set("type_id", applied.subtype_id);
    if (statusId) params.set("status_id", statusId);
    else if (applied.status_id) params.set("status_id", applied.status_id);
    if (applied.channel) params.set("channel", applied.channel);
    if (applied.severity) params.set("severity", applied.severity);
    if (applied.branch_id === "__unassigned") params.set("branch_unassigned", "true");
    else if (applied.branch_id) params.set("branch_id", applied.branch_id);
    Object.entries(extra).forEach(([key, value]) => params.set(key, value));
    const query = params.toString();
    return query ? `/incidents?${query}` : "/incidents";
  };
  const openIncidentRegistry = (statusName?: string, extra: Record<string, string> = {}) => {
    const target = incidentRegistryLink(statusName, extra);
    if (target) navigate(target);
  };
  const drillDown = (dimension: "month" | "category" | "severity" | "status" | "channel" | "branch", label: string) => {
    if (dimension === "month" && /^\d{4}-\d{2}$/.test(label)) {
      const [year, month] = label.split("-").map(Number);
      const lastDay = new Date(Date.UTC(year, month, 0)).getUTCDate();
      openIncidentRegistry(undefined, { date_from: `${label}-01`, date_to: `${label}-${String(lastDay).padStart(2, "0")}` });
    } else if (dimension === "category") {
      const reference = types.data?.find((item) => item.name === label);
      if (reference) openIncidentRegistry(undefined, { category_id: reference.id });
    } else if (dimension === "severity") {
      openIncidentRegistry(undefined, { severity: label });
    } else if (dimension === "status") {
      const reference = statuses.data?.find((item) => item.name === label);
      if (reference) openIncidentRegistry(undefined, { status_id: reference.id });
    } else if (dimension === "channel") {
      if (label !== "Not specified") openIncidentRegistry(undefined, { channel: label });
    } else if (dimension === "branch") {
      if (label === "Not specified") openIncidentRegistry(undefined, { branch_unassigned: "true" });
      else {
        const reference = branches.data?.find((item) => item.name === label);
        if (reference) openIncidentRegistry(undefined, { branch_id: reference.id });
      }
    }
  };

  return (
    <div>
      <PageHeader title="Dashboard" description="Management overview of registered incidents and recorded financial outcomes."
        actions={<div className="flex flex-wrap gap-2">{can("incident.create") && <Link to="/incidents/new" className="rounded-md bg-brand px-3 py-2 text-sm font-semibold text-ink-strong">Register incident</Link>}<Link to="/intelligence" className="rounded-md border border-line px-3 py-2 text-sm font-medium text-ink">Search history</Link>{can("report.view") && <><Link to="/reports?history=cross_incident" className="rounded-md border border-line px-3 py-2 text-sm font-medium text-ink">Repeated associations</Link><Link to="/reports" className="rounded-md border border-line px-3 py-2 text-sm font-medium text-ink">Open reports</Link></>}</div>} />

      <details className="group mb-5 rounded-lg border border-line bg-white">
        <summary className="flex cursor-pointer list-none items-center justify-between gap-3 px-4 py-3 text-sm font-semibold text-ink-strong">
          <span>Reporting period and filters</span>
          <span className="flex items-center gap-2 text-xs font-normal text-ink-muted">{activeFilterCount ? `${activeFilterCount} active` : "No filters applied"}<ChevronDown size={16} className="transition-transform group-open:rotate-180" aria-hidden /></span>
        </summary>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            apply();
          }}
          className="grid gap-3 border-t border-line p-4 sm:grid-cols-2 lg:grid-cols-4"
        >
        <div>
          <label htmlFor="f-start" className="mb-1 block text-xs font-medium text-ink-muted">Detection date from</label>
          <input id="f-start" type="date" value={draft.start_date} onChange={set("start_date")} className={inputClass} />
        </div>
        <div>
          <label htmlFor="f-end" className="mb-1 block text-xs font-medium text-ink-muted">Detection date to</label>
          <input id="f-end" type="date" value={draft.end_date} onChange={set("end_date")} className={inputClass} />
        </div>
        <div>
          <label htmlFor="f-type" className="mb-1 block text-xs font-medium text-ink-muted">Fraud category</label>
          <select id="f-type" value={draft.fraud_type_id} onChange={(e) => setDraft((d) => ({ ...d, fraud_type_id: e.target.value, subtype_id: "" }))} className={inputClass}>
            <option value="">All fraud categories</option>
            {types.data?.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="f-subtype" className="mb-1 block text-xs font-medium text-ink-muted">Fraud type</label>
          <select id="f-subtype" value={draft.subtype_id} onChange={set("subtype_id")} disabled={!draft.fraud_type_id} className={inputClass}>
            <option value="">All fraud types</option>{subtypes.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="f-status" className="mb-1 block text-xs font-medium text-ink-muted">Status</label>
          <select id="f-status" value={draft.status_id} onChange={set("status_id")} className={inputClass}>
            <option value="">All statuses</option>
            {statuses.data?.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="f-channel" className="mb-1 block text-xs font-medium text-ink-muted">Reporting channel</label>
          <select id="f-channel" value={draft.channel} onChange={set("channel")} className={inputClass}>
            <option value="">All channels</option>{channels.data?.map((channel) => <option key={channel} value={channel}>{channel}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="f-severity" className="mb-1 block text-xs font-medium text-ink-muted">Severity</label>
          <select id="f-severity" value={draft.severity} onChange={set("severity")} className={inputClass}>
            <option value="">All severities</option>{["Low", "Medium", "High", "Critical"].map((v) => <option key={v}>{v}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="f-branch" className="mb-1 block text-xs font-medium text-ink-muted">Responsible branch</label>
          <select id="f-branch" value={draft.branch_id} onChange={set("branch_id")} className={inputClass}>
            <option value="">All responsible branches</option><option value="__unassigned">Not specified</option>{branches.data?.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
          </select>
        </div>
        <div className="flex items-end gap-2">
          <button type="submit" disabled={invalidRange} className="inline-flex items-center rounded-md bg-brand px-4 py-2 text-sm font-semibold text-ink-strong hover:bg-brand/90 disabled:opacity-50">Apply filters</button>
          <button type="button" onClick={reset} className={buttonSecondary}>Reset</button>
        </div>
        {invalidRange && <p className="text-xs text-danger sm:col-span-2 lg:col-span-6">Start date must not be after end date.</p>}
        </form>
      </details>

      {loadError ? (
        <ErrorState message={errorMessage(loadError)} onRetry={() => { void types.refetch(); if (draft.fraud_type_id) void subtypes.refetch(); void statuses.refetch(); void channels.refetch(); void branches.refetch(); void summary.refetch(); void charts.refetch(); void recent.refetch(); void workQueues.refetch(); }} />
      ) : summary.isLoading || !s || workQueues.isLoading ? (
        <LoadingState label="Loading dashboard" />
      ) : (
        <>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4" aria-label="Headline incident measures">
            <Kpi label="Registered incidents" value={s.total_incidents.toLocaleString()} tone="accent" to={incidentRegistryLink()} />
            <Kpi label="Submitted incidents" value={s.submitted_incidents.toLocaleString()} to={incidentRegistryLink("Submitted")} />
            <Kpi label="Under review" value={s.under_review_incidents.toLocaleString()} to={incidentRegistryLink("Under Review")} />
            <Kpi label="Confirmed fraud" value={s.confirmed_incidents.toLocaleString()} />
          </div>
          <p className="mt-2 text-xs text-ink-muted">Counts reflect incidents matching the filters above. Confirmed fraud is based on the reviewer’s recorded classification.</p>

          {can("coordination.request.view") && <section className="mt-4 rounded-lg border border-line bg-white" aria-labelledby="coordination-workload-title">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-3"><div><h2 id="coordination-workload-title" className="text-sm font-semibold text-ink-strong">Departmental request workload</h2><p className="mt-1 text-xs text-ink-muted">Request counts are separate from incident counts and are limited to your authorized scope.</p></div><Link to="/coordination" className="text-sm font-medium text-brand underline">Open request queue</Link></div>
            {coordination.isLoading ? <LoadingState label="Loading request workload" /> : coordination.error ? <div className="p-4"><ErrorState message={errorMessage(coordination.error)} onRetry={() => void coordination.refetch()} /></div> : coordination.data && <div className="p-4"><dl className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6"><CompactMetric label="Open requests" value={coordination.data.open_request_count.toLocaleString()} /><CompactMetric label="Overdue" value={coordination.data.overdue_request_count.toLocaleString()} /><CompactMetric label="Awaiting department" value={coordination.data.awaiting_department_response_count.toLocaleString()} /><CompactMetric label="Awaiting EFM review" value={coordination.data.awaiting_efm_review_count.toLocaleString()} /><CompactMetric label="Distinct incidents" value={coordination.data.incident_count.toLocaleString()} /><CompactMetric label="Reassigned requests" value={coordination.data.reassigned_request_count.toLocaleString()} /></dl><p className="mt-3 text-xs text-ink-muted">Average first response: {coordination.data.average_first_response_days === null ? "Not available" : `${coordination.data.average_first_response_days} calendar days`} · Average closure: {coordination.data.average_closure_days === null ? "Not available" : `${coordination.data.average_closure_days} calendar days`}</p>{coordination.data.by_department.length > 0 && <div className="mt-3 overflow-x-auto"><table className="w-full text-left text-sm"><thead className="bg-surface-alt text-xs uppercase text-ink-muted"><tr><th className="px-3 py-2">Current receiving department</th><th className="px-3 py-2 text-right">Requests</th><th className="px-3 py-2 text-right">Overdue</th></tr></thead><tbody>{coordination.data.by_department.map((item) => <tr key={item.department} className="border-t border-line"><th scope="row" className="px-3 py-2 font-medium">{item.department}</th><td className="px-3 py-2 text-right tabular-nums">{item.request_count.toLocaleString()}</td><td className="px-3 py-2 text-right tabular-nums">{item.overdue_count.toLocaleString()}</td></tr>)}</tbody></table></div>}</div>}
          </section>}

          <details className="mt-3 rounded-lg border border-line bg-white">
            <summary className="cursor-pointer px-4 py-3 text-sm font-semibold text-ink-strong">Other incident and workload figures</summary>
            <dl className="grid grid-cols-2 gap-x-6 gap-y-4 border-t border-line p-4 sm:grid-cols-4">
              <CompactMetric label="Pending approval" value={s.pending_approval_incidents.toLocaleString()} to={incidentRegistryLink("Pending Approval")} />
              <CompactMetric label="Under investigation" value={s.under_investigation_incidents.toLocaleString()} to={incidentRegistryLink("Under Investigation")} />
              <CompactMetric label="Closed" value={s.closed_incidents.toLocaleString()} to={incidentRegistryLink("Closed")} />
              <CompactMetric label="Rejected" value={s.rejected_incidents.toLocaleString()} to={incidentRegistryLink("Rejected")} />
              <CompactMetric label="Open incidents" value={s.open_incidents.toLocaleString()} />
              <CompactMetric label="High / Critical severity" value={s.high_critical_incidents.toLocaleString()} />
              <CompactMetric label="Linked victims" value={s.total_linked_victims.toLocaleString()} />
              <CompactMetric label="Affected branches" value={s.affected_branches.toLocaleString()} />
              <CompactMetric label="Follow-up dates due" value={s.requiring_follow_up_incidents.toLocaleString()} />
            </dl>
            <p className="border-t border-line px-4 py-2 text-xs text-ink-muted">Open incidents exclude statuses marked terminal. Follow-up counts use due dates recorded in EFM-FIR notes.</p>
          </details>

          <section className="mt-4 overflow-hidden rounded-lg border border-line bg-white">
            <h2 className="border-b border-line px-4 py-3 text-sm font-semibold text-ink-strong">Financial totals by currency</h2>
            {s.financial_totals_by_currency.length === 0 ? <p className="px-4 py-5 text-sm text-ink-muted">No financial records match the current filters.</p> : (
              <div className="overflow-x-auto"><table className="w-full min-w-[760px] table-fixed text-sm">
              <thead className="bg-surface-alt text-xs uppercase text-ink-muted"><tr><th scope="col" className="w-[14%] px-4 py-3 text-left font-medium">Currency</th>{["Financial loss", "Amount recovered", "Outstanding loss", "Recovery rate"].map((label) => <th key={label} scope="col" className="px-4 py-3 text-right font-medium">{label}</th>)}</tr></thead>
                <tbody>{s.financial_totals_by_currency.map((row) => <tr key={row.currency ?? "currency-not-recorded"} className="border-t border-line even:bg-surface/40">
                  <th scope="row" className="px-4 py-3 text-left font-semibold text-ink tabular-nums">{row.currency ?? "Currency not recorded"}</th>
                  <td className="px-4 py-3 text-right tabular-nums">{row.financial_loss === null ? "Not recorded" : moneyText(row.financial_loss)}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{row.amount_recovered === null ? "Not recorded" : moneyText(row.amount_recovered)}</td>
                  <td className="px-4 py-3 text-right font-medium tabular-nums">{row.outstanding_loss === null ? "Not available" : moneyText(row.outstanding_loss)}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{row.recovery_rate === null ? "Not available" : `${row.recovery_rate}%`}</td>
                </tr>)}</tbody>
              </table></div>
            )}
            <p className="border-t border-line px-4 py-2 text-xs text-ink-muted">Outstanding loss is loss less recovery. Amounts remain separate by currency.</p>
          </section>

          {charts.isLoading ? <LoadingState label="Loading incident charts" /> : <Suspense fallback={<LoadingState label="Preparing incident charts" />}><div className="mt-5 grid gap-4 lg:grid-cols-2">
            <CountChart title="Incidents by month" data={charts.data?.monthly ?? []} onPointClick={(label) => drillDown("month", label)} />
            <CountChart title="Incidents by fraud category" data={charts.data?.by_fraud_type ?? []} vertical onPointClick={(label) => drillDown("category", label)} />
            <CountChart title="Incidents by severity" data={charts.data?.by_severity ?? []} onPointClick={(label) => drillDown("severity", label)} />
          </div></Suspense>}
          <details className="mt-4 rounded-lg border border-line bg-white">
            <summary className="cursor-pointer px-4 py-3 text-sm font-semibold text-ink-strong">Additional breakdowns and trends</summary>
            <div className="space-y-5 border-t border-line p-4">
              {charts.isLoading ? <LoadingState label="Loading incident breakdowns" /> : <Suspense fallback={<LoadingState label="Preparing incident breakdowns" />}><div className="grid gap-4 lg:grid-cols-2">
                <CountChart title="Incidents by fraud type" data={charts.data?.by_fraud_subtype ?? []} vertical />
                <CountChart title="Incidents by status" data={charts.data?.by_status ?? []} onPointClick={(label) => drillDown("status", label)} />
                <CountChart title="Incidents by channel" data={charts.data?.by_channel ?? []} vertical onPointClick={(label) => drillDown("channel", label)} />
                <CountChart title="Incidents by branch" data={charts.data?.by_branch ?? []} vertical onPointClick={(label) => drillDown("branch", label)} />
                <CountChart title="Incidents by source" data={charts.data?.by_source ?? []} vertical />
              </div></Suspense>}
              <section className="overflow-hidden rounded-lg border border-line bg-white">
            <h2 className="border-b border-line px-4 py-3 text-sm font-semibold text-ink-strong">Monthly financial loss by currency</h2>
            {(charts.data?.monthly_financial_loss_by_currency ?? []).length === 0 ? <p className="px-4 py-5 text-sm text-ink-muted">No financial records match the current filters.</p> : <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead className="bg-surface-alt text-xs uppercase text-ink-muted"><tr><th className="px-4 py-3">Month</th><th className="px-4 py-3">Currency</th><th className="px-4 py-3 text-right">Financial loss</th></tr></thead><tbody>{charts.data?.monthly_financial_loss_by_currency.map((r) => <tr key={`${r.month}-${r.currency ?? "unknown"}`} className="border-t border-line"><td className="px-4 py-2">{monthText(r.month)}</td><td className="px-4 py-2">{r.currency ?? "Currency not recorded"}</td><td className="px-4 py-2 text-right">{r.financial_loss === null ? "Not recorded" : moneyText(r.financial_loss)}</td></tr>)}</tbody></table></div>}
          </section>
              <section className="overflow-hidden rounded-lg border border-line bg-white">
                <h2 className="border-b border-line px-4 py-3 text-sm font-semibold text-ink-strong">Monthly recovery by currency</h2>
                {(charts.data?.monthly_recovery_by_currency ?? []).length === 0 ? <p className="px-4 py-5 text-sm text-ink-muted">No recovery records match the current filters.</p> : <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead className="bg-surface-alt text-xs uppercase text-ink-muted"><tr><th className="px-4 py-3">Month</th><th className="px-4 py-3">Currency</th><th className="px-4 py-3 text-right">Amount recovered</th></tr></thead><tbody>{charts.data?.monthly_recovery_by_currency.map((row) => <tr key={`${row.month}-${row.currency ?? "unknown"}`} className="border-t border-line"><td className="px-4 py-2">{monthText(row.month)}</td><td className="px-4 py-2">{row.currency ?? "Currency not recorded"}</td><td className="px-4 py-2 text-right tabular-nums">{row.amount_recovered === null ? "Not recorded" : moneyText(row.amount_recovered)}</td></tr>)}</tbody></table></div>}
              </section>
            </div>
          </details>

          <details className="mt-5 rounded-lg border border-line bg-white">
            <summary className="cursor-pointer px-4 py-3 text-sm font-semibold text-ink-strong">
              EFM-FIR queues <span className="ml-2 text-xs font-normal text-ink-muted">{s.awaiting_review_incidents} awaiting review | {s.high_critical_incidents} high / critical | {s.requiring_follow_up_incidents} follow-up dates reached</span>
            </summary>
          <section className="grid gap-4 border-t border-line p-4 xl:grid-cols-3" aria-label="Incident work queues">
            {([
              ["High and Critical incidents", workQueues.data?.high_critical ?? []],
              ["Awaiting review or approval", workQueues.data?.awaiting_review ?? []],
              ["Follow-up date reached", workQueues.data?.requiring_follow_up ?? []],
            ] as const).map(([title, items]) => <Card key={title} title={title}>
              {items.length === 0 ? <EmptyState title="No incidents" description="No records match this queue and the applied filters." /> : <ul className="divide-y divide-line">{items.map((item) => <li key={item.id} className="py-2"><Link to={`/incidents/${item.id}`} className="font-medium text-ink-strong hover:underline">{item.incident_ref}</Link><div className="mt-0.5 text-xs text-ink-muted">{dateText(item.date_detected)} · {item.fraud_type ?? "Category not recorded"} · {item.status ?? "Status not recorded"}</div></li>)}</ul>}
            </Card>)}
          </section>
          <p className="px-4 pb-4 text-xs text-ink-muted">Follow-up entries are incidents with a recorded date of today or earlier. EFM-FIR does not currently track whether that follow-up was completed.</p>
          </details>

          <section className="mt-6 rounded-lg border border-line bg-white">
            <h2 className="border-b border-line px-4 py-3 text-sm font-semibold text-ink-strong">Recent incidents</h2>
            {recent.isLoading ? <LoadingState label="Loading matching incidents" /> : recent.data && recent.data.items.length === 0 ? (
              <EmptyState title="No incidents found" description="No incidents match the current filters, or none have been registered yet." />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="bg-surface-alt text-xs uppercase text-ink-muted">
                    <tr>
                      {["Incident ID", "Detection date", "Fraud category", "Description", "Financial loss", "Status", "Registered by"].map((h) => (
                        <th key={h} scope="col" className="px-4 py-2 font-medium">{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {recent.data?.items.map((r) => (
                      <tr key={r.id} className="border-t border-line">
                        <td className="whitespace-nowrap px-4 py-2 font-medium text-ink-strong"><Link className="hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand" to={`/incidents/${r.id}`}>{r.incident_ref}</Link></td>
                        <td className="whitespace-nowrap px-4 py-2">{dateText(r.date_detected)}</td>
                        <td className="px-4 py-2">{r.fraud_type ?? "Not recorded"}</td>
                        <td className="max-w-xs truncate px-4 py-2" title={r.brief_description ?? undefined}>{r.brief_description ?? "Not recorded"}</td>
                        <td className="whitespace-nowrap px-4 py-2 text-right">{r.financial_loss === null ? "Not recorded" : `${r.currency ?? ""} ${moneyText(r.financial_loss)}`}</td>
                        <td className="px-4 py-2">{r.status ? <StatusBadge status={r.status} /> : "Not recorded"}</td>
                        <td className="px-4 py-2">{r.registered_by}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            {recent.data && <Pagination page={page} pageSize={PAGE_SIZE} total={recent.data.total} onChange={setPage} />}
          </section>
        </>
      )}
    </div>
  );
}
