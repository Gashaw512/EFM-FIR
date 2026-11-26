import { useMutation } from "@tanstack/react-query";
import { Activity, ArrowDownToLine, ArrowRight, BrainCircuit, CheckCircle2, FileSpreadsheet, Info, MessageSquareText, Upload } from "lucide-react";
import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { Card, EmptyState, ErrorState, inputClass, PageHeader, buttonPrimary, buttonSecondary } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { useAuth } from "../lib/auth";

type Citation = { source: string; reference: string; date: string; record_type: string };
type Answer = { answer: string; mode_label: string; source: string; retrieved_at: string; record_count: number; citations: Citation[]; calculation: { definition: string; currencies: Record<string, string> }; limitation: string };
type Report = {
  report_id: string; source: string; imported_at: string; mode_label: string; summary: string;
  counts: { accepted_rows: number; rejected_rows: number; alerts: number; report_rows: number };
  aggregates_by_currency: { currency: string; alert_count: number; amount_under_monitoring: string }[];
  status_counts: Record<string, number>;
  rows: { row: number; reference: string; report_reference: string; date: string; scenario: string; channel: string; alert_count: number; amount_under_monitoring: string; currency: string; status: string }[];
  rejected_rows: { row: number; reference: string | null; reasons: string[] }[];
  calculation: { definition: string; currency_totals: Record<string, string> };
  limitation: string;
  cross_source_comparison: { title: string; efm_source: { label: string; count: number; by_month: Record<string, number> }; clari5_source: { label: string; count: number; by_month: Record<string, number> }; periods: { month: string; confirmed_incidents: number; monitoring_report_rows: number }[]; retrieved_at: string; interpretation: string; sources: { source: string; references?: string[]; report_reference?: string }[] };
};

const suggestions = ["Summarize the synthetic confirmed incidents", "What are the recorded fraud categories?", "Show financial loss by currency", "Which methods appear more than once?"];
function timestamp(value: string) { return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(value)); }

