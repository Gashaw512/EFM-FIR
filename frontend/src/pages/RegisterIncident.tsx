import { useMutation, useQuery } from "@tanstack/react-query";
import { useRef, useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";

import { ErrorState, inputClass, LoadingState, PageHeader } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { incidentApi, netLossText } from "../lib/incidents";
import { useAuth } from "../lib/auth";
import type { RefItem } from "../lib/incidents";

const SEVERITIES = ["Low", "Medium", "High", "Critical"] as const;

function newRequestId() {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID();
  const bytes = globalThis.crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = [...bytes].map((value) => value.toString(16).padStart(2, "0")).join("");
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

function todayLocal() {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
}

function FormSection({ title, description, children }: { title: string; description: string; children: ReactNode }) {
  return <section className="rounded-lg border border-line bg-white p-5">
    <div className="mb-4 border-b border-line pb-3">
      <h2 className="text-sm font-semibold text-ink-strong">{title}</h2>
      <p className="mt-1 text-xs text-ink-muted">{description}</p>
    </div>
    {children}
  </section>;
}

export default function RegisterIncident() {
  const { user } = useAuth();
  const requestId = useRef("");
  if (!requestId.current) {
    const stored = sessionStorage.getItem("efm-fir.incident-registration-request-id");
    requestId.current = stored || newRequestId();
    sessionStorage.setItem("efm-fir.incident-registration-request-id", requestId.current);
  }
  const navigate = useNavigate();
  const categories = useQuery({ queryKey: ["incident-categories"], queryFn: incidentApi.categories });
  const statuses = useQuery({ queryKey: ["incident-statuses"], queryFn: incidentApi.statuses });
  const channels = useQuery({ queryKey: ["incident-channels"], queryFn: incidentApi.channels });
  const branches = useQuery({ queryKey: ["incident-branches"], queryFn: async () => (await api.get<RefItem[]>("/reference/branches")).data });
  const [categoryId, setCategoryId] = useState("");
  const [categorySearch, setCategorySearch] = useState("");
  const [selectedTypeId, setSelectedTypeId] = useState("");
  const [selectedTypeSearch, setSelectedTypeSearch] = useState("");
  const [branchId, setBranchId] = useState("");
  const [branchSearch, setBranchSearch] = useState("");
  const types = useQuery({
    queryKey: ["incident-types", categoryId],
    queryFn: async () => (await api.get<RefItem[]>("/reference/fraud-subtypes", { params: { fraud_type_id: categoryId } })).data,
    enabled: !!categoryId,
  });
  const selectedIncidentType = categories.data?.find((item) => item.id === categoryId);
  const idPreview = useQuery({
    queryKey: ["incident-id-preview", categoryId],
    queryFn: async () => (await api.get<{ configured: boolean; preview: string | null; is_preview: boolean; message: string }>(`/reference/fraud-types/${categoryId}/incident-id-preview`)).data,
    enabled: !!categoryId && !!selectedIncidentType?.can_register,
    staleTime: 0,
  });
  const [loss, setLoss] = useState("0.00");
  const [recovered, setRecovered] = useState("0.00");
  const [amountInvolved, setAmountInvolved] = useState("");
  const [serverError, setServerError] = useState<string | null>(null);
  const netLoss = netLossText(loss || "0", recovered || "0");
  const recoveryExceedsLoss = netLoss.startsWith("-");

  const save = useMutation({
    mutationFn: async ({ form, action }: { form: HTMLFormElement; action: "save" | "submit" }) => {
      const data = new FormData(form);
      const response = await api.post<{ id: string }>("/incidents", {
        registration_request_id: requestId.current,
        date_detected: data.get("date_detected"),
        channel: data.get("channel") || null,
        fraud_category_id: data.get("fraud_category_id"),
        fraud_type_id: data.get("fraud_type_id") || null,
        branch_id: data.get("branch_id") || null,
        external_reference: data.get("external_reference") || null,
        severity: data.get("severity"),
        brief_description: data.get("brief_description"),
        detailed_description: data.get("detailed_description") || null,
        control_gap_identified: data.get("control_gap_identified") || null,
        amount_involved: data.get("amount_involved") || "0.00",
        financial_loss: data.get("financial_loss"),
        amount_recovered: data.get("amount_recovered"),
        currency: data.get("currency"),
        action,
      });
      return response.data;
    },
    onSuccess: (created) => { sessionStorage.setItem("efm-fir.incident-registration-request-id", newRequestId()); navigate(`/incidents/${created.id}`, { replace: true }); },
    onError: (error) => setServerError(errorMessage(error)),
  });

  if (categories.isLoading || statuses.isLoading || channels.isLoading || branches.isLoading) return <LoadingState label="Loading incident references" />;
  const loadError = categories.error ?? statuses.error ?? channels.error ?? branches.error;
  if (loadError) return <ErrorState message={errorMessage(loadError)} onRetry={() => { void categories.refetch(); void statuses.refetch(); void channels.refetch(); void branches.refetch(); }} />;
  const initialStatuses = statuses.data?.filter((item) => ["Draft", "Submitted"].includes(item.name)) ?? [];
  const canSaveDraft = initialStatuses.some((item) => item.name === "Draft");
  const canSubmit = initialStatuses.some((item) => item.name === "Submitted");

  const field = (label: string, id: string, child: ReactNode, required = false) => (
    <div>
      <label htmlFor={id} className="mb-1 block text-sm font-medium text-ink">{label}{required && <span aria-hidden="true"> *</span>}</label>
      {child}
    </div>
  );

  return (
    <div className="max-w-5xl">
      <PageHeader title="Register incident" description="Enter the incident details. The Incident ID and registered user are assigned automatically." />
      <p className="mb-4 text-xs text-ink-muted"><span aria-hidden="true">*</span> Required field. Other fields are optional unless marked otherwise. The Incident Registry ID is assigned by EFM-FIR; the optional Clari5 Alert ID is entered manually.</p>
      {serverError && <div role="alert" className="mb-4"><ErrorState message={serverError} /></div>}
      <form
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          if (!categoryId) { setServerError("Choose a fraud incident type from the approved list."); return; }
          if (selectedTypeSearch && !selectedTypeId) { setServerError("Choose a fraud subtype from the approved list or clear the optional field."); return; }
          if (branchSearch && !branchId) { setServerError("Choose a responsible branch from the approved list or clear the optional field."); return; }
          if (recoveryExceedsLoss) { setServerError("Amount recovered cannot exceed financial loss."); return; }
          setServerError(null);
          save.mutate({ form: event.currentTarget, action: "save" });
        }}
      >
        <FormSection title="A. Incident identification" description="Choose the approved incident type. The generated reference is a preview until the incident is saved.">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {field("Incident Registry ID", "incident-id", <div id="incident-id" className={`${inputClass} bg-surface-alt text-ink-muted`} aria-live="polite">{idPreview.data?.preview ?? (categoryId ? selectedIncidentType?.can_register ? "Loading preview" : "No approved code configured" : "Select a fraud type to preview")}</div>)}
            {field("Fraud incident type", "category", <>
              <input id="category" list="incident-category-options" required value={categorySearch} onChange={(event) => {
                const text = event.target.value;
                const match = categories.data?.find((item) => item.name.toLocaleLowerCase() === text.trim().toLocaleLowerCase());
                setCategorySearch(text); setCategoryId(match?.id ?? ""); setSelectedTypeSearch(""); setSelectedTypeId("");
              }} className={inputClass} placeholder="Search approved incident types" />
              <datalist id="incident-category-options">{categories.data?.map((item) => <option key={item.id} value={item.name} />)}</datalist>
              <input type="hidden" name="fraud_category_id" value={categoryId} />
            </>, true)}
            {field("Fraud subtype (optional)", "fraud-type", <>
              <input id="fraud-type" list="incident-subtype-options" value={selectedTypeSearch} disabled={!categoryId || types.isLoading} onChange={(event) => {
                const text = event.target.value;
                const match = types.data?.find((item) => item.name.toLocaleLowerCase() === text.trim().toLocaleLowerCase());
                setSelectedTypeSearch(text); setSelectedTypeId(match?.id ?? "");
              }} className={inputClass} placeholder={types.isLoading ? "Loading subtypes" : "Search optional subtypes"} />
              <datalist id="incident-subtype-options">{types.data?.map((item) => <option key={item.id} value={item.name} />)}</datalist>
              <input type="hidden" name="fraud_type_id" value={selectedTypeId} />
            </>)}
            {field("EFM Alert ID (Clari5) (optional)", "external-reference", <><input id="external-reference" name="external_reference" maxLength={100} className={inputClass} aria-describedby="efm-alert-help" /><p id="efm-alert-help" className="mt-1 text-xs text-ink-muted">External reference entered manually. Enter the alert reference generated by Clari5, if available.</p></>)}
            {field("Reporting channel", "channel", <>
              <input id="channel" name="channel" list="incident-channel-options" maxLength={100} className={inputClass} />
              <datalist id="incident-channel-options">{channels.data?.map((channel) => <option key={channel} value={channel} />)}</datalist>
            </>)}
            {field("Responsible branch (optional)", "responsible-branch", <>
              <input id="responsible-branch" list="incident-branch-options" value={branchSearch} onChange={(event) => {
                const text = event.target.value;
                const match = branches.data?.find((item) => item.name.toLocaleLowerCase() === text.trim().toLocaleLowerCase());
                setBranchSearch(text); setBranchId(match?.id ?? "");
              }} className={inputClass} placeholder="Search branch or leave not specified" />
              <datalist id="incident-branch-options">{branches.data?.map((item) => <option key={item.id} value={item.name} />)}</datalist>
              <input type="hidden" name="branch_id" value={branchId} />
              {!branchSearch && <span className="mt-1 block text-xs text-ink-muted">Not specified</span>}
            </>)}
            {categoryId && !selectedIncidentType?.can_register && <p className="text-sm text-warning sm:col-span-2">This type has no approved Incident ID code. Ask a reference administrator to configure one.</p>}
            {idPreview.data?.configured && <p className="text-xs text-ink-muted sm:col-span-2">Preview only; the official ID is allocated when saved. Changing the selected type does not reserve a sequence number.</p>}
            {idPreview.error && <div className="sm:col-span-3"><ErrorState message={errorMessage(idPreview.error)} onRetry={() => void idPreview.refetch()} /></div>}
          </div>
        </FormSection>

        <FormSection title="B. Incident information" description="Record a concise summary and the known detection details.">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {field("Detection date", "detected", <input id="detected" name="date_detected" type="date" required defaultValue={todayLocal()} className={inputClass} />, true)}
            {field("Severity", "severity", <select id="severity" name="severity" required className={inputClass} defaultValue=""><option value="">Select severity</option>{SEVERITIES.map((value) => <option key={value}>{value}</option>)}</select>, true)}
            {field("Incident summary", "brief", <textarea id="brief" name="brief_description" required maxLength={500} rows={3} className={inputClass} aria-describedby="summary-help" />, true)}
            <p className="text-xs text-ink-muted sm:col-span-2 lg:col-span-3">A new incident is saved as a draft or submitted using the actions below. The authenticated account is recorded as the registrar.</p>
            <p id="summary-help" className="text-xs text-ink-muted sm:col-span-2 lg:col-span-3">Use a short description that helps colleagues recognize the historical record.</p>
            {field("Registered by", "registered-by", <input id="registered-by" disabled value={user?.full_name ?? ""} className={`${inputClass} bg-surface-alt`} />)}
          </div>
          <details className="mt-4 rounded-md border border-line px-4 py-3">
            <summary className="cursor-pointer text-sm font-medium text-ink-strong">Additional incident description (optional)</summary>
            <div className="mt-3">{field("Incident details", "detailed-description", <textarea id="detailed-description" name="detailed_description" maxLength={50000} rows={4} className={inputClass} />)}</div>
          </details>
        </FormSection>

        <FormSection title="C. Financial information" description="Enter amounts in one original currency. Net loss is calculated automatically.">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {field("Currency", "currency", <input id="currency" name="currency" required minLength={3} maxLength={3} pattern="[A-Za-z]{3}" defaultValue="ETB" className={inputClass} aria-describedby="currency-help" />, true)}
            {field("Amount involved (optional)", "amount-involved", <input id="amount-involved" name="amount_involved" type="number" min="0" step="0.01" value={amountInvolved} onChange={(event) => setAmountInvolved(event.target.value)} className={inputClass} />)}
            {field("Financial loss", "loss", <input id="loss" name="financial_loss" type="number" min="0" step="0.01" required value={loss} onChange={(event) => setLoss(event.target.value)} className={inputClass} />, true)}
            {field("Amount recovered", "recovered", <input id="recovered" name="amount_recovered" type="number" min="0" step="0.01" required value={recovered} onChange={(event) => setRecovered(event.target.value)} className={inputClass} />, true)}
            {field("Net loss", "net-loss", <output id="net-loss" className={`${inputClass} block bg-surface-alt`} aria-live="polite">{netLoss}</output>)}
          </div>
          {recoveryExceedsLoss && <p role="alert" className="mt-2 text-sm text-danger">Amount recovered cannot exceed financial loss.</p>}
          <p id="currency-help" className="mt-2 text-xs text-ink-muted">Amounts are saved and reported separately for each currency.</p>
        </FormSection>

        <FormSection title="D. Control information" description="Add control observations when available; these fields can be updated later by authorized users.">
          {field("Control gap identified (optional)", "control-gap", <textarea id="control-gap" name="control_gap_identified" maxLength={10000} rows={3} className={inputClass} />)}
        </FormSection>

        <FormSection title="E. Related historical records" description="After saving, Incident Details lets you search and link existing people, organizations, victims, and indicators. Linking is optional; EFM-FIR will not create profiles automatically.">
          <p className="text-sm text-ink-muted">Save the incident first to receive its permanent reference. You can then link related records from the incident page.</p>
        </FormSection>

        <p className="text-sm text-ink-muted">Choose <strong>Save as draft</strong> to continue later, or <strong>Submit incident</strong> to send this record into the existing review workflow.</p>

        {types.error && <div role="alert"><ErrorState message={errorMessage(types.error)} onRetry={() => void types.refetch()} /></div>}
        <div className="flex flex-wrap justify-end gap-2 border-t border-line pt-4">
          <button type="button" onClick={() => navigate("/incidents")} className="rounded-md border border-line bg-white px-4 py-2 text-sm font-medium text-ink hover:bg-surface-alt">Cancel</button>
          <button type="submit" disabled={save.isPending || recoveryExceedsLoss || !canSaveDraft || !selectedIncidentType?.can_register || !idPreview.data?.configured} className="rounded-md border border-line bg-white px-4 py-2 text-sm font-medium text-ink hover:bg-surface-alt disabled:opacity-50">{save.isPending && save.variables?.action === "save" ? "Saving draft" : "Save as draft"}</button>
          <button type="button" disabled={save.isPending || recoveryExceedsLoss || !canSubmit || !selectedIncidentType?.can_register || !idPreview.data?.configured} onClick={(event) => {
            const form = event.currentTarget.form;
            if (recoveryExceedsLoss) { setServerError("Amount recovered cannot exceed financial loss."); return; }
            if (form?.reportValidity() && form) {
              setServerError(null);
              save.mutate({ form, action: "submit" });
            }
          }} className="rounded-md bg-brand px-4 py-2 text-sm font-semibold text-ink-strong hover:bg-brand/90 disabled:opacity-50">{save.isPending && save.variables?.action === "submit" ? "Submitting incident" : "Submit incident"}</button>
        </div>
      </form>
    </div>
  );
}
