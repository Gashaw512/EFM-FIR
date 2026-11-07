import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { Card, EmptyState, ErrorState, inputClass, LoadingState, PageHeader, Pagination, StatusBadge, buttonSecondary } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { moneyText } from "../lib/incidents";

interface Summary {
  total_incidents: number;
  submitted_incidents: number;
  under_review_incidents: number;
  under_investigation_incidents: number;
  closed_incidents: number;
  confirmed_incidents: number;
  financial_totals_by_currency: {
    currency: string;
    total_financial_exposure: string;
    financial_loss: string;
    amount_recovered: string;
    outstanding_loss: string;
  }[];
}
interface Point {
  label: string;
  count: number;
}
interface Charts {
  monthly: Point[];
  by_fraud_type: Point[];
  by_severity: Point[];
  by_status: Point[];
  by_source: Point[];
}
interface Recent {
  id: string;
  incident_ref: string;
  date_detected: string;
  fraud_type: string;
  brief_description: string;
  financial_loss: string;
  currency: string | null;
  status: string;
  registered_by: string;
}
interface RecentPage {
  items: Recent[];
  total: number;
  page: number;
  page_size: number;
}
interface RefItem {
  id: string;
  name: string;
}
interface Filters {
  start_date: string;
  end_date: string;
  fraud_type_id: string;
  status_id: string;
}

const EMPTY: Filters = { start_date: "", end_date: "", fraud_type_id: "", status_id: "" };
const PAGE_SIZE = 10;
function clean(f: Filters) {
  return Object.fromEntries(Object.entries(f).filter(([, v]) => v !== ""));
}

function Kpi({ label, value, tone }: { label: string; value: string; tone?: "accent" }) {
  return (
    <div className={`rounded-lg border border-line bg-white p-4 ${tone === "accent" ? "border-l-4 border-l-brand-accent" : ""}`}>
      <div className="text-xs font-medium uppercase tracking-wide text-ink-muted">{label}</div>
      <div className="mt-2 text-2xl font-semibold text-ink-strong">{value}</div>
    </div>
  );
}

