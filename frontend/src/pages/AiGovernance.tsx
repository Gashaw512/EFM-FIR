import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, BookOpen, CheckCircle2, ShieldCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { Card, EmptyState, ErrorState, PageHeader, buttonPrimary, buttonSecondary } from "../components/ui";
import { api, errorMessage } from "../lib/api";

type Source = {
  source_id: string; name: string; primary: boolean; active: boolean; enabled: boolean;
  credentials_exposed: false; capabilities: string[]; capability_labels: Record<string, string>;
  capability_access: Record<string, string>;
  supported_data_domains: string[]; enabled_capabilities: string[]; health_state: string;
  last_successful_check: string | null; synthetic_demonstration: { enabled: boolean; operating_profile: string; control: string };
};
type AiServiceStatus = {
  operational_model: { enabled: boolean; status: "not_configured"; provider: null; model: null; message: string };
  demonstration_model: { workspace_enabled: boolean; requested_enabled: boolean; available: boolean;
    effective_state: "deployment_disabled" | "runtime_state_error" | "disabled" | "blocked_memory" | "provider_unavailable" | "model_unavailable" | "available";
    provider: string | null; model: string | null; model_version: string | null; inference_preflight: string;
    message: string; last_successful_health_check: string | null };
};
type Section = "Overview" | "AI Service" | "Data Access" | "Knowledge" | "Governance";
const sections: Section[] = ["Overview", "AI Service", "Data Access", "Knowledge", "Governance"];
const stamp = (value?: string | null) => value ? new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(value)) : "Not available";

