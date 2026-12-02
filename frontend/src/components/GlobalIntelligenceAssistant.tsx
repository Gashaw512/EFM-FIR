import { useQuery } from "@tanstack/react-query";
import { Check, Clipboard, Download, LoaderCircle, MessageSquareText, Minimize2, Plus, Send, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { useLocation } from "react-router-dom";

import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { isReportRequest, parseReportRequest, type ReportDefinition } from "../lib/intelligenceChat";

type ReportFile = { name: string; url: string; generatedAt: string; filters: string[] };
type ChatMessage = {
  id: string; role: "user" | "assistant"; text: string; details?: string[]; source?: string; generatedAt?: string;
  proposal?: ReportDefinition; file?: ReportFile;
  operation?: { question: string };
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

type OperationalResponse = { answer: string; answer_kind: string; source: string; generated_at: string; reporting_period: { from: string | null; to: string | null }; results: Record<string, unknown>; calculation: string; limitations: string[]; ai_used: boolean; ai_status?: string; ai_explanation?: string | null; ai_status_message?: string; planner_status?: string; conversation_id?: string; steps?: OperationalResponse[]; label?: string };

function OperationalResult({ question, conversationId, onConversationId, onPendingChange }: { question: string; conversationId: string | null; onConversationId: (value: string) => void; onPendingChange: (pending: boolean) => void }) {
  const requestConversationId = useRef(conversationId);
  const query = useQuery({ queryKey: ["assistant-operational-question", question, requestConversationId.current], queryFn: async () => (await api.post<OperationalResponse>("/intelligence/query", { question, conversation_id: requestConversationId.current }, { timeout: 100000 })).data, retry: false });
  useEffect(() => { onPendingChange(query.isFetching); return () => onPendingChange(false); }, [query.isFetching, onPendingChange]);
  const [copied, setCopied] = useState(false);
  const responseConversationId = query.data?.conversation_id;
  useEffect(() => { if (responseConversationId) onConversationId(responseConversationId); }, [responseConversationId, onConversationId]);
  if (query.isLoading) return <span className="inline-flex items-center gap-2 text-ink-muted"><LoaderCircle size={15} className="animate-spin" aria-hidden />Retrieving authorized EFM-FIR results…</span>;
  if (query.error) {
    const code = (query.error as { response?: { status?: number; data?: { detail?: unknown } } }).response?.status;
    const detail = (query.error as { response?: { data?: { detail?: unknown } } }).response?.data?.detail;
    const message = code === 403 ? "Your role cannot access this operational information."
      : code === 422 && typeof detail === "string" ? detail
        : "Operational information is temporarily unavailable.";
    return <div role="alert" className="space-y-2"><p>{message}</p><button type="button" onClick={() => void query.refetch()} className="text-xs font-medium text-brand underline">Retry</button></div>;
  }
  if (!query.data) return <span>No operational result was returned.</span>;
  const response = query.data;
  const rows: string[] = [];
  const tableHeaders: string[] = [];
  const tableRows: string[][] = [];
  const result = response.results;
  if (typeof result.count === "number") rows.push(`${String(result.metric ?? "Incidents")}: ${result.count}`);
  if (typeof result.difference === "number") rows.push(`Change: ${result.difference > 0 ? "+" : ""}${result.difference}`);
  for (const key of ["previous_period", "selected_period"] as const) {
    const item = result[key] as { from?: string; to?: string; incident_count?: number } | undefined;
    if (item) rows.push(`${key === "previous_period" ? "Previous" : "Selected"} period (${item.from} to ${item.to}): ${item.incident_count} incidents`);
  }
  for (const key of ["items", "by_department", "financial_totals_by_currency", "monthly_amounts_by_currency"] as const) {
    const entries = result[key];
    if (Array.isArray(entries)) entries.forEach((entry) => {
      if (!entry || typeof entry !== "object") return;
      const item = entry as Record<string, unknown>;
      if (key === "financial_totals_by_currency") {
        const values = [String(item.currency ?? "Not recorded"), String(item.total_financial_exposure ?? "Not available"), String(item.financial_loss ?? "Not available"), String(item.amount_recovered ?? "Not available"), String(item.outstanding_loss ?? "Not available")];
        if (!tableHeaders.length) tableHeaders.push("Currency", "Amount involved", "Financial loss", "Recovered", "Outstanding loss");
        tableRows.push(values); rows.push(`${values[0]}: amount involved ${values[1]}; financial loss ${values[2]}; recovered ${values[3]}; outstanding loss ${values[4]}`);
      } else if (key === "monthly_amounts_by_currency") {
        const measure = String(result.measure ?? "amount").replace(/_/g, " ");
        const value = String(item.financial_loss ?? item.amount_recovered ?? "Not available");
        const values = [String(item.month ?? "Not recorded"), String(item.currency ?? "Not recorded"), value];
        if (!tableHeaders.length) tableHeaders.push("Month", "Currency", measure);
        tableRows.push(values); rows.push(`${values[0]} · ${values[1]}: ${measure} ${value}`);
      } else if (key === "by_department") {
        const values = [String(item.department ?? "Not recorded"), String(item.request_count ?? 0), String(item.overdue_count ?? 0)];
        if (!tableHeaders.length) tableHeaders.push("Department", "Requests", "Overdue");
        tableRows.push(values); rows.push(`${values[0]}: ${values[1]} requests; ${values[2]} overdue`);
      } else {
        const values = [String(item.label ?? "Not recorded"), String(item.count ?? 0)];
        if (!tableHeaders.length) tableHeaders.push("Category", "Incidents");
        tableRows.push(values); rows.push(`${values[0]}: ${values[1]}`);
      }
    });
  }
  const period = response.reporting_period.from || response.reporting_period.to ? `${response.reporting_period.from ?? "Beginning not specified"} to ${response.reporting_period.to ?? "End not specified"}` : "All available records";
  const stepRows = (step: OperationalResponse): string[] => {
    const data = step.results ?? {};
    const summaries: string[] = [];
    if (typeof data.count === "number") summaries.push(`${String(data.metric ?? "Incidents")}: ${data.count}`);
    for (const key of ["items", "by_department", "financial_totals_by_currency", "monthly_amounts_by_currency"] as const) {
      const values = data[key];
      if (!Array.isArray(values)) continue;
      for (const raw of values.slice(0, 20)) {
        if (!raw || typeof raw !== "object") continue;
        const row = raw as Record<string, unknown>;
        if (key === "items") summaries.push(`${String(row.label ?? "Not recorded")}: ${String(row.count ?? 0)}`);
        else if (key === "by_department") summaries.push(`${String(row.department ?? "Department")}: ${String(row.request_count ?? 0)} requests, ${String(row.overdue_count ?? 0)} overdue`);
        else if (key === "financial_totals_by_currency") summaries.push(`${String(row.currency ?? "Currency")}: loss ${String(row.financial_loss ?? "not available")}, recovered ${String(row.amount_recovered ?? "not available")}`);
        else summaries.push(`${String(row.month ?? "Month")} · ${String(row.currency ?? "Currency")}: ${String(row.financial_loss ?? row.amount_recovered ?? "not available")}`);
      }
    }
    return summaries;
  };
  const copy = async () => { try { await navigator.clipboard.writeText([response.answer, ...rows, `Source: ${response.source}`, `Period: ${period}`].join("\n")); setCopied(true); window.setTimeout(() => setCopied(false), 1500); } catch { setCopied(false); } };
  return <>
    <p>{response.answer}</p>
    {response.steps?.map((step, index) => <section key={`${step.label}-${index}`} className="mt-3 rounded-md border border-line p-3"><h4 className="text-xs font-semibold text-ink">{step.label ?? `Analysis ${index + 1}`}</h4><p className="mt-1 text-sm">{step.answer}</p>{stepRows(step).length > 0 && <ul className="mt-2 list-inside list-disc space-y-1 text-xs text-ink-muted">{stepRows(step).map((line) => <li key={line}>{line}</li>)}</ul>}</section>)}
    {response.ai_used && response.ai_explanation && <p className="mt-2 rounded-md bg-surface-alt px-3 py-2 text-sm">{response.ai_explanation}</p>}
    {tableRows.length > 0 && <div className="mt-3 max-w-full overflow-x-auto rounded border border-line"><table className="min-w-full text-left text-xs"><thead className="bg-surface-alt text-ink-muted"><tr>{tableHeaders.map((header) => <th key={header} scope="col" className="px-3 py-2 font-semibold">{header}</th>)}</tr></thead><tbody>{tableRows.map((row, index) => <tr key={`${row[0]}-${index}`} className="border-t border-line">{row.map((cell, cellIndex) => <td key={`${cellIndex}-${cell}`} className="whitespace-nowrap px-3 py-2">{cell}</td>)}</tr>)}</tbody></table></div>}
    <p className="mt-2 inline-flex items-center rounded bg-emerald-50 px-2 py-1 text-[11px] font-medium text-emerald-900">{response.answer_kind === "clarification" ? "Clarification · no operational query was run" : response.answer_kind === "unsupported" ? "Operational request · unsupported by current approved capabilities" : `EFM-FIR result · figures calculated by EFM-FIR · ${response.planner_status === "model_used" ? "AI helped interpret the question" : "standard question interpretation"} · ${response.ai_used ? "AI explanation used" : "no AI explanation"}`}</p>
    {!response.ai_used && response.ai_status_message && <p className="mt-1 text-xs text-ink-muted">{response.ai_status_message}</p>}
    <button type="button" onClick={() => void copy()} className="ml-2 mt-2 inline-flex items-center gap-1 text-xs text-ink-muted hover:text-ink"><Clipboard size={13} aria-hidden />{copied ? "Copied" : "Copy summary"}</button>
    <details className="mt-3 border-t border-line pt-2 text-xs text-ink-muted"><summary className="cursor-pointer font-medium text-ink">Sources and method</summary><p className="mt-2">Source: {response.source}</p><p>Reporting period: {period}</p><p>Generated: {new Date(response.generated_at).toLocaleString()}</p><p>{response.calculation}</p>{response.limitations.map((item) => <p key={item}>{item}</p>)}</details>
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
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [busy, setBusy] = useState(false);
  const [operationalPending, setOperationalPending] = useState(false);
  const [copied, setCopied] = useState<string | null>(null);
  const [conversationId, setConversationId] = useState<string | null>(null);

  useEffect(() => {
    const openFromWorkspace = (event: Event) => {
      const detail = (event as CustomEvent<{ question?: string }>).detail;
      setOpen(true);
      setMinimized(false);
      if (detail?.question) setQuestion(detail.question);
    };
    window.addEventListener("efm-intelligence:open", openFromWorkspace);
    return () => window.removeEventListener("efm-intelligence:open", openFromWorkspace);
  }, []);
  const listRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const launcherRef = useRef<HTMLButtonElement>(null);
  const previousOpen = useRef(false);
  const createdUrls = useRef(new Set<string>());
  const lastReport = useRef<ReportDefinition | null>(null);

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
    if (!text || busy || operationalPending) return;
    setQuestion("");
    setMessages((current) => [...current, { id: id(), role: "user", text }]);
    setBusy(true);
    try {
      if (isReportRequest(text)) {
        const requested = parseReportRequest(text) ?? (/\b(?:this|that|it|same)\b/i.test(text) ? lastReport.current : null);
        if (!requested) { addAssistant("Which report do you need? Supported reports include the incident register, category or financial summaries, historical entity relationships, and departmental coordination."); return; }
        let definition: ReportDefinition;
        try { definition = await resolveReportFilters(requested); }
        catch (error) { addAssistant(error instanceof Error ? error.message : "Please clarify the report filter using a value shown in EFM-FIR."); return; }
        const missing = definition.requiredPermissions.filter((permission) => !can(permission));
        if (missing.length) { addAssistant("Your account does not have the permissions required for that report. No export was requested."); return; }
        lastReport.current = definition;
        const proposalId = id();
        setMessages((current) => [...current, { id: proposalId, role: "assistant", text: `I can generate: ${definition.label}.`,
          details: [`Reporting period: ${periodLabel(definition.params)}`, ...(definition.requestedFilters ?? []).map((filter) => `Filter: ${filter.kind} = ${filter.label}`), "Format: CSV", "The existing audited EFM-FIR report service will generate this file."], proposal: definition }]);
        return;
      }
      if (incidentAccess || coordinationAccess) {
        setMessages((current) => [...current, { id: id(), role: "assistant", text: "", operation: { question: text } }]);
        return;
      }
      addAssistant(coordinationAccess
        ? "I can answer authorized departmental coordination questions or prepare reports available to your role."
        : "I can prepare reports available to your role. This request is outside those functions.");
    } finally { setBusy(false); }
  };

  const clear = async () => {
    if (busy || operationalPending) return;
    try { await api.delete("/intelligence/conversation", { params: conversationId ? { conversation_id: conversationId } : undefined }); } catch { /* server context expires automatically */ }
    setConversationId(null);
    lastReport.current = null;
    createdUrls.current.forEach(URL.revokeObjectURL); createdUrls.current.clear();
    setMessages([]);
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
            <span className="inline-flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-brand" />Permission-checked operational assistance</span>
          </div>
          {!messages.length && <div className="rounded-lg border border-line bg-surface-alt p-3">
            <p className="text-sm text-ink">Ask an operational question within your access, or request an available report. Answers use authorized EFM-FIR services; no demonstration data is substituted.</p>
            <div className="mt-3 flex flex-wrap gap-2">{suggestions.map((suggestion) => <button key={suggestion} type="button" onClick={() => { setQuestion(suggestion); inputRef.current?.focus(); }} className="rounded-full border border-line bg-white px-3 py-1.5 text-left text-xs text-ink hover:border-brand focus-visible:outline focus-visible:ring-2 focus-visible:ring-brand">{suggestion}</button>)}</div>
          </div>}
          {messages.map((message) => <article key={message.id} className={`space-y-2 ${message.role === "user" ? "ml-8" : "mr-3"}`}>
            <div className={`rounded-lg px-3 py-2 text-sm ${message.role === "user" ? "bg-ink-strong text-white" : "border border-line bg-white text-ink"}`}>
              {message.text && <p className="whitespace-pre-wrap">{message.text}</p>}
              {message.operation && <OperationalResult question={message.operation.question} conversationId={conversationId} onConversationId={setConversationId} onPendingChange={setOperationalPending} />}
              {message.proposal && <button type="button" disabled={busy || !exportAccess || !message.proposal.requiredPermissions.every(can)} onClick={() => void downloadReport(message.id, message.proposal!)} className="mt-3 inline-flex min-h-9 items-center gap-2 rounded-md bg-brand px-3 text-sm font-semibold text-ink-strong disabled:cursor-not-allowed disabled:opacity-50"><Download size={15} aria-hidden />Generate report</button>}
              {message.file && <div className="mt-3 rounded-md border border-line bg-surface-alt p-3"><div className="text-sm font-medium text-ink-strong">{message.file.name}</div><div className="mt-1 text-xs text-ink-muted">CSV · Generated {new Date(message.file.generatedAt).toLocaleString()} · {message.file.filters.join("; ")}</div><a href={message.file.url} download={message.file.name} onClick={() => { const url = message.file!.url; window.setTimeout(() => { URL.revokeObjectURL(url); createdUrls.current.delete(url); setMessages((current) => current.map((item) => item.id === message.id ? { ...item, file: undefined, text: `${item.text} Download started.` } : item)); }, 1000); }} className="mt-2 inline-flex min-h-9 items-center gap-2 rounded-md border border-line bg-white px-3 text-sm font-medium text-ink hover:bg-surface-alt"><Download size={15} aria-hidden />Download CSV</a></div>}
              {message.details?.length ? <details className="mt-3 border-t border-line pt-2 text-xs text-ink-muted"><summary className="cursor-pointer font-medium text-ink">Sources and method</summary><ul className="mt-2 space-y-1">{message.details.map((detail) => <li key={detail}>{detail}</li>)}</ul></details> : null}
            </div>
            {message.role === "assistant" && !message.operation && message.text && <button type="button" aria-label="Copy answer" onClick={() => void copy(message)} className="inline-flex items-center gap-1 px-1 text-xs text-ink-muted hover:text-ink"><Clipboard size={13} aria-hidden />{copied === message.id ? <><Check size={13} aria-hidden />Copied</> : "Copy"}</button>}
          </article>)}
          {busy && <p className="flex items-center gap-2 text-sm text-ink-muted" role="status"><LoaderCircle size={16} className="animate-spin" aria-hidden />Preparing your request…</p>}
        </div>
        <form className="shrink-0 border-t border-line p-3" onSubmit={onSubmit}>
          <label htmlFor="global-intelligence-question" className="sr-only">Ask EFM Intelligence</label>
          <textarea ref={inputRef} id="global-intelligence-question" rows={2} maxLength={500} value={question} disabled={busy || operationalPending} onChange={(event) => setQuestion(event.target.value)} onKeyDown={keyDown} placeholder="Ask a question or request a report…" className="w-full resize-y rounded-md border border-line px-3 py-2 text-sm focus:border-brand focus:outline-none focus-visible:ring-2 focus-visible:ring-brand disabled:bg-surface-alt" />
          <div className="mt-2 flex items-center justify-between gap-2"><button type="button" disabled={busy || operationalPending || !messages.length} onClick={() => void clear()} className="inline-flex min-h-8 items-center gap-1 text-xs font-medium text-ink-muted underline disabled:opacity-50"><Plus size={14} aria-hidden />New conversation</button><span className="text-[11px] text-ink-muted">Enter to send · Shift+Enter for a new line</span><button type="submit" disabled={busy || operationalPending || !question.trim()} className="inline-flex min-h-9 shrink-0 items-center gap-2 rounded-md bg-brand px-3 text-sm font-semibold text-ink-strong disabled:opacity-50"><Send size={15} aria-hidden />Ask</button></div>
        </form>
      </>}
    </section>}
  </>;
}
