import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, FileUp, Plus, Search } from "lucide-react";
import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { EmptyState, ErrorState, inputClass, LoadingState, PageHeader, Pagination, StatusBadge } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { incidentApi, moneyText } from "../lib/incidents";
import { useAuth } from "../lib/auth";

const PAGE_SIZE = 20;
const SEVERITIES = ["Low", "Medium", "High", "Critical"];

interface ImportPreview {
  total_rows: number;
  valid_rows: number;
  invalid_rows: number;
  currency_override: string | null;
  ignored_columns: string[];
  rows: { row: number; incident_id: string | null; detection_date: string | null; fraud_category: string | null; fraud_type: string | null; severity: string | null; financial_loss: string | null; amount_recovered: string | null; net_loss: string | null; currency: string | null; status: string | null }[];
  issues: { row: number; incident_id: string | null; message: string }[];
}

export default function IncidentRegistry() {
  const { can } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const initialSearch = searchParams.get("search") ?? "";
  const queryClient = useQueryClient();
  const [searchDraft, setSearchDraft] = useState(initialSearch);
  const [search, setSearch] = useState(initialSearch);
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [typeId, setTypeId] = useState("");
  const [severity, setSeverity] = useState("");
  const [statusId, setStatusId] = useState("");
  const [channel, setChannel] = useState("");
  const [branchId, setBranchId] = useState("");
  const [sortBy, setSortBy] = useState("date_detected");
  const [sortOrder, setSortOrder] = useState("desc");
  const [page, setPage] = useState(1);
  const [importFile, setImportFile] = useState<File | null>(null);
  const [currencyOverride, setCurrencyOverride] = useState("");
  const [importPreview, setImportPreview] = useState<ImportPreview | null>(null);
  const [importError, setImportError] = useState("");
  const [importResult, setImportResult] = useState<number | null>(null);
  const [importBusy, setImportBusy] = useState(false);
  const [acceptIgnoredColumns, setAcceptIgnoredColumns] = useState(false);
  const [confirmImport, setConfirmImport] = useState(false);

  const categories = useQuery({ queryKey: ["incident-categories"], queryFn: incidentApi.categories });
  const statuses = useQuery({ queryKey: ["incident-statuses"], queryFn: incidentApi.statuses });
  const channels = useQuery({ queryKey: ["incident-channels"], queryFn: incidentApi.channels });
  const branches = useQuery({ queryKey: ["incident-branches"], queryFn: async () => (await api.get<{ id: string; name: string }[]>("/reference/branches")).data });
  const types = useQuery({ queryKey: ["incident-types", categoryId], queryFn: () => incidentApi.types(categoryId), enabled: !!categoryId });
  const invalidDateRange = Boolean(dateFrom && dateTo && dateFrom > dateTo);
  const params: Record<string, string | number> = { page, page_size: PAGE_SIZE, sort_by: sortBy, sort_order: sortOrder };
  if (search.trim()) params.search = search.trim();
  if (dateFrom) params.date_from = dateFrom;
  if (dateTo) params.date_to = dateTo;
  if (categoryId) params.category_id = categoryId;
  if (typeId) params.type_id = typeId;
  if (severity) params.severity = severity;
  if (statusId) params.status_id = statusId;
  if (channel) params.channel = channel;
  if (branchId && branchId !== "__unassigned") params.branch_id = branchId;
  if (branchId === "__unassigned") params.branch_unassigned = "true";
  const incidents = useQuery({
    queryKey: ["incidents", params],
    queryFn: () => incidentApi.list(params),
    enabled: !invalidDateRange,
    placeholderData: (previous) => previous,
  });

  const reset = () => {
    setSearch(""); setSearchDraft(""); setDateFrom(""); setDateTo(""); setCategoryId(""); setTypeId("");
    setSeverity(""); setStatusId(""); setChannel(""); setBranchId(""); setPage(1);
    setSearchParams({});
  };
  const loadError = incidents.error ?? categories.error ?? statuses.error ?? channels.error ?? branches.error;

  const importForm = () => {
    const data = new FormData();
    if (importFile) data.append("file", importFile);
    if (currencyOverride.trim()) data.append("currency_override", currencyOverride.trim());
    return data;
  };
  const previewImport = async () => {
    if (!importFile) return;
    setImportBusy(true); setImportError(""); setImportResult(null); setImportPreview(null);
    try {
      const response = await api.post<ImportPreview>("/incidents/import/preview", importForm());
      setImportPreview(response.data);
    } catch (error) { setImportError(errorMessage(error)); }
    finally { setImportBusy(false); }
  };
  const commitImport = async () => {
    if (!importFile || !importPreview || importPreview.invalid_rows || !confirmImport) return;
    setImportBusy(true); setImportError("");
    const data = importForm();
    data.append("accept_ignored_columns", String(acceptIgnoredColumns));
    try {
      const response = await api.post<{ imported_count: number }>("/incidents/import", data);
      setImportResult(response.data.imported_count);
      setImportFile(null); setImportPreview(null); setConfirmImport(false); setAcceptIgnoredColumns(false);
      void queryClient.invalidateQueries({ queryKey: ["incidents"] });
      void queryClient.invalidateQueries({ queryKey: ["dash-summary"] });
      void queryClient.invalidateQueries({ queryKey: ["dash-charts"] });
      void queryClient.invalidateQueries({ queryKey: ["dash-recent"] });
      void queryClient.invalidateQueries({ queryKey: ["dash-work-queues"] });
    } catch (error) { setImportError(errorMessage(error)); }
    finally { setImportBusy(false); }
  };

  return (
    <div>
      <PageHeader
        title="Incident Registry"
        description="Search and review registered incidents."
        actions={can("incident.create") ? <Link to="/incidents/new" className="inline-flex items-center gap-2 rounded-md bg-brand px-4 py-2 text-sm font-semibold text-ink-strong hover:bg-brand/90"><Plus size={16} /> Register incident</Link> : undefined}
      />

      <HistoricalSearchPanel can={can} />

      {can("incident.create") && <details className="mb-5 rounded-lg border border-line bg-white">
        <summary className="flex cursor-pointer items-center gap-2 px-4 py-3 text-sm font-semibold text-ink-strong"><FileUp size={17} aria-hidden /> Import historical Excel records</summary>
        <div className="space-y-4 border-t border-line p-4">
          <p className="max-w-4xl text-sm text-ink-muted">Upload earlier incidents from Excel or CSV. Original Incident IDs and registrar names are retained, and your account is recorded as the importer. Review the results before importing.</p>
          <div className="grid gap-3 md:grid-cols-[minmax(16rem,2fr)_minmax(12rem,1fr)_auto] md:items-end">
            <label className="text-sm font-medium text-ink">Excel or CSV file<input type="file" accept=".xlsx,.csv" className={`${inputClass} mt-1`} onChange={(event) => { setImportFile(event.target.files?.[0] ?? null); setImportPreview(null); setImportResult(null); setImportError(""); setConfirmImport(false); setAcceptIgnoredColumns(false); }} /></label>
            <label className="text-sm font-medium text-ink">Default currency for blank rows<input value={currencyOverride} onChange={(event) => setCurrencyOverride(event.target.value.toUpperCase())} maxLength={3} pattern="[A-Za-z]{3}" placeholder="Three-letter currency code" className={`${inputClass} mt-1`} /></label>
            <button type="button" onClick={() => void previewImport()} disabled={!importFile || importBusy} className="inline-flex items-center justify-center gap-2 rounded-md border border-line px-4 py-2 text-sm font-medium text-ink disabled:opacity-50"><Search size={16} aria-hidden />{importBusy ? "Checking file" : "Preview import"}</button>
          </div>
          <p className="text-xs text-ink-muted">Include a currency for each row when the file contains multiple currencies. Dates, reference values, and financial calculations are checked; duplicate Incident IDs are not imported.</p>
          {importError && <ErrorState message={importError} />}
          {importResult !== null && <div role="status" className="flex items-center gap-2 rounded-md border border-success/30 bg-success/5 p-3 text-sm text-success"><CheckCircle2 size={17} aria-hidden />Imported {importResult} historical incident{importResult === 1 ? "" : "s"}. <button type="button" className="ml-auto underline" onClick={() => { setSearch(""); setPage(1); }}>View registry</button></div>}
          {importPreview && <div className="space-y-3" aria-live="polite">
            <div className="flex flex-wrap gap-x-5 gap-y-1 text-sm"><span><strong>{importPreview.valid_rows}</strong> valid</span><span><strong className={importPreview.invalid_rows ? "text-danger" : ""}>{importPreview.invalid_rows}</strong> invalid</span><span>{importPreview.total_rows} rows scanned</span></div>
            {importPreview.ignored_columns.length > 0 && <label className="flex items-start gap-2 rounded-md border border-warning/30 bg-warning/5 p-3 text-sm"><input type="checkbox" checked={acceptIgnoredColumns} onChange={(event) => setAcceptIgnoredColumns(event.target.checked)} className="mt-0.5 accent-brand" /><span>These columns are not part of the incident registry and will be ignored: <strong>{importPreview.ignored_columns.join(", ")}</strong>. I have reviewed and approve ignoring them.</span></label>}
            <div className="overflow-x-auto rounded-md border border-line"><table className="w-full min-w-[850px] text-left text-xs"><thead className="bg-surface-alt uppercase text-ink-muted"><tr>{["Source row", "Incident ID", "Detection date", "Category / type", "Severity", "Loss", "Recovered", "Net loss", "Currency", "Status"].map((title) => <th key={title} className="px-3 py-2 font-medium">{title}</th>)}</tr></thead><tbody>{importPreview.rows.map((row) => <tr key={row.row} className="border-t border-line"><td className="px-3 py-2">{row.row}</td><td className="whitespace-nowrap px-3 py-2 font-medium">{row.incident_id ?? "—"}</td><td className="px-3 py-2">{row.detection_date ?? "—"}</td><td className="px-3 py-2">{row.fraud_category ?? "—"}{row.fraud_type ? ` / ${row.fraud_type}` : ""}</td><td className="px-3 py-2">{row.severity ?? "Not specified"}</td><td className="px-3 py-2 text-right">{row.financial_loss ?? "—"}</td><td className="px-3 py-2 text-right">{row.amount_recovered ?? "—"}</td><td className="px-3 py-2 text-right">{row.net_loss ?? "—"}</td><td className="px-3 py-2">{row.currency ?? "—"}</td><td className="px-3 py-2">{row.status ?? "—"}</td></tr>)}</tbody></table></div>
            {importPreview.total_rows > importPreview.rows.length && <p className="text-xs text-ink-muted">Showing the first {importPreview.rows.length} rows only. All {importPreview.total_rows} rows are validated.</p>}
            {importPreview.issues.length > 0 && <div className="max-h-48 overflow-y-auto rounded-md border border-danger/30 p-3"><h3 className="text-sm font-semibold text-danger">Resolve row issues and preview again</h3><ul className="mt-2 space-y-1 text-xs text-ink">{importPreview.issues.map((issue, index) => <li key={`${issue.row}-${index}`}>Row {issue.row}{issue.incident_id ? ` (${issue.incident_id})` : ""}: {issue.message}</li>)}</ul>{importPreview.invalid_rows > importPreview.issues.length && <p className="mt-2 text-xs text-ink-muted">Additional issues not shown.</p>}</div>}
            {importPreview.valid_rows > 0 && importPreview.invalid_rows === 0 && <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-3"><label className="flex items-center gap-2 text-sm text-ink"><input type="checkbox" checked={confirmImport} onChange={(event) => setConfirmImport(event.target.checked)} className="accent-brand" />I confirm these {importPreview.valid_rows} historical records should be added.</label><button type="button" onClick={() => void commitImport()} disabled={!confirmImport || importBusy || (importPreview.ignored_columns.length > 0 && !acceptIgnoredColumns)} className="rounded-md bg-brand px-4 py-2 text-sm font-semibold text-ink-strong disabled:opacity-50">{importBusy ? "Importing records" : `Import ${importPreview.valid_rows} incidents`}</button></div>}
          </div>}
        </div>
      </details>}

      <form onSubmit={(event) => { event.preventDefault(); const value = searchDraft.trim(); setSearch(value); setPage(1); setSearchParams(value ? { search: value } : {}); }} className="mb-5 grid gap-3 rounded-lg border border-line bg-white p-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="relative lg:col-span-2">
          <label htmlFor="search" className="mb-1 block text-xs font-medium text-ink-muted">Search</label>
          <Search size={16} aria-hidden className="absolute left-3 top-9 text-ink-muted" />
          <input id="search" value={searchDraft} onChange={(event) => setSearchDraft(event.target.value)} placeholder="Incident ID, EFM Alert ID, or description" className={`${inputClass} pl-9`} />
        </div>
        <div><label htmlFor="from" className="mb-1 block text-xs font-medium text-ink-muted">Detection date from</label><input id="from" type="date" value={dateFrom} onChange={(event) => { setDateFrom(event.target.value); setPage(1); }} className={inputClass} /></div>
        <div><label htmlFor="to" className="mb-1 block text-xs font-medium text-ink-muted">Detection date to</label><input id="to" type="date" value={dateTo} onChange={(event) => { setDateTo(event.target.value); setPage(1); }} className={inputClass} /></div>
        <div><label htmlFor="category" className="mb-1 block text-xs font-medium text-ink-muted">Fraud category</label><select id="category" value={categoryId} onChange={(event) => { setCategoryId(event.target.value); setTypeId(""); setPage(1); }} className={inputClass}><option value="">All categories</option>{categories.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></div>
        <div><label htmlFor="type" className="mb-1 block text-xs font-medium text-ink-muted">Fraud type</label><select id="type" value={typeId} disabled={!categoryId} onChange={(event) => { setTypeId(event.target.value); setPage(1); }} className={inputClass}><option value="">All types</option>{types.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></div>
        <div><label htmlFor="severity" className="mb-1 block text-xs font-medium text-ink-muted">Severity</label><select id="severity" value={severity} onChange={(event) => { setSeverity(event.target.value); setPage(1); }} className={inputClass}><option value="">All severities</option>{SEVERITIES.map((item) => <option key={item}>{item}</option>)}</select></div>
        <div><label htmlFor="status" className="mb-1 block text-xs font-medium text-ink-muted">Status</label><select id="status" value={statusId} onChange={(event) => { setStatusId(event.target.value); setPage(1); }} className={inputClass}><option value="">All statuses</option>{statuses.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></div>
        <div><label htmlFor="channel" className="mb-1 block text-xs font-medium text-ink-muted">Channel</label><select id="channel" value={channel} onChange={(event) => { setChannel(event.target.value); setPage(1); }} className={inputClass}><option value="">All channels</option>{channels.data?.map((item) => <option key={item}>{item}</option>)}</select></div>
        <div><label htmlFor="branch" className="mb-1 block text-xs font-medium text-ink-muted">Responsible branch</label><select id="branch" value={branchId} onChange={(event) => { setBranchId(event.target.value); setPage(1); }} className={inputClass}><option value="">All branches</option><option value="__unassigned">Not specified</option>{branches.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></div>
        <div><label htmlFor="sort" className="mb-1 block text-xs font-medium text-ink-muted">Sort by</label><select id="sort" value={sortBy} onChange={(event) => { setSortBy(event.target.value); setPage(1); }} className={inputClass}><option value="date_detected">Detection date</option><option value="incident_ref">Incident ID</option><option value="severity">Severity</option><option value="financial_loss">Financial loss</option><option value="status">Status</option><option value="created_at">Registration time</option></select></div>
        <div className="flex items-end gap-2"><label htmlFor="sort-order" className="sr-only">Sort order</label><select id="sort-order" value={sortOrder} onChange={(event) => { setSortOrder(event.target.value); setPage(1); }} className={inputClass}><option value="desc">Descending</option><option value="asc">Ascending</option></select><button type="button" onClick={reset} className="shrink-0 rounded-md border border-line px-3 py-2 text-sm text-ink hover:bg-surface-alt">Reset</button></div>
      </form>

      {invalidDateRange && <p role="alert" className="-mt-3 mb-4 text-sm text-danger">The start date must be on or before the end date.</p>}

      {invalidDateRange ? <div className="rounded-lg border border-line bg-white"><EmptyState title="Update the date range" description="Choose a start date on or before the end date to view results." /></div> : loadError ? <ErrorState message={errorMessage(loadError)} onRetry={() => void incidents.refetch()} /> : incidents.isLoading || !incidents.data ? <LoadingState label="Loading incidents" /> : incidents.data.items.length === 0 ? <div className="rounded-lg border border-line bg-white"><EmptyState title="No incidents found" description="Try changing your filters or register an incident." /></div> : (
        <section className="overflow-hidden rounded-lg border border-line bg-white">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[1300px] text-left text-sm">
              <thead className="bg-surface-alt text-xs uppercase text-ink-muted"><tr>
                {["Incident ID", "Detection Date", "Channel", "Fraud Category", "Fraud Type", "Severity", "Brief Description", "Responsible Branch", "Financial Loss", "Recovered", "Net Loss", "Status", "Registered By"].map((label) => <th key={label} scope="col" className="px-3 py-3 font-medium">{label}</th>)}
              </tr></thead>
              <tbody>{incidents.data.items.map((item) => <tr key={item.id} className="border-t border-line hover:bg-surface/70">
                <td className="whitespace-nowrap px-3 py-3 font-medium"><Link to={`/incidents/${item.id}`} className="text-ink-strong underline-offset-2 hover:underline">{item.incident_ref}</Link></td>
                <td className="whitespace-nowrap px-3 py-3">{item.date_detected}</td><td className="px-3 py-3">{item.channel ?? "—"}</td>
                <td className="px-3 py-3">{item.fraud_category}</td><td className="px-3 py-3">{item.fraud_type ?? "—"}</td>
                <td className="px-3 py-3">{item.severity ?? "—"}</td><td className="max-w-xs truncate px-3 py-3" title={item.brief_description}>{item.brief_description}</td><td className="px-3 py-3">{item.responsible_branch ?? "Not specified"}</td>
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

type SearchPermission = (permission: string) => boolean;
type SearchResult =
  | { kind: "incident"; items: { id: string; incident_ref: string; brief_description: string; status: string }[] }
  | { kind: "entity"; items: { id: string; entity_ref: string; entity_type: string; full_name: string | null; association_status: string; incident_count: number }[] }
  | { kind: "victim"; items: { id: string; victim_ref: string; full_name: string | null }[] }
  | { kind: "indicator"; found: boolean; indicator_type: string; value: string | null; incident_refs: string[]; incident_links: { id: string; incident_ref: string }[]; incident_count: number };

function HistoricalSearchPanel({ can }: { can: SearchPermission }) {
  const [kind, setKind] = useState("incident");
  const [value, setValue] = useState("");
  const [indicatorType, setIndicatorType] = useState("Bank Account");
  const search = useMutation({
    mutationFn: async (): Promise<SearchResult> => {
      if (kind === "incident") {
        const result = (await api.get<{ items: Extract<SearchResult, { kind: "incident" }>['items'] }>("/incidents", { params: { search: value.trim(), page: 1, page_size: 10 } })).data;
        return { kind, items: result.items };
      }
      if (kind === "entity") {
        const response = can("entity.sensitive.view")
          ? await api.post<{ items: Extract<SearchResult, { kind: "entity" }>['items'] }>("/entities/search", { value: value.trim() }, { params: { page: 1, page_size: 10 } })
          : await api.get<{ items: Extract<SearchResult, { kind: "entity" }>['items'] }>("/entities", { params: { search: value.trim(), page: 1, page_size: 10 } });
        return { kind, items: response.data.items };
      }
      if (kind === "victim") {
        const response = can("victim.search")
          ? await api.post<{ items: Extract<SearchResult, { kind: "victim" }>['items'] }>("/victims/search", { value: value.trim() }, { params: { page: 1, page_size: 10 } })
          : await api.get<{ items: Extract<SearchResult, { kind: "victim" }>['items'] }>("/victims", { params: { search: value.trim(), page: 1, page_size: 10 } });
        return { kind, items: response.data.items };
      }
      const response = await api.post<Extract<SearchResult, { kind: "indicator" }>>("/indicators/search", { indicator_type: indicatorType, value: value.trim() });
      return response.data;
    },
  });
  const placeholder = kind === "incident" ? "Incident ID, Clari5 alert reference, or description"
    : kind === "entity" ? can("entity.sensitive.view") ? "Exact name, alias, or identifier" : "Entity reference"
      : kind === "victim" ? can("victim.search") ? "Exact customer, account, phone, or email reference" : "Victim reference"
        : "Exact recorded indicator value";

  return <section className="mb-5 rounded-lg border border-line bg-white p-4">
    <div className="mb-3">
      <h2 className="text-sm font-semibold text-ink-strong">Search historical records</h2>
      <p className="mt-1 text-xs text-ink-muted">Choose a record type. Sensitive identifiers use exact protected matching and are never searched as partial text.</p>
    </div>
    <form onSubmit={(event) => { event.preventDefault(); if (value.trim()) search.mutate(); }} className="grid gap-3 sm:grid-cols-[minmax(10rem,1fr)_minmax(15rem,2fr)_auto]">
      <label className="text-sm">Record type<select className={`${inputClass} mt-1`} value={kind} onChange={(event) => { search.reset(); setKind(event.target.value); }}>
        <option value="incident">Incident</option>
        {can("entity.view") && <option value="entity">People and organizations</option>}
        {(can("victim.view") || can("victim.search")) && <option value="victim">Victim</option>}
        {can("indicator.search") && <option value="indicator">Identifier or indicator</option>}
      </select></label>
      {kind === "indicator" ? <>
        <label className="text-sm">Indicator type<select className={`${inputClass} mt-1`} value={indicatorType} onChange={(event) => setIndicatorType(event.target.value)}>{["Bank Account", "Beneficiary Account", "Telephone Number", "Email Address", "Device Identifier", "IP Address", "Digital Wallet", "Card Reference", "Transaction Reference", "Merchant Identifier", "Other"].map((item) => <option key={item}>{item}</option>)}</select></label>
        <label className="text-sm sm:col-span-2">Exact value<input autoComplete="off" required className={`${inputClass} mt-1`} value={value} onChange={(event) => setValue(event.target.value)} placeholder={placeholder} /></label>
      </> : <label className="text-sm">Search value<input autoComplete="off" required className={`${inputClass} mt-1`} value={value} onChange={(event) => setValue(event.target.value)} placeholder={placeholder} /></label>}
      <button type="submit" className="self-end rounded-md bg-brand px-4 py-2 text-sm font-semibold text-ink-strong disabled:opacity-50" disabled={!value.trim() || search.isPending}>{search.isPending ? "Searching" : "Search"}</button>
    </form>
    {search.error && <div className="mt-3"><ErrorState message={errorMessage(search.error)} /></div>}
    {search.data && <div className="mt-3 rounded-md border border-line bg-surface-alt p-3" aria-live="polite">
      {search.data.kind === "incident" && (search.data.items.length ? <ul className="divide-y divide-line">{search.data.items.map((item) => <li key={item.id} className="py-2 text-sm"><Link className="font-medium text-brand underline" to={`/incidents/${item.id}`}>{item.incident_ref}</Link><span className="ml-2 text-ink-muted">{item.status} · {item.brief_description}</span></li>)}</ul> : <p className="text-sm text-ink-muted">No matching incidents.</p>)}
      {search.data.kind === "entity" && (search.data.items.length ? <ul className="divide-y divide-line">{search.data.items.map((item) => <li key={item.id} className="py-2 text-sm"><Link className="font-medium text-brand underline" to={`/entities/${item.id}`}>{item.entity_ref}</Link><span className="ml-2 text-ink-muted">{item.full_name ?? "Name restricted"} · {item.entity_type} · {item.incident_count} linked incidents · {item.association_status} association</span></li>)}</ul> : <p className="text-sm text-ink-muted">No matching people or organizations.</p>)}
      {search.data.kind === "victim" && (search.data.items.length ? <ul className="divide-y divide-line">{search.data.items.map((item) => <li key={item.id} className="py-2 text-sm"><Link className="font-medium text-brand underline" to={`/victims/${item.id}`}>{item.victim_ref}</Link><span className="ml-2 text-ink-muted">{item.full_name ?? "Personal details restricted"}</span></li>)}</ul> : <p className="text-sm text-ink-muted">No matching victim record.</p>)}
      {search.data.kind === "indicator" && (search.data.found ? <div className="text-sm"><p><strong>{search.data.indicator_type}</strong> · {search.data.value ?? "Value restricted"} · {search.data.incident_count} recorded incident(s)</p><ul className="mt-2 flex flex-wrap gap-3">{search.data.incident_links.map((item) => <li key={item.id}><Link className="text-brand underline" to={`/incidents/${item.id}`}>{item.incident_ref}</Link></li>)}</ul><p className="mt-2 text-xs text-ink-muted">Recorded association only; it does not establish wrongdoing.</p></div> : <p className="text-sm text-ink-muted">No matching historical indicator.</p>)}
    </div>}
  </section>;
}
