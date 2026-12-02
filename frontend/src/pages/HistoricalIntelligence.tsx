import { useMutation, useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { Card, EmptyState, ErrorState, inputClass, LoadingState, PageHeader, Pagination, buttonPrimary } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { dateText, incidentApi, type IncidentListItem } from "../lib/incidents";
import { useAuth } from "../lib/auth";

const INDICATOR_TYPES = ["Bank Account", "Beneficiary Account", "Telephone Number", "Email Address", "Device Identifier", "IP Address", "Digital Wallet", "Card Reference", "Transaction Reference", "Merchant Identifier", "Other"];
type SearchResult =
  | { kind: "incident"; items: IncidentListItem[]; total: number }
  | { kind: "entity"; items: { id: string; entity_ref: string; entity_type: string; full_name: string | null; association_status: string; incident_count: number }[]; total: number; page: number; page_size: number }
  | { kind: "victim"; items: { id: string; victim_ref: string; full_name: string | null; links?: { incident_ref: string }[] }[]; total: number; page: number; page_size: number }
  | { kind: "indicator"; found: boolean; indicator_id: string | null; indicator_type: string; value: string | null; incident_refs: string[]; incident_links: { id: string; incident_ref: string; relationship_sources: string[] }[]; incident_count: number; entities: { id: string; entity_ref: string; entity_type: string }[]; victim_profiles: { id: string; victim_ref: string }[]; first_observed_date: string | null; last_observed_date: string | null };
type Reference = { id: string; name: string };

function relationshipLabel(source: string) {
  if (source === "Direct incident link") return "Direct indicator link";
  if (source === "Through linked person or organization") return "Through person or organization";
  if (source === "Through linked victim") return "Through victim profile";
  return source;
}

export default function HistoricalIntelligence() {
  const { can } = useAuth();
  const [searchParams] = useSearchParams();
  const [kind, setKind] = useState(() => {
    const requested = searchParams.get("kind");
    if (requested === "incident" && (can("incident.view") || can("incident.oversight.view"))) return requested;
    if (requested === "entity" && can("entity.view")) return requested;
    if (requested === "victim" && (can("victim.view") || can("victim.search"))) return requested;
    if (requested === "indicator" && can("indicator.search")) return requested;
    return can("incident.view") || can("incident.oversight.view") ? "incident"
      : can("entity.view") ? "entity" : can("victim.view") || can("victim.search") ? "victim" : "indicator";
  });
  const [value, setValue] = useState("");
  const [indicatorType, setIndicatorType] = useState(INDICATOR_TYPES[0]);
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [subtypeId, setSubtypeId] = useState("");
  const [branchId, setBranchId] = useState("");
  const [statusId, setStatusId] = useState("");
  const [page, setPage] = useState(1);

  const categories = useQuery({ queryKey: ["incident-categories"], queryFn: incidentApi.categories, enabled: kind === "incident" });
  const types = useQuery({ queryKey: ["incident-types"], queryFn: () => incidentApi.types(), enabled: kind === "incident" });
  const statuses = useQuery({ queryKey: ["incident-statuses"], queryFn: incidentApi.statuses, enabled: kind === "incident" });
  const branches = useQuery({ queryKey: ["incident-branches"], queryFn: async () => (await api.get<Reference[]>("/reference/branches")).data, enabled: kind === "incident" });

  const search = useMutation({
    mutationFn: async (requestedPage: number): Promise<SearchResult> => {
      if (kind === "incident") {
        const params: Record<string, string | number> = { search: value.trim(), page: requestedPage, page_size: 20 };
        if (dateFrom) params.date_from = dateFrom;
        if (dateTo) params.date_to = dateTo;
        if (categoryId) params.category_id = categoryId;
        if (subtypeId) params.type_id = subtypeId;
        if (branchId === "__unassigned") params.branch_unassigned = "true";
        else if (branchId) params.branch_id = branchId;
        if (statusId) params.status_id = statusId;
        const result = (await api.get<{ items: IncidentListItem[]; total: number }>("/incidents", { params })).data;
        return { kind, ...result };
      }
      if (kind === "entity") {
        type EntityPageResult = { items: Extract<SearchResult, { kind: "entity" }>['items']; total: number; page: number; page_size: number };
        const response = can("entity.sensitive.view")
          ? await api.post<EntityPageResult>("/entities/search", { value: value.trim() }, { params: { page: requestedPage, page_size: 20 } })
          : await api.get<EntityPageResult>("/entities", { params: { search: value.trim(), page: requestedPage, page_size: 20 } });
        return { kind, ...response.data };
      }
      if (kind === "victim") {
        type VictimPageResult = { items: Extract<SearchResult, { kind: "victim" }>['items']; total: number; page: number; page_size: number };
        const response = can("victim.search")
          ? await api.post<VictimPageResult>("/victims/search", { value: value.trim() }, { params: { page: requestedPage, page_size: 20 } })
          : await api.get<VictimPageResult>("/victims", { params: { search: value.trim(), page: requestedPage, page_size: 20 } });
        return { kind, ...response.data };
      }
      return (await api.post<Extract<SearchResult, { kind: "indicator" }>>("/indicators/search", { indicator_type: indicatorType, value: value.trim() })).data;
    },
  });
  const clearResults = () => { search.reset(); setPage(1); };
  const placeholder = kind === "incident" ? "Incident ID, Clari5 alert reference, or description"
    : kind === "entity" ? can("entity.sensitive.view") ? "Exact name, alias, or identifier" : "Entity reference"
      : kind === "victim" ? can("victim.search") ? "Exact customer, account, phone, or email reference" : "Victim reference"
        : "Exact recorded indicator value";
  const dateRangeInvalid = dateFrom && dateTo && dateFrom > dateTo;
  const incidentFilters = kind === "incident";
  const canSearch = kind === "incident"
    ? Boolean(value.trim() || dateFrom || dateTo || categoryId || subtypeId || branchId || statusId)
    : Boolean(value.trim());

  return <div className="space-y-5">
    <PageHeader title="Historical Intelligence" description="Choose a record type to find incidents, people, organizations, victims, or exact indicator matches. Open a result to review its recorded links; an association is not a finding of wrongdoing."
      actions={<div className="flex flex-wrap gap-2">{can("indicator.search") && <Link className="rounded-md border border-line px-3 py-2 text-sm font-medium text-ink hover:bg-surface-alt" to="/indicators">Manage indicator records</Link>}{(can("incident.view") || can("incident.oversight.view") || can("report.view") || can("coordination.request.view")) && <Link className="rounded-md bg-ink px-3 py-2 text-sm font-medium text-white hover:bg-ink/90" to="/efm-intelligence">Open EFM Intelligence</Link>}</div>} />
    <Card title="Search historical records">
      <form onSubmit={(event) => { event.preventDefault(); if (canSearch && !dateRangeInvalid) { setPage(1); search.mutate(1); } }} className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <label className="text-sm font-medium text-ink">Record type<select className={`${inputClass} mt-1`} value={kind} onChange={(event) => { clearResults(); setValue(""); setKind(event.target.value); }}>
          {(can("incident.view") || can("incident.oversight.view")) && <option value="incident">Incident</option>}
          {can("entity.view") && <option value="entity">Person or organization</option>}
          {(can("victim.view") || can("victim.search")) && <option value="victim">Victim</option>}
          {can("indicator.search") && <option value="indicator">Identifier or indicator</option>}
        </select></label>
        {kind === "indicator" && <label className="text-sm font-medium text-ink">Indicator type<select className={`${inputClass} mt-1`} value={indicatorType} onChange={(event) => { clearResults(); setIndicatorType(event.target.value); }}>{INDICATOR_TYPES.map((item) => <option key={item}>{item}</option>)}</select></label>}
        <label className="text-sm font-medium text-ink md:col-span-2">{kind === "indicator" ? "Exact value" : "Search value"}<input autoComplete="off" required={kind !== "incident"} className={`${inputClass} mt-1`} value={value} onChange={(event) => { clearResults(); setValue(event.target.value); }} placeholder={placeholder} /></label>
        {incidentFilters && <>
          <label className="text-sm font-medium text-ink">Detection date from<input type="date" className={`${inputClass} mt-1`} value={dateFrom} onChange={(event) => { clearResults(); setDateFrom(event.target.value); }} /></label>
          <label className="text-sm font-medium text-ink">Detection date to<input type="date" className={`${inputClass} mt-1`} value={dateTo} onChange={(event) => { clearResults(); setDateTo(event.target.value); }} /></label>
          <label className="text-sm font-medium text-ink">Fraud Type<select className={`${inputClass} mt-1`} value={categoryId} onChange={(event) => { clearResults(); setCategoryId(event.target.value); setSubtypeId(""); }}><option value="">All Fraud Types</option>{categories.data?.map((row) => <option key={row.id} value={row.id}>{row.name}</option>)}</select></label>
          <label className="text-sm font-medium text-ink">Fraud Category<select className={`${inputClass} mt-1`} value={subtypeId} onChange={(event) => { clearResults(); setSubtypeId(event.target.value); }}><option value="">All Fraud Categories</option>{types.data?.map((row) => <option key={row.id} value={row.id}>{row.name}</option>)}</select></label>
          <label className="text-sm font-medium text-ink">Responsible branch<select className={`${inputClass} mt-1`} value={branchId} onChange={(event) => { clearResults(); setBranchId(event.target.value); }}><option value="">All branches</option><option value="__unassigned">Not specified</option>{branches.data?.map((row) => <option key={row.id} value={row.id}>{row.name}</option>)}</select></label>
          <label className="text-sm font-medium text-ink">Incident status<select className={`${inputClass} mt-1`} value={statusId} onChange={(event) => { clearResults(); setStatusId(event.target.value); }}><option value="">All statuses</option>{statuses.data?.map((row) => <option key={row.id} value={row.id}>{row.name}</option>)}</select></label>
        </>}
        <div className="flex items-end gap-2"><button type="submit" className={`${buttonPrimary} inline-flex items-center gap-2`} disabled={!canSearch || search.isPending || Boolean(dateRangeInvalid)}><Search size={16} />{search.isPending ? "Searching" : "Search records"}</button><button type="button" className="rounded-md border border-line px-3 py-2 text-sm" onClick={() => { setValue(""); setDateFrom(""); setDateTo(""); setCategoryId(""); setSubtypeId(""); setBranchId(""); setStatusId(""); clearResults(); }}>Reset</button></div>
      </form>
      {dateRangeInvalid && <p role="alert" className="mt-3 text-sm text-danger">The start date must be on or before the end date.</p>}
      {kind === "indicator" && <p className="mt-3 text-xs text-ink-muted">Use Historical Intelligence to discover cross-record connections. Open Manage indicator records for registration and profile maintenance. Sensitive values are matched exactly using protected lookup.</p>}
      {kind === "entity" && <p className="mt-3 text-xs text-ink-muted">Use People &amp; Organizations to maintain reusable profiles. This search helps find profiles and the incidents associated with them.</p>}
      {kind === "victim" && <p className="mt-3 text-xs text-ink-muted">Use Victim Registry to maintain affected customer records. Searches and displayed personal details follow your access permissions.</p>}
      {kind === "incident" && <p className="mt-3 text-xs text-ink-muted">Use Incident Registry to register and maintain incidents. This search helps locate historical incidents and their connected records.</p>}
      {search.error && <div className="mt-4"><ErrorState message={errorMessage(search.error)} /></div>}
    </Card>
    {search.isPending && <LoadingState label="Searching authorized historical records" />}
    {search.data?.kind === "incident" && <Card title={`Incidents (${search.data.total.toLocaleString()} matching)`}>
      {search.data.items.length ? <><div className="overflow-x-auto"><table className="w-full min-w-[850px] text-left text-sm"><thead className="bg-surface-alt text-xs uppercase text-ink-muted"><tr>{["Incident ID", "Detection date", "Fraud Type / Category", "Branch", "Status", "Description"].map((label) => <th key={label} className="px-3 py-2">{label}</th>)}</tr></thead><tbody>{search.data.items.map((item) => <tr key={item.id} className="border-t border-line"><td className="px-3 py-3"><Link className="font-medium text-brand underline" to={`/incidents/${item.id}`}>{item.incident_ref}</Link></td><td className="px-3 py-3">{dateText(item.date_detected)}</td><td className="px-3 py-3">{[item.fraud_category, item.fraud_type].filter(Boolean).join(" / ") || "Not recorded"}</td><td className="px-3 py-3">{item.responsible_branch ?? "Not specified"}</td><td className="px-3 py-3">{item.status ?? "Not recorded"}</td><td className="max-w-sm truncate px-3 py-3" title={item.brief_description ?? undefined}>{item.brief_description ?? "Not recorded"}</td></tr>)}</tbody></table></div><Pagination page={page} pageSize={20} total={search.data.total} onChange={(next) => { setPage(next); search.mutate(next); }} /></> : <EmptyState title="No incidents found" description="Try a different reference or adjust the filters." />}
    </Card>}
    {search.data?.kind === "entity" && <Card title={`People and organizations (${search.data.total.toLocaleString()} matching)`}>
      {search.data.items.length ? <><ul className="divide-y divide-line">{search.data.items.map((item) => <li key={item.id} className="py-3 text-sm"><Link className="font-medium text-brand underline" to={`/entities/${item.id}`}>{item.entity_ref}</Link><span className="ml-2 text-ink-muted">{item.full_name ?? "Name restricted"} · {item.entity_type} · {item.incident_count} linked incidents · {item.association_status} association</span></li>)}</ul><Pagination page={search.data.page} pageSize={search.data.page_size} total={search.data.total} onChange={(next) => { setPage(next); search.mutate(next); }} /></> : <EmptyState title="No profiles found" description="No profile matched the permitted search." />}
    </Card>}
    {search.data?.kind === "victim" && <Card title={`Victims (${search.data.total.toLocaleString()} matching)`}>
      {search.data.items.length ? <><ul className="divide-y divide-line">{search.data.items.map((item) => <li key={item.id} className="py-3 text-sm"><Link className="font-medium text-brand underline" to={`/victims/${item.id}`}>{item.victim_ref}</Link><span className="ml-2 text-ink-muted">{item.full_name ?? "Personal details restricted"}</span>{item.links?.length ? <span className="ml-2 text-ink-muted">· {item.links.length} linked incidents</span> : null}</li>)}</ul><Pagination page={search.data.page} pageSize={search.data.page_size} total={search.data.total} onChange={(next) => { setPage(next); search.mutate(next); }} /></> : <EmptyState title="No victim found" description="No victim matched the permitted search." />}
    </Card>}
    {search.data?.kind === "indicator" && <Card title="Historical indicator result">
      {search.data.found ? <div className="space-y-3 text-sm"><p><strong>{search.data.indicator_type}</strong> · {search.data.value ?? "Value restricted"} · {search.data.incident_count} related incident(s)</p><p className="text-ink-muted">First observed: {dateText(search.data.first_observed_date)} · Last observed: {dateText(search.data.last_observed_date)}</p>
        {search.data.indicator_id && <Link className="text-brand underline" to={`/indicators/${search.data.indicator_id}`}>Open indicator history</Link>}
        {!search.data.indicator_id && <p className="text-xs text-ink-muted">This exact value appears in a profile record; a reusable indicator profile has not been created.</p>}
        <div><h3 className="font-semibold">Related incidents</h3>{search.data.incident_links.length ? <ul className="mt-1 space-y-2">{search.data.incident_links.map((item) => <li key={item.id}><Link className="text-brand underline" to={`/incidents/${item.id}`}>{item.incident_ref}</Link><div className="mt-1 flex flex-wrap gap-1">{(item.relationship_sources.length ? item.relationship_sources : ["Recorded historical link"]).map((source) => <span key={source} className="rounded bg-surface-alt px-2 py-0.5 text-xs text-ink-muted">{relationshipLabel(source)}</span>)}</div></li>)}</ul> : <p className="text-ink-muted">No related incidents are available to your role.</p>}</div>
        {search.data.entities.length > 0 && <div><h3 className="font-semibold">Associated people and organizations</h3><ul className="mt-1 flex flex-wrap gap-x-4">{search.data.entities.map((item) => <li key={item.id}><Link className="text-brand underline" to={`/entities/${item.id}`}>{item.entity_ref}</Link></li>)}</ul></div>}
        {search.data.victim_profiles.length > 0 && <div><h3 className="font-semibold">Associated victims</h3><ul className="mt-1 flex flex-wrap gap-x-4">{search.data.victim_profiles.map((item) => <li key={item.id}><Link className="text-brand underline" to={`/victims/${item.id}`}>{item.victim_ref}</Link></li>)}</ul></div>}
        <p className="text-xs text-ink-muted">This is a recorded historical association, not a finding of wrongdoing.</p>
      </div> : <EmptyState title="No historical match" description="No value of this type matched the exact search." />}
    </Card>}
  </div>;
}
