import { useQuery } from "@tanstack/react-query";
import { Plus, Search } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

import { EmptyState, ErrorState, inputClass, LoadingState, PageHeader, Pagination, StatusBadge } from "../components/ui";
import { errorMessage } from "../lib/api";
import { incidentApi, moneyText } from "../lib/incidents";
import { useAuth } from "../lib/auth";

const PAGE_SIZE = 20;
const SEVERITIES = ["Low", "Medium", "High", "Critical"];

export default function IncidentRegistry() {
  const { can } = useAuth();
  const [search, setSearch] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [typeId, setTypeId] = useState("");
  const [severity, setSeverity] = useState("");
  const [statusId, setStatusId] = useState("");
  const [sortBy, setSortBy] = useState("date_detected");
  const [sortOrder, setSortOrder] = useState("desc");
  const [page, setPage] = useState(1);

  const categories = useQuery({ queryKey: ["incident-categories"], queryFn: incidentApi.categories });
  const statuses = useQuery({ queryKey: ["incident-statuses"], queryFn: incidentApi.statuses });
  const types = useQuery({ queryKey: ["incident-types", categoryId], queryFn: () => incidentApi.types(categoryId), enabled: !!categoryId });
  const params: Record<string, string | number> = { page, page_size: PAGE_SIZE, sort_by: sortBy, sort_order: sortOrder };
  if (search.trim()) params.search = search.trim();
  if (dateFrom) params.date_from = dateFrom;
  if (dateTo) params.date_to = dateTo;
  if (categoryId) params.category_id = categoryId;
  if (typeId) params.type_id = typeId;
  if (severity) params.severity = severity;
  if (statusId) params.status_id = statusId;
  const incidents = useQuery({
    queryKey: ["incidents", params],
    queryFn: () => incidentApi.list(params),
    placeholderData: (previous) => previous,
  });

  const reset = () => {
    setSearch(""); setDateFrom(""); setDateTo(""); setCategoryId(""); setTypeId("");
    setSeverity(""); setStatusId(""); setPage(1);
  };
  const loadError = incidents.error ?? categories.error ?? statuses.error;

  return (
    <div>
      <PageHeader
        title="Incident Registry"
        description="Search and review manually registered fraud incidents. Financial values remain grouped by their recorded currency."
        actions={can("incident.create") ? <Link to="/incidents/new" className="inline-flex items-center gap-2 rounded-md bg-brand px-4 py-2 text-sm font-semibold text-ink-strong hover:bg-brand/90"><Plus size={16} /> Register incident</Link> : undefined}
      />

      <form onSubmit={(event) => { event.preventDefault(); setPage(1); }} className="mb-5 grid gap-3 rounded-lg border border-line bg-white p-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="relative lg:col-span-2">
          <label htmlFor="search" className="mb-1 block text-xs font-medium text-ink-muted">Search</label>
          <Search size={16} aria-hidden className="absolute left-3 top-9 text-ink-muted" />
          <input id="search" value={search} onChange={(event) => { setSearch(event.target.value); setPage(1); }} placeholder="Incident ID or brief description" className={`${inputClass} pl-9`} />
        </div>
        <div><label htmlFor="from" className="mb-1 block text-xs font-medium text-ink-muted">Detection date from</label><input id="from" type="date" value={dateFrom} onChange={(event) => { setDateFrom(event.target.value); setPage(1); }} className={inputClass} /></div>
        <div><label htmlFor="to" className="mb-1 block text-xs font-medium text-ink-muted">Detection date to</label><input id="to" type="date" value={dateTo} onChange={(event) => { setDateTo(event.target.value); setPage(1); }} className={inputClass} /></div>
        <div><label htmlFor="category" className="mb-1 block text-xs font-medium text-ink-muted">Fraud category</label><select id="category" value={categoryId} onChange={(event) => { setCategoryId(event.target.value); setTypeId(""); setPage(1); }} className={inputClass}><option value="">All categories</option>{categories.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></div>
        <div><label htmlFor="type" className="mb-1 block text-xs font-medium text-ink-muted">Fraud type</label><select id="type" value={typeId} disabled={!categoryId} onChange={(event) => { setTypeId(event.target.value); setPage(1); }} className={inputClass}><option value="">All types</option>{types.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></div>
        <div><label htmlFor="severity" className="mb-1 block text-xs font-medium text-ink-muted">Severity</label><select id="severity" value={severity} onChange={(event) => { setSeverity(event.target.value); setPage(1); }} className={inputClass}><option value="">All severities</option>{SEVERITIES.map((item) => <option key={item}>{item}</option>)}</select></div>
        <div><label htmlFor="status" className="mb-1 block text-xs font-medium text-ink-muted">Status</label><select id="status" value={statusId} onChange={(event) => { setStatusId(event.target.value); setPage(1); }} className={inputClass}><option value="">All statuses</option>{statuses.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></div>
        <div><label htmlFor="sort" className="mb-1 block text-xs font-medium text-ink-muted">Sort by</label><select id="sort" value={sortBy} onChange={(event) => { setSortBy(event.target.value); setPage(1); }} className={inputClass}><option value="date_detected">Detection date</option><option value="incident_ref">Incident ID</option><option value="severity">Severity</option><option value="financial_loss">Financial loss</option><option value="status">Status</option><option value="created_at">Registration time</option></select></div>
        <div className="flex items-end gap-2"><label htmlFor="sort-order" className="sr-only">Sort order</label><select id="sort-order" value={sortOrder} onChange={(event) => { setSortOrder(event.target.value); setPage(1); }} className={inputClass}><option value="desc">Descending</option><option value="asc">Ascending</option></select><button type="button" onClick={reset} className="shrink-0 rounded-md border border-line px-3 py-2 text-sm text-ink hover:bg-surface-alt">Reset</button></div>
      </form>

      {loadError ? <ErrorState message={errorMessage(loadError)} onRetry={() => void incidents.refetch()} /> : incidents.isLoading || !incidents.data ? <LoadingState label="Loading incidents" /> : incidents.data.items.length === 0 ? <div className="rounded-lg border border-line bg-white"><EmptyState title="No incidents found" description="Try changing your filters or register an incident." /></div> : (
        <section className="overflow-hidden rounded-lg border border-line bg-white">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[1180px] text-left text-sm">
              <thead className="bg-surface-alt text-xs uppercase text-ink-muted"><tr>
                {["Incident ID", "Detection Date", "Channel", "Fraud Category", "Fraud Type", "Severity", "Brief Description", "Financial Loss", "Recovered", "Net Loss", "Status", "Registered By"].map((label) => <th key={label} scope="col" className="px-3 py-3 font-medium">{label}</th>)}
              </tr></thead>
              <tbody>{incidents.data.items.map((item) => <tr key={item.id} className="border-t border-line hover:bg-surface/70">
                <td className="whitespace-nowrap px-3 py-3 font-medium"><Link to={`/incidents/${item.id}`} className="text-ink-strong underline-offset-2 hover:underline">{item.incident_ref}</Link></td>
                <td className="whitespace-nowrap px-3 py-3">{item.date_detected}</td><td className="px-3 py-3">{item.channel ?? "—"}</td>
                <td className="px-3 py-3">{item.fraud_category}</td><td className="px-3 py-3">{item.fraud_type ?? "—"}</td>
                <td className="px-3 py-3">{item.severity ?? "—"}</td><td className="max-w-xs truncate px-3 py-3" title={item.brief_description}>{item.brief_description}</td>
                <td className="whitespace-nowrap px-3 py-3 text-right">{item.currency} {moneyText(item.financial_loss)}</td>
                <td className="whitespace-nowrap px-3 py-3 text-right">{item.currency} {moneyText(item.amount_recovered)}</td>
                <td className="whitespace-nowrap px-3 py-3 text-right">{item.currency} {moneyText(item.net_loss)}</td>
                <td className="px-3 py-3"><StatusBadge status={item.status} /></td><td className="whitespace-nowrap px-3 py-3">{item.registered_by}</td>
              </tr>)}</tbody>
            </table>
          </div>
          <Pagination page={page} pageSize={PAGE_SIZE} total={incidents.data.total} onChange={setPage} />
        </section>
      )}
    </div>
  );
}
