import { useMutation, useQuery } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";

import { ErrorState, inputClass, LoadingState, PageHeader } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { incidentApi, netLossText } from "../lib/incidents";
import { useAuth } from "../lib/auth";

const SEVERITIES = ["Low", "Medium", "High", "Critical"] as const;

function todayLocal() {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
}

export default function RegisterIncident() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const categories = useQuery({ queryKey: ["incident-categories"], queryFn: incidentApi.categories });
  const statuses = useQuery({ queryKey: ["incident-statuses"], queryFn: incidentApi.statuses });
  const channels = useQuery({ queryKey: ["incident-channels"], queryFn: incidentApi.channels });
  const [categoryId, setCategoryId] = useState("");
  const types = useQuery({
    queryKey: ["incident-types", categoryId],
    queryFn: () => incidentApi.types(categoryId),
    enabled: !!categoryId,
  });
  const [loss, setLoss] = useState("0.00");
  const [recovered, setRecovered] = useState("0.00");
  const [serverError, setServerError] = useState<string | null>(null);

  const save = useMutation({
    mutationFn: async (form: HTMLFormElement) => {
      const data = new FormData(form);
      const action = String(data.get("status")) === "Submitted" ? "submit" : "save";
      const response = await api.post<{ id: string }>("/incidents", {
        date_detected: data.get("date_detected"),
        channel: data.get("channel") || null,
        fraud_category_id: data.get("fraud_category_id"),
        fraud_type_id: data.get("fraud_type_id") || null,
        severity: data.get("severity"),
        brief_description: data.get("brief_description"),
        control_gap_identified: data.get("control_gap_identified") || null,
        financial_loss: data.get("financial_loss"),
        amount_recovered: data.get("amount_recovered"),
        currency: data.get("currency"),
        action,
      });
      return response.data;
    },
    onSuccess: (created) => navigate(`/incidents/${created.id}`, { replace: true }),
    onError: (error) => setServerError(errorMessage(error)),
  });

  if (categories.isLoading || statuses.isLoading || channels.isLoading) return <LoadingState label="Loading incident references" />;
  const loadError = categories.error ?? statuses.error ?? channels.error;
  if (loadError) return <ErrorState message={errorMessage(loadError)} onRetry={() => { void categories.refetch(); void statuses.refetch(); void channels.refetch(); }} />;
  const initialStatuses = statuses.data?.filter((item) => ["Draft", "Submitted"].includes(item.name)) ?? [];

  const field = (label: string, id: string, child: ReactNode, required = false) => (
    <div>
      <label htmlFor={id} className="mb-1 block text-sm font-medium text-ink">{label}{required && <span aria-hidden="true"> *</span>}</label>
      {child}
    </div>
  );

  return (
    <div className="max-w-5xl">
      <PageHeader title="Register incident" description="Enter the manually reported incident details. The Incident ID and registered user are assigned by the system." />
      {serverError && <div role="alert" className="mb-4"><ErrorState message={serverError} /></div>}
      <form
        className="space-y-6 rounded-lg border border-line bg-white p-5"
        onSubmit={(event) => {
          event.preventDefault();
          setServerError(null);
          save.mutate(event.currentTarget);
        }}
      >
        <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {field("Incident ID", "incident-id", <div id="incident-id" className={`${inputClass} bg-surface-alt text-ink-muted`} aria-live="polite">Assigned automatically when saved</div>)}
          {field("Detection date", "detected", <input id="detected" name="date_detected" type="date" required defaultValue={todayLocal()} className={inputClass} />, true)}
          {field("Channel", "channel", <>
            <input id="channel" name="channel" list="incident-channel-options" maxLength={100} className={inputClass} />
            <datalist id="incident-channel-options">{channels.data?.map((channel) => <option key={channel} value={channel} />)}</datalist>
          </>, true)}
          {field("Fraud category", "category", <select id="category" name="fraud_category_id" required value={categoryId} onChange={(event) => setCategoryId(event.target.value)} className={inputClass}>
            <option value="">Select category</option>{categories.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select>, true)}
          {field("Fraud type", "fraud-type", <select id="fraud-type" name="fraud_type_id" disabled={!categoryId || types.isLoading} className={inputClass}>
            <option value="">{types.isLoading ? "Loading types" : types.data?.length ? "Select type (optional)" : "No types configured"}</option>{types.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select>)}
          {field("Severity", "severity", <select id="severity" name="severity" required className={inputClass} defaultValue="">
            <option value="">Select severity</option>{SEVERITIES.map((value) => <option key={value}>{value}</option>)}
          </select>, true)}
          {field("Incident status", "status", <select id="status" name="status" className={inputClass} defaultValue="Draft">
            {initialStatuses.map((item) => <option key={item.id} value={item.name}>{item.name}</option>)}
          </select>)}
          {field("Registered by", "registered-by", <input id="registered-by" disabled value={user?.full_name ?? ""} className={`${inputClass} bg-surface-alt`} />)}
          {field("Currency", "currency", <input id="currency" name="currency" required minLength={3} maxLength={3} pattern="[A-Za-z]{3}" defaultValue="ETB" className={inputClass} aria-describedby="currency-help" />)}
        </section>

        {field("Incident brief description", "brief", <textarea id="brief" name="brief_description" required maxLength={500} rows={3} className={inputClass} />, true)}

        <section className="grid gap-4 sm:grid-cols-3">
          {field("Financial loss", "loss", <input id="loss" name="financial_loss" type="number" min="0" step="0.01" required value={loss} onChange={(event) => setLoss(event.target.value)} className={inputClass} />)}
          {field("Amount recovered", "recovered", <input id="recovered" name="amount_recovered" type="number" min="0" step="0.01" required value={recovered} onChange={(event) => setRecovered(event.target.value)} className={inputClass} />)}
          {field("Net loss", "net-loss", <output id="net-loss" className={`${inputClass} block bg-surface-alt`} aria-live="polite">{netLossText(loss || "0", recovered || "0")}</output>)}
        </section>
        <p id="currency-help" className="-mt-3 text-xs text-ink-muted">Financial values are stored and reported only with this currency.</p>

        {field("Control gap identified (optional)", "control-gap", <textarea id="control-gap" name="control_gap_identified" maxLength={10000} rows={3} className={inputClass} />)}

        {types.error && <div role="alert"><ErrorState message={errorMessage(types.error)} onRetry={() => void types.refetch()} /></div>}
        <div className="flex flex-wrap justify-end gap-2 border-t border-line pt-4">
          <button type="button" onClick={() => navigate("/incidents")} className="rounded-md border border-line bg-white px-4 py-2 text-sm font-medium text-ink hover:bg-surface-alt">Cancel</button>
          <button type="submit" disabled={save.isPending || !initialStatuses.length} className="rounded-md border border-line bg-white px-4 py-2 text-sm font-medium text-ink hover:bg-surface-alt disabled:opacity-50">{save.isPending ? "Saving" : "Save"}</button>
          <button type="button" disabled={save.isPending || !initialStatuses.length} onClick={(event) => {
            const form = event.currentTarget.form;
            const statusSelect = form?.elements.namedItem("status") as HTMLSelectElement | null;
            if (statusSelect) statusSelect.value = "Submitted";
            if (form?.reportValidity()) {
              setServerError(null);
              save.mutate(form);
            }
          }} className="rounded-md bg-brand px-4 py-2 text-sm font-semibold text-ink-strong hover:bg-brand/90 disabled:opacity-50">{save.isPending ? "Submitting" : "Submit"}</button>
        </div>
      </form>
    </div>
  );
}