export default function EfmIntelligence() {
  const { can } = useAuth();
  const canQuery = can("incident.view") || can("incident.oversight.view");
  const canImport = can("report.view");
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [fileError, setFileError] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);
  const ask = useMutation({
    mutationFn: async (prompt: string) => (await api.post<Answer>("/intelligence-demo/query", { question: prompt })).data,
    onSuccess: setAnswer,
  });
  const importReport = useMutation({
    mutationFn: async (file: File) => { const body = new FormData(); body.append("file", file); return (await api.post<Report>("/intelligence-demo/clari5-report", body, { timeout: 30000 })).data; },
    onSuccess: (result) => { setReport(result); setFileError(""); },
  });
  async function downloadSample(extension: "csv" | "xlsx") {
    try {
      const response = await api.get<Blob>(`/intelligence-demo/sample-report.${extension}`, { responseType: "blob" });
      const url = URL.createObjectURL(response.data); const link = document.createElement("a"); link.href = url; link.download = `efm-fir-synthetic-clari5-report.${extension}`; link.click(); URL.revokeObjectURL(url);
    } catch { setFileError("The synthetic sample could not be downloaded. Please try again."); }
  }

  return <div className="mx-auto max-w-7xl space-y-5">
    <PageHeader title="EFM Intelligence" description="A synthetic demonstration of historical retrieval, report analysis and source comparison." />
    <div className="flex flex-wrap items-center gap-2 rounded-lg border border-info/30 bg-info/5 px-4 py-3 text-sm text-ink"><Info size={17} className="shrink-0 text-info" aria-hidden /><span><strong>Prototype only.</strong> Synthetic information only. No live EFM-FIR records, Clari5 connection, or external AI service is used.</span></div>

    <div className="grid gap-4 xl:grid-cols-[minmax(0,1.1fr)_minmax(360px,.9fr)]">
      {canQuery && <Card title="Ask synthetic EFM-FIR records">
        <div className="mb-3 flex items-center gap-2 text-xs text-ink-muted"><BrainCircuit size={15} aria-hidden /> Fixed synthetic fixture · confirmed incidents only</div>
        <form onSubmit={(event) => { event.preventDefault(); ask.mutate(question); }} className="space-y-3">
          <label className="sr-only" htmlFor="efm-question">Ask a question about synthetic confirmed incidents</label>
          <textarea id="efm-question" value={question} onChange={(event) => setQuestion(event.target.value)} maxLength={500} rows={3} className={inputClass} placeholder="Ask about categories, methods, period or financial loss..." />
          <div className="flex flex-wrap items-center justify-between gap-2"><span className="text-xs text-ink-muted">{question.length}/500</span><button className={buttonPrimary} disabled={ask.isPending || !question.trim()}><MessageSquareText size={16} />Ask</button></div>
        </form>
        <div className="mt-4 flex flex-wrap gap-2" aria-label="Suggested questions">{suggestions.map((item) => <button type="button" key={item} onClick={() => { setQuestion(item); ask.mutate(item); }} disabled={ask.isPending} className="rounded-full border border-line px-3 py-1.5 text-xs text-ink hover:bg-surface-alt disabled:opacity-50">{item}</button>)}</div>
        {ask.isError && <div className="mt-4"><ErrorState message={errorMessage(ask.error)} /></div>}
        {answer && <div className="mt-5 rounded-lg border border-line bg-surface-alt p-4">
          <div className="flex flex-wrap items-center justify-between gap-2"><span className="text-xs font-semibold text-brand">{answer.mode_label}</span><span className="text-xs text-ink-muted">Retrieved {timestamp(answer.retrieved_at)}</span></div>
          <p className="mt-3 text-sm leading-6 text-ink">{answer.answer}</p><p className="mt-3 text-xs text-ink-muted">Calculation: {answer.calculation.definition}</p>
          {Object.keys(answer.calculation.currencies).length > 0 && <div className="mt-2 flex flex-wrap gap-2">{Object.entries(answer.calculation.currencies).map(([currency, amount]) => <span key={currency} className="rounded border border-line bg-white px-2 py-1 text-xs">{currency} {amount}</span>)}</div>}
          <p className="mt-3 text-xs text-ink-muted">{answer.limitation}</p>
          {answer.citations.length > 0 ? <div className="mt-4 border-t border-line pt-3"><h3 className="text-xs font-semibold text-ink">Source references</h3><div className="mt-2 flex flex-wrap gap-2">{answer.citations.map((citation) => <span key={citation.reference} title={`${citation.source} · ${citation.record_type} · ${citation.date}`} className="rounded bg-white px-2 py-1 text-xs text-ink">{citation.reference} · {citation.date}</span>)}</div></div> : <p className="mt-3 text-xs text-ink-muted">Record-level citations are not shown for this oversight-only view.</p>}
        </div>}
      </Card>}

      {canImport && <Card title="Analyze a synthetic Clari5 report">
        <div className="mb-4 flex items-start gap-2 text-sm text-ink-muted"><FileSpreadsheet size={17} className="mt-0.5 shrink-0" aria-hidden /><p>Import the approved synthetic sample format (CSV or XLSX). The upload is processed in memory and is not saved.</p></div>
        <div className="flex flex-wrap gap-2"><button type="button" onClick={() => inputRef.current?.click()} disabled={importReport.isPending} className={buttonPrimary}><Upload size={16} />{importReport.isPending ? "Analyzing report…" : "Choose synthetic report"}</button><button type="button" onClick={() => void downloadSample("csv")} className={buttonSecondary}><ArrowDownToLine size={16} />Sample CSV</button><button type="button" onClick={() => void downloadSample("xlsx")} className={buttonSecondary}><ArrowDownToLine size={16} />Sample Excel</button>
          <input ref={inputRef} className="sr-only" type="file" accept=".csv,.xlsx,.xlsm" aria-label="Choose synthetic Clari5 report" onChange={(event) => { const file = event.target.files?.[0]; if (file) importReport.mutate(file); event.currentTarget.value = ""; }} />
        </div>
        <p className="mt-3 text-xs text-ink-muted">Only the explicit synthetic marker and sample columns are accepted. Monetary values are monitoring amounts, not confirmed loss.</p>
        {(fileError || importReport.isError) && <div className="mt-4"><ErrorState message={fileError || errorMessage(importReport.error)} /></div>}
        {report && <div className="mt-5 border-t border-line pt-4">
          <div className="flex flex-wrap items-start justify-between gap-2"><div><h3 className="text-sm font-semibold text-ink">{report.source}</h3><p className="mt-1 text-xs text-ink-muted">{report.report_id} · Imported {timestamp(report.imported_at)}</p></div><span className="rounded bg-surface-alt px-2 py-1 text-xs">{report.mode_label}</span></div>
          <p className="mt-3 text-sm text-ink">{report.summary}</p>
          <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">{[["Valid rows", report.counts.accepted_rows], ["Rejected rows", report.counts.rejected_rows], ["Monitoring alerts", report.counts.alerts], ["Source rows", report.counts.report_rows]].map(([label, value]) => <div key={label} className="rounded border border-line p-3"><p className="text-xs text-ink-muted">{label}</p><p className="mt-1 text-lg font-semibold text-ink">{value}</p></div>)}</div>
          {report.aggregates_by_currency.length > 0 && <div className="mt-4 overflow-x-auto"><table className="w-full text-left text-xs"><thead><tr className="border-b border-line text-ink-muted"><th className="py-2 pr-3">Currency</th><th className="py-2 pr-3">Alerts</th><th className="py-2">Amount under monitoring</th></tr></thead><tbody>{report.aggregates_by_currency.map((row) => <tr key={row.currency} className="border-b border-line/70"><td className="py-2 pr-3 font-medium">{row.currency}</td><td className="py-2 pr-3">{row.alert_count}</td><td className="py-2">{row.amount_under_monitoring}</td></tr>)}</tbody></table></div>}
          {report.rows.length > 0 && <div className="mt-4 overflow-x-auto"><h4 className="mb-2 text-xs font-semibold text-ink">Imported source rows</h4><table className="w-full min-w-[700px] text-left text-xs"><thead><tr className="border-b border-line text-ink-muted"><th className="py-2 pr-3">Alert reference</th><th className="py-2 pr-3">Report reference</th><th className="py-2 pr-3">Report date</th><th className="py-2 pr-3">Scenario</th><th className="py-2 pr-3">Alerts</th><th className="py-2 pr-3">Monitoring amount</th><th className="py-2">Status</th></tr></thead><tbody>{report.rows.map((row) => <tr key={`${row.row}-${row.reference}`} className="border-b border-line/70"><td className="py-2 pr-3 font-medium">{row.reference}</td><td className="py-2 pr-3">{row.report_reference}</td><td className="py-2 pr-3">{row.date}</td><td className="py-2 pr-3">{row.scenario}</td><td className="py-2 pr-3">{row.alert_count}</td><td className="py-2 pr-3">{row.currency} {row.amount_under_monitoring}</td><td className="py-2">{row.status}</td></tr>)}</tbody></table></div>}
          {report.rejected_rows.length > 0 && <div className="mt-3 rounded border border-warning/30 bg-warning/5 p-3"><p className="text-xs font-semibold">Rows needing correction</p>{report.rejected_rows.map((row) => <p key={row.row} className="mt-1 text-xs">Excel row {row.row}: {row.reasons.join(" ")}</p>)}</div>}
        </div>}
      </Card>}
    </div>

    {report && canQuery && <Card title="Cross-source comparison">
      <div className="mb-3 flex flex-wrap items-center gap-2 text-xs"><span className="rounded bg-brand/10 px-2 py-1 font-medium text-ink">{report.cross_source_comparison.efm_source.label}</span><ArrowRight size={14} className="text-ink-muted" aria-hidden /><span className="rounded bg-info/10 px-2 py-1 font-medium text-ink">{report.cross_source_comparison.clari5_source.label}</span><span className="ml-auto text-ink-muted">As of {timestamp(report.cross_source_comparison.retrieved_at)}</span></div>
      <p className="mb-4 text-sm text-ink">{report.cross_source_comparison.interpretation}</p>
      <div className="h-64 w-full" role="img" aria-label="Monthly counts of synthetic confirmed incidents and rows in the synthetic monitoring report"><ResponsiveContainer width="100%" height="100"><BarChart data={report.cross_source_comparison.periods} margin={{ top: 4, right: 12, left: 0, bottom: 4 }}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="month" tick={{ fontSize: 11 }} /><YAxis allowDecimals={false} tick={{ fontSize: 11 }} /><Tooltip /><Bar dataKey="confirmed_incidents" name="Confirmed incidents" fill="#00334E" radius={[3, 3, 0, 0]} /><Bar dataKey="monitoring_report_rows" name="Monitoring rows" fill="#FF6600" radius={[3, 3, 0, 0]} /></BarChart></ResponsiveContainer></div>
      <div className="mt-3 grid gap-3 text-xs text-ink-muted sm:grid-cols-2"><div><p className="font-semibold text-ink">EFM-FIR source references</p><p className="mt-1">Synthetic incident fixture: {report.cross_source_comparison.sources[0]?.references?.join(", ") || "none"}</p></div><div><p className="font-semibold text-ink">Monitoring report reference</p><p className="mt-1">{report.cross_source_comparison.sources[1]?.report_reference}</p></div></div>
      <p className="mt-3 rounded bg-surface-alt p-3 text-xs text-ink-muted">{report.cross_source_comparison.interpretation}</p><div className="mt-4 flex items-start gap-2 rounded border border-line px-3 py-2 text-xs text-ink-muted"><Activity size={15} className="mt-0.5 shrink-0" />{report.calculation.definition}</div>
    </Card>}

    <Card title="Management summary draft">{report ? <div><p className="text-sm leading-6 text-ink">{report.summary} The report contains {report.counts.accepted_rows} accepted and {report.counts.rejected_rows} rejected rows for human review. This draft describes a synthetic monitoring snapshot only; it does not characterize confirmed fraud.</p><p className="mt-3 text-xs text-ink-muted">Source: {report.report_id} · {report.mode_label} · {timestamp(report.imported_at)}</p></div> : <EmptyState title="Import the synthetic report to prepare a management summary" description="The draft will use validated aggregates and show its source and calculation limits." />}</Card>
    <div className="flex flex-wrap gap-2 text-sm">{canQuery && <Link className="inline-flex items-center gap-1 font-medium text-ink hover:underline" to="/intelligence">Open Historical Intelligence <ArrowRight size={15} /></Link>}{canImport && can("incident.view") && <Link className="inline-flex items-center gap-1 font-medium text-ink hover:underline" to="/reports">Open Reports & Analytics <ArrowRight size={15} /></Link>}</div>
    <div className="flex items-start gap-2 text-xs text-ink-muted"><CheckCircle2 size={14} className="mt-0.5 shrink-0" />No model is installed or invoked by this prototype. Responses are deterministic summaries generated from the synthetic fixture and validated report aggregates.</div>
  </div>;
}
