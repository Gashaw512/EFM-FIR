import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, FileUp, Plus, Search } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { EmptyState, ErrorState, inputClass, LoadingState, PageHeader, Pagination, StatusBadge } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { dateText, incidentApi, moneyText } from "../lib/incidents";
import { useAuth } from "../lib/auth";

const PAGE_SIZE = 20;
const SEVERITIES = ["Low", "Medium", "High", "Critical"];

interface ImportPreview {
  total_rows: number;
  complete_rows: number;
  incomplete_rows: number;
  rejected_rows: number;
  valid_rows: number;
  invalid_rows: number;
  currency_override: string | null;
  preview_fingerprint: string;
  ignored_columns: string[];
  columns: { source_index: number; header: string; suggested_field: string | null; mapped_field: string | null; confidence: string; populated_rows: number }[];
  available_fields: { name: string; label: string; description: string }[];
  rows: { row: number; incident_id: string | null; detection_date: string | null; fraud_category: string | null; fraud_type: string | null; severity: string | null; financial_loss: string | null; amount_recovered: string | null; net_loss: string | null; currency: string | null; status: string | null; outcome: string; reasons: string[]; missing_fields: string[]; source_values: Record<string, string | null> }[];
  result_rows: ImportPreview["rows"];
  issues: { row: number; incident_id: string | null; message: string }[];
}
interface ImportResult { imported_count: number; complete_count: number; incomplete_count: number; rejected_count: number; incident_ids: string[]; rows: ImportPreview["rows"] }
interface MappingTemplate { name: string; fields: Record<string, string> }

const mappingFingerprint = (mapping: Record<number, string>) => JSON.stringify(Object.entries(mapping).sort(([a], [b]) => Number(a) - Number(b)));
const importOutcomeLabel = (outcome: string) => outcome === "incomplete"
  ? "Accepted – Incomplete"
  : outcome === "rejected" ? "Rejected – Requires Correction" : "Accepted";

