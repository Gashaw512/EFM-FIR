import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { lazy, useEffect, useState, type ChangeEvent, type ReactNode } from "react";
import { Link, useLocation, useParams } from "react-router-dom";

import { buttonPrimary, buttonSecondary, ErrorState, inputClass, LoadingState, PageHeader, StatusBadge } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { dateText, incidentApi, moneyText, type IncidentDetail } from "../lib/incidents";
import { useAuth } from "../lib/auth";

const SEVERITIES = ["Low", "Medium", "High", "Critical"] as const;
const ALLOWED_NEXT_STATUS: Record<string, string[]> = {
  Draft: ["Submitted"], Submitted: ["Under Review", "Rejected"],
  "Under Review": ["Under Investigation", "Pending Approval", "Rejected"],
  "Under Investigation": ["Pending Approval", "Closed", "Rejected"],
  "Pending Approval": ["Under Investigation", "Closed", "Rejected"],
  Closed: ["Reopened"], Rejected: ["Reopened"],
  Reopened: ["Under Review", "Under Investigation", "Rejected"],
};
const AUDIT_ACTION_LABELS: Record<string, string> = {
  INCIDENT_CREATED: "Incident registered",
  INCIDENT_UPDATED: "Incident details updated",
  INCIDENT_SUBMITTED: "Incident submitted",
  INCIDENT_STATUS_CHANGED: "Status changed",
  INCIDENT_CONFIRMATION_CHANGED: "Fraud confirmation changed",
  INCIDENT_INDICATORS_VIEWED: "Indicators viewed",
  INCIDENT_IMPORTED: "Incident imported",
};
const ROUTINE_AUDIT_ACTIONS = new Set(["INCIDENT_INDICATORS_VIEWED"]);

function auditActionLabel(action: string) {
  return AUDIT_ACTION_LABELS[action] ?? action.toLocaleLowerCase().replace(/_/g, " ").replace(/^[a-z]/, (letter: string) => letter.toLocaleUpperCase());
}
type EditValues = {
  date_detected: string; channel: string; fraud_category_id: string; fraud_type_id: string; severity: string;
  branch_id: string; external_reference: string; brief_description: string; detailed_description: string; control_gap_identified: string;
  amount_involved: string; financial_loss: string; amount_recovered: string; currency: string;
};

type IncidentTab = "overview" | "parties" | "connections" | "history" | "requests" | "evidence";
const CoordinationWorkspace = lazy(() => import("./CoordinationWorkspace"));
type EvidenceItem = {
  evidence_ref: string; original_filename: string; detected_media_type: string; file_size: number; sha256: string;
  uploaded_by: string; uploaded_at: string; linked_at: string; scan_status: string; lifecycle_status: string; scan_message: string;
};

function initialEdit(item: IncidentDetail): EditValues {
  return {
    date_detected: item.date_detected ?? "", channel: item.channel ?? "", fraud_category_id: item.fraud_category_id ?? "", fraud_type_id: item.fraud_type_id ?? "",
    branch_id: item.branch_id ?? "", external_reference: item.external_reference ?? "",
    severity: item.severity ?? "", brief_description: item.brief_description ?? "", detailed_description: item.detailed_description ?? "",
    control_gap_identified: item.control_gap_identified ?? "", financial_loss: item.financial_loss ?? "",
    amount_involved: item.amount_involved ?? "", amount_recovered: item.amount_recovered ?? "", currency: item.currency ?? "",
  };
}