export default function AiGovernance({ embedded = false }: { embedded?: boolean }) {
  const client = useQueryClient();
  const [section, setSection] = useState<Section>("Overview");
  const [enabled, setEnabled] = useState(false);
  const [capabilities, setCapabilities] = useState<string[]>([]);
  const source = useQuery({ queryKey: ["operational-intelligence-sources"], retry: false, queryFn: async () => (await api.get<Source[]>("/intelligence/data-sources")).data });
  const aiService = useQuery({ queryKey: ["intelligence-ai-service-status"], enabled: section === "AI Service", retry: false, refetchInterval: 30000, queryFn: async () => (await api.get<AiServiceStatus>("/intelligence/ai-service-status")).data });
  const demoRuntime = useMutation({ mutationFn: async (requested_enabled: boolean) => (await api.put<AiServiceStatus>("/intelligence-demo/ai-runtime", { requested_enabled })).data,
    onSuccess: async () => { await client.invalidateQueries({ queryKey: ["intelligence-ai-service-status"] }); },
    onError: async () => { await client.invalidateQueries({ queryKey: ["intelligence-ai-service-status"] }); } });
  useEffect(() => {
    if (source.data?.[0]) { setEnabled(source.data[0].enabled); setCapabilities(source.data[0].enabled_capabilities); }
  }, [source.data]);
  const save = useMutation({ mutationFn: async () => {
    const current = source.data?.[0];
    if (!current) throw new Error("Information source is not available.");
    return (await api.put<Source>(`/intelligence/data-sources/${current.source_id}`, { source_id: current.source_id, enabled, enabled_capabilities: capabilities })).data;
  }, onSuccess: async () => { await client.invalidateQueries({ queryKey: ["operational-intelligence-sources"] }); } });
  const check = useMutation({ mutationFn: async () => {
    const current = source.data?.[0];
    if (!current) throw new Error("Information source is not available.");
    return (await api.post(`/intelligence/data-sources/${current.source_id}/test`)).data;
  }, onSuccess: async () => { await client.invalidateQueries({ queryKey: ["operational-intelligence-sources"] }); } });
  const item = source.data?.[0];
  const demoStatus = aiService.data?.demonstration_model;
  const health = item?.health_state === "available" ? "Connected" : item?.health_state === "unavailable" ? "Needs attention" : "Not checked";

  return <div className={embedded ? "space-y-5" : "mx-auto max-w-6xl space-y-5"}>
    {!embedded && <PageHeader title="EFM Intelligence Administration" description="Review AI service status, approved information access and governance." />}
    <div className="flex flex-wrap gap-1 border-b border-line" role="tablist" aria-label="AI administration sections">
      {sections.map((value) => <button key={value} type="button" role="tab" aria-selected={section === value} onClick={() => setSection(value)} className={`border-b-2 px-3 py-2.5 text-sm font-medium ${section === value ? "border-brand text-brand" : "border-transparent text-ink-muted hover:text-ink"}`}>{value}</button>)}
    </div>

    {section === "Overview" && <div className="grid gap-4 md:grid-cols-2">
      <Card title="Operational information"><div className="flex items-center gap-2 text-sm"><span className={`h-2.5 w-2.5 rounded-full ${item?.enabled && item.health_state === "available" ? "bg-success" : "bg-warning"}`} /><strong>{source.isLoading ? "Checking" : source.error || !item ? "Needs attention" : item.enabled ? "Enabled" : "Disabled"}</strong></div><p className="mt-2 text-sm text-ink-muted">EFM Intelligence uses the same EFM-FIR application database and respects each user’s existing access.</p><p className="mt-3 text-xs text-ink-muted">Last connection check: {health} · {stamp(item?.last_successful_check)}</p>{source.error && <div className="mt-3"><ErrorState message="Operational information status could not be loaded." onRetry={() => void source.refetch()} /></div>}</Card>
      <Card title="AI service"><p className="text-sm"><strong>Operational questions:</strong> deterministic EFM-FIR analysis; an AI model is not required.</p><p className="mt-2 text-sm text-ink-muted">No model is configured for operational record access. The optional local model, when available, is limited to the separate fictional demonstration workspace.</p></Card>
      <Card title="Approved information"><p className="text-sm text-ink-muted">Incident summaries, recorded financial information by currency and authorized coordination summaries are available according to user permissions.</p><p className="mt-2 text-sm"><strong>Knowledge documents:</strong> Not configured</p></Card>
      <Card title="Current limitations"><ul className="list-disc space-y-1 pl-5 text-sm text-ink-muted"><li>Answers are limited to approved application analysis.</li><li>Document review and indexing are not implemented.</li><li>Model training is not configured.</li></ul></Card>
    </div>}

    {section === "AI Service" && <div className="grid items-start gap-4 md:grid-cols-2">
        <Card title="Operational answers"><p className="text-sm"><strong>Configured state:</strong> {item?.enabled ? "Enabled" : "Disabled"}</p><p className="mt-2 text-sm text-ink-muted">Supported questions use validated application analysis. The language model does not query operational records or calculate figures.</p><p className="mt-3 text-sm"><strong>Provider settings:</strong> Not administrator-configurable. Operational analysis does not require a model.</p></Card>
      <Card title="Fictional demonstration model"><p className="text-sm text-ink-muted">This optional local model is separate from operational information. Its availability does not affect the employee assistant.</p>
        {aiService.isLoading ? <p className="mt-3 text-sm">Checking demonstration availability…</p> : aiService.error ? <div className="mt-3 rounded-md border border-line bg-surface-alt p-3 text-sm text-ink-muted">Demonstration model status is unavailable.</div> : demoStatus && <>
          <div className="mt-3 grid gap-2 text-sm sm:grid-cols-2"><p><span className="text-ink-muted">Status</span><br /><strong>{demoStatus.effective_state === "available" ? "Connected" : demoStatus.effective_state === "blocked_memory" || demoStatus.effective_state === "runtime_state_error" ? "Needs attention" : demoStatus.effective_state === "disabled" || demoStatus.effective_state === "deployment_disabled" ? "Disabled" : "Not connected"}</strong></p><p><span className="text-ink-muted">Provider</span><br /><strong>{demoStatus.provider ?? "Not configured"}</strong></p><p><span className="text-ink-muted">Model</span><br /><strong>{demoStatus.model ?? "Not configured"}</strong></p><p><span className="text-ink-muted">Last successful health check</span><br /><strong>{stamp(demoStatus.last_successful_health_check)}</strong></p></div>
          <p className="mt-2 text-xs text-ink-muted">{demoStatus.message}</p>
          {demoStatus.workspace_enabled && <label className="mt-4 flex items-center gap-2 border-t border-line pt-3 text-sm"><input type="checkbox" checked={demoStatus.requested_enabled} disabled={demoRuntime.isPending || aiService.isFetching || demoStatus.effective_state === "runtime_state_error"} onChange={(event) => demoRuntime.mutate(event.target.checked)} />Request demonstration model {demoStatus.requested_enabled ? "enabled" : "disabled"}</label>}
          {demoStatus.effective_state === "blocked_memory" && <p className="mt-2 text-sm text-warning">The server does not meet the memory requirement. The application remains available.</p>}
          {demoRuntime.error && <div className="mt-2"><ErrorState message="The demonstration setting could not be changed." /></div>}{demoRuntime.isSuccess && <p role="status" className="mt-2 text-sm text-success">Setting updated. Availability is confirmed by the server.</p>}
        </>}
      </Card>
      <Card title="Service configuration"><p className="text-sm text-ink-muted">Operational model and provider configuration is managed by the deployment. This workspace does not store or expose service credentials or addresses.</p><p className="mt-2 text-sm"><strong>Operational model health check:</strong> Not implemented</p></Card>
    </div>}

    {section === "Data Access" && (source.isLoading ? <Card><p className="text-sm text-ink-muted">Loading approved information…</p></Card> : source.error ? <Card><ErrorState message="Approved information settings could not be loaded." onRetry={() => void source.refetch()} /></Card> : !item ? <Card><EmptyState title="Information source unavailable" description="The EFM-FIR information source could not be loaded." /></Card> : <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(280px,.65fr)]">
      <Card title="EFM-FIR application database"><p className="text-sm text-ink-muted">This is the same information source used by EFM-FIR. No separate database or credentials are configured.</p><div className="mt-4 grid gap-2 text-sm sm:grid-cols-2"><p><span className="text-ink-muted">Last connection check</span><br /><strong>{health}</strong></p><p><span className="text-ink-muted">Operational answers</span><br /><strong>{item.enabled ? "Enabled" : "Disabled"}</strong></p><p className="sm:col-span-2"><span className="text-ink-muted">Last successful check</span><br /><strong>{stamp(item.last_successful_check)}</strong></p></div>
        <div className="mt-4"><h3 className="text-xs font-semibold uppercase tracking-wide text-ink-muted">Information areas</h3><ul className="mt-1 list-disc pl-5 text-sm leading-6">{item.supported_data_domains.map((domain) => <li key={domain}>{domain}</li>)}</ul></div>
        <label className="mt-5 flex items-center gap-2 border-t border-line pt-4 text-sm font-medium"><input type="checkbox" checked={enabled} onChange={(event) => setEnabled(event.target.checked)} />Enable operational answers</label>
        <div className="mt-4"><h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-ink-muted">Available analysis</h3><div className="divide-y divide-line">{item.capabilities.map((capability) => <label key={capability} className="flex items-start gap-2 py-2 text-sm"><input className="mt-1" type="checkbox" checked={capabilities.includes(capability)} onChange={(event) => setCapabilities((current) => event.target.checked ? [...current, capability] : current.filter((value) => value !== capability))} /><span>{item.capability_labels[capability] ?? capability.replace(/_/g, " ")}<span className="block text-xs text-ink-muted">Access: {item.capability_access[capability] ?? "Existing application permissions apply"}</span></span></label>)}</div></div>
        {save.error && <div className="mt-3"><ErrorState message={errorMessage(save.error)} /></div>}{save.isSuccess && <p role="status" className="mt-3 text-sm text-success"><CheckCircle2 size={15} className="mr-1 inline" aria-hidden />Information access settings saved.</p>}
        <div className="mt-4 flex flex-wrap gap-2"><button type="button" className={buttonPrimary} disabled={save.isPending} onClick={() => save.mutate()}>{save.isPending ? "Saving…" : "Save settings"}</button><button type="button" className={buttonSecondary} disabled={check.isPending} onClick={() => check.mutate()}>{check.isPending ? "Checking…" : <><Activity size={15} aria-hidden />Check connection</>}</button></div>
        {check.error && <div className="mt-3"><ErrorState message="Connection check failed. Check that the EFM-FIR database is available." /></div>}{check.isSuccess && <p role="status" className="mt-3 text-sm text-success">Connection check succeeded.</p>}
      </Card>
      <Card title="Access boundaries"><p className="text-sm text-ink-muted">Information is filtered by the signed-in user’s existing permissions before calculations. Department Users receive only the coordination scope their role and active membership allow. Intelligence does not grant incident access.</p><p className="mt-3 text-sm text-ink-muted">Financial amounts remain grouped by original currency. No unrestricted record search or model-generated queries are available.</p></Card>
    </div>)}

    {section === "Knowledge" && <div className="grid gap-4 md:grid-cols-2">
      <Card title="Approved knowledge"><BookOpen size={20} className="text-ink-muted" aria-hidden /><EmptyState title="No knowledge sources configured" description="No organizational documents are available to Intelligence. Incident evidence remains separate." /></Card>
      <Card title="Document review and indexing"><EmptyState title="Not implemented" description="Document registration, approval and indexing are not available. No indexing success is simulated." /></Card>
      <Card title="Retrieval access"><p className="text-sm text-ink-muted">No document retrieval is active. Any future source will require explicit review and approval and remain subject to existing access permissions.</p></Card>
    </div>}

    {section === "Governance" && <div className="grid gap-4 md:grid-cols-2">
      <Card title="Information use"><ul className="list-disc space-y-2 pl-5 text-sm text-ink-muted"><li>Operational Intelligence uses approved, permission-checked EFM-FIR services.</li><li>Knowledge retrieval and document indexing are not configured.</li><li>Confidential banking information is not used for model training.</li></ul></Card>
      <Card title="Model training"><p className="text-sm"><strong>Not configured</strong></p><p className="mt-1 text-sm text-ink-muted">No training or fine-tuning pipeline is implemented. No training action is available.</p></Card>
      <Card title="Audit and oversight"><p className="text-sm text-ink-muted">Source configuration changes and operational Intelligence queries use the existing audit trail. Sensitive prompt contents and credentials are not shown here.</p><Link to="/audit" className="mt-3 inline-flex items-center gap-2 text-sm font-medium text-brand underline"><ShieldCheck size={15} aria-hidden />Open Audit Trail</Link></Card>
      <Card title="Current limitations"><p className="text-sm text-ink-muted">Answers are limited to supported analysis and the signed-in user’s existing permissions. Document retrieval and model training are unavailable.</p></Card>
    </div>}
  </div>;
}
