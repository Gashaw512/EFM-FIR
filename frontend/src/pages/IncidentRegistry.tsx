import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, FileUp, Plus, Search } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { EmptyState, ErrorState, inputClass, LoadingState, Pagination, StatusBadge } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { dateText, incidentApi, moneyText } from "../lib/incidents";
import { useAuth } from "../lib/auth";

const PAGE_SIZE = 20;
const SEVERITIES = ["Low", "Medium", "High", "Critical"];
const MISSING_FIELD_LABELS: Record<string, string> = {
  date_detected: "detection date", channel: "reporting channel", category: "fraud category", fraud_type: "fraud type",
  severity: "severity", brief_description: "description", branch: "responsible branch", currency: "currency",
  financial_loss: "financial loss", amount_recovered: "recovered amount", net_loss: "net loss", status: "status",
  control_gap: "control gap",
};

interface RegistryFilters {
  search: string; dateFrom: string; dateTo: string; categoryId: string; typeId: string; severity: string;
  statusId: string; channel: string; branchId: string; incompleteImports: boolean; sortBy: string; sortOrder: string;
}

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
  const initialFilters: RegistryFilters = {
    search: initialSearch, dateFrom: searchParams.get("date_from") ?? "", dateTo: searchParams.get("date_to") ?? "",
    categoryId: searchParams.get("category_id") ?? "", typeId: searchParams.get("type_id") ?? "",
    severity: searchParams.get("severity") ?? "", statusId: initialStatusId, channel: searchParams.get("channel") ?? "",
    branchId: searchParams.get("branch_unassigned") === "true" ? "__unassigned" : searchParams.get("branch_id") ?? "",
    incompleteImports: searchParams.get("incomplete_imports") === "true",
    sortBy: searchParams.get("sort_by") ?? "date_detected", sortOrder: searchParams.get("sort_order") ?? "desc",
  };
  const queryClient = useQueryClient();
  const [searchDraft, setSearchDraft] = useState(initialSearch);
  const [appliedFilters, setAppliedFilters] = useState(initialFilters);
  const [dateFrom, setDateFrom] = useState(initialFilters.dateFrom);
  const [dateTo, setDateTo] = useState(initialFilters.dateTo);
  const [categoryId, setCategoryId] = useState(initialFilters.categoryId);
  const [typeId, setTypeId] = useState(initialFilters.typeId);
  const [severity, setSeverity] = useState(initialFilters.severity);
  const [statusId, setStatusId] = useState(initialFilters.statusId);
  const [channel, setChannel] = useState(initialFilters.channel);
  const [branchId, setBranchId] = useState(initialFilters.branchId);
  const [incompleteImports, setIncompleteImports] = useState(initialFilters.incompleteImports);
  const [sortBy, setSortBy] = useState(initialFilters.sortBy);
  const [sortOrder, setSortOrder] = useState(initialFilters.sortOrder);
  const [importOpen, setImportOpen] = useState(false);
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
  const params: Record<string, string | number> = { page, page_size: PAGE_SIZE, sort_by: appliedFilters.sortBy, sort_order: appliedFilters.sortOrder };
  if (appliedFilters.search) params.search = appliedFilters.search;
  if (appliedFilters.dateFrom) params.date_from = appliedFilters.dateFrom;
  if (appliedFilters.dateTo) params.date_to = appliedFilters.dateTo;
  if (appliedFilters.categoryId) params.category_id = appliedFilters.categoryId;
  if (appliedFilters.typeId) params.type_id = appliedFilters.typeId;
  if (appliedFilters.severity) params.severity = appliedFilters.severity;
  if (appliedFilters.statusId) params.status_id = appliedFilters.statusId;
  if (appliedFilters.channel) params.channel = appliedFilters.channel;
  if (appliedFilters.branchId && appliedFilters.branchId !== "__unassigned") params.branch_id = appliedFilters.branchId;
  if (appliedFilters.branchId === "__unassigned") params.branch_unassigned = "true";
  if (appliedFilters.incompleteImports) params.incomplete_imports = "true";
  const incidents = useQuery({
    queryKey: ["incidents", params],
    queryFn: () => incidentApi.list(params),
    placeholderData: (previous) => appliedFilters.incompleteImports ? undefined : previous,
  });

  const toQueryParams = (filters: RegistryFilters): Record<string, string> => ({
    ...(filters.search ? { search: filters.search } : {}),
    ...(filters.dateFrom ? { date_from: filters.dateFrom } : {}),
    ...(filters.dateTo ? { date_to: filters.dateTo } : {}),
    ...(filters.categoryId ? { category_id: filters.categoryId } : {}),
    ...(filters.typeId ? { type_id: filters.typeId } : {}),
    ...(filters.severity ? { severity: filters.severity } : {}),
    ...(filters.statusId ? { status_id: filters.statusId } : {}),
    ...(filters.channel ? { channel: filters.channel } : {}),
    ...(filters.branchId === "__unassigned" ? { branch_unassigned: "true" } : filters.branchId ? { branch_id: filters.branchId } : {}),
    ...(filters.incompleteImports ? { incomplete_imports: "true" } : {}),
    ...(filters.sortBy !== "date_detected" ? { sort_by: filters.sortBy } : {}),
    ...(filters.sortOrder !== "desc" ? { sort_order: filters.sortOrder } : {}),
  });
  const applyFilters = (event: FormEvent) => {
    event.preventDefault();
    if (invalidDateRange) return;
    const next: RegistryFilters = { search: searchDraft.trim(), dateFrom, dateTo, categoryId, typeId, severity, statusId, channel, branchId, incompleteImports, sortBy, sortOrder };
    setAppliedFilters(next);
    setPage(1);
    setSearchParams(toQueryParams(next));
  };
  const reset = () => {
    setSearchDraft(""); setDateFrom(""); setDateTo(""); setCategoryId(""); setTypeId("");
    setSeverity(""); setStatusId(""); setChannel(""); setBranchId(""); setIncompleteImports(false); setPage(1);
    const cleared: RegistryFilters = { search: "", dateFrom: "", dateTo: "", categoryId: "", typeId: "", severity: "", statusId: "", channel: "", branchId: "", incompleteImports: false, sortBy: "date_detected", sortOrder: "desc" };
    setSortBy(cleared.sortBy); setSortOrder(cleared.sortOrder); setAppliedFilters(cleared);
    setSearchParams({});
  };
  const showImportResults = (incompleteOnly: boolean) => {
    const next: RegistryFilters = { search: "", dateFrom: "", dateTo: "", categoryId: "", typeId: "", severity: "", statusId: "", channel: "", branchId: "", incompleteImports: incompleteOnly, sortBy: "date_detected", sortOrder: "desc" };
    setSearchDraft(""); setDateFrom(""); setDateTo(""); setCategoryId(""); setTypeId(""); setSeverity(""); setStatusId("");
    setChannel(""); setBranchId(""); setIncompleteImports(incompleteOnly); setSortBy(next.sortBy); setSortOrder(next.sortOrder);
    setAppliedFilters(next); setPage(1); setSearchParams(toQueryParams(next));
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
  const activeFilterLabels = [
    appliedFilters.search ? `Search: ${appliedFilters.search}` : "",
    appliedFilters.dateFrom ? `From ${dateText(appliedFilters.dateFrom)}` : "",
    appliedFilters.dateTo ? `To ${dateText(appliedFilters.dateTo)}` : "",
    appliedFilters.categoryId ? categories.data?.find((item) => item.id === appliedFilters.categoryId)?.name ?? "Fraud category" : "",
    appliedFilters.typeId ? "Fraud type selected" : "",
    appliedFilters.severity,
    appliedFilters.statusId ? statuses.data?.find((item) => item.id === appliedFilters.statusId)?.name ?? "Status" : "",
    appliedFilters.channel,
    appliedFilters.branchId === "__unassigned" ? "Branch not specified" : appliedFilters.branchId ? branches.data?.find((item) => item.id === appliedFilters.branchId)?.name ?? "Branch" : "",
    appliedFilters.incompleteImports ? "Imported records needing completion" : "",
  ].filter(Boolean);
  const activeFilterCount = activeFilterLabels.length;

  return (
    <div>
      <header className="mb-6 flex flex-col gap-4 border-b border-line pb-5 sm:flex-row sm:items-end sm:justify-between">
        <div><p className="mb-1 text-xs font-semibold uppercase tracking-wide text-ink-muted">Incident work</p><h1 className="text-2xl font-semibold tracking-tight text-ink-strong">Incident Registry</h1><p className="mt-1 max-w-2xl text-sm text-ink-muted">Register and find historical fraud incidents, then open a record to review its information and relationships.</p></div>
        <div className="flex flex-wrap gap-2">
          {can("incident.create") && <Link to="/incidents/new" className="inline-flex items-center gap-2 rounded-md bg-brand px-4 py-2 text-sm font-semibold text-ink-strong hover:bg-brand/90"><Plus size={16} aria-hidden />Register incident</Link>}
          {can("incident.create") && <button type="button" onClick={() => setImportOpen((open) => !open)} className="inline-flex items-center gap-2 rounded-md border border-line bg-white px-3 py-2 text-sm font-medium text-ink hover:bg-surface-alt"><FileUp size={16} aria-hidden />Import historical records</button>}
          <Link to="/intelligence" className="inline-flex items-center gap-2 rounded-md border border-line px-3 py-2 text-sm font-medium text-ink hover:bg-surface-alt"><Search size={16} aria-hidden />Historical search</Link>
        </div>
      </header>

      {can("incident.create") && <details open={importOpen} onToggle={(event) => setImportOpen(event.currentTarget.open)} className="mb-5 rounded-lg border border-line bg-white">
        <summary className="flex cursor-pointer items-center gap-2 px-4 py-3 text-sm font-semibold text-ink-strong"><FileUp size={17} aria-hidden /> Import historical Excel or CSV records</summary>
        <div className="space-y-4 border-t border-line p-4">
          <p className="max-w-4xl text-sm text-ink-muted">Upload earlier incidents from Excel or CSV. Original Incident IDs and registrar names are retained, and your account is recorded as the importer. Review the results before importing.</p>
          <div className="grid gap-3 md:grid-cols-[minmax(16rem,2fr)_minmax(12rem,1fr)_auto] md:items-end">
            <label className="text-sm font-medium text-ink">Excel or CSV file<input type="file" accept=".xlsx,.csv" className={`${inputClass} mt-1`} onChange={(event) => { setImportFile(event.target.files?.[0] ?? null); setImportPreview(null); setImportResult(null); setImportError(""); setConfirmImport(false); setAcceptIgnoredColumns(false); setColumnMapping({}); setValidatedMapping(""); }} /></label>
            <label className="text-sm font-medium text-ink">Optional currency for blank currency cells<input value={currencyOverride} onChange={(event) => { setCurrencyOverride(event.target.value.toUpperCase()); setValidatedMapping(""); setConfirmImport(false); }} maxLength={3} pattern="[A-Za-z]{3}" placeholder="Leave blank to preserve as unknown" className={`${inputClass} mt-1`} /></label>
            <button type="button" onClick={() => void previewImport()} disabled={!importFile || importBusy} className="inline-flex items-center justify-center gap-2 rounded-md border border-line px-4 py-2 text-sm font-medium text-ink disabled:opacity-50"><Search size={16} aria-hidden />{importBusy ? "Checking file" : "Preview import"}</button>
          </div>
          <p className="text-xs text-ink-muted">Use a currency on each row for multi-currency files. A blank currency remains unknown unless you deliberately provide a one-currency override. Missing dates and amounts are preserved; malformed values and unsupported references are rejected.</p>
          {importError && <ErrorState message={importError} />}
          {importResult !== null && <div role="status" className="space-y-2 rounded-md border border-success/30 bg-success/5 p-3 text-sm text-ink"><p className="flex items-center gap-2 font-semibold text-success"><CheckCircle2 size={17} aria-hidden />Import completed</p><p>{importResult.complete_count} complete · {importResult.incomplete_count} incomplete · {importResult.rejected_count} rejected · {importResult.imported_count} added</p>{importResult.rows.some((row) => row.outcome === "rejected") && <ul className="max-h-36 list-inside list-disc overflow-y-auto text-xs">{importResult.rows.filter((row) => row.outcome === "rejected").map((row) => <li key={row.row}>Excel row {row.row}{row.incident_id ? ` (${row.incident_id})` : ""}: {row.reasons.join("; ")}</li>)}</ul>}<div className="flex flex-wrap gap-4"><button type="button" className="underline" onClick={() => downloadImportSummary(importResult.rows)}>Download import results</button><button type="button" className="underline" onClick={() => showImportResults(false)}>View incident registry</button>{importResult.incomplete_count > 0 && <button type="button" className="underline" onClick={() => showImportResults(true)}>Review incomplete imports</button>}</div></div>}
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

      <form onSubmit={applyFilters} className="mb-5 space-y-3 rounded-lg border border-line bg-white p-4">
        <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-end">
          <div><label htmlFor="search" className="mb-1 block text-xs font-medium text-ink-muted">Search incidents</label><div className="relative"><Search size={16} aria-hidden className="absolute left-3 top-1/2 -translate-y-1/2 text-ink-muted" /><input id="search" value={searchDraft} onChange={(event) => setSearchDraft(event.target.value)} placeholder="Incident ID, EFM Alert ID, or description" className={`${inputClass} pl-9`} /></div></div>
          <p className="pb-2 text-xs text-ink-muted">Search applies with the selected filters.</p>
        </div>
        <details className="rounded-md border border-line">
          <summary className="flex cursor-pointer list-none flex-wrap items-center justify-between gap-2 px-3 py-2.5 text-sm font-medium text-ink"><span>More filters</span><span className="rounded-full bg-surface-alt px-2 py-0.5 text-xs text-ink-muted">{activeFilterCount} active</span></summary>
          <div className="grid gap-x-5 gap-y-4 border-t border-line p-3 md:grid-cols-2 xl:grid-cols-4">
            <fieldset className="space-y-2"><legend className="mb-1 text-xs font-semibold uppercase tracking-wide text-ink-muted">Detection date</legend><label className="block text-xs text-ink-muted">From<input aria-label="Detection date from" type="date" value={dateFrom} onChange={(event) => setDateFrom(event.target.value)} className={`${inputClass} mt-1`} /></label><label className="block text-xs text-ink-muted">To<input aria-label="Detection date to" type="date" value={dateTo} onChange={(event) => setDateTo(event.target.value)} className={`${inputClass} mt-1`} /></label></fieldset>
            <fieldset className="space-y-2"><legend className="mb-1 text-xs font-semibold uppercase tracking-wide text-ink-muted">Classification</legend><label className="block text-xs text-ink-muted">Fraud category<select aria-label="Fraud category" value={categoryId} onChange={(event) => { setCategoryId(event.target.value); setTypeId(""); }} className={`${inputClass} mt-1`}><option value="">All categories</option>{categories.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label><label className="block text-xs text-ink-muted">Fraud type<select aria-label="Fraud type" value={typeId} disabled={!categoryId} onChange={(event) => setTypeId(event.target.value)} className={`${inputClass} mt-1`}><option value="">All types</option>{types.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label><label className="block text-xs text-ink-muted">Severity<select aria-label="Severity" value={severity} onChange={(event) => setSeverity(event.target.value)} className={`${inputClass} mt-1`}><option value="">All severities</option>{SEVERITIES.map((item) => <option key={item}>{item}</option>)}</select></label></fieldset>
            <fieldset className="space-y-2"><legend className="mb-1 text-xs font-semibold uppercase tracking-wide text-ink-muted">Workflow</legend><label className="block text-xs text-ink-muted">Incident status<select aria-label="Incident status" value={statusId} onChange={(event) => setStatusId(event.target.value)} className={`${inputClass} mt-1`}><option value="">All statuses</option>{statuses.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label><label className="flex items-center gap-2 pt-1 text-sm text-ink"><input type="checkbox" checked={incompleteImports} onChange={(event) => setIncompleteImports(event.target.checked)} className="accent-brand" />Imported records needing completion</label></fieldset>
            <fieldset className="space-y-2"><legend className="mb-1 text-xs font-semibold uppercase tracking-wide text-ink-muted">Source and location</legend><label className="block text-xs text-ink-muted">Reporting channel<select aria-label="Reporting channel" value={channel} onChange={(event) => setChannel(event.target.value)} className={`${inputClass} mt-1`}><option value="">All channels</option>{channels.data?.map((item) => <option key={item}>{item}</option>)}</select></label><label className="block text-xs text-ink-muted">Responsible branch<select aria-label="Responsible branch" value={branchId} onChange={(event) => setBranchId(event.target.value)} className={`${inputClass} mt-1`}><option value="">All branches</option><option value="__unassigned">Not specified</option>{branches.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label></fieldset>
            <fieldset className="space-y-2"><legend className="mb-1 text-xs font-semibold uppercase tracking-wide text-ink-muted">Sort results</legend><label className="block text-xs text-ink-muted">Sort by<select aria-label="Sort by" value={sortBy} onChange={(event) => setSortBy(event.target.value)} className={`${inputClass} mt-1`}><option value="date_detected">Detection date</option><option value="incident_ref">Incident ID</option><option value="severity">Severity</option><option value="financial_loss">Financial loss</option><option value="status">Status</option><option value="created_at">Registration time</option></select></label><label className="block text-xs text-ink-muted">Order<select aria-label="Sort order" value={sortOrder} onChange={(event) => setSortOrder(event.target.value)} className={`${inputClass} mt-1`}><option value="desc">Newest / highest first</option><option value="asc">Oldest / lowest first</option></select></label></fieldset>
          </div>
        </details>
        {invalidDateRange && <p role="alert" className="text-sm text-danger">The start date must be on or before the end date.</p>}
        {activeFilterLabels.length > 0 && <div className="flex flex-wrap gap-1.5" aria-label="Active filters">{activeFilterLabels.map((label) => <span key={label} className="rounded-full bg-surface-alt px-2.5 py-1 text-xs text-ink-muted">{label}</span>)}</div>}
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line pt-3"><p className="text-xs text-ink-muted">{activeFilterCount ? `${activeFilterCount} filter${activeFilterCount === 1 ? "" : "s"} applied` : "Showing all incidents"}</p><div className="flex gap-2"><button type="button" onClick={reset} className="rounded-md border border-line px-3 py-2 text-sm text-ink hover:bg-surface-alt">Reset</button><button type="submit" disabled={invalidDateRange} className="rounded-md bg-brand px-4 py-2 text-sm font-semibold text-ink-strong hover:bg-brand/90 disabled:opacity-50">Apply filters</button></div></div>
      </form>

      {loadError ? <ErrorState message={errorMessage(loadError)} onRetry={() => void incidents.refetch()} /> : incidents.isLoading || !incidents.data ? <LoadingState label="Loading incidents" /> : incidents.data.items.length === 0 ? <div className="rounded-lg border border-line bg-white"><EmptyState title={appliedFilters.incompleteImports ? "No incomplete imported incidents found" : "No incidents found"} description={appliedFilters.incompleteImports ? "No imported records currently match these filters." : "Try changing your filters or register an incident."} /></div> : (
        <section className="overflow-hidden rounded-lg border border-line bg-white">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-3"><div><h2 className="text-sm font-semibold text-ink-strong">Registered incidents</h2><p className="text-xs text-ink-muted">{incidents.data.total.toLocaleString()} matching record{incidents.data.total === 1 ? "" : "s"}</p></div>{appliedFilters.incompleteImports && <span className="rounded-full bg-warning/10 px-2.5 py-1 text-xs font-medium text-warning">Imported records needing completion</span>}</div>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[1050px] text-left text-sm">
              <thead className="bg-surface-alt text-xs uppercase text-ink-muted"><tr>
                {["Incident ID", "Detection date", "Fraud category / type", "Severity", "Brief description", "Responsible branch", "Financial loss", "Incident status", "Registered by"].map((label) => <th key={label} scope="col" className="px-3 py-3 font-medium">{label}</th>)}
              </tr></thead>
              <tbody>{incidents.data.items.map((item) => {
                const missingLabels = item.import_missing_fields.map((field) => MISSING_FIELD_LABELS[field] ?? field.replace(/_/g, " "));
                const incomplete = item.imported_from_excel && item.import_outcome === "incomplete";
                const severityStyle = item.severity === "Critical" ? "bg-danger/10 text-danger" : item.severity === "High" ? "bg-warning/10 text-warning" : item.severity === "Medium" ? "bg-info/10 text-info" : "bg-surface-alt text-ink-muted";
                const valueOrMissing = (value: string | null, field: string, empty = "Not recorded") => value ?? (item.imported_from_excel && item.import_missing_fields.includes(field) ? "Imported with no value" : empty);
                return <tr key={item.id} className={`border-t border-line align-top hover:bg-surface/70 ${incomplete ? "bg-warning/[0.035]" : ""}`}>
                  <td className="whitespace-nowrap px-3 py-3 font-medium"><Link to={`/incidents/${item.id}`} aria-label={`Open incident ${item.incident_ref}`} className="text-brand underline-offset-2 hover:underline">{item.incident_ref}</Link>{item.imported_from_excel && <span className="mt-1 block text-[11px] font-normal text-ink-muted">Historical import</span>}</td>
                  <td className="whitespace-nowrap px-3 py-3">{item.date_detected ? dateText(item.date_detected) : valueOrMissing(null, "date_detected")}</td>
                  <td className="px-3 py-3"><div className="font-medium text-ink">{valueOrMissing(item.fraud_category, "category")}</div><div className="mt-0.5 text-xs text-ink-muted">{valueOrMissing(item.fraud_type, "fraud_type")}</div></td>
                  <td className="px-3 py-3">{item.severity ? <span className={`inline-block rounded-full px-2 py-0.5 text-xs font-medium ${severityStyle}`}>{item.severity}</span> : valueOrMissing(null, "severity")}</td>
                  <td className="max-w-xs px-3 py-3"><p className="max-w-xs truncate" title={item.brief_description ?? undefined}>{valueOrMissing(item.brief_description, "brief_description")}</p>{incomplete && <p title={missingLabels.join(", ")} className="mt-1 max-w-xs truncate text-xs font-medium text-warning">Needs completion{missingLabels.length ? ` · ${missingLabels.join(", ")}` : ""}</p>}</td>
                  <td className="px-3 py-3">{valueOrMissing(item.responsible_branch, "branch", "Not specified")}</td>
                  <td className="whitespace-nowrap px-3 py-3 text-right tabular-nums">{item.financial_loss === null ? valueOrMissing(null, "financial_loss") : <span className="font-medium">{item.currency ?? "Currency not recorded"} {moneyText(item.financial_loss)}</span>}</td>
                  <td className="px-3 py-3">{item.status ? <StatusBadge status={item.status} /> : valueOrMissing(null, "status")}{incomplete && <span className="mt-1 block w-fit rounded-full bg-warning/10 px-2 py-0.5 text-[11px] font-medium text-warning">Incomplete import</span>}</td>
                  <td className="whitespace-nowrap px-3 py-3">{item.registered_by}</td>
                </tr>;
              })}</tbody>
            </table>
          </div>
          <Pagination page={page} pageSize={PAGE_SIZE} total={incidents.data.total} onChange={setPage} />
        </section>
      )}
    </div>
  );
}