export default function IncidentDetails() {
  const { incidentId = "" } = useParams();
  const location = useLocation();
  const { can, user } = useAuth();
  const queryClient = useQueryClient();
  const query = useQuery({ queryKey: ["incident", incidentId], queryFn: () => incidentApi.detail(incidentId), enabled: !!incidentId });
  const categories = useQuery({ queryKey: ["incident-categories"], queryFn: incidentApi.categories });
  const statuses = useQuery({ queryKey: ["incident-statuses"], queryFn: incidentApi.statuses });
  const branches = useQuery({ queryKey: ["incident-branches"], queryFn: async () => (await api.get<{ id: string; name: string }[]>("/reference/branches")).data });
  const [editing, setEditing] = useState(false);
  const [activeTab, setActiveTab] = useState<IncidentTab>("overview");
  const [form, setForm] = useState<EditValues | null>(null);
  const [selectedCategory, setSelectedCategory] = useState("");
  const [nextStatus, setNextStatus] = useState("");
  const [statusReason, setStatusReason] = useState("");
  const [confirmationReason, setConfirmationReason] = useState("");
  const [entitySearchValue, setEntitySearchValue] = useState("");
  const [entityRole, setEntityRole] = useState("");
  const [entitySource, setEntitySource] = useState("");
  const [entityEvidence, setEntityEvidence] = useState("");
  const [entityLinkNotice, setEntityLinkNotice] = useState("");
  const [victimSearchValue, setVictimSearchValue] = useState("");
  const [indicatorType, setIndicatorType] = useState("Bank Account");
  const [indicatorValue, setIndicatorValue] = useState("");
  const [indicatorLinkMessage, setIndicatorLinkMessage] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [evidenceError, setEvidenceError] = useState<string | null>(null);
  const [evidenceFiles, setEvidenceFiles] = useState<File[]>([]);
  const [evidencePreview, setEvidencePreview] = useState<{ item: EvidenceItem; url: string } | null>(null);
  const [evidenceNotice] = useState(() => {
    const state = location.state as { evidenceUploadErrors?: string[] } | null;
    return state?.evidenceUploadErrors?.length ? `The incident was saved, but these files could not be attached: ${state.evidenceUploadErrors.join(", ")}. You can retry below.` : "";
  });
  const incident = query.data;
  const importedValue = (field: string, value: string | null | undefined) => value ?? (incident?.imported_from_excel && incident.import_missing_fields.includes(field) ? "Imported with no value" : "Not recorded");
  const financialValue = (field: string, value: string | null) => value === null ? importedValue(field, value) : `${incident?.currency ?? "Currency not recorded"} ${moneyText(value)}`;
  const financialAmount = (field: string, value: string | null) => value === null ? importedValue(field, value) : moneyText(value);
  const auditEvents = useQuery({
    queryKey: ["incident-audit", incidentId, incident?.incident_ref],
    enabled: Boolean(incident && can("audit.view")),
    queryFn: async () => (await api.get<{ items: { id: string; occurred_at: string; actor: string | null; action: string; record_type: string; record_ref: string | null }[] }>("/audit", {
      params: { record_ref: incident?.incident_ref, page: 1, page_size: 100 },
    })).data,
  });
  const recentAuditEvents = auditEvents.data?.items.filter((entry) => !ROUTINE_AUDIT_ACTIONS.has(entry.action)).slice(0, 10) ?? [];
  const canViewEvidence = can("incident.evidence.view") && can("incident.view");
  const canUploadEvidence = can("incident.evidence.upload") && can("incident.edit");
  const evidenceQuery = useQuery({
    queryKey: ["incident-evidence", incidentId],
    enabled: Boolean(incidentId && canViewEvidence),
    queryFn: async () => (await api.get<EvidenceItem[]>(`/incidents/${incidentId}/evidence`)).data,
  });
  const evidencePolicy = useQuery({
    queryKey: ["incident-evidence-policy"],
    enabled: canUploadEvidence,
    queryFn: async () => (await api.get<{ max_upload_bytes: number; allowed_extensions: string[] }>("/incidents/evidence-upload-policy")).data,
  });

  useEffect(() => {
    if (incident) setForm(initialEdit(incident));
  }, [incident]);

  const selectedFraudTypeId = selectedCategory || form?.fraud_category_id || incident?.fraud_category_id || "";
  const types = useQuery({
    queryKey: ["incident-subtypes", selectedFraudTypeId],
    queryFn: async () => (await api.get<{ id: string; name: string; fraud_type_id?: string | null }[]>(
      "/reference/fraud-subtypes", { params: selectedFraudTypeId ? { fraud_type_id: selectedFraudTypeId } : {} },
    )).data,
    enabled: editing,
  });
  const invalidate = async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["incident", incidentId] }),
      queryClient.invalidateQueries({ queryKey: ["incidents"] }),
      queryClient.invalidateQueries({ queryKey: ["dash-summary"] }),
      queryClient.invalidateQueries({ queryKey: ["dash-charts"] }),
      queryClient.invalidateQueries({ queryKey: ["dash-recent"] }),
    ]);
  };
  const update = useMutation({
    mutationFn: async (values: EditValues) => api.patch(`/incidents/${incidentId}`, {
      date_detected: values.date_detected || null, channel: values.channel || null, fraud_category_id: values.fraud_category_id || null,
      fraud_type_id: values.fraud_type_id || null, severity: values.severity || null, brief_description: values.brief_description || null,
      branch_id: values.branch_id || null, external_reference: values.external_reference || null,
      detailed_description: values.detailed_description || null, control_gap_identified: values.control_gap_identified || null,
      amount_involved: values.amount_involved || null, financial_loss: values.financial_loss || null,
      amount_recovered: values.amount_recovered || null, currency: values.currency || null,
    }),
    onSuccess: async () => { setEditing(false); setError(null); await invalidate(); },
    onError: (reason) => setError(errorMessage(reason)),
  });
  const changeStatus = useMutation({
    mutationFn: async () => api.post(`/incidents/${incidentId}/status`, { status_id: nextStatus, reason: statusReason }),
    onSuccess: async () => { setStatusReason(""); setError(null); await invalidate(); },
    onError: (reason) => setError(errorMessage(reason)),
  });
  const submitIncident = useMutation({
    mutationFn: async () => api.post(`/incidents/${incidentId}/submit`),
    onSuccess: async () => { setError(null); await invalidate(); },
    onError: (reason) => setError(errorMessage(reason)),
  });
  const confirm = useMutation({
    mutationFn: async () => api.post(`/incidents/${incidentId}/confirmation`, {
      is_confirmed_fraud: !incident?.is_confirmed_fraud, reason: confirmationReason,
    }),
    onSuccess: async () => { setConfirmationReason(""); setError(null); await invalidate(); },
    onError: (reason) => setError(errorMessage(reason)),
  });
  const entityLookup = useMutation({
    mutationFn: async () => (await api.post<{ items: { id: string; entity_ref: string; entity_type: string; full_name: string | null; association_status: string }[] }>(
      "/entities/search", { value: entitySearchValue.trim() }, { params: { page: 1, page_size: 10 } },
    )).data,
    onError: (reason) => setError(errorMessage(reason)),
  });
  const linkEntity = useMutation({
    mutationFn: async (entityId: string) => api.post(`/entities/${entityId}/incidents/${incidentId}`, {
      role: entityRole.trim() || null, source: entitySource.trim(), evidence_reference: entityEvidence.trim() || null,
    }),
    onSuccess: async () => { setError(null); setEntityLinkNotice("Profile linked to this incident. The association and incident view have been refreshed."); await invalidate(); entityLookup.mutate(); },
    onError: async (reason) => {
      const message = errorMessage(reason);
      if (message.toLocaleLowerCase().includes("already associated with this incident")) {
        setError(null);
        setEntityLinkNotice("This profile was already linked. The existing association has been refreshed below.");
        await invalidate();
        entityLookup.mutate();
        return;
      }
      setError(message);
    },
  });
  const victimLookup = useMutation({
    mutationFn: async () => (await api.post<{ items: { id: string; victim_ref: string; full_name: string | null; links: { incident_id: string }[] }[] }>(
      "/victims/search", { value: victimSearchValue.trim() }, { params: { page: 1, page_size: 10 } },
    )).data,
    onError: (reason) => setError(errorMessage(reason)),
  });
  const linkVictim = useMutation({
    mutationFn: async (victimId: string) => api.post(`/victims/${victimId}/incidents/${incidentId}`),
    onSuccess: async () => { setError(null); await invalidate(); victimLookup.mutate(); },
    onError: (reason) => setError(errorMessage(reason)),
  });
  const unlinkVictim = useMutation({
    mutationFn: async (victimId: string) => api.delete(`/victims/${victimId}/incidents/${incidentId}`),
    onSuccess: async () => { setError(null); await invalidate(); },
    onError: (reason) => setError(errorMessage(reason)),
  });
  const indicatorLookup = useMutation({
    mutationFn: async () => (await api.post<{
      found: boolean; indicator_id: string | null; indicator_type: string; value: string | null; incident_count: number; incident_refs: string[];
      incident_links: { id: string; incident_ref: string; relationship_sources: string[] }[];
      first_observed_date: string | null; last_observed_date: string | null;
    }>("/indicators/search", { indicator_type: indicatorType, value: indicatorValue.trim() })).data,
    onMutate: () => setIndicatorLinkMessage(""),
    onError: (reason) => setError(errorMessage(reason)),
  });
  const linkIndicator = useMutation({
    mutationFn: async () => api.post("/indicators", {
      indicator_type: indicatorType, value: indicatorValue.trim(), incident_ids: [incidentId],
    }),
    onSuccess: async () => { setError(null); setIndicatorLinkMessage("Identifier linked to this incident."); await invalidate(); indicatorLookup.mutate(); },
    onError: (reason) => setError(errorMessage(reason)),
  });
  const uploadEvidence = useMutation({
    mutationFn: async (files: File[]) => {
      const failures: string[] = [];
      for (const file of files) {
        const data = new FormData(); data.append("file", file, file.name);
        try { await api.post(`/incidents/${incidentId}/evidence`, data); }
        catch (reason) { failures.push(`${file.name}: ${errorMessage(reason)}`); }
      }
      return failures;
    },
    onSuccess: async (failures) => {
      setEvidenceError(failures.length ? failures.join(" ") : null);
      setEvidenceFiles([]);
      await evidenceQuery.refetch();
    },
  });
  const rescanEvidence = useMutation({
    mutationFn: async (evidenceRef: string) => api.post(`/incidents/${incidentId}/evidence/${encodeURIComponent(evidenceRef)}/scan`),
    onSuccess: async () => { setEvidenceError(null); await evidenceQuery.refetch(); },
    onError: (reason) => setEvidenceError(errorMessage(reason)),
  });
  const downloadEvidence = useMutation({
    mutationFn: async (item: EvidenceItem) => (await api.get<Blob>(`/incidents/${incidentId}/evidence/${encodeURIComponent(item.evidence_ref)}/download`, { responseType: "blob" })).data,
    onSuccess: (blob, item) => {
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a"); anchor.href = url; anchor.download = item.original_filename;
      document.body.appendChild(anchor); anchor.click(); anchor.remove(); URL.revokeObjectURL(url);
    },
    onError: (reason) => setEvidenceError(errorMessage(reason)),
  });
  const previewEvidence = useMutation({
    mutationFn: async (item: EvidenceItem) => (await api.get<Blob>(`/incidents/${incidentId}/evidence/${encodeURIComponent(item.evidence_ref)}/download`, { responseType: "blob" })).data,
    onSuccess: (blob, item) => { setEvidencePreview((previous) => { if (previous) URL.revokeObjectURL(previous.url); return { item, url: URL.createObjectURL(blob) }; }); },
    onError: (reason) => setEvidenceError(errorMessage(reason)),
  });
  useEffect(() => () => { if (evidencePreview) URL.revokeObjectURL(evidencePreview.url); }, [evidencePreview?.url]);

  if (query.isLoading || !incident) {
    if (query.error) return <ErrorState message={errorMessage(query.error)} onRetry={() => void query.refetch()} />;
    return <LoadingState label="Loading incident details" />;
  }
  const fullView = incident.view_scope === "full";
  const canEdit = fullView && can("incident.edit");
  const canReview = fullView && can("incident.review");
  const tabs: { id: IncidentTab; label: string }[] = [
    { id: "overview", label: "Overview & finances" },
    ...(fullView && (can("entity.view") || can("victim.view") || can("victim.search")) ? [{ id: "parties" as const, label: "People & victims" }] : []),
    ...(fullView && (can("indicator.search") || can("entity.view") || can("victim.view") || can("victim.search")) ? [{ id: "connections" as const, label: "Identifiers & connections" }] : []),
    ...(fullView || can("audit.view") ? [{ id: "history" as const, label: "History & review" }] : []),
    ...(fullView && can("coordination.request.view") ? [{ id: "requests" as const, label: "Departmental requests" }] : []),
    ...(canViewEvidence ? [{ id: "evidence" as const, label: "Evidence" }] : []),
  ];
  const editField = (label: string, key: keyof EditValues, control: ReactNode, required = false) => (
    <div><label htmlFor={`edit-${key}`} className="mb-1 block text-sm font-medium text-ink">{label}{required && " *"}</label>{control}</div>
  );
  const setValue = (key: keyof EditValues) => (event: ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
    setForm((current) => current ? { ...current, [key]: event.target.value } : current);

  return (
    <div className="max-w-7xl">
      <PageHeader title={incident.incident_ref} description={incident.brief_description || (incident.view_scope === "oversight" ? "Incident overview" : "Incident details and history")}
        actions={<div className="flex gap-2">{can("audit.view") && <Link to={`/audit?search=${encodeURIComponent(incident.incident_ref)}`} className="rounded-md border border-line bg-white px-3 py-2 text-sm text-ink hover:bg-surface-alt">View audit history</Link>}<Link to="/incidents" className="rounded-md border border-line bg-white px-3 py-2 text-sm text-ink hover:bg-surface-alt">Back to registry</Link></div>} />
      {error && <div className="mb-4"><ErrorState message={error} /></div>}
      <section aria-label="Incident summary" className="mb-4 rounded-lg border border-line bg-white px-4 py-3">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2 border-b border-line pb-3">
          <StatusBadge status={incident.status ?? "Incomplete import"} />
          <span className="text-sm font-medium text-ink-strong">{incident.fraud_category ?? "Category not recorded"}{incident.fraud_type ? ` · ${incident.fraud_type}` : ""}</span>
          <span className="rounded bg-surface-alt px-2 py-1 text-xs text-ink-muted">{incident.severity ?? "Severity not recorded"}</span>
          {incident.is_confirmed_fraud && <span className="rounded bg-success/10 px-2 py-1 text-xs font-medium text-success">Confirmed by review</span>}
          <div className="ml-auto flex gap-2">
            {can("incident.review") && fullView && <button type="button" onClick={() => setActiveTab("history")} className="rounded-md border border-line px-3 py-1.5 text-sm text-ink hover:bg-surface-alt">Review status</button>}
            {canEdit && !editing && <button type="button" onClick={() => { setActiveTab("overview"); setEditing(true); setForm(initialEdit(incident)); setSelectedCategory(""); }} className={buttonSecondary}>Edit incident</button>}
            {can("incident.create") && incident.status === "Draft" && incident.registered_by_user_id === user?.id && <button type="button" disabled={submitIncident.isPending} onClick={() => submitIncident.mutate()} className={buttonPrimary}>{submitIncident.isPending ? "Submitting" : "Submit incident"}</button>}
          </div>
        </div>
        <dl className="grid grid-cols-2 gap-x-4 gap-y-3 pt-3 text-sm sm:grid-cols-3 lg:grid-cols-6">
          <SummaryFact label="Detected" value={incident.date_detected ? dateText(incident.date_detected) : "Not recorded"} />
          <SummaryFact label="Incident date" value={incident.incident_date ? dateText(incident.incident_date) : "Not recorded"} />
          {fullView && <SummaryFact label="Responsible branch" value={incident.responsible_branch ?? "Not specified"} />}
          {fullView && <SummaryFact label="Assigned officer" value={incident.assigned_officer ?? "Not assigned"} />}
          <SummaryFact label="Financial loss" value={financialValue("financial_loss", incident.financial_loss)} />
          {fullView && <SummaryFact label="Clari5 Alert ID" value={incident.external_reference ?? "Not provided"} />}
        </dl>
      </section>
      <nav aria-label="Incident details sections" role="tablist" className="sticky top-0 z-10 mb-4 flex gap-1 overflow-x-auto rounded-lg border border-line bg-white p-2 text-sm">
        {tabs.map((tab, index) => <button key={tab.id} type="button" role="tab" tabIndex={activeTab === tab.id ? 0 : -1} id={`incident-tab-${tab.id}`} aria-selected={activeTab === tab.id} aria-controls={`incident-panel-${tab.id}`} onKeyDown={(event) => {
          if (event.key === "ArrowRight" || event.key === "ArrowLeft") {
            event.preventDefault();
            const nextIndex = (index + (event.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length;
            setActiveTab(tabs[nextIndex].id);
            document.getElementById(`incident-tab-${tabs[nextIndex].id}`)?.focus();
          }
        }} onClick={() => setActiveTab(tab.id)} className={`shrink-0 rounded-md px-3 py-2 font-medium ${activeTab === tab.id ? "bg-brand text-ink-strong" : "text-ink-muted hover:bg-surface-alt hover:text-ink"}`}>{tab.label}</button>)}
      </nav>
      {canViewEvidence && <div id="incident-panel-evidence" role="tabpanel" aria-labelledby="incident-tab-evidence" hidden={activeTab !== "evidence"}>
        <section className="overflow-hidden rounded-lg border border-line bg-white">
          <div className="border-b border-line px-5 py-4">
            <h2 className="text-sm font-semibold text-ink-strong">Incident evidence</h2>
            <p className="mt-1 text-xs text-ink-muted">Files are private to this incident. Evidence is not available for download until an approved security scan reports clean.</p>
          </div>
          {evidenceNotice && <p role="status" className="border-b border-warning/20 bg-warning/5 px-5 py-3 text-sm text-warning">{evidenceNotice}</p>}
          {evidenceError && <div className="p-4"><ErrorState message={evidenceError} /></div>}
          {canUploadEvidence && <form className="border-b border-line bg-surface-alt/40 p-4" onSubmit={(event) => { event.preventDefault(); if (evidenceFiles.length) { setEvidenceError(null); uploadEvidence.mutate(evidenceFiles); } }}>
            <label htmlFor="add-incident-evidence" className="mb-1 block text-sm font-medium text-ink">Add supporting files</label>
            <p className="mb-3 text-xs text-ink-muted">{evidencePolicy.data ? `${evidencePolicy.data.allowed_extensions.join(", ")} · maximum ${(evidencePolicy.data.max_upload_bytes / 1_048_576).toFixed(0)} MB per file` : evidencePolicy.isError ? "Allowed formats and size limit could not be loaded. Upload validation is enforced by the server." : "Loading allowed formats and size limit…"}</p>
            <input id="add-incident-evidence" type="file" multiple accept=".pdf,.png,.jpg,.jpeg,.webp,.txt,.csv,.xlsx,.docx" onChange={(event) => {
              const chosen = Array.from(event.currentTarget.files ?? []);
              setEvidenceFiles((current) => [...current, ...chosen]); event.currentTarget.value = "";
            }} className="block w-full text-sm text-ink file:mr-3 file:rounded-md file:border-0 file:border-line file:bg-white file:px-3 file:py-2 file:text-sm file:font-medium" />
            {evidenceFiles.length > 0 && <ul className="mt-3 divide-y divide-line rounded border border-line bg-white">{evidenceFiles.map((file, index) => <li key={`${file.name}-${file.size}-${index}`} className="flex items-center justify-between gap-3 px-3 py-2 text-sm"><span className="min-w-0 truncate">{file.name} <span className="text-xs text-ink-muted">({(file.size / 1024).toFixed(0)} KB)</span></span><button type="button" onClick={() => setEvidenceFiles((current) => current.filter((_, itemIndex) => itemIndex !== index))} className="shrink-0 text-xs font-medium text-danger">Remove</button></li>)}</ul>}
            <div className="mt-3 flex justify-end"><button type="submit" disabled={!evidenceFiles.length || uploadEvidence.isPending} className={buttonPrimary}>{uploadEvidence.isPending ? "Uploading and scanning…" : `Attach ${evidenceFiles.length || ""} file${evidenceFiles.length === 1 ? "" : "s"}`}</button></div>
          </form>}
          {evidencePreview && <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink-strong/70 p-3 sm:p-8" role="dialog" aria-modal="true" aria-label={`Evidence preview: ${evidencePreview.item.original_filename}`} onClick={() => setEvidencePreview(null)}><div className="flex max-h-full w-full max-w-5xl flex-col overflow-hidden rounded-lg bg-white shadow-xl" onClick={(event) => event.stopPropagation()}><div className="flex items-center justify-between gap-3 border-b border-line px-4 py-3"><div className="min-w-0"><h2 className="truncate font-semibold text-ink-strong">{evidencePreview.item.original_filename}</h2><p className="text-xs text-ink-muted">Preview available after a clean security scan</p></div><button type="button" autoFocus onClick={() => setEvidencePreview(null)} className={buttonSecondary}>Close preview</button></div><div className="min-h-0 flex-1 overflow-auto bg-surface-alt p-2">{evidencePreview.item.detected_media_type.startsWith("image/") ? <img src={evidencePreview.url} alt={evidencePreview.item.original_filename} className="mx-auto max-h-[75vh] max-w-full object-contain" /> : <iframe src={evidencePreview.url} title={`PDF preview: ${evidencePreview.item.original_filename}`} sandbox="" className="h-[75vh] w-full border-0" />}</div></div></div>}
          {evidenceQuery.isLoading ? <div className="p-5"><LoadingState label="Loading incident evidence" /></div> : evidenceQuery.error ? <div className="p-5"><ErrorState message={errorMessage(evidenceQuery.error)} onRetry={() => void evidenceQuery.refetch()} /></div> : evidenceQuery.data?.length ? <div className="overflow-x-auto">
            <table className="w-full min-w-[880px] text-left text-sm"><thead className="bg-surface-alt text-xs uppercase text-ink-muted"><tr>{["File", "Type and size", "Uploaded by", "Uploaded", "Integrity", "Security status", "Action"].map((label) => <th key={label} className="px-4 py-3">{label}</th>)}</tr></thead>
              <tbody>{evidenceQuery.data.map((item) => <tr key={item.evidence_ref} className="border-t border-line align-top"><td className="max-w-64 px-4 py-3"><span className="block break-words font-medium text-ink-strong" title={item.original_filename}>{item.original_filename}</span><span className="mt-1 block text-xs text-ink-muted">{item.evidence_ref}</span></td><td className="px-4 py-3 text-xs"><span className="block max-w-48 break-all text-ink-muted">{item.detected_media_type}</span><span className="mt-1 block font-medium text-ink-strong">{(item.file_size / 1024).toFixed(0)} KB</span></td><td className="max-w-40 break-words px-4 py-3">{item.uploaded_by}</td><td className="whitespace-nowrap px-4 py-3">{new Date(item.uploaded_at).toLocaleString()}</td><td className="px-4 py-3"><button type="button" title={`Copy full SHA-256: ${item.sha256}`} aria-label={`Copy full SHA-256 for ${item.original_filename}`} onClick={() => { void navigator.clipboard?.writeText(item.sha256); }} className="text-left"><code className="text-xs">SHA-256 {item.sha256.slice(0, 12)}…</code><span className="sr-only">Copy full digest</span></button></td><td className="max-w-64 px-4 py-3"><span className={`inline-flex rounded px-2 py-1 text-xs font-medium ${item.scan_status === "clean" && item.lifecycle_status === "available" ? "bg-success/10 text-success" : item.scan_status === "rejected" || item.scan_status === "failed" ? "bg-danger/10 text-danger" : "bg-warning/10 text-warning"}`}>{item.scan_status.replace(/_/g, " ")}</span><p className="mt-1 text-xs text-ink-muted">{item.scan_message}</p></td><td className="px-4 py-3"><div className="flex flex-col items-start gap-2">{item.scan_status === "clean" && item.lifecycle_status === "available" ? <>{(item.detected_media_type.startsWith("image/") || item.detected_media_type === "application/pdf") && <button type="button" disabled={previewEvidence.isPending} onClick={() => previewEvidence.mutate(item)} className="text-xs font-medium text-brand underline">Preview</button>}<button type="button" disabled={downloadEvidence.isPending} onClick={() => downloadEvidence.mutate(item)} className="text-xs font-medium text-brand underline">{downloadEvidence.isPending && downloadEvidence.variables?.evidence_ref === item.evidence_ref ? "Preparing…" : "Download"}</button></> : <span className="text-xs text-ink-muted">Download unavailable</span>}{canUploadEvidence && item.scan_status !== "clean" && <button type="button" disabled={rescanEvidence.isPending} onClick={() => rescanEvidence.mutate(item.evidence_ref)} className="text-xs font-medium text-brand underline">{rescanEvidence.isPending && rescanEvidence.variables === item.evidence_ref ? "Checking…" : "Retry security scan"}</button>}</div></td></tr>)}</tbody>
            </table>
          </div> : <p className="px-5 py-8 text-center text-sm text-ink-muted">No evidence has been attached to this incident.</p>}
        </section>
      </div>}

      {fullView && can("coordination.request.view") && <div id="incident-panel-requests" role="tabpanel" aria-labelledby="incident-tab-requests" hidden={activeTab !== "requests"}>
        <section className="rounded-lg border border-line bg-white p-4 sm:p-5">
          <div className="mb-4 flex flex-wrap items-start justify-between gap-3 border-b border-line pb-3"><div><h2 className="text-sm font-semibold text-ink-strong">Departmental requests for this incident</h2><p className="mt-1 text-xs text-ink-muted">Requests coordinate follow-up work. Their status does not change the incident status or confirm fraud.</p></div><Link to="/coordination" className="text-sm font-medium text-brand underline">Open request queue</Link></div>
          <CoordinationWorkspace incidentId={incident.id} embedded />
        </section>
      </div>}
      <div id="incident-panel-overview" role="tabpanel" aria-labelledby="incident-tab-overview" hidden={activeTab !== "overview"}>
      <section id="incident-information" className="scroll-mt-16 rounded-lg border border-line bg-white">
        <h2 className="border-b border-line px-5 py-4 text-sm font-semibold text-ink-strong">{editing ? "Edit incident" : "Incident information"}</h2>
        {incident.imported_from_excel && <p className="border-b border-line bg-surface-alt px-5 py-3 text-sm text-ink-muted">Imported from Excel{incident.import_source_row ? ` · source row ${incident.import_source_row}` : ""}{incident.import_batch_id ? ` · batch ${incident.import_batch_id}` : ""}. The authenticated importer is shown as Registered by; the original source registrar is separate. Missing source text is shown as “Imported with no value.”</p>}
        {incident.imported_from_excel && incident.import_missing_fields.length > 0 && <p className="border-b border-warning/20 bg-warning/5 px-5 py-3 text-sm text-warning">Incomplete historical record. Missing source fields: {incident.import_missing_fields.map((field) => field.replace(/_/g, " ")).join(", ")}.</p>}
        {incident.imported_from_excel && incident.import_outcome === "incomplete" && incident.imported_source_status && <p className="border-b border-line px-5 py-3 text-sm text-ink-muted">Status recorded in the source workbook: {incident.imported_source_status}. It is retained as source history and was not applied to the EFM-FIR workflow because this imported record is incomplete.</p>}
        {incident.status === "Draft" && <p className="border-b border-line bg-surface-alt px-5 py-3 text-sm text-ink-muted">This draft has not been submitted. The registering user can submit it when the required information is ready.</p>}

        {editing && form ? (
        <form className="space-y-4 p-4 sm:p-5" onSubmit={(event) => { event.preventDefault(); if (form) update.mutate(form); }}>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {editField("Detection date", "date_detected", <input id="edit-date_detected" type="date" value={form.date_detected} onChange={setValue("date_detected")} className={inputClass} />)}
              {editField("Channel", "channel", <input id="edit-channel" maxLength={100} value={form.channel} onChange={setValue("channel")} className={inputClass} />)}
              {editField("Fraud Category", "fraud_category_id", <select id="edit-fraud_category_id" value={selectedCategory || form.fraud_category_id} onChange={(event) => { setSelectedCategory(event.target.value); setForm({ ...form, fraud_category_id: event.target.value, fraud_type_id: "" }); }} className={inputClass}><option value="">Select Fraud Category</option>{categories.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select>)}
              {editField("Fraud Type", "fraud_type_id", <select id="edit-fraud_type_id" value={form.fraud_type_id} onChange={setValue("fraud_type_id")} className={inputClass}><option value="">{types.data?.length ? "Select type (optional)" : "No types configured"}</option>{types.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select>)}
              {editField("Responsible branch (optional)", "branch_id", <select id="edit-branch_id" value={form.branch_id} onChange={setValue("branch_id")} className={inputClass}><option value="">Not specified</option>{branches.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select>)}
              {editField("Severity", "severity", <select id="edit-severity" value={form.severity} onChange={setValue("severity")} className={inputClass}><option value="">Select severity</option>{SEVERITIES.map((value) => <option key={value}>{value}</option>)}</select>)}
              {editField("Currency", "currency", <input id="edit-currency" minLength={3} maxLength={3} pattern="[A-Za-z]{3}" value={form.currency} onChange={setValue("currency")} className={inputClass} />)}
            </div>
            {editField("Brief description", "brief_description", <textarea id="edit-brief_description" maxLength={500} rows={3} value={form.brief_description} onChange={setValue("brief_description")} className={inputClass} />)}
            {editField("Additional incident details (optional)", "detailed_description", <textarea id="edit-detailed_description" maxLength={50000} rows={4} value={form.detailed_description} onChange={setValue("detailed_description")} className={inputClass} />)}
            <div className="grid gap-4 sm:grid-cols-2">
              {editField("Amount involved (optional)", "amount_involved", <input id="edit-amount_involved" type="number" min="0" step="0.01" value={form.amount_involved} onChange={setValue("amount_involved")} className={inputClass} />)}
              {editField("Financial loss", "financial_loss", <input id="edit-financial_loss" type="number" min="0" step="0.01" value={form.financial_loss} onChange={setValue("financial_loss")} className={inputClass} />)}
              {editField("Amount recovered", "amount_recovered", <input id="edit-amount_recovered" type="number" min="0" step="0.01" value={form.amount_recovered} onChange={setValue("amount_recovered")} className={inputClass} />)}
            </div>
            {editField("Control gap identified", "control_gap_identified", <textarea id="edit-control_gap_identified" maxLength={10000} rows={3} value={form.control_gap_identified} onChange={setValue("control_gap_identified")} className={inputClass} />)}
            {editField("EFM Alert ID (Clari5)", "external_reference", <input id="edit-external_reference" maxLength={100} value={form.external_reference} onChange={setValue("external_reference")} className={inputClass} />)}
            <div className="flex justify-end gap-2"><button type="button" onClick={() => setEditing(false)} className="rounded-md border border-line px-4 py-2 text-sm text-ink">Cancel</button><button type="submit" disabled={update.isPending} className="rounded-md bg-brand px-4 py-2 text-sm font-semibold text-ink-strong disabled:opacity-50">{update.isPending ? "Saving" : "Save changes"}</button></div>
          </form>
        ) : (
          <dl className="grid gap-x-6 gap-y-5 p-5 sm:grid-cols-2 lg:grid-cols-3">
            <Detail label="Detection date" value={incident.date_detected ? dateText(incident.date_detected) : importedValue("date_detected", null)} />
            <Detail label="Channel" value={importedValue("channel", incident.channel)} />
            <Detail label="Fraud Category" value={importedValue("category", incident.fraud_category)} />
            <Detail label="Fraud Type" value={importedValue("fraud_type", incident.fraud_type)} />
            <Detail label="Primary department for Fraud Category" value={incident.primary_department_name ?? "Not configured"} />
            {incident.ownership_needs_review && <p role="status" className="text-sm text-warning">This incident type has conflicting preserved legacy department mappings. An administrator should review the ownership history; no department was selected automatically.</p>}
            <Detail label="Severity" value={importedValue("severity", incident.severity)} />
            <Detail label="Incident date" value={incident.incident_date ? dateText(incident.incident_date) : importedValue("date_detected", null)} />
            <Detail label="Incident status" value={importedValue("status", incident.status)} />
            <Detail label="Registered by" value={incident.registered_by} />
            {fullView && incident.imported_from_excel && (incident.historical_excel_registrar || incident.import_missing_fields.includes("historical_registrar")) && <Detail label="Original Excel registered by" value={importedValue("historical_registrar", incident.historical_excel_registrar)} />}
            <Detail label="Assigned officer" value={incident.assigned_officer} />
            <div className="sm:col-span-2 lg:col-span-3"><Detail label="Brief description" value={importedValue("brief_description", incident.brief_description)} /></div>
            {fullView && <>
              <div className="sm:col-span-2 lg:col-span-3"><Detail label="Control gap identified" value={importedValue("control_gap", incident.control_gap_identified)} /></div>
              <div className="sm:col-span-2 lg:col-span-3"><Detail label="Detailed description" value={incident.detailed_description} /></div>
              <Detail label="Detection method" value={incident.detection_method} />
              <Detail label="Incident location" value={incident.incident_location} />
              <Detail label="EFM Alert ID (Clari5)" value={importedValue("external_reference", incident.external_reference)} />
              <Detail label="Responsible branch" value={incident.responsible_branch ?? (incident.imported_from_excel && incident.import_missing_fields.includes("branch") ? "Imported with no value" : "Not specified")} />
              <Detail label="Transaction reference" value={incident.transaction_reference} />
              <Detail label="Investigation status" value={incident.investigation_status} />
            </>}
            <Detail label="Last updated" value={new Date(incident.updated_at).toLocaleString()} />
          </dl>
        )}
      </section>

      {!editing && <section id="financial-information" className="mt-4 scroll-mt-16 rounded-lg border border-line bg-white">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-3">
          <h2 className="text-sm font-semibold text-ink-strong">Financial impact</h2>
          <span className="rounded bg-surface-alt px-2 py-1 text-xs font-semibold text-ink-muted">Currency: {importedValue("currency", incident.currency)}</span>
        </div>
        <dl className="grid grid-cols-2 divide-x divide-y divide-line sm:grid-cols-4 sm:divide-y-0">
          <FinancialFact label="Amount involved" value={financialAmount("amount_involved", incident.amount_involved)} />
          <FinancialFact label="Financial loss" value={financialAmount("financial_loss", incident.financial_loss)} />
          <FinancialFact label="Amount recovered" value={financialAmount("amount_recovered", incident.amount_recovered)} />
          <FinancialFact label="Net loss" value={incident.net_loss === null ? "Not available" : financialAmount("net_loss", incident.net_loss)} prominent />
        </dl>
      </section>}
      </div>

      <div id="incident-panel-parties" role="tabpanel" aria-labelledby="incident-tab-parties" hidden={activeTab !== "parties"}>
      {fullView && can("entity.view") && <section id="people-organizations" className="mt-5 scroll-mt-16 rounded-lg border border-line bg-white">
        <div className="border-b border-line px-5 py-4">
          <h2 className="text-sm font-semibold text-ink-strong">People and organizations associated with this incident</h2>
          <p className="mt-1 text-xs text-ink-muted">Each relationship is recorded for this incident. A reported or suspected association is not proof of wrongdoing.</p>
        </div>
        {incident.associated_entities.length ? <div className="overflow-x-auto"><table className="w-full min-w-[700px] text-left text-sm"><thead className="bg-surface-alt text-xs uppercase text-ink-muted"><tr>{["Person or organization", "Type", "Role in incident", "Association", "Confidence", "Actions"].map((label) => <th key={label} className="px-4 py-3">{label}</th>)}</tr></thead><tbody>{incident.associated_entities.map((entity) => <tr key={entity.entity_id} className="border-t border-line align-top">
          <td className="px-4 py-3"><Link className="font-medium text-brand underline" to={`/entities/${entity.entity_id}`}>{entity.full_name ?? (entity.full_name_restricted ? "Name restricted" : "Name not recorded")}</Link><div className="text-xs text-ink-muted">{entity.entity_ref}</div></td>
          <td className="px-4 py-3">{entity.entity_type}</td>
          <td className="px-4 py-3">{entity.role ?? <span className="text-ink-muted">Not specified</span>}</td>
          <td className="px-4 py-3">{entity.association_status}</td>
          <td className="px-4 py-3">{entity.confidence === null ? "Not assessed" : `${entity.confidence}%`}</td>
          <td className="px-4 py-3"><Link className="font-medium text-brand underline" to={`/entities/${entity.entity_id}`}>Review profile and relationship history</Link></td>
        </tr>)}</tbody></table></div> : <p className="px-5 py-4 text-sm text-ink-muted">No profiles are linked to this incident.</p>}
        {entityLinkNotice && <p role="status" className="border-t border-line bg-success/5 px-5 py-3 text-sm text-success">{entityLinkNotice}</p>}
        {can("entity.edit") && <div className="border-t border-line p-5">
          <h3 className="text-sm font-semibold text-ink-strong">Find and link an existing profile</h3>
          <p className="mt-1 text-xs text-ink-muted">Search by an authorized exact identifier. Record the person or organization’s role in this incident; association does not establish guilt. If the person is unidentified, add an Unknown profile without inventing identity details.</p>
          <form onSubmit={(event) => { event.preventDefault(); entityLookup.mutate(); }} className="mt-3 grid gap-2 sm:grid-cols-[1fr_auto]">
            <input required aria-label="Entity identifier search" className={inputClass} value={entitySearchValue} onChange={(event) => { setEntitySearchValue(event.target.value); setEntityLinkNotice(""); entityLookup.reset(); }} placeholder="Identifier or contact reference" />
            <button className={buttonSecondary} disabled={entityLookup.isPending}>{entityLookup.isPending ? "Searching" : "Find profiles"}</button>
          </form>
          {entityLookup.data && entityLookup.data.items.length > 0 && <div className="mt-3 grid gap-2 sm:grid-cols-2">
            <label className="text-sm">Role in this incident <span className="text-ink-muted">(optional)</span><input aria-label="Role in this incident" className={`${inputClass} mt-1`} maxLength={100} value={entityRole} onChange={(event) => setEntityRole(event.target.value)} placeholder="For example: beneficiary or intermediary" /><span className="mt-1 block text-xs text-ink-muted">Use a short description of reported involvement, not a conclusion or sensitive identifier.</span></label>
            <label className="text-sm">Information source for this association<input aria-label="Association source" className={`${inputClass} mt-1`} value={entitySource} onChange={(event) => setEntitySource(event.target.value)} placeholder="Required only if you link a profile" /></label>
            <label className="text-sm">Evidence reference (optional)<input className={`${inputClass} mt-1`} value={entityEvidence} onChange={(event) => setEntityEvidence(event.target.value)} /></label>
          </div>}
          {entityLookup.data && <ul className="mt-3 divide-y divide-line rounded-md border border-line">{entityLookup.data.items.length ? entityLookup.data.items.map((entity) => {
            const existingAssociation = incident.associated_entities.find((item) => item.entity_id === entity.id);
            return <li key={entity.id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-sm">
              <span>{entity.entity_ref}{entity.full_name ? ` · ${entity.full_name}` : ""} · {entity.entity_type} · {entity.association_status} association</span>
              {existingAssociation ? <span className="flex flex-wrap items-center gap-2"><span className="text-ink-muted">Already linked · {existingAssociation.role ?? "Role not specified"} · {existingAssociation.association_status}</span><Link className="font-medium text-brand underline" to={`/entities/${entity.id}`}>View association</Link></span> : <button type="button" className={buttonSecondary} disabled={linkEntity.isPending || !entitySource.trim()} onClick={() => linkEntity.mutate(entity.id)}>Link to incident</button>}
            </li>;
          }) : <li className="px-3 py-2 text-sm text-ink-muted">No matching profile found. You can add one and link it if useful, or continue without a profile.</li>}</ul>}
          {entityLookup.data && entityLookup.data.items.length > 0 && !entitySource.trim() && <p className="mt-2 text-xs text-ink-muted">Enter an information source to enable linking. You can leave the profiles unlinked.</p>}
          {can("entity.create") && <Link className="mt-3 inline-block text-sm font-medium text-brand underline" to={`/entities?incidentId=${incidentId}`}>Add person or organization</Link>}
        </div>}
      </section>}

      {fullView && (can("victim.view") || can("victim.search")) && <section id="victims" className="mt-5 scroll-mt-16 rounded-lg border border-line bg-white">
        <div className="border-b border-line px-5 py-4">
          <h2 className="text-sm font-semibold text-ink-strong">Associated victims</h2>
          <p className="mt-1 text-xs text-ink-muted">Victim links are optional. Personal details are shown only when your access permits; association records do not duplicate incident financial figures.</p>
        </div>
        {incident.associated_victims.length ? <ul className="divide-y divide-line px-5">{incident.associated_victims.map((victim) => <li key={victim.victim_id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm">
          <span><Link className="font-medium text-ink-strong hover:underline" to={`/victims/${victim.victim_id}`}>{victim.victim_ref}</Link><span className="text-ink-muted">{victim.full_name ? ` · ${victim.full_name}` : " · Personal details restricted"}{victim.branch ? ` · ${victim.branch}` : ""}</span></span>
          {can("victim.edit") && <button type="button" className="text-sm text-danger hover:underline" disabled={unlinkVictim.isPending} onClick={() => {
            if (window.confirm(`Remove ${victim.victim_ref} from this incident? The victim profile will remain in the registry.`)) unlinkVictim.mutate(victim.victim_id);
          }}>Remove association</button>}
        </li>)}</ul> : <p className="px-5 py-4 text-sm text-ink-muted">No victims are linked to this incident.</p>}
        {incident.victim_association_history.length > 0 && <details className="border-t border-line px-5 py-3">
          <summary className="cursor-pointer text-sm font-medium text-ink">Association history</summary>
          <ul className="mt-2 space-y-1 text-xs text-ink-muted">{incident.victim_association_history.map((item, index) => <li key={`${item.changed_at}-${index}`}>{item.action}: {item.victim_ref} · {item.changed_by ?? "Unknown user"} · {new Date(item.changed_at).toLocaleString()}</li>)}</ul>
        </details>}
        {(can("victim.create") || can("victim.edit")) && <div className="border-t border-line p-5">
          {can("victim.search") && <>
            <h3 className="text-sm font-semibold text-ink-strong">Find an existing victim</h3>
            <p className="mt-1 text-xs text-ink-muted">Search uses protected exact matching. You can skip this step if no victim association is needed.</p>
            <form onSubmit={(event) => { event.preventDefault(); victimLookup.mutate(); }} className="mt-3 grid gap-2 sm:grid-cols-[1fr_auto]">
              <input required aria-label="Victim reference search" className={inputClass} value={victimSearchValue} onChange={(event) => setVictimSearchValue(event.target.value)} placeholder="Customer, account, telephone or email reference" />
              <button className={buttonSecondary} disabled={victimLookup.isPending}>{victimLookup.isPending ? "Searching" : "Find victims"}</button>
            </form>
            {victimLookup.data && <ul className="mt-3 divide-y divide-line rounded-md border border-line">{victimLookup.data.items.length ? victimLookup.data.items.map((victim) => {
              const linked = incident.associated_victims.some((item) => item.victim_id === victim.id);
              return <li key={victim.id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-sm"><span>{victim.victim_ref}{victim.full_name ? ` · ${victim.full_name}` : " · Personal details restricted"}</span>{linked ? <span className="flex items-center gap-2 text-ink-muted">Already linked <Link className="font-medium text-brand underline" to={`/victims/${victim.id}`}>View victim profile</Link></span> : can("victim.create") || can("victim.edit") ? <button type="button" className={buttonSecondary} disabled={linkVictim.isPending} onClick={() => linkVictim.mutate(victim.id)}>Link to incident</button> : null}</li>;
            }) : <li className="px-3 py-2 text-sm text-ink-muted">No matching victim found.</li>}</ul>}
          </>}
          {can("victim.create") && <Link className="mt-3 inline-block text-sm font-medium text-brand underline" to={`/victims?incidentId=${incidentId}`}>Add a new victim and link to this incident</Link>}
        </div>}
      </section>}
      </div>

      <div id="incident-panel-connections" role="tabpanel" aria-labelledby="incident-tab-connections" hidden={activeTab !== "connections"}>
      {fullView && can("indicator.search") && <section id="indicators" className="mt-5 scroll-mt-16 rounded-lg border border-line bg-white">
        <div className="border-b border-line px-5 py-4">
          <h2 className="text-sm font-semibold text-ink-strong">Associated identifiers and indicators</h2>
          <p className="mt-1 text-xs text-ink-muted">Reusable account, contact, device, and transaction references directly linked to this incident. Related incidents may also connect through a shared profile. These links are historical references, not findings of ownership or wrongdoing.</p>
        </div>
        {incident.associated_indicators.length ? <><h3 className="px-5 pt-4 text-sm font-semibold text-ink-strong">Indicators already linked to this incident</h3><ul className="divide-y divide-line px-5">{incident.associated_indicators.map((indicator) => <li key={indicator.indicator_id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm">
          <span><Link className="font-medium text-brand underline" to={`/indicators/${indicator.indicator_id}`}>{indicator.indicator_type}</Link>{indicator.role && <span className="ml-2 text-xs text-ink-muted">{indicator.role}</span>}<span className="ml-2 text-xs text-ink-muted">· <Link className="underline" to={`/indicators/${indicator.indicator_id}`}>Review indicator history</Link></span></span><span className="text-ink-muted">{indicator.value}</span>
        </li>)}</ul></> : <p className="px-5 py-4 text-sm text-ink-muted">No indicators are linked to this incident.</p>}
        {can("indicator.create") && <div className="border-t border-line p-5">
          <h3 className="text-sm font-semibold text-ink-strong">Find an existing indicator</h3>
          <form onSubmit={(event) => { event.preventDefault(); indicatorLookup.mutate(); }} className="mt-3 grid gap-2 sm:grid-cols-[220px_1fr_auto]">
            <select aria-label="Indicator type" className={inputClass} value={indicatorType} onChange={(event) => { setIndicatorType(event.target.value); setIndicatorLinkMessage(""); indicatorLookup.reset(); }}>
              {["Bank Account", "Beneficiary Account", "Telephone Number", "Email Address", "Device Identifier", "IP Address", "Digital Wallet", "Card Reference", "Transaction Reference", "Merchant Identifier", "Other"].map((type) => <option key={type}>{type}</option>)}
            </select>
            <input required aria-label="Indicator value" className={inputClass} value={indicatorValue} onChange={(event) => { setIndicatorValue(event.target.value); setIndicatorLinkMessage(""); indicatorLookup.reset(); }} placeholder="Enter the value to check" />
            <button className={buttonSecondary} disabled={indicatorLookup.isPending}>{indicatorLookup.isPending ? "Searching" : "Search history"}</button>
          </form>
          {indicatorLookup.data && <div className="mt-3 rounded-md border border-line bg-surface-alt p-3 text-sm">
            {indicatorLinkMessage && <p role="status" className="mb-2 text-success">{indicatorLinkMessage}</p>}
            {indicatorLookup.data.found ? <>
              <p><span className="font-medium">Existing historical value found.</span> {indicatorLookup.data.incident_count} incident(s) are associated with it. This is a reference match, not a fraud finding.</p>
              <p className="mt-1 text-xs text-ink-muted">{indicatorLookup.data.value ?? "Value restricted"} · First seen {indicatorLookup.data.first_observed_date ?? "not recorded"} · Last seen {indicatorLookup.data.last_observed_date ?? "not recorded"}</p>
            {indicatorLookup.data.incident_links.some((item) => item.id === incidentId && item.relationship_sources.includes("Direct incident link"))
                ? <p className="mt-2 flex flex-wrap items-center gap-2 text-xs font-medium text-success">Already directly linked to this incident.{indicatorLookup.data.indicator_id && <Link className="text-brand underline" to={`/indicators/${indicatorLookup.data.indicator_id}`}>View indicator profile</Link>}</p>
                : <button type="button" className={`${buttonPrimary} mt-2`} disabled={linkIndicator.isPending} onClick={() => linkIndicator.mutate()}>{linkIndicator.isPending ? "Linking" : indicatorLookup.data.incident_links.some((item) => item.id === incidentId) ? "Link indicator directly to this incident" : "Link existing value to incident"}</button>}
              {indicatorLookup.data.incident_refs.length > 0 && <p className="mt-2 text-xs text-ink-muted">Related incidents: {indicatorLookup.data.incident_refs.join(", ")}</p>}
            </> : <>
              <p>No matching value was found.</p>
              <p className="mt-3 text-sm font-medium text-ink-strong">Add a new reusable indicator</p>
              <p className="mt-1 text-xs text-ink-muted">No exact historical match was found. Add the value only if it is relevant to this incident.</p>
              <button type="button" className={`${buttonPrimary} mt-2`} disabled={linkIndicator.isPending} onClick={() => linkIndicator.mutate()}>{linkIndicator.isPending ? "Adding" : "Add new indicator and link"}</button>
            </>}
          </div>}
        </div>}
      </section>}

      {fullView && (can("entity.view") || can("indicator.search") || can("victim.view") || can("victim.search")) && <section id="related-incidents" className="mt-5 scroll-mt-16 rounded-lg border border-line bg-white">
        <div className="border-b border-line px-5 py-4"><h2 className="text-sm font-semibold text-ink-strong">Related historical incidents</h2><p className="mt-1 text-xs text-ink-muted">These links show shared profiles, victims, indicators, or an explicit incident relationship. A historical connection is not a finding of wrongdoing.</p></div>
        {incident.related_historical_incidents.length ? <ul className="divide-y divide-line px-5">{incident.related_historical_incidents.map((related) => <li key={related.incident_id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm">
          <Link className="font-medium text-ink-strong hover:underline" to={`/incidents/${related.incident_id}`}>{related.incident_ref}</Link><span className="text-ink-muted">{related.relationship}</span>
        </li>)}</ul> : <p className="px-5 py-4 text-sm text-ink-muted">No related incidents were found through linked profiles or indicators.</p>}
      </section>}
      </div>

      <div id="incident-panel-history" role="tabpanel" aria-labelledby="incident-tab-history" hidden={activeTab !== "history"}>
      {canReview && (
        <section className="mt-5 grid gap-4 lg:grid-cols-2">
          <div className="rounded-lg border border-line bg-white p-5">
            <h2 className="text-sm font-semibold text-ink-strong">Change status</h2>
            <p className="mt-1 text-xs text-ink-muted">Enter a reason for the status change.</p>
            <div className="mt-3 space-y-3">
              <select aria-label="New status" value={nextStatus} onChange={(event) => setNextStatus(event.target.value)} className={inputClass}><option value="">Select status</option>{statuses.data?.filter((item) => incident.status === null ? item.name === "Draft" : ALLOWED_NEXT_STATUS[incident.status]?.includes(item.name)).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select>
              <textarea aria-label="Status change reason" value={statusReason} onChange={(event) => setStatusReason(event.target.value)} maxLength={1000} placeholder="Reason" className={inputClass} />
              <button type="button" disabled={!nextStatus || !statusReason.trim() || changeStatus.isPending} onClick={() => changeStatus.mutate()} className="rounded-md bg-brand px-3 py-2 text-sm font-semibold text-ink-strong disabled:opacity-50">Update status</button>
            </div>
          </div>
          <div className="rounded-lg border border-line bg-white p-5">
            <h2 className="text-sm font-semibold text-ink-strong">Fraud confirmation</h2>
            <p className="mt-1 text-xs text-ink-muted">Provide a reason before confirming or reversing this decision.</p>
            <div className="mt-3 space-y-3">
              <textarea aria-label="Confirmation reason" value={confirmationReason} onChange={(event) => setConfirmationReason(event.target.value)} maxLength={1000} placeholder="Evidence-based review reason" className={inputClass} />
              <button type="button" disabled={!confirmationReason.trim() || confirm.isPending} onClick={() => confirm.mutate()} className="rounded-md border border-line px-3 py-2 text-sm font-medium text-ink disabled:opacity-50">{incident.is_confirmed_fraud ? "Reverse confirmation" : "Confirm fraud"}</button>
            </div>
          </div>
        </section>
      )}

      {fullView && <section id="status-history" className="mt-5 scroll-mt-16 overflow-hidden rounded-lg border border-line bg-white">
        <h2 className="border-b border-line px-5 py-4 text-sm font-semibold text-ink-strong">Status history</h2>
        {incident.status_history.length ? <ol className="divide-y divide-line">{incident.status_history.map((entry, index) => <li key={`${entry.changed_at}-${index}`} className="grid gap-1 px-5 py-4 sm:grid-cols-[1fr_auto]">
          <div className="text-sm text-ink"><span className="font-medium">{entry.from_status ?? "Created"}</span> → <span className="font-medium">{entry.to_status}</span>{entry.reason && <p className="mt-1 text-xs text-ink-muted">{entry.reason}</p>}</div>
          <div className="text-xs text-ink-muted">{entry.changed_by} · {new Date(entry.changed_at).toLocaleString()}</div>
        </li>)}</ol> : <p className="px-5 py-5 text-sm text-ink-muted">No status history is available.</p>}
      </section>}
      {can("audit.view") && <section id="audit-history" className="mt-5 scroll-mt-16 overflow-hidden rounded-lg border border-line bg-white">
        <div className="flex items-center justify-between border-b border-line px-5 py-4"><div><h2 className="text-sm font-semibold text-ink-strong">Recent audit activity</h2><p className="mt-1 text-xs text-ink-muted">Recent incident changes. Routine indicator-view events are omitted here and remain in the full Audit Trail.</p></div><Link className="text-sm font-medium text-brand underline" to={`/audit?search=${encodeURIComponent(incident.incident_ref)}`}>Open full Audit Trail</Link></div>
        {auditEvents.isLoading ? <div className="p-5"><LoadingState label="Loading incident audit history" /></div> : auditEvents.error ? <div className="p-5"><ErrorState message={errorMessage(auditEvents.error)} onRetry={() => void auditEvents.refetch()} /></div> : recentAuditEvents.length ? <div className="overflow-x-auto"><table className="w-full min-w-[620px] text-left text-sm"><thead className="bg-surface-alt text-xs uppercase text-ink-muted"><tr>{["Date and time", "User", "Action", "Record"].map((label) => <th key={label} className="px-4 py-2">{label}</th>)}</tr></thead><tbody>{recentAuditEvents.map((entry) => <tr key={entry.id} className="border-t border-line"><td className="whitespace-nowrap px-4 py-3">{new Date(entry.occurred_at).toLocaleString()}</td><td className="px-4 py-3">{entry.actor ?? "System"}</td><td className="px-4 py-3 font-medium">{auditActionLabel(entry.action)}</td><td className="px-4 py-3">{entry.record_type}{entry.record_ref ? ` · ${entry.record_ref}` : ""}</td></tr>)}</tbody></table></div> : <p className="px-5 py-5 text-sm text-ink-muted">No recent incident changes are available. Routine access events remain in the full Audit Trail.</p>}
      </section>}
      </div>
      {types.error && editing && <div className="mt-4"><ErrorState message={errorMessage(types.error)} onRetry={() => void types.refetch()} /></div>}
    </div>
  );
}

function Detail({ label, value }: { label: string; value: string | null | undefined }) {
  return <div><dt className="text-xs font-medium uppercase tracking-wide text-ink-muted">{label}</dt><dd className="mt-1 whitespace-pre-wrap break-words text-sm text-ink-strong">{value?.trim() || "Not recorded"}</dd></div>;
}

function SummaryFact({ label, value }: { label: string; value: string }) {
  return <div><dt className="text-xs text-ink-muted">{label}</dt><dd className="mt-1 truncate font-medium text-ink" title={value}>{value}</dd></div>;
}

function FinancialFact({ label, value, prominent = false }: { label: string; value: string; prominent?: boolean }) {
  return <div className={`min-w-0 px-4 py-3 ${prominent ? "bg-brand/5" : ""}`}><dt className="text-xs text-ink-muted">{label}</dt><dd className={`mt-1 break-words tabular-nums ${prominent ? "font-semibold text-ink-strong" : "font-medium text-ink"}`}>{value}</dd></div>;
}
