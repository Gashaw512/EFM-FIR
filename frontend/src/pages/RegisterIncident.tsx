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

function FormSection({ title, description, children }: { title: string; description?: string; children: ReactNode }) {
  return <section className="rounded-lg border border-line bg-white p-4 sm:p-5">
    <div className={`${description ? "mb-3 border-b border-line pb-3" : "mb-3"}`}>
      <h2 className="text-sm font-semibold text-ink-strong">{title}</h2>
      {description && <p className="mt-1 text-xs text-ink-muted">{description}</p>}
    </div>
    {children}
  </section>;
}

export default function RegisterIncident() {
  const { can } = useAuth();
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
  const [scenarioId, setScenarioId] = useState("");
  const [branchId, setBranchId] = useState("");
  const [branchSearch, setBranchSearch] = useState("");
  const types = useQuery({
    queryKey: ["incident-types", categoryId],
    queryFn: async () => (await api.get<RefItem[]>("/reference/fraud-subtypes", { params: { fraud_type_id: categoryId } })).data,
    enabled: !!categoryId,
  });
  const scenarios = useQuery({
    queryKey: ["incident-scenarios", categoryId, selectedTypeId],
    queryFn: async () => (await api.get<{ id: string; code: string; name: string; primary_department_name: string | null }[]>("/organization/scenarios/available", {
      params: { fraud_type_id: categoryId, fraud_subtype_id: selectedTypeId || undefined },
    })).data,
    enabled: Boolean(categoryId),
  });
  const selectedIncidentType = categories.data?.find((item) => item.id === categoryId);
  const idPreview = useQuery({
    queryKey: ["incident-id-preview", categoryId],
    queryFn: async () => (await api.get<{ configured: boolean; preview: string | null; is_preview: boolean; message: string }>(`/reference/fraud-types/${categoryId}/incident-id-preview`)).data,
    enabled: !!categoryId && !!selectedIncidentType?.can_register,
    staleTime: 0,
  });
  const [loss, setLoss] = useState("");
  const [recovered, setRecovered] = useState("");
  const [amountInvolved, setAmountInvolved] = useState("");
  const [serverError, setServerError] = useState<string | null>(null);
  const [evidenceFiles, setEvidenceFiles] = useState<File[]>([]);
  const [validationErrors, setValidationErrors] = useState<Record<string, string>>({});
  const netLossAvailable = loss.trim() !== "" && recovered.trim() !== "";
  const netLoss = netLossAvailable ? netLossText(loss, recovered) : "Not available";
  const recoveryExceedsLoss = netLossAvailable && netLoss.startsWith("-");

  const save = useMutation({
    mutationFn: async ({ form, action }: { form: HTMLFormElement; action: "save" | "submit" }) => {
      const data = new FormData(form);
      const response = await api.post<{ id: string }>("/incidents", {
        registration_request_id: requestId.current,
        date_detected: data.get("date_detected"),
        channel: data.get("channel") || null,
        fraud_category_id: data.get("fraud_category_id"),
        fraud_type_id: data.get("fraud_type_id") || null,
        fraud_scenario_id: data.get("fraud_scenario_id") || null,
        branch_id: data.get("branch_id") || null,
        external_reference: data.get("external_reference") || null,
        severity: data.get("severity"),
        brief_description: data.get("brief_description"),
        detailed_description: data.get("detailed_description") || null,
        control_gap_identified: data.get("control_gap_identified") || null,
        amount_involved: data.get("amount_involved") || null,
        financial_loss: data.get("financial_loss"),
        amount_recovered: data.get("amount_recovered") || null,
        currency: data.get("currency"),
        action,
      });
      const uploadErrors: string[] = [];
      for (const file of evidenceFiles) {
        const attachment = new FormData();
        attachment.append("file", file, file.name);
        try {
          await api.post(`/incidents/${response.data.id}/evidence`, attachment);
        } catch {
          uploadErrors.push(file.name);
        }
      }
      return { ...response.data, uploadErrors };
    },
    onSuccess: (created) => {
      sessionStorage.setItem("efm-fir.incident-registration-request-id", newRequestId());
      navigate(`/incidents/${created.id}`, { replace: true, state: { evidenceUploadErrors: created.uploadErrors } });
    },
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
      <label htmlFor={id} className="mb-1 block text-sm font-medium text-ink">{label}{required && <span className="text-danger" aria-label="required"> *</span>}</label>
      {child}
    </div>
  );

  const validateReferences = () => {
    const errors: Record<string, string> = {};
    if (!categoryId) errors.category = "Choose a fraud incident type from the approved list.";
    if (selectedTypeSearch && !selectedTypeId) errors.subtype = "Choose a subtype from the selected type or clear this optional field.";
    if (categoryId && scenarios.isLoading) errors.scenario = "Wait for the applicable fraud scenarios to load before saving.";
    if (categoryId && scenarios.error) errors.scenario = "Fraud scenarios could not be loaded. Retry before saving.";
    if ((scenarios.data?.length ?? 0) > 0 && !scenarioId) errors.scenario = "Choose the applicable configured fraud scenario.";
    if (branchSearch && !branchId) errors.branch = "Choose a branch from the approved list or clear this optional field.";
    if (recoveryExceedsLoss) errors.recovered = "Amount recovered cannot exceed financial loss.";
    setValidationErrors(errors);
    return Object.keys(errors).length === 0;
  };

  return (
    <div className="mx-auto max-w-6xl pb-4">
      <PageHeader title="Register incident" description="Record the known incident information. Your signed-in account is recorded as the registrar." />
      <p className="mb-4 text-xs text-ink-muted"><span className="font-semibold text-danger">*</span> Required</p>
      {serverError && <div role="alert" className="mb-4"><ErrorState message={serverError} /></div>}
      <form
        className="space-y-3"
        onSubmit={(event) => {
          event.preventDefault();
          if (!validateReferences()) return;
          setServerError(null);
          save.mutate({ form: event.currentTarget, action: "save" });
        }}
      >
        <FormSection title="A. Incident identification">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {field("Fraud incident type", "category", <>
              <input id="category" list="incident-category-options" required value={categorySearch} onChange={(event) => {
                const text = event.target.value;
                const match = categories.data?.find((item) => item.name.toLocaleLowerCase() === text.trim().toLocaleLowerCase());
                setCategorySearch(text); setCategoryId(match?.id ?? ""); setSelectedTypeSearch(""); setSelectedTypeId(""); setScenarioId("");
                setValidationErrors((current) => ({ ...current, category: "", subtype: "" }));
              }} className={inputClass} placeholder="Search approved incident types" />
              <datalist id="incident-category-options">{categories.data?.map((item) => <option key={item.id} value={item.name} />)}</datalist>
              <input type="hidden" name="fraud_category_id" value={categoryId} />
            </>, true)}
            {field("Incident Registry ID preview", "incident-id", <div id="incident-id" className={`${inputClass} flex items-center justify-between gap-2 bg-surface-alt font-semibold text-ink-strong`} aria-live="polite"><span>{idPreview.data?.preview ?? (categoryId ? selectedIncidentType?.can_register ? "Loading preview" : "Code not configured" : "Select an incident type")}</span><span className="rounded bg-white px-2 py-0.5 text-[10px] font-medium uppercase tracking-wide text-ink-muted">Preview</span></div>)}
            {field("Fraud subtype (optional)", "fraud-type", <>
              <input id="fraud-type" list="incident-subtype-options" value={selectedTypeSearch} disabled={!categoryId || types.isLoading} onChange={(event) => {
                const text = event.target.value;
                const match = types.data?.find((item) => item.name.toLocaleLowerCase() === text.trim().toLocaleLowerCase());
                setSelectedTypeSearch(text); setSelectedTypeId(match?.id ?? ""); setScenarioId(""); setValidationErrors((current) => ({ ...current, subtype: "", scenario: "" }));
              }} className={inputClass} placeholder={types.isLoading ? "Loading subtypes" : "Search optional subtypes"} />
              <datalist id="incident-subtype-options">{types.data?.map((item) => <option key={item.id} value={item.name} />)}</datalist>
              <input type="hidden" name="fraud_type_id" value={selectedTypeId} />
            </>)}
            {validationErrors.category && <p role="alert" className="text-xs text-danger">{validationErrors.category}</p>}
            {validationErrors.subtype && <p role="alert" className="text-xs text-danger">{validationErrors.subtype}</p>}
            {categoryId && <div className="sm:col-span-2 lg:col-span-3">
              <label htmlFor="fraud-scenario" className="mb-1 block text-sm font-medium text-ink">Fraud scenario{(scenarios.data?.length ?? 0) > 0 && <span className="text-danger" aria-label="required"> *</span>}</label>
              <select id="fraud-scenario" name="fraud_scenario_id" value={scenarioId} onChange={(event) => { setScenarioId(event.target.value); setValidationErrors((current) => ({ ...current, scenario: "" })); }} className={inputClass} disabled={scenarios.isLoading} required={(scenarios.data?.length ?? 0) > 0}>
                <option value="">{scenarios.isLoading ? "Loading scenarios" : scenarios.data?.length ? "Select applicable scenario" : "No active scenario configured"}</option>
                {scenarios.data?.map((scenario) => <option key={scenario.id} value={scenario.id}>{scenario.code} · {scenario.name}{scenario.primary_department_name ? ` · ${scenario.primary_department_name}` : " · Department not assigned"}</option>)}
              </select>
              {scenarios.data?.length === 0 && !scenarios.isLoading && <p className="mt-1 text-xs text-ink-muted">No active scenario is configured for this category and subtype. Registration may continue.</p>}
              {scenarios.error && <div role="alert" className="mt-1 flex flex-wrap items-center gap-2 text-xs text-danger"><span>Could not load configured scenarios.</span><button type="button" className="underline" onClick={() => void scenarios.refetch()}>Retry</button></div>}
              {validationErrors.scenario && <p role="alert" className="mt-1 text-xs text-danger">{validationErrors.scenario}</p>}
            </div>}
            {field("EFM Alert ID (Clari5) (optional)", "external-reference", <><input id="external-reference" name="external_reference" maxLength={100} className={inputClass} aria-describedby="efm-alert-help" /><p id="efm-alert-help" className="mt-1 text-[11px] text-ink-muted">Enter the alert reference generated by Clari5, if available.</p></>)}
            {field("Reporting channel", "channel", <>
              <input id="channel" name="channel" list="incident-channel-options" maxLength={100} className={inputClass} placeholder="Select or enter a channel" />
              <datalist id="incident-channel-options">{channels.data?.map((channel) => <option key={channel} value={channel} />)}</datalist>
            </>)}
            {field("Responsible branch (optional)", "responsible-branch", <>
              <input id="responsible-branch" list="incident-branch-options" value={branchSearch} onChange={(event) => {
                const text = event.target.value;
                const match = branches.data?.find((item) => item.name.toLocaleLowerCase() === text.trim().toLocaleLowerCase());
                setBranchSearch(text); setBranchId(match?.id ?? ""); setValidationErrors((current) => ({ ...current, branch: "" }));
              }} className={inputClass} placeholder="Search branches" />
              <datalist id="incident-branch-options">{branches.data?.map((item) => <option key={item.id} value={item.name} />)}</datalist>
              <input type="hidden" name="branch_id" value={branchId} />
              {!branchSearch && <span className="mt-1 block text-xs text-ink-muted">Not specified</span>}
            </>)}
            {validationErrors.branch && <p role="alert" className="text-xs text-danger">{validationErrors.branch}</p>}
            {categoryId && !selectedIncidentType?.can_register && <p className="text-sm text-warning sm:col-span-2">This type needs an approved Incident ID code before registration. Contact a reference administrator.</p>}
            {idPreview.data?.configured && <p className="text-xs text-ink-muted sm:col-span-3">Preview only. EFM-FIR allocates the permanent ID when the incident is saved.</p>}
            {idPreview.error && <div className="sm:col-span-3"><ErrorState message={errorMessage(idPreview.error)} onRetry={() => void idPreview.refetch()} /></div>}
          </div>
        </FormSection>

        <FormSection title="B. Incident details">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {field("Detection date", "detected", <input id="detected" name="date_detected" type="date" required defaultValue={todayLocal()} className={inputClass} />, true)}
            {field("Severity", "severity", <select id="severity" name="severity" required className={inputClass} defaultValue=""><option value="">Select severity</option>{SEVERITIES.map((value) => <option key={value}>{value}</option>)}</select>, true)}
            {field("Incident summary", "brief", <><textarea id="brief" name="brief_description" required maxLength={500} rows={2} className={inputClass} aria-describedby="summary-help" placeholder="Briefly describe the reported incident" /><p id="summary-help" className="mt-1 text-[11px] text-ink-muted">A short summary helps colleagues recognize the record.</p></>, true)}
          </div>
          <details className="mt-3 rounded-md border border-line px-3 py-2.5">
            <summary className="cursor-pointer text-sm font-medium text-ink-strong">Additional description (optional)</summary>
            <div className="mt-3">{field("Incident details", "detailed-description", <textarea id="detailed-description" name="detailed_description" maxLength={50000} rows={3} className={inputClass} />)}</div>
          </details>
        </FormSection>

        <FormSection title="C. Financial information">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            {field("Currency", "currency", <input id="currency" name="currency" required minLength={3} maxLength={3} pattern="[A-Za-z]{3}" defaultValue="ETB" className={inputClass} aria-describedby="currency-help" />, true)}
            {field("Amount involved (optional)", "amount-involved", <input id="amount-involved" name="amount_involved" type="number" min="0" step="0.01" value={amountInvolved} onChange={(event) => setAmountInvolved(event.target.value)} className={inputClass} />)}
            {field("Financial loss", "loss", <input id="loss" name="financial_loss" type="number" min="0" step="0.01" required value={loss} onChange={(event) => setLoss(event.target.value)} className={inputClass} />, true)}
            {field("Amount recovered (optional)", "recovered", <input id="recovered" name="amount_recovered" type="number" min="0" step="0.01" value={recovered} onChange={(event) => { setRecovered(event.target.value); setValidationErrors((current) => ({ ...current, recovered: "" })); }} className={inputClass} />)}
            {field("Net loss", "net-loss", <output id="net-loss" className={`${inputClass} block bg-surface-alt tabular-nums`} aria-live="polite">{netLoss}</output>)}
          </div>
          {(recoveryExceedsLoss || validationErrors.recovered) && <p role="alert" className="mt-2 text-sm text-danger">{validationErrors.recovered ?? "Amount recovered cannot exceed financial loss."}</p>}
          <p id="currency-help" className="mt-2 text-xs text-ink-muted">Amounts remain in this currency. Net loss is shown only when both loss and recovery are recorded.</p>
        </FormSection>

        <details className="rounded-lg border border-line bg-white">
          <summary className="cursor-pointer px-4 py-3 text-sm font-semibold text-ink-strong">D. Control observations (optional)</summary>
          <div className="border-t border-line p-4">{field("Control gap identified", "control-gap", <textarea id="control-gap" name="control_gap_identified" maxLength={10000} rows={2} className={inputClass} />)}</div>
        </details>

        {can("incident.evidence.upload") && <details className="rounded-lg border border-line bg-white">
          <summary className="cursor-pointer px-4 py-3 text-sm font-semibold text-ink-strong">E. Supporting evidence (optional)</summary>
          <div className="border-t border-line p-4">
            <p className="mb-3 text-xs text-ink-muted">Evidence is attached after the incident is saved and is subject to the configured upload limit. Files remain unavailable for download until they pass the configured security scan.</p>
            <label htmlFor="incident-evidence" className="mb-1 block text-sm font-medium text-ink">Choose files</label>
            <input id="incident-evidence" type="file" multiple accept=".pdf,.png,.jpg,.jpeg,.txt,.csv,.xlsx,.docx" onChange={(event) => {
              const files = Array.from(event.currentTarget.files ?? []);
              setEvidenceFiles((current) => [...current, ...files]);
              event.currentTarget.value = "";
            }} className="block w-full text-sm text-ink file:mr-3 file:rounded-md file:border file:border-line file:bg-white file:px-3 file:py-2 file:text-sm file:font-medium" />
            {evidenceFiles.length > 0 && <ul className="mt-3 divide-y divide-line rounded border border-line" aria-label="Selected evidence files">{evidenceFiles.map((file, index) => <li key={`${file.name}-${file.size}-${index}`} className="flex items-center justify-between gap-3 px-3 py-2 text-sm"><span className="min-w-0 truncate">{file.name} <span className="text-xs text-ink-muted">({(file.size / 1024).toFixed(0)} KB)</span></span><button type="button" onClick={() => setEvidenceFiles((current) => current.filter((_, itemIndex) => itemIndex !== index))} className="shrink-0 text-xs font-medium text-danger">Remove</button></li>)}</ul>}
          </div>
        </details>}

        <p className="rounded-md border border-line bg-surface-alt px-3 py-2 text-xs text-ink-muted">After saving, you can link existing people, organizations, victims, and identifiers from Incident Details. No profiles are created automatically.</p>

        {types.error && <div role="alert"><ErrorState message={errorMessage(types.error)} onRetry={() => void types.refetch()} /></div>}
        <div className="sticky bottom-0 z-20 -mx-4 flex flex-wrap items-center justify-between gap-3 border-t border-line bg-white/95 px-4 py-3 shadow-[0_-4px_12px_rgba(15,23,42,0.06)] backdrop-blur sm:-mx-6 sm:px-6">
          <p className="hidden text-xs text-ink-muted sm:block">Save a draft to continue later, or submit for the existing review workflow.</p>
          <div className="ml-auto flex flex-wrap justify-end gap-2">
          <button type="button" onClick={() => navigate("/incidents")} className="rounded-md border border-line bg-white px-4 py-2 text-sm font-medium text-ink hover:bg-surface-alt">Cancel</button>
          <button type="submit" disabled={save.isPending || scenarios.isLoading || Boolean(scenarios.error) || recoveryExceedsLoss || !canSaveDraft || !selectedIncidentType?.can_register || !idPreview.data?.configured} className="rounded-md border border-line bg-white px-4 py-2 text-sm font-medium text-ink hover:bg-surface-alt disabled:opacity-50">{save.isPending && save.variables?.action === "save" ? "Saving draft" : "Save as draft"}</button>
          <button type="button" disabled={save.isPending || scenarios.isLoading || Boolean(scenarios.error) || recoveryExceedsLoss || !canSubmit || !selectedIncidentType?.can_register || !idPreview.data?.configured} onClick={(event) => {
            const form = event.currentTarget.form;
            if (form?.reportValidity() && form && validateReferences()) {
              setServerError(null);
              save.mutate({ form, action: "submit" });
            }
          }} className="rounded-md bg-brand px-4 py-2 text-sm font-semibold text-ink-strong hover:bg-brand/90 disabled:opacity-50">{save.isPending && save.variables?.action === "submit" ? "Submitting incident" : "Submit incident"}</button>
          </div>
        </div>
      </form>
    </div>
  );
}
