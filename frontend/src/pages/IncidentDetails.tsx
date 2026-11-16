import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type ChangeEvent, type ReactNode } from "react";
import { Link, useParams } from "react-router-dom";

import { ErrorState, inputClass, LoadingState, PageHeader, StatusBadge } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { incidentApi, moneyText, type IncidentDetail } from "../lib/incidents";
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
type EditValues = {
  date_detected: string; channel: string; fraud_category_id: string; fraud_type_id: string; severity: string;
  brief_description: string; control_gap_identified: string; financial_loss: string; amount_recovered: string; currency: string;
};

function initialEdit(item: IncidentDetail): EditValues {
  return {
    date_detected: item.date_detected, channel: item.channel ?? "", fraud_category_id: item.fraud_category_id, fraud_type_id: item.fraud_type_id ?? "",
    severity: item.severity ?? "", brief_description: item.brief_description,
    control_gap_identified: item.control_gap_identified ?? "", financial_loss: item.financial_loss,
    amount_recovered: item.amount_recovered, currency: item.currency,
  };
}

export default function IncidentDetails() {
  const { incidentId = "" } = useParams();
  const { can, user } = useAuth();
  const queryClient = useQueryClient();
  const query = useQuery({ queryKey: ["incident", incidentId], queryFn: () => incidentApi.detail(incidentId), enabled: !!incidentId });
  const categories = useQuery({ queryKey: ["incident-categories"], queryFn: incidentApi.categories });
  const statuses = useQuery({ queryKey: ["incident-statuses"], queryFn: incidentApi.statuses });
  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState<EditValues | null>(null);
  const [selectedCategory, setSelectedCategory] = useState("");
  const [nextStatus, setNextStatus] = useState("");
  const [statusReason, setStatusReason] = useState("");
  const [confirmationReason, setConfirmationReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const incident = query.data;

  useEffect(() => {
    if (incident) setForm(initialEdit(incident));
  }, [incident]);

  const types = useQuery({
    queryKey: ["incident-types", selectedCategory || form?.fraud_category_id],
    queryFn: () => incidentApi.types(selectedCategory || form?.fraud_category_id || ""),
    enabled: editing && !!(selectedCategory || form?.fraud_category_id),
  });
  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ["incident", incidentId] });
    void queryClient.invalidateQueries({ queryKey: ["incidents"] });
    void queryClient.invalidateQueries({ queryKey: ["dash-summary"] });
    void queryClient.invalidateQueries({ queryKey: ["dash-charts"] });
    void queryClient.invalidateQueries({ queryKey: ["dash-recent"] });
  };
  const update = useMutation({
    mutationFn: async (values: EditValues) => api.patch(`/incidents/${incidentId}`, {
      date_detected: values.date_detected, channel: values.channel, fraud_category_id: values.fraud_category_id,
      fraud_type_id: values.fraud_type_id, severity: values.severity, brief_description: values.brief_description,
      control_gap_identified: values.control_gap_identified || null, financial_loss: values.financial_loss,
      amount_recovered: values.amount_recovered, currency: values.currency,
    }),
    onSuccess: () => { setEditing(false); setError(null); invalidate(); },
    onError: (reason) => setError(errorMessage(reason)),
  });
  const changeStatus = useMutation({
    mutationFn: async () => api.post(`/incidents/${incidentId}/status`, { status_id: nextStatus, reason: statusReason }),
    onSuccess: () => { setStatusReason(""); setError(null); invalidate(); },
    onError: (reason) => setError(errorMessage(reason)),
  });
  const submitIncident = useMutation({
    mutationFn: async () => api.post(`/incidents/${incidentId}/submit`),
    onSuccess: () => { setError(null); invalidate(); },
    onError: (reason) => setError(errorMessage(reason)),
  });
  const confirm = useMutation({
    mutationFn: async () => api.post(`/incidents/${incidentId}/confirmation`, {
      is_confirmed_fraud: !incident?.is_confirmed_fraud, reason: confirmationReason,
    }),
    onSuccess: () => { setConfirmationReason(""); setError(null); invalidate(); },
    onError: (reason) => setError(errorMessage(reason)),
  });

  if (query.isLoading || !incident) {
    if (query.error) return <ErrorState message={errorMessage(query.error)} onRetry={() => void query.refetch()} />;
    return <LoadingState label="Loading incident details" />;
  }
  const fullView = incident.view_scope === "full";
  const canEdit = fullView && can("incident.edit");
  const canReview = fullView && can("incident.review");
  const editField = (label: string, key: keyof EditValues, control: ReactNode, required = false) => (
    <div><label htmlFor={`edit-${key}`} className="mb-1 block text-sm font-medium text-ink">{label}{required && " *"}</label>{control}</div>
  );
  const setValue = (key: keyof EditValues) => (event: ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
    setForm((current) => current ? { ...current, [key]: event.target.value } : current);

  return (
    <div className="max-w-5xl">
      <PageHeader title={incident.incident_ref} description={incident.view_scope === "oversight" ? "Read-only oversight summary" : "Incident record and review history"}
        actions={<Link to="/incidents" className="rounded-md border border-line bg-white px-3 py-2 text-sm text-ink hover:bg-surface-alt">Back to registry</Link>} />
      {error && <div className="mb-4"><ErrorState message={error} /></div>}
      <section className="rounded-lg border border-line bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-5 py-4">
          <div className="flex items-center gap-3"><StatusBadge status={incident.status} />
            <span className={`rounded px-2 py-1 text-xs font-semibold ${incident.is_confirmed_fraud ? "bg-success/10 text-success" : "bg-surface-alt text-ink-muted"}`}>
              {incident.is_confirmed_fraud ? "Confirmed by review" : "Not confirmed"}
            </span>
          </div>
          <div className="flex gap-2">
            {can("incident.create") && incident.status === "Draft" && incident.registered_by === user?.full_name && <button type="button" disabled={submitIncident.isPending} onClick={() => submitIncident.mutate()} className="rounded-md bg-brand px-3 py-2 text-sm font-semibold text-ink-strong disabled:opacity-50">{submitIncident.isPending ? "Submitting" : "Submit incident"}</button>}
            {canEdit && !editing && <button type="button" onClick={() => { setEditing(true); setForm(initialEdit(incident)); setSelectedCategory(""); }} className="rounded-md border border-line px-3 py-2 text-sm font-medium text-ink hover:bg-surface-alt">Edit incident</button>}
          </div>
        </div>

        {editing && form ? (
          <form className="space-y-5 p-5" onSubmit={(event) => { event.preventDefault(); if (form) update.mutate(form); }}>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {editField("Detection date", "date_detected", <input id="edit-date_detected" type="date" required value={form.date_detected} onChange={setValue("date_detected")} className={inputClass} />, true)}
              {editField("Channel", "channel", <input id="edit-channel" maxLength={100} value={form.channel} onChange={setValue("channel")} className={inputClass} />)}
              {editField("Fraud category", "fraud_category_id", <select id="edit-fraud_category_id" required value={selectedCategory || form.fraud_category_id} onChange={(event) => { setSelectedCategory(event.target.value); setForm({ ...form, fraud_category_id: event.target.value, fraud_type_id: "" }); }} className={inputClass}><option value="">Select category</option>{categories.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select>, true)}
              {editField("Fraud type", "fraud_type_id", <select id="edit-fraud_type_id" value={form.fraud_type_id} onChange={setValue("fraud_type_id")} className={inputClass}><option value="">{types.data?.length ? "Select type (optional)" : "No types configured"}</option>{types.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select>)}
              {editField("Severity", "severity", <select id="edit-severity" required value={form.severity} onChange={setValue("severity")} className={inputClass}><option value="">Select severity</option>{SEVERITIES.map((value) => <option key={value}>{value}</option>)}</select>, true)}
              {editField("Currency", "currency", <input id="edit-currency" required minLength={3} maxLength={3} pattern="[A-Za-z]{3}" value={form.currency} onChange={setValue("currency")} className={inputClass} />)}
            </div>
            {editField("Brief description", "brief_description", <textarea id="edit-brief_description" required maxLength={500} rows={3} value={form.brief_description} onChange={setValue("brief_description")} className={inputClass} />, true)}
            <div className="grid gap-4 sm:grid-cols-2">
              {editField("Financial loss", "financial_loss", <input id="edit-financial_loss" type="number" min="0" step="0.01" required value={form.financial_loss} onChange={setValue("financial_loss")} className={inputClass} />)}
              {editField("Amount recovered", "amount_recovered", <input id="edit-amount_recovered" type="number" min="0" step="0.01" required value={form.amount_recovered} onChange={setValue("amount_recovered")} className={inputClass} />)}
            </div>
            {editField("Control gap identified", "control_gap_identified", <textarea id="edit-control_gap_identified" maxLength={10000} rows={3} value={form.control_gap_identified} onChange={setValue("control_gap_identified")} className={inputClass} />)}
            <div className="flex justify-end gap-2"><button type="button" onClick={() => setEditing(false)} className="rounded-md border border-line px-4 py-2 text-sm text-ink">Cancel</button><button type="submit" disabled={update.isPending} className="rounded-md bg-brand px-4 py-2 text-sm font-semibold text-ink-strong disabled:opacity-50">{update.isPending ? "Saving" : "Save changes"}</button></div>
          </form>
        ) : (
          <dl className="grid gap-x-6 gap-y-5 p-5 sm:grid-cols-2 lg:grid-cols-3">
            <Detail label="Detection date" value={incident.date_detected} />
            <Detail label="Channel" value={incident.channel} />
            <Detail label="Fraud category" value={incident.fraud_category} />
            <Detail label="Fraud type" value={incident.fraud_type} />
            <Detail label="Severity" value={incident.severity} />
            <Detail label="Incident date" value={incident.incident_date} />
            <Detail label="Incident status" value={incident.status} />
            <Detail label="Registered by" value={incident.registered_by} />
            {fullView && incident.historical_excel_registrar && <Detail label="Original Excel registered by" value={incident.historical_excel_registrar} />}
            <Detail label="Assigned officer" value={incident.assigned_officer} />
            <Detail label="Financial loss" value={`${incident.currency} ${moneyText(incident.financial_loss)}`} />
            <Detail label="Amount recovered" value={`${incident.currency} ${moneyText(incident.amount_recovered)}`} />
            <Detail label="Net loss" value={`${incident.currency} ${moneyText(incident.net_loss)}`} />
            <div className="sm:col-span-2 lg:col-span-3"><Detail label="Brief description" value={incident.brief_description} /></div>
            {fullView && <>
              <div className="sm:col-span-2 lg:col-span-3"><Detail label="Control gap identified" value={incident.control_gap_identified} /></div>
              <div className="sm:col-span-2 lg:col-span-3"><Detail label="Detailed description" value={incident.detailed_description} /></div>
              <Detail label="Detection method" value={incident.detection_method} />
              <Detail label="Incident location" value={incident.incident_location} />
              <Detail label="External reference" value={incident.external_reference} />
              <Detail label="Transaction reference" value={incident.transaction_reference} />
              <Detail label="Investigation status" value={incident.investigation_status} />
            </>}
            <Detail label="Last updated" value={new Date(incident.updated_at).toLocaleString()} />
          </dl>
        )}
      </section>

      {canReview && (
        <section className="mt-5 grid gap-4 lg:grid-cols-2">
          <div className="rounded-lg border border-line bg-white p-5">
            <h2 className="text-sm font-semibold text-ink-strong">Change status</h2>
            <p className="mt-1 text-xs text-ink-muted">Status changes are recorded with the reviewer and reason.</p>
            <div className="mt-3 space-y-3">
              <select aria-label="New status" value={nextStatus} onChange={(event) => setNextStatus(event.target.value)} className={inputClass}><option value="">Select status</option>{statuses.data?.filter((item) => ALLOWED_NEXT_STATUS[incident.status]?.includes(item.name)).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select>
              <textarea aria-label="Status change reason" value={statusReason} onChange={(event) => setStatusReason(event.target.value)} maxLength={1000} placeholder="Reason" className={inputClass} />
              <button type="button" disabled={!nextStatus || !statusReason.trim() || changeStatus.isPending} onClick={() => changeStatus.mutate()} className="rounded-md bg-brand px-3 py-2 text-sm font-semibold text-ink-strong disabled:opacity-50">Update status</button>
            </div>
          </div>
          <div className="rounded-lg border border-line bg-white p-5">
            <h2 className="text-sm font-semibold text-ink-strong">Fraud confirmation</h2>
            <p className="mt-1 text-xs text-ink-muted">Only authorized review actions can confirm or reverse this finding. A reason is required and audited.</p>
            <div className="mt-3 space-y-3">
              <textarea aria-label="Confirmation reason" value={confirmationReason} onChange={(event) => setConfirmationReason(event.target.value)} maxLength={1000} placeholder="Evidence-based review reason" className={inputClass} />
              <button type="button" disabled={!confirmationReason.trim() || confirm.isPending} onClick={() => confirm.mutate()} className="rounded-md border border-line px-3 py-2 text-sm font-medium text-ink disabled:opacity-50">{incident.is_confirmed_fraud ? "Reverse confirmation" : "Confirm fraud"}</button>
            </div>
          </div>
        </section>
      )}

      {fullView && <section className="mt-5 overflow-hidden rounded-lg border border-line bg-white">
        <h2 className="border-b border-line px-5 py-4 text-sm font-semibold text-ink-strong">Status history</h2>
        {incident.status_history.length ? <ol className="divide-y divide-line">{incident.status_history.map((entry, index) => <li key={`${entry.changed_at}-${index}`} className="grid gap-1 px-5 py-4 sm:grid-cols-[1fr_auto]">
          <div className="text-sm text-ink"><span className="font-medium">{entry.from_status ?? "Created"}</span> → <span className="font-medium">{entry.to_status}</span>{entry.reason && <p className="mt-1 text-xs text-ink-muted">{entry.reason}</p>}</div>
          <div className="text-xs text-ink-muted">{entry.changed_by} · {new Date(entry.changed_at).toLocaleString()}</div>
        </li>)}</ol> : <p className="px-5 py-5 text-sm text-ink-muted">No status history is available.</p>}
      </section>}
      {types.error && editing && <div className="mt-4"><ErrorState message={errorMessage(types.error)} onRetry={() => void types.refetch()} /></div>}
    </div>
  );
}

function Detail({ label, value }: { label: string; value: string | null | undefined }) {
  return <div><dt className="text-xs font-medium uppercase tracking-wide text-ink-muted">{label}</dt><dd className="mt-1 whitespace-pre-wrap break-words text-sm text-ink-strong">{value || "—"}</dd></div>;
}
