import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, FileUp, Plus, Search } from "lucide-react";
import { Fragment, useEffect, useState, type FormEvent } from "react";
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

interface ImportRow {
  row: number; incident_id: string | null; detection_date: string | null; fraud_category: string | null; fraud_type: string | null;
  severity: string | null; financial_loss: string | null; amount_recovered: string | null; net_loss: string | null;
  source_net_loss: string | null; net_loss_difference: string | null; currency: string | null; status: string | null;
  outcome: string; classification: string; reasons: string[]; warnings: string[]; missing_fields: string[];
  unresolved_references: string[]; source_values: Record<string, string | null>;
  suggested_references?: Record<string, { id: string; name: string; confidence: string }>;
  applied_corrections: Record<string, { source: string | null; corrected: string | null }>;
}
type ImportReferenceField = "category" | "fraud_type" | "branch" | "status";
type ImportReferenceMappings = Partial<Record<ImportReferenceField, Record<string, string>>>;
type ImportCorrectionField = "incident_ref" | "date_detected" | "channel" | "category" | "fraud_type" | "severity" | "brief_description" | "financial_loss" | "amount_recovered" | "net_loss" | "control_gap" | "status" | "historical_registrar" | "currency" | "branch" | "external_reference";
type ImportRowCorrections = Record<number, Partial<Record<ImportCorrectionField, string>>>;

interface ImportPreview {
  total_rows: number;
  complete_rows: number;
  incomplete_rows: number;
  rejected_rows: number;
  ready_rows: number;
  needs_review_rows: number;
  warning_rows: number;
  valid_rows: number;
  invalid_rows: number;
  currency_override: string | null;
  preview_fingerprint: string;
  ignored_columns: string[];
  columns: { source_index: number; header: string; suggested_field: string | null; mapped_field: string | null; confidence: string; populated_rows: number }[];
  available_fields: { name: string; label: string; description: string }[];
  rows: ImportRow[];
  result_rows: ImportPreview["rows"];
  issues: { row: number; incident_id: string | null; message: string }[];
}
interface ImportResult { imported_count: number; complete_count: number; incomplete_count: number; rejected_count: number; incident_ids: string[]; rows: ImportPreview["rows"] }
interface MappingTemplate { name: string; fields: Record<string, string> }
interface SavedImportDraft { id: string; filename: string; content_sha256: string; state: Record<string, unknown>; updated_at: string }

