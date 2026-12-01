import { useMutation, useQuery } from "@tanstack/react-query";
import { Bot, Check, Clipboard, Download, LoaderCircle, MessageSquareText, Minimize2, Plus, Send, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { useLocation } from "react-router-dom";

import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { isReportRequest, operationalIntent, parseReportRequest, requestedPeriod, type OperationalIntent, type ReportDefinition } from "../lib/intelligenceChat";

type AssistantAnswer = {
  answer: string;
  conversation_id: string | null;
  planner_status: string;
  execution_method: string;
  source: string;
  citations: string[];
  calculation: string;
  interpretation: string;
  generated_at: string;
};
type Point = { label: string; count: number };
type DashboardSummary = {
  total_incidents: number;
  financial_totals_by_currency: Array<{ currency: string | null; total_financial_exposure: string | null; financial_loss: string | null; amount_recovered: string | null; outstanding_loss: string | null }>;
};
type DashboardCharts = {
  monthly: Point[]; by_fraud_type: Point[]; by_fraud_subtype: Point[]; by_severity: Point[]; by_status: Point[]; by_branch: Point[];
};
type CoordinationSummary = {
  generated_at: string; period_start: string | null; period_end: string | null; request_count: number; incident_count: number;
  open_request_count: number; overdue_request_count: number; awaiting_department_response_count: number;
  awaiting_efm_review_count: number; clarification_count: number; closed_request_count: number;
};
type ReportFile = { name: string; url: string; generatedAt: string; filters: string[] };
type ChatMessage = {
  id: string; role: "user" | "assistant"; text: string; details?: string[]; source?: string; generatedAt?: string;
  method?: string; synthetic?: boolean; proposal?: ReportDefinition; file?: ReportFile;
  operation?: { intent: OperationalIntent; period: Record<string, string>; question: string };
};

const id = () => `${Date.now()}-${Math.random().toString(36).slice(2)}`;

function currentSection(pathname: string): string {
  if (/^\/incidents\/[^/]+/.test(pathname)) return "Incident Details";
  if (pathname.startsWith("/incidents")) return "Incident Registry";
  if (pathname.startsWith("/coordination")) return "Coordination";
  if (pathname.startsWith("/reports")) return "Reports";
  if (pathname.startsWith("/intelligence")) return "Historical Intelligence";
  if (pathname.startsWith("/reference")) return "Reference Data";
  if (pathname.startsWith("/users")) return "User Administration";
  if (pathname.startsWith("/efm-intelligence")) return "Intelligence Workbench";
  if (pathname === "/") return "Dashboard";
  return "EFM-FIR";
}

function periodLabel(params: Record<string, string>): string {
  const start = params.start_date ?? params.date_from;
  const end = params.end_date ?? params.date_to;
  return start && end ? `${start} to ${end}` : start ? `From ${start}` : end ? `Through ${end}` : "All available records";
}

async function resolveReportFilters(definition: ReportDefinition): Promise<ReportDefinition> {
  const params = { ...definition.params };
  const filters = definition.requestedFilters ?? [];
  if (definition.endpoint === "/reports/coordination.csv" && filters.length) {
    throw new Error("The coordination report supports a reporting period only. Use Reports & Analytics to review request scope.");
  }
  const referenceSources: Record<string, { endpoint: string; parameter: string }> = {
    category: { endpoint: "/reference/fraud-types", parameter: "category_id" },
    subtype: { endpoint: "/reference/fraud-subtypes", parameter: "subtype_id" },
    status: { endpoint: "/reference/statuses", parameter: "status_id" },
    branch: { endpoint: "/reference/branches", parameter: "branch_id" },
  };
  for (const filter of filters) {
    let value: string | undefined;
    if (filter.kind === "severity") {
      value = ["low", "medium", "high", "critical"].find((item) => item === filter.label.toLowerCase());
      value = value ? value[0].toUpperCase() + value.slice(1) : undefined;
      if (value) params.severity = value;
    } else if (filter.kind === "currency") {
      if (/^[A-Z]{3}$/i.test(filter.label)) { value = filter.label.toUpperCase(); params.currency = value; }
    } else if (filter.kind === "channel") {
      const channels = (await api.get<string[]>("/reference/channels")).data;
      value = channels.find((item) => item.toLowerCase() === filter.label.toLowerCase());
      if (value) params.channel = value;
    } else if (filter.kind === "branch" && /^(unassigned|not assigned|no branch)$/i.test(filter.label)) {
      params.branch_unassigned = "true";
      continue;
    } else {
      const source = referenceSources[filter.kind];
      const items = (await api.get<Array<{ id: string; name: string }>>(source.endpoint,
        filter.kind === "subtype" ? { params: { fraud_type_id: params.category_id ?? params.fraud_type_id } } : undefined)).data;
      const matches = items.filter((item) => item.name.toLowerCase() === filter.label.toLowerCase());
      if (matches.length === 1) value = matches[0].id;
      if (value) {
        const key = definition.endpoint === "/reports/summary.csv"
          ? filter.kind === "category" ? "fraud_type_id" : filter.kind === "subtype" ? "subtype_id" : source.parameter
          : definition.endpoint === "/reports/history.csv"
            ? filter.kind === "category" ? "category_id" : filter.kind === "subtype" ? "subtype_id" : source.parameter
            : filter.kind === "subtype" ? "type_id" : source.parameter;
        params[key] = value;
      }
    }
    if (!value) throw new Error(`I could not match “${filter.label}” to one active ${filter.kind} value. Use the exact value shown in EFM-FIR, then try again.`);
  }
  return { ...definition, params };
}

function OperationalResult({ intent, period, question }: { intent: OperationalIntent; period: Record<string, string>; question: string }) {
  const incidentAccess = intent !== "coordination";
  const summaryQuery = useQuery({
    queryKey: ["assistant-dashboard-summary", period],
    enabled: incidentAccess,
    queryFn: async () => (await api.get<DashboardSummary>("/dashboard/summary", { params: period })).data,
  });
  const chartQuery = useQuery({
    queryKey: ["assistant-dashboard-charts", period],
    enabled: incidentAccess,
    queryFn: async () => (await api.get<DashboardCharts>("/dashboard/charts", { params: period })).data,
  });
  const coordinationQuery = useQuery({
    queryKey: ["assistant-coordination-summary"],
    enabled: !incidentAccess,
    queryFn: async () => (await api.get<CoordinationSummary>("/coordination/requests/summary", { params: period })).data,
  });
  const [result, setResult] = useState<{ text: string; details: string[]; source: string } | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (intent === "coordination" && coordinationQuery.data) {
      const data = coordinationQuery.data;
      setResult({ text: `There are ${data.open_request_count} open departmental requests, including ${data.overdue_request_count} overdue.`,
        details: [`Total requests: ${data.request_count}`, `Linked incidents (distinct): ${data.incident_count}`, `Awaiting department response: ${data.awaiting_department_response_count}`, `Awaiting EFM review: ${data.awaiting_efm_review_count}`, `Clarification requested: ${data.clarification_count}`, `Closed: ${data.closed_request_count}`],
        source: "Authorized departmental coordination summary" });
      return;
    }
    if (!summaryQuery.data || !chartQuery.data) return;
    const summary = summaryQuery.data; const charts = chartQuery.data;
    const points = intent === "category" ? charts.by_fraud_type : intent === "subtype" ? charts.by_fraud_subtype
      : intent === "branch" || intent === "unsupported" ? charts.by_branch : intent === "severity" ? charts.by_severity : intent === "status" ? charts.by_status : charts.monthly;
    if (intent === "unsupported") {
      const comparison = /\b(compare|comparison|versus|vs\.?)\b/i.test(question);
      const regional = /\b(region|regional)\b/i.test(question);
      setResult({ text: comparison ? "The current dashboard APIs do not provide a validated period-comparison result. Please use the Reports & Analytics filters to compare supported reports." : regional ? "The authorized dashboard does not provide a regional dimension. The available branch distribution is shown instead." : "This question requests a combination that the available dashboard summary cannot answer reliably. Ask for one supported measure at a time.", details: regional ? points.map((point) => `${point.label}: ${point.count}`) : [], source: "EFM-FIR dashboard API" });
    } else if (intent === "count") {
      setResult({ text: `The selected reporting scope contains ${summary.total_incidents} incidents.`, details: [], source: "Permission-checked EFM-FIR dashboard summary" });
    } else if (intent === "financial") {
      const rows = summary.financial_totals_by_currency.map((row) => `${row.currency ?? "Currency not recorded"}: amount involved ${row.total_financial_exposure ?? "not available"}; financial loss ${row.financial_loss ?? "not available"}; recovered ${row.amount_recovered ?? "not available"}; outstanding ${row.outstanding_loss ?? "not available"}`);
      setResult({ text: rows.length ? "Recorded financial figures are shown separately by original currency." : "No financial totals are available for this reporting scope.", details: rows, source: "Permission-checked EFM-FIR dashboard summary; currencies are not combined" });
    } else {
      const rows = points.map((point) => `${point.label}: ${point.count}`);
      const title = intent === "trend" ? "Monthly incident trend" : intent === "category" ? "Fraud type distribution" : intent === "subtype" ? "Fraud subtype distribution" : intent === "branch" ? "Branch distribution" : intent === "severity" ? "Severity distribution" : "Incident status distribution";
      setResult({ text: title, details: rows.length ? rows : ["No rows were returned for this scope."], source: "Permission-checked EFM-FIR dashboard charts" });
    }
  }, [intent, summaryQuery.data, chartQuery.data, coordinationQuery.data]);

  const loading = incidentAccess ? summaryQuery.isLoading || chartQuery.isLoading : coordinationQuery.isLoading;
  const error = incidentAccess ? summaryQuery.error || chartQuery.error : coordinationQuery.error;
  if (loading) return <span className="inline-flex items-center gap-2 text-ink-muted"><LoaderCircle size={15} className="animate-spin" aria-hidden />Retrieving authorized summary…</span>;
  if (error) return <span role="alert">I could not retrieve this summary. Check your access or connection, then <button type="button" className="underline" onClick={() => { if (incidentAccess) { void summaryQuery.refetch(); void chartQuery.refetch(); } else void coordinationQuery.refetch(); }}>retry</button>.</span>;
  if (!result) return <span>There is no supported summary available for this question.</span>;
  const copySummary = async () => {
    try { await navigator.clipboard.writeText([result.text, ...result.details, `Source: ${result.source}`, `Reporting period: ${periodLabel(period)}`].join("\n")); setCopied(true); window.setTimeout(() => setCopied(false), 1500); }
    catch { setCopied(false); }
  };
  return <>
    <p>{result.text}</p>
    {result.details.length > 0 && <ul className="mt-2 list-disc space-y-1 pl-5">{result.details.map((line) => <li key={line}>{line}</li>)}</ul>}
    <button type="button" onClick={() => void copySummary()} className="mt-2 inline-flex items-center gap-1 text-xs text-ink-muted hover:text-ink"><Clipboard size={13} aria-hidden />{copied ? "Copied" : "Copy summary"}</button>
    <details className="mt-3 border-t border-line pt-2 text-xs text-ink-muted"><summary className="cursor-pointer font-medium text-ink">Sources and method</summary><p className="mt-2">Source: {result.source}</p><p>Reporting period: {periodLabel(period)}</p><p>Retrieved: {new Date().toLocaleString()}</p><p>Calculated by the authorized application service. Results are not generated by an AI model.</p></details>
  </>;
}

