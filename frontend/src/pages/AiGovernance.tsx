import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, BookOpen, CheckCircle2, ShieldCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { Card, EmptyState, ErrorState, PageHeader, buttonPrimary, buttonSecondary } from "../components/ui";
import { api, errorMessage } from "../lib/api";

type Source = {
  source_id: string; name: string; primary: boolean; active: boolean; enabled: boolean;
  credentials_exposed: false; capabilities: string[]; capability_labels: Record<string, string>;
  supported_data_domains: string[]; enabled_capabilities: string[]; health_state: string;
  last_successful_check: string | null; synthetic_demonstration: { enabled: boolean; operating_profile: string; control: string };
};
type DemoAiStatus = {
  message: string; model: string | null; available: boolean; requested_enabled: boolean;
  effective_state: "deployment_disabled" | "runtime_state_error" | "disabled" | "blocked_memory" | "provider_unavailable" | "model_unavailable" | "available";
  runtime: { enabled: boolean };
};
type Section = "Overview" | "Approved data" | "Knowledge & governance";
const sections: Section[] = ["Overview", "Approved data", "Knowledge & governance"];
const stamp = (value?: string | null) => value ? new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(value)) : "Not available";

export default function AiGovernance() {
  const client = useQueryClient();
  const [section, setSection] = useState<Section>("Overview");
  const [enabled, setEnabled] = useState(false);
  const [capabilities, setCapabilities] = useState<string[]>([]);
  const demoAi = useQuery({ queryKey: ["intelligence-ai-status"], retry: false, refetchInterval: 30000, queryFn: async () => (await api.get<DemoAiStatus>("/intelligence-demo/ai-status")).data });
  const demoRuntime = useMutation({ mutationFn: async (requested_enabled: boolean) => (await api.put<DemoAiStatus>("/intelligence-demo/ai-runtime", { requested_enabled })).data,
    onSuccess: async () => { await client.invalidateQueries({ queryKey: ["intelligence-ai-status"] }); },
    onError: async () => { await client.invalidateQueries({ queryKey: ["intelligence-ai-status"] }); } });
  const source = useQuery({ queryKey: ["operational-intelligence-sources"], retry: false, queryFn: async () => (await api.get<Source[]>("/intelligence/data-sources")).data });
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
  const health = item?.health_state === "available" ? "Connected" : item?.health_state === "unavailable" ? "Needs attention" : "Not checked";

  return <div className="mx-auto max-w-6xl space-y-5">
    <PageHeader title="AI Intelligence Administration" description="Manage approved information access and review the current capabilities and limits." />
    <div className="flex flex-wrap gap-1 border-b border-line" role="tablist" aria-label="AI administration sections">
      {sections.map((value) => <button key={value} type="button" role="tab" aria-selected={section === value} onClick={() => setSection(value)} className={`border-b-2 px-3 py-2.5 text-sm font-medium ${section === value ? "border-brand text-brand" : "border-transparent text-ink-muted hover:text-ink"}`}>{value}</button>)}
    </div>
    {source.isLoading ? <Card><p className="text-sm text-ink-muted">Loading AI information…</p></Card> : source.error ? <Card><ErrorState message={errorMessage(source.error)} onRetry={() => void source.refetch()} /></Card> : !item ? <Card><EmptyState title="Information source unavailable" description="The approved EFM-FIR data source could not be loaded." /></Card> : <>
      {section === "Overview" && <div className="grid gap-4 md:grid-cols-2">
        <Card title="Operational Intelligence"><div className="flex items-center gap-2 text-sm"><span className={`h-2.5 w-2.5 rounded-full ${item.enabled && item.health_state === "available" ? "bg-success" : "bg-warning"}`} /><strong>{item.enabled && item.health_state === "available" ? "Available" : item.enabled ? "Needs attention" : "Disabled"}</strong></div><p className="mt-2 text-sm text-ink-muted">Information source: EFM-FIR application database. The assistant uses the same database as EFM-FIR and applies the signed-in user’s permissions.</p><p className="mt-3 text-xs text-ink-muted">Last successful connection check: {stamp(item.last_successful_check)}</p></Card>
        <Card title="Operational AI service"><p className="text-sm"><strong>Operational answers:</strong> deterministic application analysis; no language model is used for operational calculations.</p><p className="mt-2 text-sm"><strong>Knowledge retrieval:</strong> Not configured.</p></Card>
        <Card title="Synthetic demonstration AI"><p className="text-sm text-ink-muted">This optional model is separate from operational information and only supports the fictional demonstration workspace.</p>
          {demoAi.isLoading ? <p className="mt-3 text-sm">Checking availability...</p> : demoAi.error ? <div className="mt-3"><ErrorState message="Demonstration AI status is unavailable." onRetry={() => void demoAi.refetch()} /></div> : demoAi.data && <>
            <div className="mt-3 grid gap-2 text-sm sm:grid-cols-2"><p><span className="text-ink-muted">Status</span><br /><strong>{demoAi.data.effective_state === "available" ? "Connected" : demoAi.data.effective_state === "blocked_memory" ? "Needs attention: memory requirement" : demoAi.data.effective_state === "disabled" || demoAi.data.effective_state === "deployment_disabled" ? "Disabled" : demoAi.data.effective_state === "runtime_state_error" ? "Needs attention" : "Not connected"}</strong></p><p><span className="text-ink-muted">Model</span><br /><strong>{demoAi.data.model ?? "Not configured"}</strong></p></div>
            <p className="mt-2 text-xs text-ink-muted">{demoAi.data.message}</p>
            <label className="mt-4 flex items-center gap-2 border-t border-line pt-3 text-sm"><input type="checkbox" checked={demoAi.data.requested_enabled} disabled={demoRuntime.isPending || demoAi.isFetching || demoAi.data.effective_state === "runtime_state_error"} onChange={(event) => demoRuntime.mutate(event.target.checked)} />Request demonstration AI {demoAi.data.requested_enabled ? "enabled" : "disabled"}</label>
            {demoAi.data.effective_state === "blocked_memory" && <p className="mt-2 text-sm text-warning">AI cannot run until the server meets its memory requirement. The application remains available.</p>}
            {demoRuntime.error && <div className="mt-2"><ErrorState message={errorMessage(demoRuntime.error)} /></div>}{demoRuntime.isSuccess && <p role="status" className="mt-2 text-sm text-success">Setting updated. Availability is confirmed by the server.</p>}
          </>}
        </Card>
        <Card title="Current limitations"><ul className="list-disc space-y-1 pl-5 text-sm text-ink-muted"><li>Operational answers use a fixed set of approved application services.</li><li>Approved knowledge documents and document indexing are not configured.</li><li>Model training is not configured.</li><li>Synthetic demonstration results remain separate from operational information.</li></ul></Card>
        <Card title="Governance records"><p className="text-sm text-ink-muted">Operational queries and source configuration changes use the existing audit trail. Sensitive prompt contents and credentials are not shown here.</p><Link to="/audit" className="mt-3 inline-flex items-center gap-2 text-sm font-medium text-brand underline"><ShieldCheck size={15} aria-hidden />Open Audit Trail</Link></Card>
      </div>}
      {section === "Approved data" && <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(280px,.65fr)]">
        <Card title="EFM-FIR application database"><p className="text-sm text-ink-muted">This is the same information source used by EFM-FIR. No separate database or credentials are configured for Intelligence.</p><div className="mt-4 grid gap-2 text-sm sm:grid-cols-2"><p><span className="text-ink-muted">Connection status</span><br /><strong>{health}</strong></p><p><span className="text-ink-muted">Operational answers</span><br /><strong>{item.enabled ? "Enabled" : "Disabled"}</strong></p><p className="sm:col-span-2"><span className="text-ink-muted">Last successful check</span><br /><strong>{stamp(item.last_successful_check)}</strong></p></div>
          <div className="mt-4"><h3 className="text-xs font-semibold uppercase tracking-wide text-ink-muted">Information areas</h3><ul className="mt-1 list-disc pl-5 text-sm leading-6">{item.supported_data_domains.map((domain) => <li key={domain}>{domain}</li>)}</ul></div>
          <label className="mt-5 flex items-center gap-2 border-t border-line pt-4 text-sm font-medium"><input type="checkbox" checked={enabled} onChange={(event) => setEnabled(event.target.checked)} />Enable operational answers</label>
          <div className="mt-4"><h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-ink-muted">Available analysis</h3><div className="grid gap-2 sm:grid-cols-2">{item.capabilities.map((capability) => <label key={capability} className="flex items-center gap-2 text-sm"><input type="checkbox" checked={capabilities.includes(capability)} onChange={(event) => setCapabilities((current) => event.target.checked ? [...current, capability] : current.filter((value) => value !== capability))} />{item.capability_labels[capability] ?? capability.replace(/_/g, " ")}</label>)}</div></div>
          {save.error && <div className="mt-3"><ErrorState message={errorMessage(save.error)} /></div>}{save.isSuccess && <p role="status" className="mt-3 text-sm text-success"><CheckCircle2 size={15} className="mr-1 inline" aria-hidden />Information access settings saved.</p>}
          <div className="mt-4 flex flex-wrap gap-2"><button type="button" className={buttonPrimary} disabled={save.isPending} onClick={() => save.mutate()}>{save.isPending ? "Saving…" : "Save settings"}</button><button type="button" className={buttonSecondary} disabled={check.isPending} onClick={() => check.mutate()}>{check.isPending ? "Checking…" : <><Activity size={15} aria-hidden />Check connection</>}</button></div>
          {check.error && <div className="mt-3"><ErrorState message={errorMessage(check.error)} /></div>}{check.isSuccess && <p role="status" className="mt-3 text-sm text-success">Connection check succeeded.</p>}
        </Card>
        <Card title="Access boundaries"><p className="text-sm text-ink-muted">Information is filtered by the signed-in user’s existing permissions before calculations. Department Users receive only the coordination scope their role and active membership allow; Intelligence does not grant incident access.</p><p className="mt-3 text-sm text-ink-muted">Financial amounts remain grouped by their original currency. The model cannot query the database or generate SQL.</p></Card>
      </div>}
      {section === "Knowledge & governance" && <div className="grid gap-4 md:grid-cols-2">
        <Card title="Approved knowledge"><BookOpen size={20} className="text-ink-muted" aria-hidden /><EmptyState title="No knowledge sources configured" description="Documents are not available to Intelligence. No incident evidence is automatically included." /></Card>
        <Card title="Document indexing"><EmptyState title="Indexing is not configured" description="No document search or retrieval service is active." /></Card>
        <Card title="Model training"><p className="text-sm"><strong>Not configured</strong></p><p className="mt-1 text-sm text-ink-muted">Knowledge retrieval finds approved documents. Indexing prepares approved documents for search. Model training changes model parameters and is not implemented.</p></Card>
        <Card title="Audit and limitations"><p className="text-sm text-ink-muted">Source configuration changes and operational Intelligence queries are recorded in the existing audit trail. No confidential bank data is used to train a model.</p></Card>
      </div>}
    </>}
  </div>;
}