export default function IncidentRegistry() {
  const { can, user } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const initialSearch = searchParams.get("search") ?? "";
  const initialStatusId = searchParams.get("status_id") ?? "";
  const queryClient = useQueryClient();
  const [searchDraft, setSearchDraft] = useState(initialSearch);
  const [search, setSearch] = useState(initialSearch);
  const [dateFrom, setDateFrom] = useState(searchParams.get("date_from") ?? "");
  const [dateTo, setDateTo] = useState(searchParams.get("date_to") ?? "");
  const [categoryId, setCategoryId] = useState(searchParams.get("category_id") ?? "");
  const [typeId, setTypeId] = useState(searchParams.get("type_id") ?? "");
  const [severity, setSeverity] = useState(searchParams.get("severity") ?? "");
  const [statusId, setStatusId] = useState(initialStatusId);
  const [channel, setChannel] = useState(searchParams.get("channel") ?? "");
  const [branchId, setBranchId] = useState(searchParams.get("branch_unassigned") === "true" ? "__unassigned" : searchParams.get("branch_id") ?? "");
  const [incompleteImports, setIncompleteImports] = useState(searchParams.get("incomplete_imports") === "true");
  const [sortBy, setSortBy] = useState("date_detected");
  const [sortOrder, setSortOrder] = useState("desc");
  const [page, setPage] = useState(1);
  const [importFile, setImportFile] = useState<File | null>(null);
  const [currencyOverride, setCurrencyOverride] = useState("");
  const [importPreview, setImportPreview] = useState<ImportPreview | null>(null);
  const [importError, setImportError] = useState("");
  const [importResult, setImportResult] = useState<ImportResult | null>(null);
  const [importBusy, setImportBusy] = useState(false);
  const [acceptIgnoredColumns, setAcceptIgnoredColumns] = useState(false);
  const [confirmImport, setConfirmImport] = useState(false);
  const [columnMapping, setColumnMapping] = useState<Record<number, string>>({});
  const [validatedMapping, setValidatedMapping] = useState("");
  const [mappingTemplateName, setMappingTemplateName] = useState("");
  const [mappingTemplates, setMappingTemplates] = useState<MappingTemplate[]>([]);
  const [selectedTemplateName, setSelectedTemplateName] = useState("");
  const templateStorageKey = user ? `efm-fir:incident-import-mappings:${user.id}` : null;
  const [templateStorageReady, setTemplateStorageReady] = useState(false);

  useEffect(() => {
    if (!templateStorageKey) { setMappingTemplates([]); setTemplateStorageReady(false); return; }
    try {
      const parsed: unknown = JSON.parse(localStorage.getItem(templateStorageKey) ?? "[]");
      const valid = Array.isArray(parsed) ? parsed.filter((item): item is MappingTemplate =>
        !!item && typeof item.name === "string" && !!item.fields && typeof item.fields === "object" &&
        Object.entries(item.fields).every(([header, field]) => typeof header === "string" && typeof field === "string"),
      ) : [];
      setMappingTemplates(valid);
    } catch { setMappingTemplates([]); }
    setSelectedTemplateName("");
    setTemplateStorageReady(true);
  }, [templateStorageKey]);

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
  if (incompleteImports) params.incomplete_imports = "true";
  const incidents = useQuery({
    queryKey: ["incidents", params],
    queryFn: () => incidentApi.list(params),
    enabled: !invalidDateRange,
    placeholderData: (previous) => incompleteImports ? undefined : previous,
  });

  const reset = () => {
    setSearch(""); setSearchDraft(""); setDateFrom(""); setDateTo(""); setCategoryId(""); setTypeId("");
    setSeverity(""); setStatusId(""); setChannel(""); setBranchId(""); setIncompleteImports(false); setPage(1);
    setSearchParams({});
  };
  const loadError = incidents.error ?? categories.error ?? statuses.error ?? channels.error ?? branches.error;

  const importForm = () => {
    const data = new FormData();
    if (importFile) data.append("file", importFile);
    if (currencyOverride.trim()) data.append("currency_override", currencyOverride.trim());
    if (Object.keys(columnMapping).length) data.append("column_mapping", JSON.stringify(columnMapping));
    return data;
  };
  const previewImport = async () => {
    if (!importFile) return;
    setImportBusy(true); setImportError(""); setImportResult(null); setValidatedMapping(""); setConfirmImport(false);
    try {
      const response = await api.post<ImportPreview>("/incidents/import/preview", importForm());
      setImportPreview(response.data);
      const selected = Object.fromEntries(response.data.columns.map((column) => [column.source_index, column.mapped_field ?? ""]));
      setColumnMapping(selected);
      setValidatedMapping(mappingFingerprint(selected));
      setAcceptIgnoredColumns(false);
    } catch (error) { setImportError(errorMessage(error)); }
    finally { setImportBusy(false); }
  };
  const commitImport = async () => {
    if (!importFile || !importPreview || importPreview.valid_rows === 0 || !confirmImport || validatedMapping !== mappingFingerprint(columnMapping)) return;
    setImportBusy(true); setImportError("");
    const data = importForm();
    data.append("accept_ignored_columns", String(acceptIgnoredColumns));
    data.append("preview_fingerprint", importPreview.preview_fingerprint);
    try {
      const response = await api.post<ImportResult>("/incidents/import", data);
      setImportResult(response.data);
      setImportFile(null); setImportPreview(null); setConfirmImport(false); setAcceptIgnoredColumns(false);
      void queryClient.invalidateQueries({ queryKey: ["incidents"] });
      void queryClient.invalidateQueries({ queryKey: ["dash-summary"] });
      void queryClient.invalidateQueries({ queryKey: ["dash-charts"] });
      void queryClient.invalidateQueries({ queryKey: ["dash-recent"] });
      void queryClient.invalidateQueries({ queryKey: ["dash-work-queues"] });
    } catch (error) { setImportError(errorMessage(error)); }
    finally { setImportBusy(false); }
  };
  const downloadImportSummary = (rows: ImportPreview["result_rows"], prefix = "import-results") => {
    const safeCell = (value: string) => {
      const protectedValue = /^[\s\u0000-\u001f]*[=+@\-]/.test(value) ? `'${value}` : value;
      return `"${protectedValue.replace(/"/g, '""')}"`;
    };
    const lines = [
      ["Excel Row", "Incident Registry ID", "Outcome", "Missing Fields", "Reasons"],
      ...rows.map((row) => [String(row.row), row.incident_id ?? "", importOutcomeLabel(row.outcome), row.missing_fields.join("; "), row.reasons.join("; ")]),
    ];
    const csv = `\uFEFF${lines.map((line) => line.map(safeCell).join(",")).join("\r\n")}`;
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `efm-fir-${prefix}-${new Date().toISOString().slice(0, 10)}.csv`;
    anchor.click();
    URL.revokeObjectURL(url);
  };
  const saveMappingTemplate = () => {
    if (!templateStorageReady || !templateStorageKey || !importPreview || !mappingTemplateName.trim()) return;
    const fields = Object.fromEntries(importPreview.columns.map((column) => [column.header, columnMapping[column.source_index] ?? ""]));
    const next = [...mappingTemplates.filter((item) => item.name !== mappingTemplateName.trim()), { name: mappingTemplateName.trim(), fields }];
    try {
      localStorage.setItem(templateStorageKey, JSON.stringify(next));
      setMappingTemplates(next);
      setSelectedTemplateName(mappingTemplateName.trim());
      setMappingTemplateName("");
      setImportError("");
    } catch { setImportError("The mapping template could not be saved in this browser. You can still map and import this workbook."); }
  };
  const removeMappingTemplate = () => {
    if (!templateStorageKey || !selectedTemplateName) return;
    const next = mappingTemplates.filter((item) => item.name !== selectedTemplateName);
    try {
      localStorage.setItem(templateStorageKey, JSON.stringify(next));
      setMappingTemplates(next);
      setSelectedTemplateName("");
    } catch { setImportError("The saved mapping template could not be removed from this browser."); }
  };

  return (
    <div>
      <PageHeader
        title="Incident Registry"
        description="Register, update, and find fraud incidents. Open an incident to review its linked victims, people, organizations, indicators, and history."
        actions={<div className="flex flex-wrap gap-2"><Link to="/intelligence" className="rounded-md border border-line px-3 py-2 text-sm font-medium text-ink hover:bg-surface-alt">Search historical records</Link>{can("incident.create") && <Link to="/incidents/new" className="inline-flex items-center gap-2 rounded-md bg-brand px-4 py-2 text-sm font-semibold text-ink-strong hover:bg-brand/90"><Plus size={16} /> Register incident</Link>}</div>}
      />

      {can("incident.create") && <details className="mb-5 rounded-lg border border-line bg-white">
        <summary className="flex cursor-pointer items-center gap-2 px-4 py-3 text-sm font-semibold text-ink-strong"><FileUp size={17} aria-hidden /> Import historical Excel records</summary>
        <div className="space-y-4 border-t border-line p-4">
          <p className="max-w-4xl text-sm text-ink-muted">Upload earlier incidents from Excel or CSV. Original Incident IDs and registrar names are retained, and your account is recorded as the importer. Review the results before importing.</p>
          <div className="grid gap-3 md:grid-cols-[minmax(16rem,2fr)_minmax(12rem,1fr)_auto] md:items-end">
            <label className="text-sm font-medium text-ink">Excel or CSV file<input type="file" accept=".xlsx,.csv" className={`${inputClass} mt-1`} onChange={(event) => { setImportFile(event.target.files?.[0] ?? null); setImportPreview(null); setImportResult(null); setImportError(""); setConfirmImport(false); setAcceptIgnoredColumns(false); setColumnMapping({}); setValidatedMapping(""); }} /></label>
            <label className="text-sm font-medium text-ink">Optional currency for blank currency cells<input value={currencyOverride} onChange={(event) => { setCurrencyOverride(event.target.value.toUpperCase()); setValidatedMapping(""); setConfirmImport(false); }} maxLength={3} pattern="[A-Za-z]{3}" placeholder="Leave blank to preserve as unknown" className={`${inputClass} mt-1`} /></label>
            <button type="button" onClick={() => void previewImport()} disabled={!importFile || importBusy} className="inline-flex items-center justify-center gap-2 rounded-md border border-line px-4 py-2 text-sm font-medium text-ink disabled:opacity-50"><Search size={16} aria-hidden />{importBusy ? "Checking file" : "Preview import"}</button>
          </div>
          <p className="text-xs text-ink-muted">Use a currency on each row for multi-currency files. A blank currency remains unknown unless you deliberately provide a one-currency override. Missing dates and amounts are preserved; malformed values and unsupported references are rejected.</p>
          {importError && <ErrorState message={importError} />}
          {importResult !== null && <div role="status" className="space-y-2 rounded-md border border-success/30 bg-success/5 p-3 text-sm text-ink"><p className="flex items-center gap-2 font-semibold text-success"><CheckCircle2 size={17} aria-hidden />Import completed</p><p>{importResult.complete_count} complete · {importResult.incomplete_count} incomplete · {importResult.rejected_count} rejected · {importResult.imported_count} added</p>{importResult.rows.some((row) => row.outcome === "rejected") && <ul className="max-h-36 list-inside list-disc overflow-y-auto text-xs">{importResult.rows.filter((row) => row.outcome === "rejected").map((row) => <li key={row.row}>Excel row {row.row}{row.incident_id ? ` (${row.incident_id})` : ""}: {row.reasons.join("; ")}</li>)}</ul>}<div className="flex gap-4"><button type="button" className="underline" onClick={() => downloadImportSummary(importResult.rows)}>Download import results</button><button type="button" className="underline" onClick={() => { setIncompleteImports(false); setSearch(""); setSearchDraft(""); setPage(1); }}>View registry</button>{importResult.incomplete_count > 0 && <button type="button" className="underline" onClick={() => { setIncompleteImports(true); setSearch(""); setSearchDraft(""); setPage(1); }}>Review incomplete imports</button>}</div></div>}
          {importPreview && <div className="space-y-3" aria-live="polite">
            <section className="space-y-3 rounded-md border border-line p-3" aria-label="Excel column mapping">
              <div><h3 className="text-sm font-semibold text-ink-strong">Match Excel columns to incident fields</h3><p className="mt-1 text-xs text-ink-muted">Suggested matches are based on column headings. Review every populated source column. Unmapped columns will only be excluded after you explicitly confirm.</p></div>
              {mappingTemplates.length > 0 && <div className="flex flex-wrap items-end gap-2"><label className="block max-w-sm text-xs font-medium text-ink">Saved mapping template<select value={selectedTemplateName} className={`${inputClass} mt-1`} onChange={(event) => { const name = event.target.value; const template = mappingTemplates.find((item) => item.name === name); setSelectedTemplateName(name); if (!template || !importPreview) return; const next = Object.fromEntries(importPreview.columns.map((column) => [column.source_index, template.fields[column.header] ?? ""])); setColumnMapping(next); setValidatedMapping(""); setConfirmImport(false); setAcceptIgnoredColumns(false); }}><option value="">Choose a saved template</option>{mappingTemplates.map((item) => <option key={item.name} value={item.name}>{item.name}</option>)}</select></label><button type="button" disabled={!selectedTemplateName} className="rounded-md border border-line px-3 py-2 text-xs disabled:opacity-50" onClick={removeMappingTemplate}>Remove template</button></div>}
              <div className="overflow-x-auto rounded-md border border-line"><table className="w-full min-w-[650px] text-left text-xs"><thead className="bg-surface-alt uppercase text-ink-muted"><tr>{["Excel column", "Suggested match", "EFM-FIR field", "Source values"].map((label) => <th key={label} className="px-3 py-2 font-medium">{label}</th>)}</tr></thead><tbody>{importPreview.columns.map((column) => { const selectedField = importPreview.available_fields.find((field) => field.name === columnMapping[column.source_index]); return <tr key={column.source_index} className="border-t border-line"><td className="px-3 py-2 font-medium">{column.header}</td><td className="px-3 py-2">{column.suggested_field ? importPreview.available_fields.find((field) => field.name === column.suggested_field)?.label : column.confidence === "ambiguous" ? "Multiple columns suggest the same field" : "No confident match"}{column.confidence === "high" && <span className="ml-1 text-success">Suggested</span>}</td><td className="px-3 py-2"><select aria-label={`Map Excel column ${column.header}`} value={columnMapping[column.source_index] ?? ""} onChange={(event) => { setColumnMapping((current) => ({ ...current, [column.source_index]: event.target.value })); setValidatedMapping(""); setConfirmImport(false); setAcceptIgnoredColumns(false); }} className={`${inputClass} min-w-52`}><option value="">Do not import this column</option>{importPreview.available_fields.map((field) => <option key={field.name} value={field.name}>{field.label}</option>)}</select>{selectedField && <span className="mt-1 block max-w-sm text-[11px] text-ink-muted">{selectedField.description}</span>}</td><td className="px-3 py-2">{column.populated_rows} populated rows</td></tr>; })}</tbody></table></div>
              {(() => { const used = new Set(Object.values(columnMapping).filter(Boolean)); const absent = importPreview.available_fields.filter((field) => !used.has(field.name)); return <p className="text-xs text-ink-muted">EFM-FIR fields with no mapped source column: {absent.length ? absent.map((field) => field.label).join(", ") : "None"}. Missing source information remains subject to the existing incomplete-import rules.</p>; })()}
              <div className="flex flex-wrap items-end gap-2"><label className="text-xs font-medium text-ink">Save mapping on this browser for your account<input value={mappingTemplateName} onChange={(event) => setMappingTemplateName(event.target.value)} maxLength={60} placeholder="e.g. Previous incident register" className={`${inputClass} mt-1`} /></label><button type="button" disabled={!templateStorageReady || !mappingTemplateName.trim()} className="rounded-md border border-line px-3 py-2 text-xs disabled:opacity-50" onClick={saveMappingTemplate}>Save template</button><button type="button" disabled={importBusy} className="rounded-md bg-brand px-3 py-2 text-xs font-semibold text-ink-strong disabled:opacity-50" onClick={() => void previewImport()}>{validatedMapping === mappingFingerprint(columnMapping) ? "Validate mapped data again" : "Preview mapped data"}</button><span className="text-[11px] text-ink-muted">Templates are not shared across users or devices.</span></div>
              {validatedMapping !== mappingFingerprint(columnMapping) && <p role="status" className="text-xs text-warning">The mapping has changed. Preview mapped data again before importing.</p>}
            </section>
            <div className="flex flex-wrap gap-x-5 gap-y-1 text-sm"><span><strong>{importPreview.complete_rows}</strong> complete</span><span><strong>{importPreview.incomplete_rows}</strong> incomplete</span><span><strong className={importPreview.rejected_rows ? "text-danger" : ""}>{importPreview.rejected_rows}</strong> rejected</span><span>{importPreview.total_rows} rows scanned</span></div>
            <button type="button" className="text-xs font-medium text-ink underline" onClick={() => downloadImportSummary(importPreview.result_rows, "import-preview-results")}>Download all preview row results</button>
            {importPreview.ignored_columns.length > 0 && <label className="flex items-start gap-2 rounded-md border border-warning/30 bg-warning/5 p-3 text-sm"><input type="checkbox" checked={acceptIgnoredColumns} onChange={(event) => setAcceptIgnoredColumns(event.target.checked)} className="mt-0.5 accent-brand" /><span>These populated source columns are not mapped and will be excluded from the incident records: <strong>{importPreview.ignored_columns.join(", ")}</strong>. I have reviewed and approve excluding them.</span></label>}
            <div className="overflow-x-auto rounded-md border border-line"><table className="w-full min-w-[980px] text-left text-xs"><thead className="bg-surface-alt uppercase text-ink-muted"><tr>{["Source row", "Outcome", "Incident ID", "Detection date", "Category / type", "Severity", "Loss", "Recovered", "Net loss", "Currency", "Status"].map((title) => <th key={title} className="px-3 py-2 font-medium">{title}</th>)}</tr></thead><tbody>{importPreview.rows.map((row) => <tr key={row.row} className="border-t border-line"><td className="px-3 py-2">{row.row}</td><td className="px-3 py-2 font-medium">{row.outcome === "incomplete" ? "Incomplete" : row.outcome === "rejected" ? "Rejected" : "Complete"}{row.missing_fields.length > 0 && <span title={row.missing_fields.join(", ")} className="block max-w-48 truncate text-ink-muted">Missing: {row.missing_fields.join(", ")}</span>}</td><td className="whitespace-nowrap px-3 py-2 font-medium">{row.incident_id ?? "Assigned on import"}</td><td className="px-3 py-2">{row.detection_date ?? "Imported with no value"}</td><td className="px-3 py-2">{row.fraud_category ?? "Imported with no value"}{row.fraud_type ? ` / ${row.fraud_type}` : ""}</td><td className="px-3 py-2">{row.severity ?? "Imported with no value"}</td><td className="px-3 py-2 text-right">{row.financial_loss ?? "Imported with no value"}</td><td className="px-3 py-2 text-right">{row.amount_recovered ?? "Imported with no value"}</td><td className="px-3 py-2 text-right">{row.net_loss ?? "Not calculated"}</td><td className="px-3 py-2">{row.currency ?? "Not recorded"}</td><td className="px-3 py-2">{row.status ?? "Imported with no value"}</td></tr>)}</tbody></table></div>
            <details className="rounded-md border border-line"><summary className="cursor-pointer px-3 py-2 text-xs font-medium text-ink">Review mapped source values</summary><div className="overflow-x-auto"><table className="w-full min-w-[700px] text-left text-xs"><thead className="bg-surface-alt text-ink-muted"><tr><th className="px-3 py-2">Source row</th>{importPreview.columns.filter((column) => column.mapped_field).map((column) => <th key={column.source_index} className="px-3 py-2">{importPreview.available_fields.find((field) => field.name === column.mapped_field)?.label ?? column.header}</th>)}</tr></thead><tbody>{importPreview.rows.map((row) => <tr key={row.row} className="border-t border-line"><td className="px-3 py-2">{row.row}</td>{importPreview.columns.filter((column) => column.mapped_field).map((column) => { const value = row.source_values[column.mapped_field!]; return <td key={column.source_index} title={value ?? "Imported with no value"} className="max-w-64 truncate px-3 py-2">{value ?? "Imported with no value"}</td>; })}</tr>)}</tbody></table></div></details>
            {importPreview.total_rows > importPreview.rows.length && <p className="text-xs text-ink-muted">Showing the first {importPreview.rows.length} rows only. All {importPreview.total_rows} rows are validated.</p>}
            {importPreview.issues.length > 0 && <div className="max-h-48 overflow-y-auto rounded-md border border-danger/30 p-3"><h3 className="text-sm font-semibold text-danger">Rows that will not be imported</h3><ul className="mt-2 space-y-1 text-xs text-ink">{importPreview.issues.map((issue, index) => <li key={`${issue.row}-${index}`}>Row {issue.row}{issue.incident_id ? ` (${issue.incident_id})` : ""}: {issue.message}</li>)}</ul>{importPreview.rejected_rows > importPreview.issues.length && <p className="mt-2 text-xs text-ink-muted">Additional issues not shown.</p>}</div>}
            {importPreview.valid_rows > 0 && <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-3"><label className="flex items-center gap-2 text-sm text-ink"><input type="checkbox" checked={confirmImport} onChange={(event) => setConfirmImport(event.target.checked)} className="accent-brand" />I confirm these {importPreview.valid_rows} complete or incomplete historical records should be added. Rejected rows are excluded.</label><button type="button" onClick={() => void commitImport()} disabled={!confirmImport || importBusy || validatedMapping !== mappingFingerprint(columnMapping) || (importPreview.ignored_columns.length > 0 && !acceptIgnoredColumns)} className="rounded-md bg-brand px-4 py-2 text-sm font-semibold text-ink-strong disabled:opacity-50">{importBusy ? "Importing records" : `Import ${importPreview.valid_rows} incidents`}</button></div>}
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
        <label className="flex items-center gap-2 text-sm text-ink"><input type="checkbox" checked={incompleteImports} onChange={(event) => { setIncompleteImports(event.target.checked); setPage(1); }} className="accent-brand" />Imported records needing completion</label>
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
                <td className="whitespace-nowrap px-3 py-3">{item.date_detected ? dateText(item.date_detected) : item.imported_from_excel && item.import_missing_fields.includes("date_detected") ? "Imported with no value" : "Not recorded"}</td><td className="px-3 py-3">{item.channel ?? (item.imported_from_excel && item.import_missing_fields.includes("channel") ? "Imported with no value" : "Not recorded")}</td>
                <td className="px-3 py-3">{item.fraud_category ?? (item.imported_from_excel && item.import_missing_fields.includes("category") ? "Imported with no value" : "Not recorded")}</td><td className="px-3 py-3">{item.fraud_type ?? (item.imported_from_excel && item.import_missing_fields.includes("fraud_type") ? "Imported with no value" : "Not recorded")}</td>
                <td className="px-3 py-3">{item.severity ?? (item.imported_from_excel && item.import_missing_fields.includes("severity") ? "Imported with no value" : "Not recorded")}</td><td className="max-w-xs truncate px-3 py-3" title={item.brief_description ?? undefined}>{item.brief_description ?? (item.imported_from_excel && item.import_missing_fields.includes("brief_description") ? "Imported with no value" : "Not recorded")}</td><td className="px-3 py-3">{item.responsible_branch ?? (item.imported_from_excel && item.import_missing_fields.includes("branch") ? "Imported with no value" : "Not specified")}</td>
                <td className="whitespace-nowrap px-3 py-3 text-right">{item.financial_loss === null ? item.imported_from_excel && item.import_missing_fields.includes("financial_loss") ? "Imported with no value" : "Not recorded" : `${item.currency ?? "Currency not recorded"} ${moneyText(item.financial_loss)}`}</td>
                <td className="whitespace-nowrap px-3 py-3 text-right">{item.amount_recovered === null ? item.imported_from_excel && item.import_missing_fields.includes("amount_recovered") ? "Imported with no value" : "Not recorded" : `${item.currency ?? "Currency not recorded"} ${moneyText(item.amount_recovered)}`}</td>
                <td className="whitespace-nowrap px-3 py-3 text-right">{item.net_loss === null ? "Not available" : `${item.currency ?? "Currency not recorded"} ${moneyText(item.net_loss)}`}</td>
                <td className="px-3 py-3">{item.status ? <StatusBadge status={item.status} /> : item.imported_from_excel && item.import_missing_fields.includes("status") ? "Imported with no value" : "Not recorded"}{item.import_outcome === "incomplete" && <span className="ml-2 rounded bg-warning/10 px-2 py-1 text-xs text-warning">Incomplete import</span>}</td><td className="whitespace-nowrap px-3 py-3">{item.registered_by}</td>
              </tr>)}</tbody>
            </table>
          </div>
          <Pagination page={page} pageSize={PAGE_SIZE} total={incidents.data.total} onChange={setPage} />
        </section>
      )}
    </div>
  );
}