function CountChart({ title, data, vertical = false }: { title: string; data: Point[]; vertical?: boolean }) {
  return (
    <Card title={title}>
      {data.length === 0 ? (
        <EmptyState title="No data to display" description="Charts populate as incidents are registered." />
      ) : (
        <div className="h-64" role="img" aria-label={title}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data} layout={vertical ? "vertical" : "horizontal"} margin={{ left: vertical ? 8 : 0, right: 8 }}>
              <CartesianGrid stroke="#E2E8F0" strokeDasharray="3 3" horizontal={!vertical} vertical={vertical} />
              {vertical ? (
                <>
                  <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11, fill: "#64748B" }} />
                  <YAxis type="category" dataKey="label" width={170} tick={{ fontSize: 11, fill: "#1E293B" }} />
                </>
              ) : (
                <>
                  <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#64748B" }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#64748B" }} />
                </>
              )}
              <Tooltip cursor={{ fill: "#F1F5F9" }} />
              <Bar dataKey="count" name="Incidents" fill="#112E82" radius={[2, 2, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </Card>
  );
}

export default function Dashboard() {
  const [draft, setDraft] = useState<Filters>(EMPTY);
  const [applied, setApplied] = useState<Filters>(EMPTY);
  const [page, setPage] = useState(1);
  const params = clean(applied);

  const types = useQuery({ queryKey: ["ref-types"], queryFn: async () => (await api.get<RefItem[]>("/reference/fraud-types")).data });
  const statuses = useQuery({ queryKey: ["ref-statuses"], queryFn: async () => (await api.get<RefItem[]>("/reference/statuses")).data });
  const summary = useQuery({ queryKey: ["dash-summary", applied], queryFn: async () => (await api.get<Summary>("/dashboard/summary", { params })).data });
  const charts = useQuery({ queryKey: ["dash-charts", applied], queryFn: async () => (await api.get<Charts>("/dashboard/charts", { params })).data });
  const recent = useQuery({
    queryKey: ["dash-recent", applied, page],
    queryFn: async () => (await api.get<RecentPage>("/dashboard/recent-incidents", { params: { ...params, page, page_size: PAGE_SIZE } })).data,
    placeholderData: (prev) => prev,
  });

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
  const loadError = summary.error ?? charts.error ?? recent.error;

  return (
    <div>
      <PageHeader title="Dashboard" description="Summary of registered fraud incidents, calculated from the registry database." />

      <form
        onSubmit={(e) => {
          e.preventDefault();
          apply();
        }}
        className="mb-6 grid gap-3 rounded-lg border border-line bg-white p-4 sm:grid-cols-2 lg:grid-cols-6"
      >
        <div>
          <label htmlFor="f-start" className="mb-1 block text-xs font-medium text-ink-muted">Start date</label>
          <input id="f-start" type="date" value={draft.start_date} onChange={set("start_date")} className={inputClass} />
        </div>
        <div>
          <label htmlFor="f-end" className="mb-1 block text-xs font-medium text-ink-muted">End date</label>
          <input id="f-end" type="date" value={draft.end_date} onChange={set("end_date")} className={inputClass} />
        </div>
        <div>
          <label htmlFor="f-type" className="mb-1 block text-xs font-medium text-ink-muted">Fraud type</label>
          <select id="f-type" value={draft.fraud_type_id} onChange={set("fraud_type_id")} className={inputClass}>
            <option value="">All types</option>
            {types.data?.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="f-status" className="mb-1 block text-xs font-medium text-ink-muted">Status</label>
          <select id="f-status" value={draft.status_id} onChange={set("status_id")} className={inputClass}>
            <option value="">All statuses</option>
            {statuses.data?.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
          </select>
        </div>
        <div className="flex items-end gap-2 lg:col-span-2">
          <button type="submit" disabled={invalidRange} className="inline-flex items-center rounded-md bg-brand px-4 py-2 text-sm font-medium text-white hover:bg-brand/90 disabled:opacity-50">Apply filters</button>
          <button type="button" onClick={reset} className={buttonSecondary}>Reset</button>
        </div>
        {invalidRange && <p className="text-xs text-danger sm:col-span-2 lg:col-span-6">Start date must not be after end date.</p>}
      </form>

      {loadError ? (
        <ErrorState message={errorMessage(loadError)} onRetry={() => { void summary.refetch(); void charts.refetch(); void recent.refetch(); }} />
      ) : summary.isLoading || !s ? (
        <LoadingState label="Loading dashboard" />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
            <Kpi label="Total incidents" value={s.total_incidents.toLocaleString()} tone="accent" />
            <Kpi label="Submitted" value={s.submitted_incidents.toLocaleString()} />
            <Kpi label="Under review" value={s.under_review_incidents.toLocaleString()} />
            <Kpi label="Under investigation" value={s.under_investigation_incidents.toLocaleString()} />
            <Kpi label="Closed" value={s.closed_incidents.toLocaleString()} />
            <Kpi label="Confirmed fraud" value={s.confirmed_incidents.toLocaleString()} />
          </div>
          <p className="mt-2 text-xs text-ink-muted">Confirmed incidents are records marked confirmed by an authorized reviewer. Reported incidents remain unconfirmed until that review action is recorded.</p>

          <section className="mt-4 overflow-hidden rounded-lg border border-line bg-white">
            <h2 className="border-b border-line px-4 py-3 text-sm font-semibold text-ink-strong">Financial totals by currency</h2>
            {s.financial_totals_by_currency.length === 0 ? <p className="px-4 py-5 text-sm text-ink-muted">No financial records are available.</p> : (
              <div className="overflow-x-auto"><table className="w-full min-w-[680px] text-left text-sm">
                <thead className="bg-surface-alt text-xs uppercase text-ink-muted"><tr>{["Currency", "Financial loss", "Recovered", "Outstanding loss"].map((label) => <th key={label} scope="col" className="px-4 py-3 font-medium">{label}</th>)}</tr></thead>
                <tbody>{s.financial_totals_by_currency.map((row) => <tr key={row.currency} className="border-t border-line">
                  <th scope="row" className="px-4 py-3 font-semibold text-ink">{row.currency}</th>
                  <td className="px-4 py-3 text-right">{moneyText(row.financial_loss)}</td>
                  <td className="px-4 py-3 text-right">{moneyText(row.amount_recovered)}</td>
                  <td className="px-4 py-3 text-right">{moneyText(row.outstanding_loss)}</td>
                </tr>)}</tbody>
              </table></div>
            )}
            <p className="border-t border-line px-4 py-2 text-xs text-ink-muted">Outstanding loss is financial loss less recovered amount. Currencies are not converted or combined.</p>
          </section>

          <div className="mt-6 grid gap-4 lg:grid-cols-2">
            <CountChart title="Incidents by month" data={charts.data?.monthly ?? []} />
            <CountChart title="Incidents by status" data={charts.data?.by_status ?? []} />
            <CountChart title="Incidents by fraud category" data={charts.data?.by_fraud_type ?? []} vertical />
            <CountChart title="Incidents by severity" data={charts.data?.by_severity ?? []} />
            <CountChart title="Incidents by source" data={charts.data?.by_source ?? []} vertical />
          </div>

          <section className="mt-6 rounded-lg border border-line bg-white">
            <h2 className="border-b border-line px-4 py-3 text-sm font-semibold text-ink-strong">Recent incidents</h2>
            {recent.data && recent.data.items.length === 0 ? (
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
                        <td className="whitespace-nowrap px-4 py-2 font-medium text-ink-strong">{r.incident_ref}</td>
                        <td className="whitespace-nowrap px-4 py-2">{r.date_detected}</td>
                        <td className="px-4 py-2">{r.fraud_type}</td>
                        <td className="max-w-xs truncate px-4 py-2" title={r.brief_description}>{r.brief_description}</td>
                        <td className="whitespace-nowrap px-4 py-2 text-right">{r.currency ?? ""} {moneyText(r.financial_loss)}</td>
                        <td className="px-4 py-2"><StatusBadge status={r.status} /></td>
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