const mappingFingerprint = (mapping: Record<number, string>) => JSON.stringify(Object.entries(mapping).sort(([a], [b]) => Number(a) - Number(b)));
const referenceKey = (value: string) => value.trim().toLocaleLowerCase().replace(/[^a-z0-9]/g, "");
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
  const [importDraftId, setImportDraftId] = useState("");
  const [currencyOverride, setCurrencyOverride] = useState("");
  const [dateFormat, setDateFormat] = useState("");
  const [referenceMappings, setReferenceMappings] = useState<ImportReferenceMappings>({});
  const [rowCorrections, setRowCorrections] = useState<ImportRowCorrections>({});
  const [validatedReferences, setValidatedReferences] = useState("");
  const [validatedImportSettings, setValidatedImportSettings] = useState("");
  const [importRowFilter, setImportRowFilter] = useState("all");
  const [importRowPage, setImportRowPage] = useState(1);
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
  const savedImportDrafts = useQuery({
    queryKey: ["incident-import-drafts"],
    queryFn: async () => (await api.get<SavedImportDraft[]>("/incidents/import/drafts")).data,
    enabled: importOpen && can("incident.create"),
  });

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
  const branches = useQuery({ queryKey: ["incident-branches"], queryFn: async () => (await api.get<{ id: string; name: string; code?: string | null }[]>("/reference/branches")).data });
  const importSubtypes = useQuery({ queryKey: ["incident-import-subtypes"], queryFn: async () => (await api.get<{ id: string; name: string; fraud_type_id?: string | null }[]>("/reference/fraud-subtypes")).data, enabled: can("incident.create") });
  const types = useQuery({ queryKey: ["incident-types"], queryFn: () => incidentApi.types(), enabled: can("incident.view") || can("incident.oversight.view") || can("incident.create") });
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
  const loadError = incidents.error ?? categories.error ?? statuses.error ?? channels.error ?? branches.error ?? (can("incident.create") ? importSubtypes.error : null);

  const importForm = (corrections = rowCorrections) => {
    const data = new FormData();
    if (importFile) data.append("file", importFile);
    if (currencyOverride.trim()) data.append("currency_override", currencyOverride.trim());
    if (Object.keys(columnMapping).length) data.append("column_mapping", JSON.stringify(columnMapping));
    if (dateFormat) data.append("date_format", dateFormat);
    if (Object.keys(referenceMappings).length) data.append("reference_mappings", JSON.stringify(referenceMappings));
    if (Object.keys(corrections).length) data.append("row_corrections", JSON.stringify(corrections));
    return data;
  };
  const persistImportDraft = async (corrections = rowCorrections) => {
    if (!importFile) throw new Error("Choose a workbook before saving the import draft.");
    const data = new FormData();
    if (!importDraftId) data.append("file", importFile);
    else data.append("draft_id", importDraftId);
    data.append("state", JSON.stringify({
      currencyOverride, dateFormat, referenceMappings, rowCorrections: corrections,
      columnMapping, acceptIgnoredColumns,
    }));
    const saved = (await api.post<SavedImportDraft>("/incidents/import/drafts", data)).data;
    setImportDraftId(saved.id);
    void queryClient.invalidateQueries({ queryKey: ["incident-import-drafts"] });
    return saved.id;
  };
  const resumeImportDraft = async (draft: SavedImportDraft) => {
    setImportBusy(true); setImportError("");
    try {
      const file = await api.get<Blob>(`/incidents/import/drafts/${draft.id}/file`, { responseType: "blob" });
      const state = draft.state ?? {};
      setImportFile(new File([file.data], draft.filename, { type: draft.filename.toLowerCase().endsWith(".csv") ? "text/csv" : "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" }));
      setImportDraftId(draft.id);
      setCurrencyOverride(typeof state.currencyOverride === "string" ? state.currencyOverride : "");
      setDateFormat(typeof state.dateFormat === "string" ? state.dateFormat : "");
      setReferenceMappings((state.referenceMappings as ImportReferenceMappings) ?? {});
      setRowCorrections((state.rowCorrections as ImportRowCorrections) ?? {});
      setColumnMapping((state.columnMapping as Record<number, string>) ?? {});
      setAcceptIgnoredColumns(state.acceptIgnoredColumns === true);
      setImportPreview(null); setImportResult(null); setConfirmImport(false); setImportOpen(true);
    } catch (error) { setImportError(errorMessage(error)); }
    finally { setImportBusy(false); }
  };
  const removeImportDraft = async (draftId: string) => {
    try {
      await api.delete(`/incidents/import/drafts/${draftId}`);
      void queryClient.invalidateQueries({ queryKey: ["incident-import-drafts"] });
      if (importDraftId === draftId) setImportDraftId("");
    } catch (error) { setImportError(errorMessage(error)); }
  };
  const updateReferenceMapping = (field: ImportReferenceField, sourceValue: string, targetId: string) => {
    setReferenceMappings((current) => {
      const entries = { ...(current[field] ?? {}) };
      for (const key of Object.keys(entries)) if (referenceKey(key) === referenceKey(sourceValue)) delete entries[key];
      if (targetId) entries[sourceValue] = targetId;
      const next = { ...current };
      if (Object.keys(entries).length) next[field] = entries; else delete next[field];
      return next;
    });
    setConfirmImport(false);
  };
  const updateRowCorrection = (row: number, field: ImportCorrectionField, value: string) => {
    setRowCorrections((current) => ({ ...current, [row]: { ...(current[row] ?? {}), [field]: value } }));
    setConfirmImport(false);
  };
  const importSettingsFingerprint = (corrections = rowCorrections) => JSON.stringify([currencyOverride.trim().toUpperCase(), dateFormat, referenceMappings, corrections]);
  const previewImport = async (corrections = rowCorrections) => {
    if (!importFile) return;
    setImportBusy(true); setImportError(""); setImportResult(null); setValidatedMapping(""); setConfirmImport(false);
    try {
      await persistImportDraft(corrections);
      const response = await api.post<ImportPreview>("/incidents/import/preview", importForm(corrections));
      setImportPreview(response.data);
      const selected = Object.fromEntries(response.data.columns.map((column) => [column.source_index, column.mapped_field ?? ""]));
      setColumnMapping(selected);
      setValidatedMapping(mappingFingerprint(selected));
      setValidatedReferences(JSON.stringify(referenceMappings));
      setValidatedImportSettings(importSettingsFingerprint(corrections));
      setAcceptIgnoredColumns(false);
    } catch (error) { setImportError(errorMessage(error)); }
    finally { setImportBusy(false); }
  };
  const commitImport = async () => {
    if (!importFile || !importPreview || importPreview.valid_rows === 0 || !confirmImport || validatedMapping !== mappingFingerprint(columnMapping) || validatedReferences !== JSON.stringify(referenceMappings) || validatedImportSettings !== importSettingsFingerprint()) return;
    setImportBusy(true); setImportError("");
    const data = importForm();
    data.append("accept_ignored_columns", String(acceptIgnoredColumns));
    data.append("preview_fingerprint", importPreview.preview_fingerprint);
    let savedDraftId = "";
    try { savedDraftId = await persistImportDraft(); } catch (error) { setImportError(`Could not save your draft: ${errorMessage(error)}. The import was not submitted.`); setImportBusy(false); return; }
    data.append("draft_id", savedDraftId);
    try {
      const response = await api.post<ImportResult>("/incidents/import", data);
      setImportResult(response.data);
      setImportFile(null); setImportDraftId(""); setImportPreview(null); setConfirmImport(false); setAcceptIgnoredColumns(false);
      void queryClient.invalidateQueries({ queryKey: ["incident-import-drafts"] });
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
      ["Excel Row", "Incident Registry ID", "Outcome", "Missing Fields", "Warnings", "Blocking Issues", "Source Net Loss", "Calculated Net Loss", "Difference"],
      ...rows.map((row) => [String(row.row), row.incident_id ?? "", importOutcomeLabel(row.outcome), row.missing_fields.join("; "), row.warnings.join("; "), row.reasons.join("; "), row.source_net_loss ?? "", row.net_loss ?? "", row.net_loss_difference ?? ""]),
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
    appliedFilters.categoryId ? categories.data?.find((item) => item.id === appliedFilters.categoryId)?.name ?? "Fraud Category" : "",
    appliedFilters.typeId ? "Fraud Type selected" : "",
    appliedFilters.severity,
    appliedFilters.statusId ? statuses.data?.find((item) => item.id === appliedFilters.statusId)?.name ?? "Status" : "",
    appliedFilters.channel,
    appliedFilters.branchId === "__unassigned" ? "Branch not specified" : appliedFilters.branchId ? branches.data?.find((item) => item.id === appliedFilters.branchId)?.name ?? "Branch" : "",
    appliedFilters.incompleteImports ? "Imported records needing completion" : "",
  ].filter(Boolean);
  const activeFilterCount = activeFilterLabels.length;
  const importRows = importPreview?.result_rows ?? [];
  const filteredImportRows = importRowFilter === "all" ? importRows
    : importRowFilter === "warnings" ? importRows.filter((row) => row.warnings.length > 0)
      : importRows.filter((row) => row.classification === importRowFilter);
  const importRowPageCount = Math.max(1, Math.ceil(filteredImportRows.length / 50));
  const visibleImportRows = filteredImportRows.slice((importRowPage - 1) * 50, importRowPage * 50);
  const unresolvedImportReferences = (() => {
    const found = new Map<string, { field: ImportReferenceField; value: string; suggestion?: { id: string; name: string; confidence: string } }>();
    for (const row of importRows) for (const field of row.unresolved_references) {
      const value = row.source_values[field];
      if (value?.trim()) found.set(`${field}:${referenceKey(value)}`, { field: field as ImportReferenceField, value, suggestion: row.suggested_references?.[field] });
    }
    return [...found.values()];
  })();
  const mappedReferenceId = (field: ImportReferenceField, sourceValue: string | null | undefined) => sourceValue
    ? Object.entries(referenceMappings[field] ?? {}).find(([source]) => referenceKey(source) === referenceKey(sourceValue))?.[1] ?? ""
    : "";
  const rowReferenceId = (row: ImportRow, field: ImportReferenceField, sourceValue: string | null | undefined, options: { id: string; name: string; code?: string | null }[]) => {
    const corrections = rowCorrections[row.row];
    if (corrections && Object.prototype.hasOwnProperty.call(corrections, field)) return corrections[field] ?? "";
    const mapped = mappedReferenceId(field, sourceValue);
    if (mapped) return mapped;
    if (field === "status") return "";
    const displayed = field === "category" ? row.fraud_category : field === "fraud_type" ? row.fraud_type : sourceValue;
    return options.find((option) => referenceKey(option.name) === referenceKey(displayed ?? "") || (!!option.code && referenceKey(option.code) === referenceKey(displayed ?? "")))?.id ?? "";
  };
  const rowCategoryId = (row: ImportRow) => {
    const corrections = rowCorrections[row.row];
    if (corrections && Object.prototype.hasOwnProperty.call(corrections, "category")) return corrections.category ?? "";
    return mappedReferenceId("category", row.source_values.category) || (categories.data?.find((item) => referenceKey(item.name) === referenceKey(row.fraud_category ?? ""))?.id ?? "");
  };
  const rowSubtypeOptions = (row: ImportRow) => {
    const categoryIdValue = rowCategoryId(row);
    return (importSubtypes.data ?? []).filter((item) => !item.fraud_type_id || item.fraud_type_id === categoryIdValue);
  };
  const rowCorrectionEditor = (row: ImportRow) => {
    const corrections = rowCorrections[row.row] ?? {};
    const fields = new Set<ImportCorrectionField>();
    const issueText = [...row.reasons, ...row.warnings].join(" ").toLowerCase();
    if (issueText.includes("incident id")) fields.add("incident_ref");
    if (issueText.includes("date")) fields.add("date_detected");
    if (issueText.includes("severity")) fields.add("severity");
    if (issueText.includes("channel")) fields.add("channel");
    if (issueText.includes("description")) fields.add("brief_description");
    if (issueText.includes("registered by")) fields.add("historical_registrar");
    if (issueText.includes("alert id")) fields.add("external_reference");
    if (issueText.includes("financial loss")) fields.add("financial_loss");
    if (issueText.includes("amount recovered")) fields.add("amount_recovered");
    if (issueText.includes("net loss")) fields.add("net_loss");
    if (issueText.includes("currency")) fields.add("currency");
    for (const field of row.unresolved_references) {
      if (["category", "fraud_type", "branch", "status"].includes(field)) fields.add(field as ImportCorrectionField);
    }
    if (fields.size === 0) return null;
    const raw = (field: ImportCorrectionField, sourceField: string) => Object.prototype.hasOwnProperty.call(corrections, field)
      ? corrections[field] ?? "" : row.source_values[sourceField] ?? "";
    const sourceDate = raw("date_detected", "date_detected");
    const dateValue = Object.prototype.hasOwnProperty.call(corrections, "date_detected")
      ? corrections.date_detected ?? ""
      : row.detection_date ?? (/^\d{4}-\d{2}-\d{2}/.test(sourceDate) ? sourceDate.slice(0, 10) : "");
    const categoryOptions = categories.data ?? [];
    const subtypeOptions = rowSubtypeOptions(row);
    const branchOptions = branches.data ?? [];
    const statusOptions = statuses.data ?? [];
    const textField = (field: ImportCorrectionField, label: string, sourceField = field, type = "text", maxLength = 255) => <label key={field} className="text-xs font-medium text-ink">{label}<input type={type} maxLength={maxLength} value={field === "date_detected" ? dateValue : raw(field, sourceField)} onChange={(event) => updateRowCorrection(row.row, field, event.target.value)} className={`${inputClass} mt-1`} placeholder={field === "incident_ref" ? "Blank = assign by system" : undefined} /></label>;
    const selectField = (field: ImportReferenceField, label: string, sourceField: string, options: { id: string; name: string; code?: string | null }[], value: string, disabled = false) => <label key={field} className="text-xs font-medium text-ink">{label}<select value={value} disabled={disabled} onChange={(event) => updateRowCorrection(row.row, field, event.target.value)} className={`${inputClass} mt-1`}><option value="">Keep unresolved / clear value</option>{options.map((item) => <option key={item.id} value={item.id}>{item.name}{item.code ? ` (${item.code})` : ""}</option>)}</select><span className="mt-1 block font-normal text-ink-muted">Source: {row.source_values[sourceField] || "blank"}</span></label>;
    const categoryIdValue = rowReferenceId(row, "category", row.source_values.category, categoryOptions);
    return <details className="rounded-md border border-line bg-white"><summary className="cursor-pointer px-3 py-2 text-xs font-semibold text-ink-strong">Correct row {row.row}{Object.keys(corrections).length ? " · edits pending" : ""}</summary><section className="border-t border-line p-3"><div className="mb-3 flex flex-wrap items-start justify-between gap-2"><p className="text-xs text-ink-muted">Changes are rechecked before import. Leave Incident ID blank to request a system-assigned ID; this requires an active Fraud Category with an ID code.</p><button type="button" className="text-xs text-ink-muted underline" onClick={() => setRowCorrections((current) => { const next = { ...current }; delete next[row.row]; return next; })}>Reset row corrections</button></div><div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
      {fields.has("incident_ref") && textField("incident_ref", "Incident ID", "incident_ref", "text", 60)}
      {fields.has("date_detected") && textField("date_detected", "Detection date", "date_detected", "date", 10)}
      {fields.has("currency") && textField("currency", "Currency", "currency", "text", 3)}
      {fields.has("severity") && textField("severity", "Severity", "severity", "text", 20)}
      {fields.has("category") && selectField("category", "Fraud Category", "category", categoryOptions, categoryIdValue)}
      {fields.has("fraud_type") && selectField("fraud_type", "Fraud Type", "fraud_type", subtypeOptions, rowReferenceId(row, "fraud_type", row.source_values.fraud_type, subtypeOptions))}
      {fields.has("branch") && selectField("branch", "Responsible Branch", "branch", branchOptions, rowReferenceId(row, "branch", row.source_values.branch, branchOptions))}
      {fields.has("status") && selectField("status", "Historical status mapping", "status", statusOptions, rowReferenceId(row, "status", row.source_values.status, statusOptions))}
      {fields.has("financial_loss") && textField("financial_loss", "Financial loss", "financial_loss", "text", 64)}
      {fields.has("amount_recovered") && textField("amount_recovered", "Amount recovered", "amount_recovered", "text", 64)}
      {fields.has("net_loss") && textField("net_loss", "Source net loss", "net_loss", "text", 64)}
      {fields.has("channel") && textField("channel", "Reporting channel", "channel", "text", 100)}
      {fields.has("external_reference") && textField("external_reference", "EFM Alert ID", "external_reference", "text", 100)}
      {fields.has("historical_registrar") && textField("historical_registrar", "Historical registrar", "historical_registrar", "text", 150)}
      {fields.has("brief_description") && textField("brief_description", "Brief description", "brief_description", "text", 500)}
      {fields.has("control_gap") && textField("control_gap", "Control gap", "control_gap", "text", 1000)}
    </div>{dateValue === "" && sourceDate && fields.has("date_detected") && <p className="mt-2 text-xs text-warning">Original date: {sourceDate}. Select a valid date above or leave it unresolved.</p>}<button type="button" onClick={() => void previewImport()} disabled={importBusy} className="mt-3 rounded-md bg-brand px-3 py-2 text-xs font-semibold text-ink-strong disabled:opacity-50">{importBusy ? "Rechecking file" : "Save correction and recheck"}</button></section></details>;
  };
  const groupedImportIssues = (() => {
    const groups = new Map<string, { rows: number[]; ids: string[] }>();
    for (const issue of importPreview?.issues ?? []) {
      const group = groups.get(issue.message) ?? { rows: [], ids: [] };
      group.rows.push(issue.row);
      if (issue.incident_id) group.ids.push(issue.incident_id);
      groups.set(issue.message, group);
    }
    return [...groups.entries()];
  })();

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
          {savedImportDrafts.data && savedImportDrafts.data.length > 0 && <section className="rounded-md border border-line bg-surface-alt p-3" aria-label="Saved import drafts"><h3 className="text-sm font-semibold text-ink-strong">Saved drafts</h3><p className="mt-1 text-xs text-ink-muted">Your workbook and review edits are saved to your account and can be resumed after signing in again.</p><ul className="mt-2 space-y-2">{savedImportDrafts.data.map((draft) => <li key={draft.id} className="flex flex-wrap items-center justify-between gap-2 rounded border border-line bg-white p-2 text-sm"><span className="min-w-0 flex-1 truncate font-medium" title={draft.filename}>{draft.filename}<span className="ml-2 text-xs font-normal text-ink-muted">Saved {dateText(draft.updated_at)}</span></span><span className="flex gap-3"><button type="button" disabled={importBusy} className="text-brand underline" onClick={() => void resumeImportDraft(draft)}>Resume</button><button type="button" disabled={importBusy} className="text-ink-muted underline" onClick={() => void removeImportDraft(draft.id)}>Delete</button></span></li>)}</ul></section>}
          {savedImportDrafts.error && <ErrorState message={errorMessage(savedImportDrafts.error)} onRetry={() => void savedImportDrafts.refetch()} />}
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4 md:items-end">
            <label className="text-sm font-medium text-ink">Excel or CSV file<input type="file" accept=".xlsx,.csv" className={`${inputClass} mt-1`} onChange={(event) => { setImportFile(event.target.files?.[0] ?? null); setImportDraftId(""); setImportPreview(null); setImportResult(null); setImportError(""); setConfirmImport(false); setAcceptIgnoredColumns(false); setColumnMapping({}); setValidatedMapping(""); setReferenceMappings({}); setRowCorrections({}); setValidatedReferences(""); setValidatedImportSettings(""); }} /></label>
            <label className="text-sm font-medium text-ink">Currency for blank cells (optional)<input value={currencyOverride} onChange={(event) => { setCurrencyOverride(event.target.value.toUpperCase()); setConfirmImport(false); }} maxLength={3} pattern="[A-Za-z]{3}" placeholder="Blank stays unknown" className={`${inputClass} mt-1`} /></label>
            <label className="text-sm font-medium text-ink">Date format if needed<select value={dateFormat} onChange={(event) => { setDateFormat(event.target.value); setConfirmImport(false); }} className={`${inputClass} mt-1`}><option value="">Detect safe formats</option><option value="DMY">Day / month / year</option><option value="MDY">Month / day / year</option></select></label>
            <button type="button" onClick={() => void previewImport()} disabled={!importFile || importBusy} className="inline-flex items-center justify-center gap-2 rounded-md border border-line px-4 py-2 text-sm font-medium text-ink disabled:opacity-50"><Search size={16} aria-hidden />{importBusy ? "Checking file" : "Preview import"}</button>
          </div>
          <p className="text-xs text-ink-muted">Use row currencies for mixed-currency files. A blank currency stays unknown unless you confirm one currency for all blank cells. Ambiguous dates are never guessed.</p>
          {importError && <ErrorState message={importError} />}
          {importResult !== null && <div role="status" className="space-y-2 rounded-md border border-success/30 bg-success/5 p-3 text-sm text-ink"><p className="flex items-center gap-2 font-semibold text-success"><CheckCircle2 size={17} aria-hidden />Import completed</p><p>{importResult.complete_count} complete · {importResult.incomplete_count} incomplete · {importResult.rejected_count} rejected · {importResult.imported_count} added</p>{importResult.rows.some((row) => row.outcome === "rejected") && <ul className="max-h-36 list-inside list-disc overflow-y-auto text-xs">{importResult.rows.filter((row) => row.outcome === "rejected").map((row) => <li key={row.row}>Excel row {row.row}{row.incident_id ? ` (${row.incident_id})` : ""}: {row.reasons.join("; ")}</li>)}</ul>}{importResult.rows.some((row) => row.warnings.length > 0) && <ul className="max-h-36 list-inside list-disc overflow-y-auto text-xs text-warning">{importResult.rows.flatMap((row) => row.warnings.map((warning, index) => <li key={`${row.row}:${index}`}>Excel row {row.row}{row.incident_id ? ` → ${row.incident_id}` : ""}: {warning}</li>))}</ul>}<div className="flex flex-wrap gap-4"><button type="button" className="underline" onClick={() => downloadImportSummary(importResult.rows)}>Download import results</button><button type="button" className="underline" onClick={() => showImportResults(false)}>View incident registry</button>{importResult.incomplete_count > 0 && <button type="button" className="underline" onClick={() => showImportResults(true)}>Review incomplete imports</button>}</div></div>}
          {importPreview && <div className="space-y-3" aria-live="polite">
            <section className="space-y-3 rounded-md border border-line p-3" aria-label="Excel column mapping">
              <div><h3 className="text-sm font-semibold text-ink-strong">Match Excel columns to incident fields</h3><p className="mt-1 text-xs text-ink-muted">Suggested matches are based on column headings. Review every populated source column. Unmapped columns will only be excluded after you explicitly confirm.</p></div>
              {mappingTemplates.length > 0 && <div className="flex flex-wrap items-end gap-2"><label className="block max-w-sm text-xs font-medium text-ink">Saved mapping template<select value={selectedTemplateName} className={`${inputClass} mt-1`} onChange={(event) => { const name = event.target.value; const template = mappingTemplates.find((item) => item.name === name); setSelectedTemplateName(name); if (!template || !importPreview) return; const next = Object.fromEntries(importPreview.columns.map((column) => [column.source_index, template.fields[column.header] ?? ""])); setColumnMapping(next); setValidatedMapping(""); setConfirmImport(false); setAcceptIgnoredColumns(false); }}><option value="">Choose a saved template</option>{mappingTemplates.map((item) => <option key={item.name} value={item.name}>{item.name}</option>)}</select></label><button type="button" disabled={!selectedTemplateName} className="rounded-md border border-line px-3 py-2 text-xs disabled:opacity-50" onClick={removeMappingTemplate}>Remove template</button></div>}
              <div className="overflow-x-auto rounded-md border border-line"><table className="w-full min-w-[650px] text-left text-xs"><thead className="bg-surface-alt uppercase text-ink-muted"><tr>{["Excel column", "Suggested match", "EFM-FIR field", "Source values"].map((label) => <th key={label} className="px-3 py-2 font-medium">{label}</th>)}</tr></thead><tbody>{importPreview.columns.map((column) => { const selectedField = importPreview.available_fields.find((field) => field.name === columnMapping[column.source_index]); return <tr key={column.source_index} className="border-t border-line"><td className="px-3 py-2 font-medium">{column.header}</td><td className="px-3 py-2">{column.suggested_field ? importPreview.available_fields.find((field) => field.name === column.suggested_field)?.label : column.confidence === "ambiguous" ? "Multiple columns suggest the same field" : "No confident match"}{column.confidence === "high" && <span className="ml-1 text-success">Suggested</span>}</td><td className="px-3 py-2"><select aria-label={`Map Excel column ${column.header}`} value={columnMapping[column.source_index] ?? ""} onChange={(event) => { setColumnMapping((current) => ({ ...current, [column.source_index]: event.target.value })); setValidatedMapping(""); setConfirmImport(false); setAcceptIgnoredColumns(false); }} className={`${inputClass} min-w-52`}><option value="">Do not import this column</option>{importPreview.available_fields.map((field) => <option key={field.name} value={field.name}>{field.label}</option>)}</select>{selectedField && <span className="mt-1 block max-w-sm text-[11px] text-ink-muted">{selectedField.description}</span>}</td><td className="px-3 py-2">{column.populated_rows} populated rows</td></tr>; })}</tbody></table></div>
              {(() => { const used = new Set(Object.values(columnMapping).filter(Boolean)); const absent = importPreview.available_fields.filter((field) => !used.has(field.name)); return <p className="text-xs text-ink-muted">EFM-FIR fields with no mapped source column: {absent.length ? absent.map((field) => field.label).join(", ") : "None"}. Missing source information remains subject to the existing incomplete-import rules.</p>; })()}
              <div className="flex flex-wrap items-end gap-2"><label className="text-xs font-medium text-ink">Save mapping on this browser for your account<input value={mappingTemplateName} onChange={(event) => setMappingTemplateName(event.target.value)} maxLength={60} placeholder="e.g. Previous incident register" className={`${inputClass} mt-1`} /></label><button type="button" disabled={!templateStorageReady || !mappingTemplateName.trim()} className="rounded-md border border-line px-3 py-2 text-xs disabled:opacity-50" onClick={saveMappingTemplate}>Save template</button><button type="button" disabled={importBusy} className="rounded-md bg-brand px-3 py-2 text-xs font-semibold text-ink-strong disabled:opacity-50" onClick={() => void previewImport()}>{validatedMapping === mappingFingerprint(columnMapping) ? "Validate mapped data again" : "Preview mapped data"}</button><span className="text-[11px] text-ink-muted">Templates are not shared across users or devices.</span></div>
              {validatedMapping !== mappingFingerprint(columnMapping) && <p role="status" className="text-xs text-warning">The mapping has changed. Preview mapped data again before importing.</p>}
            </section>
            {unresolvedImportReferences.length > 0 && <section className="space-y-3 rounded-md border border-warning/30 bg-warning/5 p-3" aria-label="Unresolved reference values"><div><h3 className="text-sm font-semibold text-ink-strong">Review unmatched reference values</h3><p className="text-xs text-ink-muted">Choose an existing active value to apply that match to every row with the same source wording. Suggestions require your confirmation; no reference records are created.</p></div><div className="grid gap-3 md:grid-cols-2">{unresolvedImportReferences.map(({ field, value, suggestion }) => {
              const mappedId = Object.entries(referenceMappings[field] ?? {}).find(([source]) => referenceKey(source) === referenceKey(value))?.[1] ?? "";
              const mappedCategory = categories.data?.find((item) => item.id === mappedId || referenceKey(item.name) === referenceKey(value));
              const options = field === "category" ? categories.data ?? []
                : field === "fraud_type" ? (importSubtypes.data ?? []).filter((item) => !item.fraud_type_id || (mappedCategory && item.fraud_type_id === mappedCategory.id))
                  : field === "branch" ? branches.data ?? [] : statuses.data ?? [];
              const label = field === "category" ? "Fraud Category" : field === "fraud_type" ? "Fraud Type" : field === "branch" ? "Responsible Branch" : "Historical status";
              return <label key={`${field}:${referenceKey(value)}`} className="text-xs font-medium text-ink">{label}: <span className="font-normal">{value}</span>{suggestion && <span className="mt-1 block font-normal text-ink-muted">Suggested match: {suggestion.name} ({suggestion.confidence})</span>}<select value={mappedId} onChange={(event) => updateReferenceMapping(field, value, event.target.value)} className={`${inputClass} mt-1`}><option value="">Leave unresolved for later completion</option>{options.map((option) => <option key={option.id} value={option.id}>{option.name}</option>)}</select>{field === "fraud_type" && <span className="mt-1 block font-normal text-ink-muted">Fraud Types may be independent or linked to the selected Fraud Category.</span>}</label>;
            })}</div>{validatedReferences !== JSON.stringify(referenceMappings) && <p role="status" className="text-xs text-warning">Reference selections changed. Preview the file again to validate them.</p>}</section>}
            <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-5" aria-label="Import validation summary"><div className="rounded border border-line p-2 text-sm"><strong>{importPreview.total_rows}</strong><span className="ml-1 text-ink-muted">scanned</span></div><div className="rounded border border-success/30 p-2 text-sm"><strong>{importPreview.ready_rows}</strong><span className="ml-1 text-ink-muted">ready</span></div><div className="rounded border border-warning/30 p-2 text-sm"><strong>{importPreview.needs_review_rows}</strong><span className="ml-1 text-ink-muted">needs review</span></div><div className="rounded border border-danger/30 p-2 text-sm"><strong>{importPreview.rejected_rows}</strong><span className="ml-1 text-ink-muted">blocked</span></div><div className="rounded border border-line p-2 text-sm"><strong>{importPreview.warning_rows}</strong><span className="ml-1 text-ink-muted">with warnings</span></div></div>
            {validatedImportSettings !== importSettingsFingerprint() && <p role="status" className="text-xs text-warning">Import settings or row corrections changed. Preview again to recheck before importing.</p>}
            <div className="flex flex-wrap gap-2" role="group" aria-label="Filter import rows">{[["all", "All rows"], ["ready", "Ready"], ["needs_review", "Needs review"], ["blocked", "Blocked"], ["warnings", "Warnings"]].map(([value, label]) => <button key={value} type="button" onClick={() => { setImportRowFilter(value); setImportRowPage(1); }} aria-pressed={importRowFilter === value} className={`rounded-md border px-3 py-1.5 text-xs ${importRowFilter === value ? "border-brand bg-brand/10 font-semibold text-ink-strong" : "border-line text-ink-muted"}`}>{label}</button>)}</div>
            <button type="button" className="text-xs font-medium text-ink underline" onClick={() => downloadImportSummary(importPreview.result_rows, "import-preview-results")}>Download all preview row results</button>
            {importPreview.ignored_columns.length > 0 && <label className="flex items-start gap-2 rounded-md border border-warning/30 bg-warning/5 p-3 text-sm"><input type="checkbox" checked={acceptIgnoredColumns} onChange={(event) => setAcceptIgnoredColumns(event.target.checked)} className="mt-0.5 accent-brand" /><span>These populated source columns are not mapped and will be excluded from the incident records: <strong>{importPreview.ignored_columns.join(", ")}</strong>. I have reviewed and approve excluding them.</span></label>}
            <div className="overflow-x-auto rounded-md border border-line"><table className="w-full min-w-[900px] text-left text-xs"><thead className="bg-surface-alt uppercase text-ink-muted"><tr>{["Source row", "Incident ID", "Detection date", "Fraud Category / Type", "Severity", "Financial loss", "Currency", "Import result", "Main issue"].map((title) => <th key={title} className="px-3 py-2 font-medium">{title}</th>)}</tr></thead><tbody>{visibleImportRows.map((row) => <Fragment key={row.row}><tr className="border-t border-line align-top"><td className="px-3 py-2">{row.row}</td><td className="whitespace-nowrap px-3 py-2 font-medium">{row.incident_id ?? "Assigned on import"}</td><td className="whitespace-nowrap px-3 py-2">{row.detection_date ?? row.source_values.date_detected ?? "Not recorded"}</td><td className="max-w-56 px-3 py-2">{row.fraud_category ?? "Unresolved"}{row.fraud_type ? ` / ${row.fraud_type}` : ""}</td><td className="px-3 py-2">{row.severity ?? "Not recorded"}</td><td className="whitespace-nowrap px-3 py-2 text-right tabular-nums">{row.financial_loss ?? "Not recorded"}</td><td className="px-3 py-2">{row.currency ?? (row.financial_loss !== null ? "Currency unknown" : "Not applicable")}</td><td className="px-3 py-2 font-medium">{row.classification === "blocked" ? "Blocked" : row.classification === "needs_review" ? "Needs review" : "Ready"}</td><td className="max-w-64 truncate px-3 py-2" title={row.reasons[0] ?? row.warnings[0] ?? row.missing_fields[0] ?? "No issue"}>{row.reasons[0] ?? row.warnings[0] ?? (row.missing_fields.length ? `Missing ${row.missing_fields.length} item(s)` : "—")}</td></tr><tr className="border-t border-line/60 bg-surface/50"><td colSpan={9} className="px-3 py-2"><details><summary className="cursor-pointer text-xs font-medium text-ink-muted">Row {row.row} validation details</summary><div className="mt-2 grid gap-3 text-xs md:grid-cols-2"><div>{row.reasons.length > 0 && <div><strong className="text-danger">Blocked:</strong><ul className="list-inside list-disc">{row.reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul></div>}{row.warnings.length > 0 && <div className="mt-1"><strong className="text-warning">Warnings:</strong><ul className="list-inside list-disc">{row.warnings.map((warning) => <li key={warning}>{warning}</li>)}</ul></div>}{row.missing_fields.length > 0 && <p className="mt-1"><strong>Missing or unresolved:</strong> {row.missing_fields.map((field) => MISSING_FIELD_LABELS[field] ?? field.replace(/_/g, " ")).join(", ")}</p>}{row.source_net_loss && <p className="mt-1">Source Net Loss: {row.source_net_loss} · Calculated: {row.net_loss ?? "not available"}{row.net_loss_difference ? ` · Difference: ${row.net_loss_difference}` : ""}</p>}</div><div><strong>Original source values:</strong> {(["category", "fraud_type", "branch", "status"] as const).map((field) => row.source_values[field] ? `${field === "category" ? "Fraud Category" : field === "fraud_type" ? "Fraud Type" : field.replace(/_/g, " ")}: ${row.source_values[field]}` : null).filter(Boolean).join(" · ") || "None"}<p className="mt-1">Financial amounts without a currency remain unclassified and are excluded from currency-specific totals.</p></div></div></details></td></tr></Fragment>)}</tbody></table></div>
            <details className="rounded-md border border-line"><summary className="cursor-pointer px-3 py-2 text-xs font-semibold text-ink">Correct individual rows</summary><div className="space-y-3 border-t border-line p-3">{visibleImportRows.map((row) => <Fragment key={`correction-${row.row}`}>{rowCorrectionEditor(row)}</Fragment>)}{visibleImportRows.length === 0 && <p className="text-xs text-ink-muted">No rows match this filter.</p>}</div></details>
            <details className="rounded-md border border-line"><summary className="cursor-pointer px-3 py-2 text-xs font-medium text-ink">Review original mapped source values</summary><div className="overflow-x-auto"><table className="w-full min-w-[700px] text-left text-xs"><thead className="bg-surface-alt text-ink-muted"><tr><th className="px-3 py-2">Source row</th>{importPreview.columns.filter((column) => column.mapped_field).map((column) => <th key={column.source_index} className="px-3 py-2">{importPreview.available_fields.find((field) => field.name === column.mapped_field)?.label ?? column.header}</th>)}</tr></thead><tbody>{importPreview.result_rows.map((row) => <tr key={row.row} className="border-t border-line"><td className="px-3 py-2">{row.row}</td>{importPreview.columns.filter((column) => column.mapped_field).map((column) => { const value = row.source_values[column.mapped_field!]; return <td key={column.source_index} title={value ?? "Imported with no value"} className="max-w-64 truncate px-3 py-2">{value ?? "Imported with no value"}</td>; })}</tr>)}</tbody></table></div></details>
            {filteredImportRows.length > 50 && <div className="flex items-center justify-between text-xs text-ink-muted"><span>Showing {(importRowPage - 1) * 50 + 1}–{Math.min(importRowPage * 50, filteredImportRows.length)} of {filteredImportRows.length} rows</span><div className="flex gap-2"><button type="button" className="rounded border border-line px-2 py-1 disabled:opacity-40" disabled={importRowPage <= 1} onClick={() => setImportRowPage((value) => value - 1)}>Previous</button><button type="button" className="rounded border border-line px-2 py-1 disabled:opacity-40" disabled={importRowPage >= importRowPageCount} onClick={() => setImportRowPage((value) => value + 1)}>Next</button></div></div>}
            {groupedImportIssues.length > 0 && <div className="max-h-48 overflow-y-auto rounded-md border border-danger/30 p-3"><h3 className="text-sm font-semibold text-danger">Blocked rows</h3><ul className="mt-2 space-y-1 text-xs text-ink">{groupedImportIssues.map(([message, group]) => <li key={message}>{message} <span className="text-ink-muted">({group.rows.length} row{group.rows.length === 1 ? "" : "s"}: {group.rows.slice(0, 20).join(", ")}{group.rows.length > 20 ? ", …" : ""})</span></li>)}</ul>{importPreview.rejected_rows > importPreview.issues.length && <p className="mt-2 text-xs text-ink-muted">Additional issues not shown.</p>}</div>}
            {importPreview.valid_rows > 0 && <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-3"><label className="flex items-center gap-2 text-sm text-ink"><input type="checkbox" checked={confirmImport} onChange={(event) => setConfirmImport(event.target.checked)} className="accent-brand" />Import {importPreview.valid_rows} rows; skip {importPreview.rejected_rows} blocked rows.</label><button type="button" onClick={() => void commitImport()} disabled={!confirmImport || importBusy || validatedMapping !== mappingFingerprint(columnMapping) || validatedReferences !== JSON.stringify(referenceMappings) || validatedImportSettings !== importSettingsFingerprint() || (importPreview.ignored_columns.length > 0 && !acceptIgnoredColumns)} className="rounded-md bg-brand px-4 py-2 text-sm font-semibold text-ink-strong disabled:opacity-50">{importBusy ? "Importing records" : `Import ${importPreview.valid_rows} incidents`}</button></div>}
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
            <fieldset className="space-y-2"><legend className="mb-1 text-xs font-semibold uppercase tracking-wide text-ink-muted">Classification</legend><label className="block text-xs text-ink-muted">Fraud Category<select aria-label="Fraud Category" value={categoryId} onChange={(event) => { setCategoryId(event.target.value); setTypeId(""); }} className={`${inputClass} mt-1`}><option value="">All Fraud Categories</option>{categories.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label><label className="block text-xs text-ink-muted">Fraud Type<select aria-label="Fraud Type" value={typeId} onChange={(event) => setTypeId(event.target.value)} className={`${inputClass} mt-1`}><option value="">All Fraud Types</option>{types.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label><label className="block text-xs text-ink-muted">Severity<select aria-label="Severity" value={severity} onChange={(event) => setSeverity(event.target.value)} className={`${inputClass} mt-1`}><option value="">All severities</option>{SEVERITIES.map((item) => <option key={item}>{item}</option>)}</select></label></fieldset>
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
                {["Incident ID", "Detection date", "Fraud Category / Type", "Severity", "Brief description", "Responsible branch", "Financial loss", "Incident status", "Registered by"].map((label) => <th key={label} scope="col" className="px-3 py-3 font-medium">{label}</th>)}
              </tr></thead>
              <tbody>{incidents.data.items.map((item) => {
                const missingLabels = item.import_missing_fields.map((field) => MISSING_FIELD_LABELS[field] ?? field.replace(/_/g, " "));
                const incomplete = item.imported_from_excel && item.import_outcome === "incomplete";
                const severityStyle = item.severity === "Critical" ? "bg-danger/10 text-danger" : item.severity === "High" ? "bg-warning/10 text-warning" : item.severity === "Medium" ? "bg-info/10 text-info" : "bg-surface-alt text-ink-muted";
                const valueOrMissing = (value: string | null, field: string, empty = "Not recorded") => value ?? (item.imported_from_excel && item.import_missing_fields.includes(field) ? "Imported with no value" : empty);
                return <tr key={item.id} className={`border-t border-line align-top hover:bg-surface/70 ${incomplete ? "bg-warning/[0.035]" : ""}`}>
                  <td className="whitespace-nowrap px-3 py-3 font-medium"><Link to={`/incidents/${item.id}`} aria-label={`Open incident ${item.incident_ref}`} className="text-brand underline-offset-2 hover:underline">{item.incident_ref}</Link>{item.imported_from_excel && <span className="mt-1 block text-[11px] font-normal text-ink-muted">Historical import · importer: {item.registered_by}</span>}{incomplete && <span title={missingLabels.length ? `Needs completion: ${missingLabels.join(", ")}` : "Needs completion"} className="mt-1 block w-fit rounded-full bg-warning/10 px-2 py-0.5 text-[11px] font-medium text-warning">Needs completion</span>}</td>
                  <td className="whitespace-nowrap px-3 py-3">{item.date_detected ? dateText(item.date_detected) : valueOrMissing(null, "date_detected")}</td>
                  <td className="px-3 py-3"><div className="font-medium text-ink">{valueOrMissing(item.fraud_category, "category")}</div><div className="mt-0.5 text-xs text-ink-muted">{valueOrMissing(item.fraud_type, "fraud_type")}</div></td>
                  <td className="px-3 py-3">{item.severity ? <span className={`inline-block rounded-full px-2 py-0.5 text-xs font-medium ${severityStyle}`}>{item.severity}</span> : valueOrMissing(null, "severity")}</td>
                  <td className="max-w-xs px-3 py-3"><p className="max-w-xs truncate" title={item.brief_description ?? undefined}>{valueOrMissing(item.brief_description, "brief_description")}</p></td>
                  <td className="px-3 py-3">{valueOrMissing(item.responsible_branch, "branch", "Not specified")}</td>
                  <td className="whitespace-nowrap px-3 py-3 text-right tabular-nums">{item.financial_loss === null ? valueOrMissing(null, "financial_loss") : <span className="font-medium">{item.currency ?? "Currency not recorded"} {moneyText(item.financial_loss)}</span>}</td>
                  <td className="px-3 py-3">{item.status ? <StatusBadge status={item.status} /> : valueOrMissing(null, "status")}{item.imported_source_status && !item.status && <span className="mt-1 block text-xs text-ink-muted">Source status: {item.imported_source_status}</span>}</td>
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
