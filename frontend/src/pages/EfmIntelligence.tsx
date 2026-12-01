import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, ArrowDownToLine, Bot, Check, Clipboard, FileSpreadsheet, Info, LoaderCircle, MessageSquareText, Power, RefreshCw, Send, ShieldCheck } from "lucide-react";
import { FormEvent, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { Card, EmptyState, ErrorState, inputClass, PageHeader, buttonPrimary, buttonSecondary } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { useAuth } from "../lib/auth";

type Analytics = {
  generated_at: string; period: { from: string | null; to: string | null }; filters: Record<string, string | null>;
  counts: { confirmed_incidents: number }; by_category: { label: string; count: number }[]; by_method: { label: string; count: number }[];
  by_region: { label: string; count: number }[]; by_department: { label: string; count: number }[];
  by_month: { month: string; count: number }[]; financial_exposure_by_currency: { currency: string; amount: string }[];
  sources: { source: string; references: string[]; record_count: number }[]; calculation: string; limitations: string[];
  runtime?: RuntimePolicy;
};
type RuntimePolicy = { deployment_environment: string; operating_profile: string; enabled: boolean; data_source: string; ai_provider: string | null; coordination_mode: string; conversation_mode: string };
type Answer = { answer: string; asked_question?: string; answer_kind?: "analytics" | "product_information" | "unsupported" | "clarification" | "execution_error"; conversation_id?: string; ai_summary?: string; ai_fallback_reason?: string; interpretation_engine?: string; planned_operations?: string[]; planner_status: "model_not_needed" | "model_used" | "model_unavailable" | "provider_timeout" | "provider_error" | "invalid_model_output" | "rejected_model_plan"; response_status: "answer_ready" | "unsupported_request" | "clarification_required" | "deterministic_fallback_failed"; execution_method: "model_planned_python" | "python_analytics" | "deterministic_fallback_used" | "none"; explanation_status: "not_attempted" | "generated" | "provider_timeout" | "provider_error" | "invalid_model_output" | "rejected_model_output"; model_used: boolean; fallback_used: boolean; analysis_results?: { capability: string; answer: string; reporting_period: unknown; facts: Record<string, unknown>; source: string; calculation: string; interpretation: string; citations: string[] }[]; mode: string; mode_label: string; source: string; generated_at: string; reporting_period: { from?: string | null; to?: string | null; first?: { from: string | null; to: string | null }; second?: { from: string | null; to: string | null } }; calculation: string; interpretation: string; citations: string[] };
type ConversationTurn = { question: string; answer: Answer };
type DemoConfig = { dataset: string; suggested_questions: string[]; report_types: { value: string; label: string }[]; departments: string[]; priorities: string[]; coordination_statuses: string[]; incident_references: string[]; capabilities: { key: string; label: string; description: string; filters: string[]; source: string; evidence: string }[] };
type AiStatus = { status: string; message: string; model: string | null; model_version?: string | null; available: boolean; requested_enabled: boolean; effective_state: "deployment_disabled" | "runtime_state_error" | "disabled" | "blocked_memory" | "provider_unavailable" | "model_unavailable" | "available"; inference_preflight: "passed" | "blocked"; runtime: RuntimePolicy; configuration: DemoConfig };
type CoordinationRequest = { id: string; incident_reference: string; department: string; subject: string; description: string; due_date: string; priority: string; status: string; response: string | null; overdue?: boolean; history: { at: string; event: string; note?: string; previous_department?: string; new_department?: string }[] };
type SampleReport = { summary: string; report_id: string; imported_at: string; counts: { accepted_rows: number; rejected_rows: number; alerts: number; report_rows: number }; aggregates_by_currency: { currency: string; alert_count: number; amount_under_monitoring: string }[]; rows: { row: number; reference: string; date: string; scenario: string; alert_count: number; status: string }[]; rejected_rows: { row: number; reasons: string[] }[]; cross_source_comparison: { interpretation: string; periods: { month: string; confirmed_incidents: number; monitoring_report_rows: number }[] } };
type Report = { report_type: string; executive_summary: string; ai_summary?: string; counts: Analytics["counts"]; period: Analytics["period"]; by_category: Analytics["by_category"]; by_method: Analytics["by_method"]; by_month: Analytics["by_month"]; by_region: Analytics["by_region"]; financial_exposure_by_currency: Analytics["financial_exposure_by_currency"]; sources: Analytics["sources"]; calculation: string; recommendations: string[]; coordination_summary?: { request_count: number; overdue_count: number; by_status: Record<string, number> } };
type OperationalSource = { source_id: string; name: string; primary: boolean; active: boolean; enabled: boolean; connection: string; credentials_exposed: false; approved_schema: string; approved_objects: string[]; capabilities: string[]; enabled_capabilities: string[]; health_state: string; last_successful_check: string | null; synthetic_demonstration: { enabled: boolean; operating_profile: string; control: string } };

const sections = ["Intelligence", "Synthetic analytics", "Coordination demo", "Report demo", "Data sources"] as const;
type Section = typeof sections[number];
const visibleSections = (canQuery: boolean, canReport: boolean, canCoordinate: boolean, canManageSources: boolean): Section[] => sections.filter((item) => {
  if (item === "Intelligence" || item === "Synthetic analytics") return canQuery;
  if (item === "Coordination demo") return canCoordinate;
  if (item === "Report demo") return canReport;
  if (item === "Data sources") return canManageSources;
  return false;
});
const colors = ["#00334E", "#FF6600", "#64748B", "#94A3B8", "#0F766E"];
const stamp = (value?: string | null) => value ? new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(value)) : "Not available";
const executionLabel = (method: Answer["execution_method"]) => ({
  model_planned_python: "Model plan · Python calculation",
  python_analytics: "Python calculation",
  deterministic_fallback_used: "Python fallback",
  none: "No analysis performed",
}[method]);
const plannerMessage = (status: Answer["planner_status"]) => ({
  model_not_needed: "The local model was not needed for this response.",
  model_used: "The local model proposal passed validation; Python handles all calculations.",
  model_unavailable: "The local model was unavailable. Supported questions use Python fallback.",
  provider_timeout: "The local model took too long. Supported questions use Python fallback.",
  provider_error: "The local model request failed. Supported questions use Python fallback.",
  invalid_model_output: "The local model response could not be validated. Supported questions use Python fallback.",
  rejected_model_plan: "The proposed analysis did not pass validation. Supported questions use Python fallback.",
}[status]);
const responseMessage = (status: Answer["response_status"]) => ({
  answer_ready: "",
  unsupported_request: "This request is not supported by the available synthetic data and analysis.",
  clarification_required: "Please clarify the question before analysis can continue.",
  deterministic_fallback_failed: "The analysis could not be completed. No result or citations were produced.",
}[status]);
const aiStatusLabel = (state: AiStatus["effective_state"] | undefined, requested: boolean, checking = false) => checking ? "Checking AI availability" : ({
  deployment_disabled: "AI disabled",
  runtime_state_error: "AI temporarily unavailable",
  disabled: "AI disabled",
  blocked_memory: "AI blocked by memory requirements",
  provider_unavailable: requested ? "AI enabled but temporarily unavailable" : "AI provider unavailable",
  model_unavailable: requested ? "AI enabled but temporarily unavailable" : "AI provider unavailable",
  available: "AI enabled and available",
} as const)[state ?? "deployment_disabled"];
function aiControlError(error: unknown) {
  const candidate = error as { response?: { data?: { detail?: string | { message?: string } } } };
  const detail = candidate.response?.data?.detail;
  return typeof detail === "string" ? detail : detail?.message ?? errorMessage(error);
}