export default function GlobalIntelligenceAssistant() {
  const { can } = useAuth();
  const location = useLocation();
  const section = currentSection(location.pathname);
  const incidentAccess = can("incident.view") || can("incident.oversight.view");
  const coordinationAccess = can("coordination.request.view");
  const reportAccess = can("report.view");
  const exportAccess = can("export.records");
  const permitted = incidentAccess || reportAccess || coordinationAccess;
  const [open, setOpen] = useState(false);
  const [minimized, setMinimized] = useState(false);
  const [question, setQuestion] = useState("");
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState<string | null>(null);
  const listRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const launcherRef = useRef<HTMLButtonElement>(null);
  const previousOpen = useRef(false);
  const createdUrls = useRef(new Set<string>());

  const status = useQuery({
    queryKey: ["global-intelligence-assistant-status"],
    enabled: permitted && incidentAccess,
    retry: false,
    queryFn: async () => (await api.get<{ runtime?: { enabled?: boolean }; available?: boolean; requested_enabled?: boolean; model?: string; status?: string }>("/intelligence-demo/ai-status")).data,
  });
  const syntheticAvailable = incidentAccess && status.data?.runtime?.enabled === true;
  const localModelAvailable = status.data?.available === true;
  const reportSuggestionsAllowed = reportAccess;
  const suggestions = useMemo(() => {
    if (section === "Coordination" && coordinationAccess) return ["Summarize outstanding departmental requests", "Generate the departmental coordination report"];
    if (section === "Reports" && reportSuggestionsAllowed) return ["Generate an incident register for October 2026", "Prepare a monthly financial loss report"];
    if (section === "Incident Details" && incidentAccess) return ["Summarize confirmed incident trends", "Generate a fraud category summary"];
    if (incidentAccess) return ["How many incidents are recorded?", "Which fraud categories have the highest occurrence?", "Show the monthly incident trend"];
    if (reportSuggestionsAllowed) return ["Prepare a fraud category summary", "Generate an incident register"];
    return ["Summarize my authorized coordination requests"];
  }, [section, incidentAccess, coordinationAccess, reportSuggestionsAllowed]);

  useEffect(() => { listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: "smooth" }); }, [messages, busy, open, minimized]);
  useEffect(() => () => { createdUrls.current.forEach(URL.revokeObjectURL); }, []);
  useEffect(() => {
    if (open && !minimized) inputRef.current?.focus();
  }, [open, minimized]);
  useEffect(() => {
    if (previousOpen.current && !open) launcherRef.current?.focus();
    previousOpen.current = open;
  }, [open]);

  const ask = useMutation({
    mutationFn: async (text: string) => (await api.post<AssistantAnswer>("/intelligence-demo/query", { question: text, conversation_id: conversationId }, { timeout: 185000 })).data,
    onSuccess: (answer) => {
      setConversationId(answer.conversation_id);
      setMessages((current) => [...current, { id: id(), role: "assistant", text: answer.answer, details: [
        `Source: ${answer.source}`, `References: ${answer.citations.join(", ") || "No record-level references returned"}`,
        answer.calculation, answer.interpretation, `Generated: ${new Date(answer.generated_at).toLocaleString()}`,
      ], source: answer.source, generatedAt: answer.generated_at, method: answer.execution_method, synthetic: true }]);
    },
  });

  if (!permitted) return null;

  const addAssistant = (text: string, details?: string[], source?: string) => setMessages((current) => [...current, { id: id(), role: "assistant", text, details, source, generatedAt: new Date().toISOString() }]);
  const downloadReport = async (messageId: string, definition: ReportDefinition) => {
    if (!exportAccess || !definition.requiredPermissions.every(can)) {
      addAssistant("Your account does not have all permissions required for this report. No export was requested.");
      return;
    }
    setBusy(true);
    try {
      const response = await api.get<Blob>(definition.endpoint, { params: definition.params, responseType: "blob" });
      const generatedAt = String(response.headers["x-report-generated-at"] ?? new Date().toISOString());
      const url = URL.createObjectURL(response.data); createdUrls.current.add(url);
      const filters = [periodLabel(definition.params), ...(definition.requestedFilters ?? []).map((filter) => `${filter.kind}: ${filter.label}`)];
      setMessages((current) => current.map((message) => message.id === messageId ? { ...message, proposal: undefined,
        file: { name: definition.filename, url, generatedAt, filters }, text: `${definition.label} is ready. The export was generated by EFM-FIR and recorded through its existing report endpoint.` } : message));
    } catch {
      addAssistant("The report could not be generated. Check your access or connection, then retry from Reports & Analytics.");
    } finally { setBusy(false); }
  };

  const submit = async (raw: string) => {
    const text = raw.trim();
    if (!text || busy || ask.isPending) return;
    setQuestion("");
    setMessages((current) => [...current, { id: id(), role: "user", text }]);
    setBusy(true);
    try {
      if (isReportRequest(text)) {
        const requested = parseReportRequest(text);
        if (!requested) { addAssistant("Which report do you need? Supported reports include the incident register, category or financial summaries, historical entity relationships, and departmental coordination."); return; }
        let definition: ReportDefinition;
        try { definition = await resolveReportFilters(requested); }
        catch (error) { addAssistant(error instanceof Error ? error.message : "Please clarify the report filter using a value shown in EFM-FIR."); return; }
        const missing = definition.requiredPermissions.filter((permission) => !can(permission));
        if (missing.length) { addAssistant("Your account does not have the permissions required for that report. No export was requested."); return; }
        const proposalId = id();
        setMessages((current) => [...current, { id: proposalId, role: "assistant", text: `I can generate: ${definition.label}.`,
          details: [`Reporting period: ${periodLabel(definition.params)}`, ...(definition.requestedFilters ?? []).map((filter) => `Filter: ${filter.kind} = ${filter.label}`), "Format: CSV", "The existing audited EFM-FIR report service will generate this file."], proposal: definition }]);
        return;
      }
      const intent = operationalIntent(text);
      if (intent) {
        if (intent === "coordination" && !coordinationAccess) { addAssistant("Your account does not have access to departmental coordination summaries."); return; }
        if (intent !== "coordination" && !incidentAccess) { addAssistant("Your account does not have incident summary access. I can still help with reports available to your role."); return; }
        const period = requestedPeriod(text);
        setMessages((current) => [...current, { id: id(), role: "assistant", text: "", operation: { intent, period, question: text } }]);
        return;
      }
      if (!incidentAccess) { addAssistant("I can help with authorized reports and coordination summaries. This question is outside those available functions."); return; }
      if (!syntheticAvailable) {
        addAssistant(status.isLoading ? "Checking the synthetic assistant status. Please retry in a moment." : "Synthetic conversational analysis is unavailable in this environment. Authorized reports and dashboard summaries remain available.");
        return;
      }
      try { await ask.mutateAsync(text); }
      catch { setQuestion(text); }
    } finally { setBusy(false); }
  };

  const clear = async () => {
    if (busy || ask.isPending) return;
    if (conversationId) {
      try { await api.delete(`/intelligence-demo/conversations/${conversationId}`); }
      catch { addAssistant("The conversation could not be cleared on the server. Please retry; the current messages were kept."); return; }
    }
    createdUrls.current.forEach(URL.revokeObjectURL); createdUrls.current.clear();
    setConversationId(null); setMessages([]); ask.reset();
  };
  const copy = async (message: ChatMessage) => {
    try { await navigator.clipboard.writeText(message.text); setCopied(message.id); window.setTimeout(() => setCopied(null), 1500); }
    catch { addAssistant("Copy is unavailable in this browser. Select the answer text and copy it manually."); }
  };
  const keyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); void submit(question); }
  };
  const dialogKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    if (event.key === "Escape") { setOpen(false); setMinimized(false); }
  };
  const onSubmit = (event: FormEvent) => { event.preventDefault(); void submit(question); };

  return <>
    {!open && <button ref={launcherRef} type="button" aria-label="Open EFM Intelligence chat" title="EFM Intelligence" aria-expanded={open}
      onClick={() => setOpen(true)} className="fixed bottom-5 right-5 z-30 inline-flex h-12 items-center gap-2 rounded-full bg-ink-strong px-4 text-sm font-semibold text-white shadow-lg hover:bg-brand focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-accent">
      <MessageSquareText size={18} aria-hidden /><span>Ask Intelligence</span>
    </button>}
    {open && <section role="dialog" aria-modal="false" aria-labelledby="global-intelligence-title" aria-describedby="global-intelligence-context" onKeyDown={dialogKeyDown}
      className={`fixed z-40 flex flex-col overflow-hidden border border-line bg-white shadow-2xl ${minimized ? "bottom-3 right-3 h-14 w-[min(340px,calc(100vw-1.5rem))] rounded-xl sm:bottom-20 sm:right-5" : "inset-x-2 bottom-2 h-[min(78dvh,720px)] rounded-xl sm:inset-x-auto sm:bottom-20 sm:right-5 sm:w-[min(440px,calc(100vw-2rem))]"}`}>
      <header className="flex shrink-0 items-center justify-between gap-3 bg-ink-strong px-4 py-3 text-white">
        <div className="min-w-0"><h2 id="global-intelligence-title" className="text-sm font-semibold">EFM Intelligence</h2><p id="global-intelligence-context" className="truncate text-xs text-white/75">Current page: {section}</p></div>
        <div className="flex shrink-0 items-center gap-1">
          <button type="button" aria-label={minimized ? "Reopen chat" : "Minimize chat"} onClick={() => setMinimized((value) => !value)} className="rounded p-2 hover:bg-white/10"><Minimize2 size={16} aria-hidden /></button>
          <button type="button" aria-label="Close chat" onClick={() => { setOpen(false); setMinimized(false); }} className="rounded p-2 hover:bg-white/10"><X size={17} aria-hidden /></button>
        </div>
      </header>
      {!minimized && <>
        <div ref={listRef} className="min-h-0 flex-1 space-y-4 overflow-y-auto p-4" aria-live="polite" aria-relevant="additions text">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-ink-muted">
            <span className="inline-flex items-center gap-1.5"><span className={`h-2 w-2 rounded-full ${syntheticAvailable ? "bg-success" : status.isLoading ? "bg-amber-500" : "bg-slate-400"}`} />
              {status.isLoading && incidentAccess ? "Checking assistant status" : !incidentAccess ? "Operational assistance" : !syntheticAvailable ? "Synthetic analysis unavailable" : localModelAvailable ? "Synthetic demo · local model available" : status.data?.requested_enabled ? "AI enabled but unavailable · deterministic fallback" : "AI disabled · deterministic fallback"}</span>
            {incidentAccess && <span className="rounded bg-amber-50 px-2 py-1 text-amber-900">Demo data only</span>}
          </div>
          {!messages.length && <div className="rounded-lg border border-line bg-surface-alt p-3">
            <p className="text-sm text-ink">Ask about authorized EFM-FIR information or request a report. Synthetic assistant answers use demonstration data only.</p>
            <div className="mt-3 flex flex-wrap gap-2">{suggestions.map((suggestion) => <button key={suggestion} type="button" onClick={() => { setQuestion(suggestion); inputRef.current?.focus(); }} className="rounded-full border border-line bg-white px-3 py-1.5 text-left text-xs text-ink hover:border-brand focus-visible:outline focus-visible:ring-2 focus-visible:ring-brand">{suggestion}</button>)}</div>
          </div>}
          {messages.map((message) => <article key={message.id} className={`space-y-2 ${message.role === "user" ? "ml-8" : "mr-3"}`}>
            <div className={`rounded-lg px-3 py-2 text-sm ${message.role === "user" ? "bg-ink-strong text-white" : "border border-line bg-white text-ink"}`}>
              {message.text && <p className="whitespace-pre-wrap">{message.text}</p>}
              {message.operation && <OperationalResult intent={message.operation.intent} period={message.operation.period} question={message.operation.question} />}
              {message.role === "assistant" && message.synthetic && <p className="mt-2 inline-flex items-center gap-1 text-[11px] font-medium text-amber-800"><Bot size={13} aria-hidden />Synthetic demonstration · {message.method?.replace(/_/g, " ") || "deterministic result"}</p>}
              {message.proposal && <button type="button" disabled={busy || !exportAccess || !message.proposal.requiredPermissions.every(can)} onClick={() => void downloadReport(message.id, message.proposal!)} className="mt-3 inline-flex min-h-9 items-center gap-2 rounded-md bg-brand px-3 text-sm font-semibold text-ink-strong disabled:cursor-not-allowed disabled:opacity-50"><Download size={15} aria-hidden />Generate report</button>}
              {message.file && <div className="mt-3 rounded-md border border-line bg-surface-alt p-3"><div className="text-sm font-medium text-ink-strong">{message.file.name}</div><div className="mt-1 text-xs text-ink-muted">CSV · Generated {new Date(message.file.generatedAt).toLocaleString()} · {message.file.filters.join("; ")}</div><a href={message.file.url} download={message.file.name} onClick={() => { const url = message.file!.url; window.setTimeout(() => { URL.revokeObjectURL(url); createdUrls.current.delete(url); setMessages((current) => current.map((item) => item.id === message.id ? { ...item, file: undefined, text: `${item.text} Download started.` } : item)); }, 1000); }} className="mt-2 inline-flex min-h-9 items-center gap-2 rounded-md border border-line bg-white px-3 text-sm font-medium text-ink hover:bg-surface-alt"><Download size={15} aria-hidden />Download CSV</a></div>}
              {message.details?.length ? <details className="mt-3 border-t border-line pt-2 text-xs text-ink-muted"><summary className="cursor-pointer font-medium text-ink">Sources and method</summary><ul className="mt-2 space-y-1">{message.details.map((detail) => <li key={detail}>{detail}</li>)}</ul></details> : null}
            </div>
            {message.role === "assistant" && !message.operation && message.text && <button type="button" aria-label="Copy answer" onClick={() => void copy(message)} className="inline-flex items-center gap-1 px-1 text-xs text-ink-muted hover:text-ink"><Clipboard size={13} aria-hidden />{copied === message.id ? <><Check size={13} aria-hidden />Copied</> : "Copy"}</button>}
          </article>)}
          {(busy || ask.isPending) && <p className="flex items-center gap-2 text-sm text-ink-muted" role="status"><LoaderCircle size={16} className="animate-spin" aria-hidden />Working on your request…</p>}
          {ask.error && <div role="alert" className="rounded-md border border-danger/30 bg-danger/5 p-3 text-sm text-danger">The synthetic assistant request failed. Your question is still available in the input; retry when ready.</div>}
        </div>
        <form className="shrink-0 border-t border-line p-3" onSubmit={onSubmit}>
          <label htmlFor="global-intelligence-question" className="sr-only">Ask EFM Intelligence</label>
          <textarea ref={inputRef} id="global-intelligence-question" rows={2} maxLength={500} value={question} onChange={(event) => setQuestion(event.target.value)} onKeyDown={keyDown} placeholder="Ask a question or request a report…" className="w-full resize-y rounded-md border border-line px-3 py-2 text-sm focus:border-brand focus:outline-none focus-visible:ring-2 focus-visible:ring-brand" />
          <div className="mt-2 flex items-center justify-between gap-2"><button type="button" disabled={busy || ask.isPending || !messages.length} onClick={() => void clear()} className="inline-flex min-h-8 items-center gap-1 text-xs font-medium text-ink-muted underline disabled:opacity-50"><Plus size={14} aria-hidden />New conversation</button><span className="text-[11px] text-ink-muted">Enter to send · Shift+Enter for a new line</span><button type="submit" disabled={busy || ask.isPending || !question.trim()} className="inline-flex min-h-9 shrink-0 items-center gap-2 rounded-md bg-brand px-3 text-sm font-semibold text-ink-strong disabled:opacity-50"><Send size={15} aria-hidden />Ask</button></div>
        </form>
      </>}
    </section>}
  </>;
}