function FieldLabel({ children, htmlFor }: { children: React.ReactNode; htmlFor: string }) { return <label htmlFor={htmlFor} className="mb-1 block text-xs font-semibold text-ink">{children}</label>; }

export default function EfmIntelligence() {
  const { can } = useAuth();
  const client = useQueryClient();
  const canQuery = can("incident.view") || can("incident.oversight.view");
  const canCreate = can("incident.edit");
  const canReview = can("incident.review");
  const canReport = can("report.view");
  const canManageAi = can("system.health.manage");
  const [section, setSection] = useState<Section>(canManageAi && !canQuery && !canReport ? "Data sources" : canQuery ? "Intelligence" : "Report demo");
  const [sourceEnabledDraft, setSourceEnabledDraft] = useState(false);
  const [sourceCapabilitiesDraft, setSourceCapabilitiesDraft] = useState<string[]>([]);
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [conversation, setConversation] = useState<ConversationTurn[]>([]);
  const [conversationError, setConversationError] = useState("");
  const [period, setPeriod] = useState({ start: "", end: "" });
  const [analyticsFilters, setAnalyticsFilters] = useState({ category: "", region: "", department: "" });
  const [reportFilters, setReportFilters] = useState({ category: "", region: "", department: "" });
  const [reportType, setReportType] = useState("executive_summary");
  const [copied, setCopied] = useState(false);
  const [copyError, setCopyError] = useState("");
  const [requestDraft, setRequestDraft] = useState({ incident_reference: "", department: "", subject: "", description: "", due_date: "", priority: "" });
  const [responseDraft, setResponseDraft] = useState<Record<string, string>>({});
  const [reassignDepartment, setReassignDepartment] = useState<Record<string, string>>({});
  const [actionMessage, setActionMessage] = useState("");
  const uploadRef = useRef<HTMLInputElement>(null);
  const [sampleReport, setSampleReport] = useState<SampleReport | null>(null);

  const analyticsQuery = useQuery({
    queryKey: ["synthetic-intelligence-analytics", period, analyticsFilters], enabled: canQuery,
    queryFn: async () => (await api.get<Analytics>("/intelligence-demo/analytics", { params: { start: period.start || undefined, end: period.end || undefined, category: analyticsFilters.category || undefined, region: analyticsFilters.region || undefined, department: analyticsFilters.department || undefined } })).data,
  });
  const aiStatus = useQuery({ queryKey: ["intelligence-ai-status"], enabled: canQuery || canReport, refetchInterval: 30000, queryFn: async () => (await api.get<AiStatus>("/intelligence-demo/ai-status")).data });
  const sourceQuery = useQuery({ queryKey: ["operational-intelligence-sources"], enabled: canManageAi, retry: false, queryFn: async () => (await api.get<OperationalSource[]>("/intelligence/data-sources")).data });
  useEffect(() => {
    const source = sourceQuery.data?.[0];
    if (!source) return;
    setSourceEnabledDraft(source.enabled);
    setSourceCapabilitiesDraft(source.enabled_capabilities);
  }, [sourceQuery.data]);
  const sourceConfigMutation = useMutation({ mutationFn: async () => {
    const source = sourceQuery.data?.[0];
    if (!source) throw new Error("The operational source has not loaded.");
    return (await api.put<OperationalSource>(`/intelligence/data-sources/${source.source_id}`, {
      source_id: source.source_id, enabled: sourceEnabledDraft, enabled_capabilities: sourceCapabilitiesDraft,
    })).data;
  }, onSuccess: async () => { await client.invalidateQueries({ queryKey: ["operational-intelligence-sources"] }); } });
  const sourceTestMutation = useMutation({ mutationFn: async () => {
    const source = sourceQuery.data?.[0];
    if (!source) throw new Error("The operational source has not loaded.");
    return (await api.post(`/intelligence/data-sources/${source.source_id}/test`)).data;
  }, onSuccess: async () => { await client.invalidateQueries({ queryKey: ["operational-intelligence-sources"] }); } });
  const runtimeEnabled = aiStatus.data?.runtime.enabled === true;
  const aiRuntime = useMutation({ mutationFn: async (requested_enabled: boolean) => (await api.put<AiStatus>("/intelligence-demo/ai-runtime", { requested_enabled })).data,
    onSuccess: async () => { await client.invalidateQueries({ queryKey: ["intelligence-ai-status"] }); },
    onError: async () => { await client.invalidateQueries({ queryKey: ["intelligence-ai-status"] }); } });
  const suggestions = aiStatus.data?.configuration.suggested_questions ?? [];
  const demoConfig = aiStatus.data?.configuration;
  const workflowStatus = (key: string) => demoConfig?.coordination_statuses.find((status) => status.toLowerCase().replace(/ /g, "_") === key) ?? key;
  useEffect(() => {
    if (!demoConfig) return;
    setRequestDraft((current) => ({
      ...current,
      incident_reference: demoConfig.incident_references.includes(current.incident_reference) ? current.incident_reference : demoConfig.incident_references[0] ?? "",
      department: demoConfig.departments.includes(current.department) ? current.department : demoConfig.departments[0] ?? "",
      priority: demoConfig.priorities.includes(current.priority) ? current.priority : demoConfig.priorities[0] ?? "",
    }));
  }, [demoConfig]);
  const requestsQuery = useQuery({ queryKey: ["synthetic-coordination"], enabled: canQuery && can("incident.view"), queryFn: async () => (await api.get<{ departments: string[]; requests: CoordinationRequest[] }>("/intelligence-demo/coordination/requests")).data });
  const ask = useMutation({ mutationFn: async (value: string) => (await api.post<Answer>("/intelligence-demo/query", { question: value, conversation_id: conversationId }, { timeout: 185000 })).data,
    onSuccess: (result, value) => { const response = { ...result, asked_question: value }; setAnswer(response); setConversationId(result.conversation_id ?? conversationId); setConversation((turns) => [...turns, { question: value, answer: response }].slice(-6)); } });
  const createRequest = useMutation({ mutationFn: async () => (await api.post<CoordinationRequest>("/intelligence-demo/coordination/requests", { ...requestDraft, due_date: requestDraft.due_date })).data,
    onSuccess: async (created) => { setActionMessage(`Created ${created.id} as a synthetic demonstration request.`); setRequestDraft((old) => ({ ...old, subject: "", description: "" })); await client.invalidateQueries({ queryKey: ["synthetic-coordination"] }); } });
  const requestAction = useMutation({ mutationFn: async ({ id, action, payload = {} }: { id: string; action: string; payload?: object }) => (await api.post(`/intelligence-demo/coordination/requests/${id}/${action}`, payload)).data,
    onSuccess: async (result, vars) => { if (vars.action === "escalation-draft") { const draft = result as { draft: string; status: string }; setActionMessage(`${draft.status}\n\n${draft.draft}`); } else { setActionMessage("Request updated."); await client.invalidateQueries({ queryKey: ["synthetic-coordination"] }); } } });
  const resetRequests = useMutation({ mutationFn: async () => api.post("/intelligence-demo/coordination/reset"), onSuccess: () => client.invalidateQueries({ queryKey: ["synthetic-coordination"] }) });
  const loadReport = useMutation({ mutationFn: async () => (await api.get<Report>("/intelligence-demo/reports", { params: { start: period.start || undefined, end: period.end || undefined, category: reportFilters.category || undefined, region: reportFilters.region || undefined, department: reportFilters.department || undefined, report_type: reportType } })).data });
  const importReport = useMutation({ mutationFn: async (file: File) => { const body = new FormData(); body.append("file", file); return (await api.post<SampleReport>("/intelligence-demo/clari5-report", body, { timeout: 30000 })).data; }, onSuccess: setSampleReport });

  async function askQuestion(value: string) { setQuestion(value); ask.mutate(value); }
  async function startNewConversation() {
    setConversationError("");
    if (conversationId) {
      try { await api.delete(`/intelligence-demo/conversations/${conversationId}`); }
      catch (error) { setConversationError(errorMessage(error)); return; }
    }
    setConversationId(null); setConversation([]); setAnswer(null); setQuestion(""); ask.reset();
  }
  async function copyAnswer() {
    if (!answer) return;
    const periodText = answer.reporting_period.first && answer.reporting_period.second
      ? `First: ${answer.reporting_period.first.from ?? "Not available"} – ${answer.reporting_period.first.to ?? "Not available"}; second: ${answer.reporting_period.second.from ?? "Not available"} – ${answer.reporting_period.second.to ?? "Not available"}`
      : `${answer.reporting_period.from ?? "Not available"} – ${answer.reporting_period.to ?? "Not available"}`;
    const text = `${answer.answer}${answer.ai_summary ? `\n\nLocal AI interpretation: ${answer.ai_summary}` : ""}\n\nCalculation: ${answer.calculation}\nInterpretation: ${answer.interpretation}\nSource: ${answer.source}\nSource references: ${answer.citations.join(", ") || "Record-level references restricted"}\nPeriod: ${periodText}\nGenerated: ${stamp(answer.generated_at)}`;
    setCopyError("");
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      setCopyError("Clipboard access was blocked. Select and copy the answer text manually.");
    }
  }
  async function downloadWorkbook() { const response = await api.get<Blob>("/intelligence-demo/reports.xlsx", { responseType: "blob", params: { start: period.start || undefined, end: period.end || undefined, category: reportFilters.category || undefined, region: reportFilters.region || undefined, department: reportFilters.department || undefined, report_type: reportType } }); const url = URL.createObjectURL(response.data); const link = document.createElement("a"); link.href = url; link.download = "efm-intelligence-synthetic-report.xlsx"; link.click(); URL.revokeObjectURL(url); }
  async function downloadSample(extension: "csv" | "xlsx") { const response = await api.get<Blob>(`/intelligence-demo/sample-report.${extension}`, { responseType: "blob" }); const url = URL.createObjectURL(response.data); const link = document.createElement("a"); link.href = url; link.download = `efm-fir-synthetic-clari5-report.${extension}`; link.click(); URL.revokeObjectURL(url); }
  function submitCreate(event: FormEvent) { event.preventDefault(); createRequest.mutate(); }

  return <div className="mx-auto max-w-7xl space-y-5">
    <PageHeader title="EFM Intelligence" description="Ask evidence-led questions about the isolated synthetic confirmed-incident dataset." />
    <div className="flex flex-wrap items-center gap-3 rounded-lg border border-warning/30 bg-warning/5 px-4 py-3 text-sm text-ink">
      <Info size={17} className="shrink-0 text-warning" aria-hidden /><span className="min-w-0 flex-1"><strong>{runtimeEnabled ? "ISOLATED DEMONSTRATION · SYNTHETIC DATA ONLY" : aiStatus.data?.runtime ? "EFM INTELLIGENCE DISABLED FOR THIS DEPLOYMENT" : "VERIFYING DEPLOYMENT PROFILE"}</strong><br /><span className="text-xs text-ink-muted">{runtimeEnabled ? "No live incident records, Clari5 connection, or external AI service is used." : aiStatus.isError ? "Deployment profile could not be verified. Intelligence data is not available." : aiStatus.data?.runtime ? "The server has disabled this Intelligence workspace." : "Synthetic or operational data mode will not be assumed until the server responds."}</span></span>
      <span className="inline-flex items-center gap-1 rounded-full border border-line bg-white px-2.5 py-1 text-xs"><Bot size={14} />{aiStatus.isLoading ? "Checking AI availability" : aiStatus.data ? aiStatusLabel(aiStatus.data.effective_state, aiStatus.data.requested_enabled) : "AI status unavailable"}</span>
      {canManageAi && runtimeEnabled && aiStatus.data && <div className="flex items-center gap-2">
        <span className="text-xs text-ink-muted">{aiStatus.data.requested_enabled ? "Requested on" : "Requested off"}</span>
        <button type="button" role="switch" aria-checked={aiStatus.data.requested_enabled} aria-label={aiStatus.data.requested_enabled ? "Disable local AI" : "Request local AI enablement"}
          disabled={aiRuntime.isPending || aiStatus.isFetching || (aiStatus.data.effective_state === "runtime_state_error")}
          onClick={() => aiRuntime.mutate(!aiStatus.data?.requested_enabled)}
          className={`inline-flex min-h-9 items-center gap-2 rounded-md border px-3 text-xs font-semibold disabled:cursor-not-allowed disabled:opacity-60 ${aiStatus.data.requested_enabled ? "border-brand bg-brand text-white" : "border-line bg-white text-ink"}`}>
          {aiRuntime.isPending || aiStatus.isFetching ? <LoaderCircle size={15} className="animate-spin" /> : <Power size={15} />}
          {aiStatus.data.requested_enabled ? "Disable AI" : "Enable AI"}
        </button>
      </div>}
    </div>
    {aiStatus.data && runtimeEnabled && <p className="-mt-3 text-xs text-ink-muted">{aiStatus.data.message}{aiStatus.data.effective_state === "blocked_memory" ? " The server will not run inference until at least 2 GiB is available." : ""}</p>}
    {aiRuntime.isError && <p role="alert" className="-mt-3 rounded border border-danger/30 bg-danger/5 px-3 py-2 text-sm text-ink">{aiControlError(aiRuntime.error)}</p>}
    {aiRuntime.isSuccess && <p role="status" className="-mt-3 text-xs text-ink-muted">AI setting saved. Availability is determined by the server preflight.</p>}
    {runtimeEnabled && <nav aria-label="Related EFM-FIR workspaces" className="flex flex-wrap gap-x-4 gap-y-2 text-sm">{canQuery && <Link to="/intelligence" className="font-medium text-brand underline underline-offset-2">Historical Intelligence</Link>}{canReport && <Link to="/reports" className="font-medium text-brand underline underline-offset-2">Reports & Analytics</Link>}{canQuery && <Link to="/incidents" className="font-medium text-brand underline underline-offset-2">Incident Registry</Link>}</nav>}
    {!runtimeEnabled && section !== "Data sources" && <Card><EmptyState title={aiStatus.isError ? "Synthetic workspace unavailable" : "Synthetic workspace disabled"} description={aiStatus.isError ? "The server has not confirmed an enabled demonstration profile. Operational data remains separate." : "The synthetic demonstration is disabled for this deployment. Operational source settings remain available to administrators."} /></Card>}
    {(runtimeEnabled || canManageAi) && <div className="flex flex-wrap gap-1 border-b border-line" role="tablist" aria-label="EFM Intelligence workspace">
      {visibleSections(canQuery && runtimeEnabled, canReport && runtimeEnabled, can("incident.view") && runtimeEnabled, canManageAi).map((item) => <button key={item} role="tab" aria-selected={section === item} onClick={() => setSection(item)} className={`border-b-2 px-3 py-2.5 text-sm font-medium ${section === item ? "border-brand text-brand" : "border-transparent text-ink-muted hover:text-ink"}`}>{item}</button>)}
    </div>}
    {!canQuery && !canReport && !canManageAi && <Card><EmptyState title="Access is not available" description="Your current permissions do not include an EFM Intelligence workspace capability." /></Card>}
    {runtimeEnabled && section === "Report demo" && canReport && <div className="max-w-sm"><FieldLabel htmlFor="management-report-type">Synthetic report type</FieldLabel><select id="management-report-type" className={inputClass} value={reportType} onChange={(e) => setReportType(e.target.value)}>{(aiStatus.data?.configuration.report_types ?? []).map(({ value, label }) => <option key={value} value={value}>{label}</option>)}</select></div>}

    {section === "Data sources" && canManageAi && <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(280px,.65fr)]">
      {sourceQuery.isLoading ? <Card><p className="text-sm text-ink-muted">Loading registered sources…</p></Card> : sourceQuery.error ? <Card><ErrorState message={errorMessage(sourceQuery.error)} onRetry={() => void sourceQuery.refetch()} /></Card> : sourceQuery.data?.map((source) => <Card key={source.source_id} title={source.name}>
        <div className="mb-4 flex flex-wrap items-center gap-2"><span className="rounded bg-surface-alt px-2 py-1 text-xs font-medium">Primary operational source</span><span className={`rounded px-2 py-1 text-xs font-medium ${source.health_state === "available" ? "bg-success/10 text-success" : source.health_state === "unavailable" ? "bg-danger/10 text-danger" : "bg-surface-alt text-ink-muted"}`}>{source.health_state.replace(/_/g, " ")}</span></div>
        <p className="text-sm text-ink-muted">{source.connection}. Secrets and connection strings are never returned here.</p>
        <div className="mt-4 grid gap-2 text-sm sm:grid-cols-2"><div><span className="text-ink-muted">Schema</span><p className="font-medium">{source.approved_schema}</p></div><div><span className="text-ink-muted">Last successful check</span><p className="font-medium">{stamp(source.last_successful_check)}</p></div></div>
        <div className="mt-4"><p className="text-xs font-semibold uppercase tracking-wide text-ink-muted">Approved objects (fixed allowlist)</p><p className="mt-1 text-xs leading-5 text-ink">{source.approved_objects.join(" · ")}</p></div>
        <div className="mt-5 border-t border-line pt-4"><label className="flex items-center gap-2 text-sm font-medium"><input type="checkbox" checked={sourceEnabledDraft} onChange={(event) => setSourceEnabledDraft(event.target.checked)} />Enable operational Intelligence source</label>
          <div className="mt-4 grid gap-2 sm:grid-cols-2">{source.capabilities.map((capability) => <label key={capability} className="flex items-center gap-2 text-xs text-ink"><input type="checkbox" checked={sourceCapabilitiesDraft.includes(capability)} onChange={(event) => setSourceCapabilitiesDraft((items) => event.target.checked ? [...items, capability] : items.filter((item) => item !== capability))} />{capability.replace(/_/g, " ")}</label>)}</div>
          {sourceConfigMutation.isError && <div className="mt-3"><ErrorState message={errorMessage(sourceConfigMutation.error)} /></div>}
          {sourceConfigMutation.isSuccess && <p role="status" className="mt-3 text-xs text-success">Operational source settings saved and audited.</p>}
          <div className="mt-4 flex flex-wrap gap-2"><button type="button" className={buttonPrimary} disabled={sourceConfigMutation.isPending} onClick={() => sourceConfigMutation.mutate()}>{sourceConfigMutation.isPending ? "Saving…" : "Save source settings"}</button><button type="button" className={buttonSecondary} disabled={sourceTestMutation.isPending} onClick={() => sourceTestMutation.mutate()}>{sourceTestMutation.isPending ? "Testing…" : "Test database connection"}</button></div>
          {sourceTestMutation.isError && <div className="mt-3"><ErrorState message={errorMessage(sourceTestMutation.error)} /></div>}
          {sourceTestMutation.isSuccess && <p role="status" className="mt-3 text-xs text-success">Connection test succeeded using the existing application database session.</p>}
        </div>
      </Card>)}
      <Card title="Synthetic demonstration mode"><p className="text-sm">State: <strong>{sourceQuery.data?.[0]?.synthetic_demonstration.enabled ? "enabled" : "disabled"}</strong></p><p className="mt-2 text-xs text-ink-muted">{sourceQuery.data?.[0]?.synthetic_demonstration.control} This is separate from the operational source and is deployment controlled.</p></Card>
    </div>}

    {runtimeEnabled && section === "Intelligence" && canQuery && <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,1.25fr)_minmax(300px,.75fr)]">
      <Card title="Ask about confirmed historical incidents">
        <p className="mb-4 text-xs text-ink-muted">Ask one question across periods, categories, methods, regions and financial exposure. The assistant can combine supported analyses and use follow-up context’s knowledge.</p>
        <form onSubmit={(event) => { event.preventDefault(); if (question.trim()) ask.mutate(question); }} className="space-y-3">
          <label htmlFor="efm-question" className="sr-only">Ask an analytical question</label><textarea id="efm-question" value={question} onChange={(event) => setQuestion(event.target.value)} className={inputClass} rows={4} maxLength={500} placeholder="Example: Analyse confirmed incidents over the last six months, compare regions and methods, and examine financial exposure…" />
          <div className="flex items-center justify-between"><span className="text-xs text-ink-muted">{question.length}/500</span><div className="flex gap-2"><button type="button" className={buttonSecondary} disabled={ask.isPending} onClick={() => void startNewConversation()}>New conversation</button><button className={buttonPrimary} disabled={ask.isPending || !question.trim()}><MessageSquareText size={16} />{ask.isPending ? "Analyzing…" : "Ask"}</button></div></div>
        </form>
        {ask.isPending && <p role="status" aria-live="polite" className="mt-3 text-sm text-ink-muted">Validating your request, calculating supported results and preparing evidence. A local model may take longer to respond.</p>}
        {conversationError && <div className="mt-3"><ErrorState message={conversationError} /></div>}
        {conversation.slice(0, -1).map((turn, index) => <details key={`${index}-${turn.answer.generated_at}`} className="mt-3 rounded-lg border border-line bg-white p-3"><summary className="cursor-pointer text-sm font-medium text-ink">{turn.question}</summary><p className="mt-2 whitespace-pre-line text-sm leading-6 text-ink-muted">{turn.answer.answer}</p>{turn.answer.ai_summary && <p className="mt-2 text-sm leading-6 text-info">{turn.answer.ai_summary}</p>}</details>)}
        <h3 className="mb-2 mt-5 text-xs font-semibold uppercase tracking-wide text-ink-muted">Suggested questions</h3>
        <div className="flex flex-wrap gap-2">{suggestions.map((item) => <button key={item} onClick={() => askQuestion(item)} disabled={ask.isPending} className="rounded-full border border-line px-3 py-1.5 text-left text-xs text-ink hover:border-brand/40 hover:bg-surface-alt disabled:opacity-50">{item}</button>)}</div>
        {ask.isError && <div className="mt-4 space-y-2"><ErrorState message={errorMessage(ask.error)} /><button type="button" className={buttonSecondary} disabled={ask.isPending || !question.trim()} onClick={() => ask.mutate(question)}>Retry question</button></div>}
        {answer && <div className="mt-5 rounded-lg border border-line bg-surface-alt p-4">
          <div className="flex flex-wrap items-center justify-between gap-2"><span className="rounded bg-brand/10 px-2 py-1 text-xs font-semibold text-brand">{executionLabel(answer.execution_method)}</span><button className={buttonSecondary} onClick={() => void copyAnswer()}>{copied ? <Check size={15} /> : <Clipboard size={15} />}{copied ? "Copied" : "Copy answer"}</button></div>
          <p className="mt-2 text-xs text-ink-muted">{plannerMessage(answer.planner_status)}</p>
          {responseMessage(answer.response_status) && <p className="mt-2 rounded border border-warning/30 bg-warning/5 p-3 text-sm text-ink">{responseMessage(answer.response_status)}</p>}
          {copyError && <p role="status" className="mt-2 text-xs text-warning">{copyError}</p>}
          <p className="mt-4 text-xs font-semibold uppercase tracking-wide text-ink-muted">Question answered</p><p className="mt-1 text-sm text-ink">{answer.asked_question ?? question}</p><h3 className="mt-3 text-sm font-semibold text-ink">{answer.answer_kind === "product_information" ? "EFM-FIR overview" : answer.answer_kind === "execution_error" ? "Analysis unavailable" : answer.answer_kind === "clarification" || answer.answer_kind === "unsupported" ? "Clarification" : "Verified result"}</h3><p className="mt-1 text-sm leading-6 text-ink">{answer.answer}</p>
          {answer.analysis_results && answer.analysis_results.length > 1 && <div className="mt-3 space-y-2" aria-label="Verified analytical operations">{answer.analysis_results.map((item) => <article key={item.capability} className="rounded border border-line bg-white p-3"><h4 className="text-sm font-semibold text-ink">{item.capability.replace(/_/g, " ")}</h4><p className="mt-1 whitespace-pre-line text-sm leading-6 text-ink">{item.answer}</p><details className="mt-2 text-xs text-ink-muted"><summary className="cursor-pointer font-medium">Evidence and method</summary><p className="mt-2">Source: {item.source}</p><p className="mt-1">Calculation: {item.calculation}</p><p className="mt-1 break-words">References: {item.citations.join(", ") || "Record-level references are restricted."}</p></details></article>)}</div>}
          {answer.ai_summary && <div className="mt-3 rounded border border-info/30 bg-white p-3"><p className="text-xs font-semibold text-info">Actual local AI explanation · interpretation only</p><p className="mt-1 text-sm leading-6">{answer.ai_summary}</p></div>}
          {!answer.ai_summary && answer.ai_fallback_reason && <p className="mt-3 rounded border border-warning/30 bg-warning/5 p-3 text-xs text-ink">AI explanation status: {answer.ai_fallback_reason}</p>}
          <div className="mt-4 grid gap-2 text-xs text-ink-muted sm:grid-cols-3"><p><strong className="text-ink">Reporting period</strong><br />{answer.reporting_period.first && answer.reporting_period.second ? <>First: {answer.reporting_period.first.from ?? "Not available"} – {answer.reporting_period.first.to ?? "Not available"}<br />Second: {answer.reporting_period.second.from ?? "Not available"} – {answer.reporting_period.second.to ?? "Not available"}</> : <>{answer.reporting_period.from ?? "Not available"} – {answer.reporting_period.to ?? "Not available"}</>}</p><p><strong className="text-ink">Generated</strong><br />{stamp(answer.generated_at)}</p><p><strong className="text-ink">Source</strong><br />{answer.source}</p></div>
          <p className="mt-3 rounded bg-white p-3 text-xs text-ink-muted">Calculation: {answer.calculation}<br />Interpretation: {answer.interpretation}</p>
          {answer.citations.length > 0 ? <p className="mt-3 text-xs text-ink-muted"><strong className="text-ink">Source references:</strong> {answer.citations.join(", ")}</p> : <p className="mt-3 text-xs text-ink-muted">Aggregate oversight view: record-level references are withheld.</p>}
        </div>}
      </Card>
      <Card title="Source and method">
        <div className="space-y-4 text-sm"><div className="flex gap-3"><ShieldCheck className="shrink-0 text-brand" size={18} /><div><p className="font-semibold">Confirmed EFM-FIR fixture</p><p className="text-xs leading-5 text-ink-muted">Synthetic records marked as confirmed are the only source for this analysis.</p></div></div><div className="flex gap-3"><Activity className="shrink-0 text-brand" size={18} /><div><p className="font-semibold">Deterministic calculations</p><p className="text-xs leading-5 text-ink-muted">Counts and financial summaries are calculated by backend Python services. Amounts remain grouped by currency.</p></div></div><div className="flex gap-3"><Bot className="shrink-0 text-brand" size={18} /><div><p className="font-semibold">Local language model</p><p className="text-xs leading-5 text-ink-muted">{aiStatus.data?.available ? `${aiStatus.data.model} is available for supported analytics: it may interpret a question and explain verified results.` : aiStatus.data?.message ?? "Checking local model availability…"} The model cannot query the database or change incident facts.</p></div></div></div>
      </Card>
    </div>}

    {runtimeEnabled && section === "Synthetic analytics" && canQuery && <div className="space-y-4">
      <Card title="Synthetic confirmed incident analytics"><p className="mb-3 text-xs text-ink-muted">This filtered fixture view supports the demonstration. For persisted incident search, use <Link to="/intelligence" className="font-medium text-brand underline">Historical Intelligence</Link>.</p>
        <p className="mb-4 text-xs text-ink-muted">Filter the demonstration fixture. All chart values are backend-calculated.</p>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5"><div><FieldLabel htmlFor="period-start">From</FieldLabel><input id="period-start" type="date" value={period.start} onChange={(e) => setPeriod((v) => ({ ...v, start: e.target.value }))} className={inputClass} /></div><div><FieldLabel htmlFor="period-end">To</FieldLabel><input id="period-end" type="date" value={period.end} onChange={(e) => setPeriod((v) => ({ ...v, end: e.target.value }))} className={inputClass} /></div><FilterSelect id="analytics-category" label="Category" value={analyticsFilters.category} options={analyticsQuery.data?.by_category.map((r) => r.label) ?? []} onChange={(value) => setAnalyticsFilters((v) => ({ ...v, category: value }))} /><FilterSelect id="analytics-region" label="Region" value={analyticsFilters.region} options={analyticsQuery.data?.by_region.map((r) => r.label) ?? []} onChange={(value) => setAnalyticsFilters((v) => ({ ...v, region: value }))} /><FilterSelect id="analytics-department" label="Department" value={analyticsFilters.department} options={analyticsQuery.data?.by_department.map((r) => r.label) ?? []} onChange={(value) => setAnalyticsFilters((v) => ({ ...v, department: value }))} /></div><button className={`${buttonSecondary} mt-3`} onClick={() => { setPeriod({ start: "", end: "" }); setAnalyticsFilters({ category: "", region: "", department: "" }); }}><RefreshCw size={15} />Reset filters</button>
      </Card>
      {analyticsQuery.isError && <ErrorState message={errorMessage(analyticsQuery.error)} />}
      {analyticsQuery.data && <><div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4"><Metric label="Confirmed incidents" value={analyticsQuery.data.counts.confirmed_incidents} /><Metric label="Fraud categories" value={analyticsQuery.data.by_category.length} /><Metric label="Regions represented" value={analyticsQuery.data.by_region.length} /><Metric label="Departments represented" value={analyticsQuery.data.by_department.length} /></div>
        <div className="grid gap-4 xl:grid-cols-2"><ChartCard title="Monthly confirmed incidents" data={analyticsQuery.data.by_month} name="count" x="month" /><ChartCard title="Incidents by region" data={analyticsQuery.data.by_region} name="count" x="label" /><ChartCard title="Recorded categories" data={analyticsQuery.data.by_category} name="count" x="label" /><ChartCard title="Department attribution" data={analyticsQuery.data.by_department} name="count" x="label" /></div>
        <Card title="Financial exposure by original currency"><div className="grid gap-2 sm:grid-cols-3">{analyticsQuery.data.financial_exposure_by_currency.map((item) => <div className="rounded border border-line p-3" key={item.currency}><p className="text-xs text-ink-muted">{item.currency}</p><p className="mt-1 text-lg font-semibold text-ink">{item.amount}</p></div>)}</div><p className="mt-3 text-xs text-ink-muted">{analyticsQuery.data.calculation}</p></Card>
        <Card title="Source transparency"><p className="text-sm">{analyticsQuery.data.sources[0]?.source} · {analyticsQuery.data.sources[0]?.record_count} records</p><p className="mt-1 text-xs text-ink-muted">Generated {stamp(analyticsQuery.data.generated_at)} · Period {analyticsQuery.data.period.from} to {analyticsQuery.data.period.to}</p><p className="mt-2 break-words text-xs text-ink-muted">References: {analyticsQuery.data.sources[0]?.references.join(", ") || "Restricted in this aggregate view"}</p>{analyticsQuery.data.limitations.map((item) => <p key={item} className="mt-1 text-xs text-warning">{item}</p>)}</Card>
      </>}
    </div>}

    {runtimeEnabled && section === "Coordination demo" && can("incident.view") && <div className="grid items-start gap-4 xl:grid-cols-[minmax(300px,.75fr)_minmax(0,1.25fr)]">
      {canCreate && <Card title="Create a departmental request"><p className="mb-4 text-xs text-ink-muted">A synthetic request linked to a synthetic confirmed incident. It does not change incident status.</p><form onSubmit={submitCreate} className="space-y-3">
        <div><FieldLabel htmlFor="request-incident">Incident reference</FieldLabel><select id="request-incident" className={inputClass} value={requestDraft.incident_reference} onChange={(e) => setRequestDraft({ ...requestDraft, incident_reference: e.target.value })}>{(demoConfig?.incident_references ?? []).map((v) => <option key={v}>{v}</option>)}</select></div>
        <div><FieldLabel htmlFor="request-department">Receiving department</FieldLabel><select id="request-department" className={inputClass} value={requestDraft.department} onChange={(e) => setRequestDraft({ ...requestDraft, department: e.target.value })}>{(requestsQuery.data?.departments ?? demoConfig?.departments ?? []).map((v) => <option key={v}>{v}</option>)}</select></div>
        <div><FieldLabel htmlFor="request-subject">Subject</FieldLabel><input id="request-subject" className={inputClass} required maxLength={160} value={requestDraft.subject} onChange={(e) => setRequestDraft({ ...requestDraft, subject: e.target.value })} /></div>
        <div><FieldLabel htmlFor="request-description">Request and expected response</FieldLabel><textarea id="request-description" className={inputClass} required rows={3} maxLength={2000} value={requestDraft.description} onChange={(e) => setRequestDraft({ ...requestDraft, description: e.target.value })} /></div>
        <div className="grid grid-cols-2 gap-3"><div><FieldLabel htmlFor="request-due">Due date</FieldLabel><input id="request-due" className={inputClass} type="date" required value={requestDraft.due_date} onChange={(e) => setRequestDraft({ ...requestDraft, due_date: e.target.value })} /></div><div><FieldLabel htmlFor="request-priority">Priority</FieldLabel><select id="request-priority" className={inputClass} value={requestDraft.priority} onChange={(e) => setRequestDraft({ ...requestDraft, priority: e.target.value })}>{(demoConfig?.priorities ?? []).map((v) => <option key={v}>{v}</option>)}</select></div></div>
        <button className={buttonPrimary} disabled={createRequest.isPending}><Send size={15} />Create request</button>{createRequest.isError && <ErrorState message={errorMessage(createRequest.error)} />}
      </form></Card>}
      <Card title="Requests and responses"><div className="mb-3 flex justify-end"><button className={buttonSecondary} onClick={() => resetRequests.mutate()} disabled={!canReview || resetRequests.isPending}>Reset synthetic requests</button></div>
        {requestsQuery.isError && <ErrorState message={errorMessage(requestsQuery.error)} />}
        <div className="space-y-3">{requestsQuery.data?.requests.map((item) => <article key={item.id} className="rounded-lg border border-line p-4"><div className="flex flex-wrap items-start justify-between gap-2"><div><h3 className="font-semibold text-ink">{item.subject}</h3><p className="mt-1 text-xs text-ink-muted">{item.id} · {item.incident_reference} · {item.department}</p></div><span className={`rounded-full px-2.5 py-1 text-xs font-medium ${item.overdue ? "bg-danger/10 text-danger" : "bg-surface-alt text-ink"}`}>{item.status}{item.overdue ? " · Overdue" : ""}</span></div><p className="mt-3 text-sm text-ink-muted">{item.description}</p><p className="mt-2 text-xs text-ink-muted">Due {item.due_date} · {item.priority}</p>
          {item.response && <div className="mt-3 rounded bg-surface-alt p-3 text-sm"><strong>Department response</strong><p className="mt-1">{item.response}</p></div>}
        <div className="mt-3 flex flex-wrap items-center gap-2">{canCreate && item.status === workflowStatus("draft") && <ActionButton onClick={() => requestAction.mutate({ id: item.id, action: "submit" })}>Submit request</ActionButton>}{canCreate && item.status === workflowStatus("submitted") && <ActionButton onClick={() => requestAction.mutate({ id: item.id, action: "start" })}>Start work</ActionButton>}{canCreate && [workflowStatus("in_progress"), workflowStatus("clarification_requested")].includes(item.status) && <form className="flex min-w-[260px] flex-1 gap-2" onSubmit={(e) => { e.preventDefault(); requestAction.mutate({ id: item.id, action: "respond", payload: { response: responseDraft[item.id] } }); }}><input aria-label="Department response" className={inputClass} value={responseDraft[item.id] ?? ""} onChange={(e) => setResponseDraft({ ...responseDraft, [item.id]: e.target.value })} placeholder="Enter a synthetic response" required /><button className={buttonSecondary}>Submit response</button></form>}{canReview && item.status === workflowStatus("response_submitted") && <><ActionButton onClick={() => requestAction.mutate({ id: item.id, action: "review" })}>Review response</ActionButton><ActionButton onClick={() => requestAction.mutate({ id: item.id, action: "clarify" })}>Request clarification</ActionButton></>}{canReview && item.status === workflowStatus("reviewed") && <ActionButton onClick={() => requestAction.mutate({ id: item.id, action: "close" })}>Close request</ActionButton>}{canReview && item.status === workflowStatus("closed") && <ActionButton onClick={() => requestAction.mutate({ id: item.id, action: "reopen" })}>Reopen</ActionButton>}{canReview && item.overdue && <ActionButton onClick={() => requestAction.mutate({ id: item.id, action: "escalation-draft" })}>Prepare escalation draft</ActionButton>}{canReview && <><select aria-label={`Reassign ${item.id}`} className={`${inputClass} w-auto`} value={reassignDepartment[item.id] ?? item.department} onChange={(e) => setReassignDepartment({ ...reassignDepartment, [item.id]: e.target.value })}>{(requestsQuery.data?.departments ?? []).map((department) => <option key={department}>{department}</option>)}</select><ActionButton onClick={() => requestAction.mutate({ id: item.id, action: "reassign", payload: { department: reassignDepartment[item.id] ?? item.department } })}>Reassign</ActionButton></>}</div>
          <details className="mt-3 text-xs"><summary className="cursor-pointer font-medium text-ink">Communication history ({item.history.length})</summary><div className="mt-2 space-y-1">{item.history.map((event, index) => <p key={`${event.at}-${index}`} className="text-ink-muted">{stamp(event.at)} · {event.event}{event.previous_department && event.new_department ? `: ${event.previous_department} → ${event.new_department}` : ""}{event.note ? ` — ${event.note}` : ""}</p>)}</div></details>
        </article>)}</div>{actionMessage && <pre className="mt-3 whitespace-pre-wrap rounded bg-surface-alt p-3 text-sm">{actionMessage}</pre>}{requestAction.isError && <div className="mt-3"><ErrorState message={errorMessage(requestAction.error)} /></div>}</Card>
    </div>}

    {runtimeEnabled && section === "Report demo" && canReport && <div className="space-y-4"><Card title="Build a synthetic report preview"><p className="mb-4 text-xs text-ink-muted">Demonstration output from the synthetic confirmed-incident fixture. Operational reports remain in Reports & Analytics.</p><Link to="/reports" className="text-sm font-medium text-brand underline underline-offset-2">Open Reports & Analytics</Link><div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-5"><div><FieldLabel htmlFor="report-start">Period from</FieldLabel><input id="report-start" type="date" className={inputClass} value={period.start} onChange={(e) => setPeriod((v) => ({ ...v, start: e.target.value }))} /></div><div><FieldLabel htmlFor="report-end">Period to</FieldLabel><input id="report-end" type="date" className={inputClass} value={period.end} onChange={(e) => setPeriod((v) => ({ ...v, end: e.target.value }))} /></div><div><FieldLabel htmlFor="report-category">Category</FieldLabel><select id="report-category" className={inputClass} value={reportFilters.category} onChange={(e) => setReportFilters((v) => ({ ...v, category: e.target.value }))}><option value="">All</option>{(analyticsQuery.data?.by_category ?? []).map((row) => <option key={row.label}>{row.label}</option>)}</select></div><div><FieldLabel htmlFor="report-region">Region</FieldLabel><select id="report-region" className={inputClass} value={reportFilters.region} onChange={(e) => setReportFilters((v) => ({ ...v, region: e.target.value }))}><option value="">All</option>{(analyticsQuery.data?.by_region ?? []).map((row) => <option key={row.label}>{row.label}</option>)}</select></div><div><FieldLabel htmlFor="report-department">Department</FieldLabel><select id="report-department" className={inputClass} value={reportFilters.department} onChange={(e) => setReportFilters((v) => ({ ...v, department: e.target.value }))}><option value="">All</option>{(analyticsQuery.data?.by_department ?? []).map((row) => <option key={row.label}>{row.label}</option>)}</select></div></div><div className="flex flex-wrap gap-2"><button className={buttonPrimary} onClick={() => loadReport.mutate()} disabled={loadReport.isPending}>Generate report preview</button><button className={buttonSecondary} onClick={() => void downloadWorkbook()}><FileSpreadsheet size={15} />Download Excel</button><button className={buttonSecondary} onClick={() => window.print()}>Print / Save as PDF</button></div>{loadReport.isError && <div className="mt-3"><ErrorState message={errorMessage(loadReport.error)} /></div>}</Card>
      {loadReport.data && <><ReportPreviewV2 report={loadReport.data} />{loadReport.data.ai_summary && <Card title="Optional local AI wording · non-authoritative"><p className="text-sm leading-6">{loadReport.data.ai_summary}</p><p className="mt-2 text-xs text-ink-muted">Review against the verified figures and source references before reuse.</p></Card>}</>}</div>}

    {runtimeEnabled && section === "Report demo" && canReport && <div className="grid items-start gap-4 xl:grid-cols-[.7fr_1.3fr]"><Card title="Import approved synthetic monitoring report"><p className="mb-4 text-xs text-ink-muted">This demonstration accepts only the approved synthetic CSV/XLSX sample. It does not connect to Clari5.</p><div className="flex flex-wrap gap-2"><button className={buttonPrimary} onClick={() => uploadRef.current?.click()} disabled={importReport.isPending}><FileSpreadsheet size={16} />{importReport.isPending ? "Validating…" : "Choose CSV or Excel"}</button><button className={buttonSecondary} onClick={() => void downloadSample("csv")}><ArrowDownToLine size={15} />Sample CSV</button><button className={buttonSecondary} onClick={() => void downloadSample("xlsx")}><ArrowDownToLine size={15} />Sample Excel</button><input ref={uploadRef} type="file" accept=".csv,.xlsx" className="sr-only" aria-label="Choose a synthetic monitoring report" onChange={(e) => { const file = e.target.files?.[0]; if (file) importReport.mutate(file); e.currentTarget.value = ""; }} /></div><p className="mt-3 text-xs text-ink-muted">Imported report values remain monitoring information. Alerts are not confirmed incidents or confirmed financial loss.</p>{importReport.isError && <div className="mt-3"><ErrorState message={errorMessage(importReport.error)} /></div>}</Card>
      {sampleReport ? <Card title="Validated sample report"><p className="text-sm">{sampleReport.summary}</p><p className="mt-2 text-xs text-ink-muted">{sampleReport.report_id} · imported {stamp(sampleReport.imported_at)}</p><div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">{[["Accepted", sampleReport.counts.accepted_rows], ["Rejected", sampleReport.counts.rejected_rows], ["Monitoring alerts", sampleReport.counts.alerts], ["Rows read", sampleReport.counts.report_rows]].map(([label, value]) => <div key={label} className="rounded border border-line p-3"><p className="text-xs text-ink-muted">{label}</p><p className="text-lg font-semibold">{value}</p></div>)}</div>{sampleReport.aggregates_by_currency.map((row) => <p key={row.currency} className="mt-2 text-sm">{row.currency}: {row.alert_count} monitoring alerts · {row.amount_under_monitoring} under monitoring</p>)}<p className="mt-4 text-sm">{sampleReport.cross_source_comparison.interpretation}</p>{sampleReport.cross_source_comparison.periods.length > 0 && <div className="mt-4 h-56"><ResponsiveContainer width="100%" height="100%"><BarChart data={sampleReport.cross_source_comparison.periods}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="month" /><YAxis allowDecimals={false} /><Tooltip /><Bar dataKey="confirmed_incidents" name="Confirmed EFM incidents" fill="#00334E" /><Bar dataKey="monitoring_report_rows" name="Monitoring rows" fill="#FF6600" /></BarChart></ResponsiveContainer></div>}<div className="mt-4 overflow-x-auto"><table className="w-full min-w-[650px] text-left text-xs"><thead><tr className="border-b border-line text-ink-muted"><th className="py-2 pr-3">Source row</th><th className="py-2 pr-3">Alert reference</th><th className="py-2 pr-3">Report date</th><th className="py-2 pr-3">Scenario</th><th className="py-2 pr-3">Alerts</th><th className="py-2">Status</th></tr></thead><tbody>{sampleReport.rows.map((row) => <tr key={row.row} className="border-b border-line/70"><td className="py-2 pr-3">{row.row}</td><td className="py-2 pr-3">{row.reference}</td><td className="py-2 pr-3">{row.date}</td><td className="py-2 pr-3">{row.scenario}</td><td className="py-2 pr-3">{row.alert_count}</td><td className="py-2">{row.status}</td></tr>)}</tbody></table></div>{sampleReport.rejected_rows.map((row) => <p key={row.row} className="mt-2 text-xs text-danger">Excel row {row.row}: {row.reasons.join(" ")}</p>)}</Card> : <Card><EmptyState title="No report analyzed yet" description="Download the synthetic sample, then upload it to see validated source references and currency-separated totals." /></Card>}</div>}

    <div className="flex items-start gap-2 text-xs text-ink-muted"><ShieldCheck size={14} className="mt-0.5 shrink-0" />Demonstration coordination uses process-local memory and resets when the backend restarts. Actions are scoped to synthetic references and never update incident records.</div>
  </div>;
}

function Metric({ label, value }: { label: string; value: number }) { return <div className="rounded-lg border border-line bg-white p-4"><p className="text-xs text-ink-muted">{label}</p><p className="mt-1 text-2xl font-semibold text-ink">{value}</p></div>; }
function FilterSelect({ id, label, value, options, onChange }: { id: string; label: string; value: string; options: string[]; onChange: (value: string) => void }) { return <div><FieldLabel htmlFor={id}>{label}</FieldLabel><select id={id} className={inputClass} value={value} onChange={(event) => onChange(event.target.value)}><option value="">All</option>{options.map((option) => <option key={option}>{option}</option>)}</select></div>; }
function ChartCard({ title, data, name, x }: { title: string; data: Record<string, string | number>[]; name: string; x: string }) { return <Card title={title}><div className="h-64 w-full" role="img" aria-label={title}><ResponsiveContainer width="100%" height="100%"><BarChart data={data} margin={{ top: 5, right: 8, left: -15, bottom: 12 }}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey={x} tick={{ fontSize: 10 }} interval={0} angle={-15} textAnchor="end" height={48} /><YAxis allowDecimals={false} tick={{ fontSize: 10 }} /><Tooltip /><Bar dataKey={name} name="Incidents" radius={[3, 3, 0, 0]}>{data.map((_entry, index) => <Cell key={index} fill={colors[index % colors.length]} />)}</Bar></BarChart></ResponsiveContainer></div></Card>; }
function ActionButton({ children, onClick }: { children: React.ReactNode; onClick: () => void }) { return <button type="button" onClick={onClick} className={buttonSecondary}>{children}</button>; }
function ReportPreviewV2({ report }: { report: Report }) {
  if (report.report_type === "coordination_performance") return <Card title="Departmental coordination performance"><p className="text-sm leading-6">{report.executive_summary}</p><p className="mt-2 text-xs text-ink-muted">Source: {report.sources[0]?.source} · Due-date period {report.period.from ?? "All"} to {report.period.to ?? "All"}</p><div className="mt-4 grid gap-3 sm:grid-cols-2"><Metric label="Requests" value={report.coordination_summary?.request_count ?? 0} /><Metric label="Overdue" value={report.coordination_summary?.overdue_count ?? 0} /></div><div className="mt-4 flex flex-wrap gap-2">{Object.entries(report.coordination_summary?.by_status ?? {}).map(([status, count]) => <span key={status} className="rounded border border-line px-3 py-2 text-sm">{status}: {count}</span>)}</div><p className="mt-4 break-words text-xs text-ink-muted">Request references: {report.sources[0]?.references.join(", ") || "Restricted"}</p></Card>;
  if (report.report_type === "financial_exposure") return <Card title="Financial exposure report"><p className="text-sm leading-6">{report.executive_summary}</p><p className="mt-2 text-xs text-ink-muted">Source: {report.sources[0]?.source} · {report.period.from} to {report.period.to}</p><div className="mt-4 grid gap-3 sm:grid-cols-3">{report.financial_exposure_by_currency.map((row) => <div key={row.currency} className="rounded-lg border border-line bg-white p-4"><p className="text-xs text-ink-muted">{row.currency}</p><p className="mt-1 break-all text-lg font-semibold text-ink">{row.amount}</p></div>)}</div><p className="mt-3 text-xs text-ink-muted">No currency conversion is performed.</p><p className="mt-3 text-xs text-ink-muted">References: {report.sources[0]?.references.join(", ") || "Restricted"}</p></Card>;
  if (report.report_type === "historical_trends") return <Card title="Historical trend analysis"><p className="text-sm leading-6">{report.executive_summary}</p><p className="mt-2 text-xs text-ink-muted">Source: {report.sources[0]?.source} · {report.period.from} to {report.period.to}</p><ChartCard title="Incidents by month" data={report.by_month} name="count" x="month" /><p className="mt-3 text-xs text-ink-muted">References: {report.sources[0]?.references.join(", ") || "Restricted"}</p></Card>;
  if (report.report_type === "emerging_patterns") return <Card title="Recorded method comparison"><p className="text-sm leading-6">{report.executive_summary}</p><div className="mt-4 space-y-2">{report.by_method.map((row) => <div key={row.label} className="flex justify-between border-b border-line py-2 text-sm"><span>{row.label}</span><strong>{row.count}</strong></div>)}</div><p className="mt-3 text-xs text-warning">Repeated records are descriptive and do not prove an emerging or causal pattern.</p><p className="mt-2 text-xs text-ink-muted">References: {report.sources[0]?.references.join(", ") || "Restricted"}</p></Card>;
  return <ReportPreview report={report} />;
}
function ReportPreview({ report }: { report: Report }) { return <Card title="Executive summary preview"><p className="text-sm leading-6">{report.executive_summary}</p><p className="mt-2 text-xs text-ink-muted">Period {report.period.from} to {report.period.to} · {report.counts.confirmed_incidents} confirmed synthetic incidents · source: {report.sources[0]?.source}</p><div className="mt-4 grid gap-4 md:grid-cols-2"><section><h3 className="text-sm font-semibold">Category overview</h3>{report.by_category.map((row) => <p key={row.label} className="mt-1 text-sm">{row.label} <span className="text-ink-muted">({row.count})</span></p>)}</section><section><h3 className="text-sm font-semibold">Regional distribution</h3>{report.by_region.map((row) => <p key={row.label} className="mt-1 text-sm">{row.label} <span className="text-ink-muted">({row.count})</span></p>)}</section></div><div className="mt-4 flex flex-wrap gap-2">{report.financial_exposure_by_currency.map((row) => <span key={row.currency} className="rounded border border-line px-2.5 py-1 text-sm">{row.currency} {row.amount}</span>)}</div><h3 className="mt-5 text-sm font-semibold">Draft recommendations for management review</h3>{report.recommendations.map((item) => <p key={item} className="mt-1 text-sm text-ink-muted">• {item}</p>)}<p className="mt-4 border-t border-line pt-3 text-xs text-ink-muted">Calculation: {report.calculation} Source references: {report.sources[0]?.references.join(", ") || "restricted"}</p></Card>; }
