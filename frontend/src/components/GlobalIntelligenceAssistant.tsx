import { useMutation, useQuery } from "@tanstack/react-query";
import { LoaderCircle, MessageSquareText, Send, X } from "lucide-react";
import { useState } from "react";

import { api, errorMessage } from "../lib/api";
import { useAuth } from "../lib/auth";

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

export default function GlobalIntelligenceAssistant() {
  const { can } = useAuth();
  const permitted = can("incident.view") || can("incident.oversight.view");
  const [open, setOpen] = useState(false);
  const [question, setQuestion] = useState("");
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [turns, setTurns] = useState<Array<{ question: string; answer: AssistantAnswer }>>([]);
  const status = useQuery({
    queryKey: ["global-intelligence-assistant-status"],
    enabled: permitted,
    retry: false,
    queryFn: async () => (await api.get<{ runtime?: { enabled?: boolean }; effective_state?: string }>("/intelligence-demo/ai-status")).data,
  });
  const ask = useMutation({
    mutationFn: async (text: string) => (await api.post<AssistantAnswer>("/intelligence-demo/query", { question: text, conversation_id: conversationId }, { timeout: 185000 })).data,
    onSuccess: (answer, asked) => { setConversationId(answer.conversation_id); setTurns((current) => [...current, { question: asked, answer }]); setQuestion(""); },
  });
  const clear = async () => {
    if (conversationId) {
      try { await api.delete(`/intelligence-demo/conversations/${conversationId}`); }
      catch { return; }
    }
    setConversationId(null); setTurns([]); ask.reset();
  };
  if (!permitted || !status.data?.runtime?.enabled) return null;

  return <>
    <button type="button" aria-label="Open EFM Intelligence assistant" title="EFM Intelligence assistant" onClick={() => setOpen(true)} className="fixed bottom-5 right-5 z-30 inline-flex h-12 items-center gap-2 rounded-full bg-ink-strong px-4 text-sm font-semibold text-white shadow-lg hover:bg-brand focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-accent">
      <MessageSquareText size={18} aria-hidden /><span>Ask Intelligence</span>
    </button>
    {open && <section role="dialog" aria-modal="false" aria-labelledby="global-intelligence-title" className="fixed inset-x-3 bottom-3 z-40 flex h-[min(78dvh,680px)] flex-col overflow-hidden rounded-xl border border-line bg-white shadow-2xl sm:inset-x-auto sm:bottom-20 sm:right-5 sm:w-[min(440px,calc(100vw-2rem))]">
      <header className="flex items-center justify-between gap-3 bg-ink-strong px-4 py-3 text-white">
        <div><h2 id="global-intelligence-title" className="text-sm font-semibold">EFM Intelligence</h2><p className="text-xs text-white/70">Synthetic demonstration · authorized sources only</p></div>
        <button type="button" aria-label="Close assistant" onClick={() => setOpen(false)} className="rounded p-2 hover:bg-white/10"><X size={17} aria-hidden /></button>
      </header>
      <div className="min-h-0 flex-1 space-y-4 overflow-y-auto p-4" aria-live="polite">
        {!turns.length && <div className="rounded-lg border border-line bg-surface-alt p-3 text-sm text-ink-muted">Ask a question about confirmed synthetic incidents. Calculations and evidence come from the backend; the local model is optional.</div>}
        {turns.map((turn, index) => <article key={`${turn.answer.conversation_id}-${index}`} className="space-y-2">
          <p className="rounded-lg bg-surface-alt px-3 py-2 text-sm text-ink-strong">{turn.question}</p>
          <div className="rounded-lg border border-line px-3 py-3 text-sm text-ink"><p className="whitespace-pre-wrap">{turn.answer.answer}</p>
            <details className="mt-3 border-t border-line pt-2 text-xs text-ink-muted"><summary className="cursor-pointer font-medium text-ink">Evidence and method</summary><p className="mt-2">Source: {turn.answer.source}</p><p className="mt-1">References: {turn.answer.citations.join(", ") || "No record-level references returned"}</p><p className="mt-1">{turn.answer.calculation}</p><p className="mt-1">{turn.answer.interpretation}</p><p className="mt-1">Response: {turn.answer.execution_method.replace(/_/g, " ")}</p></details>
          </div>
        </article>)}
        {ask.isPending && <p className="flex items-center gap-2 text-sm text-ink-muted"><LoaderCircle size={16} className="animate-spin" aria-hidden />Analyzing the authorized synthetic source…</p>}
        {ask.error && <p role="alert" className="rounded-md border border-danger/30 bg-danger/5 p-3 text-sm text-danger">{errorMessage(ask.error)} Your question is still in the input and can be retried.</p>}
      </div>
      <form className="border-t border-line p-3" onSubmit={(event) => { event.preventDefault(); const value = question.trim(); if (value && !ask.isPending) ask.mutate(value); }}>
        <label htmlFor="global-intelligence-question" className="sr-only">Ask a question</label>
        <textarea id="global-intelligence-question" rows={3} maxLength={500} value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="Ask about confirmed incidents…" className="w-full resize-y rounded-md border border-line px-3 py-2 text-sm focus:border-brand focus:outline-none" />
        <div className="mt-2 flex items-center justify-between gap-2"><button type="button" disabled={ask.isPending || !turns.length} onClick={() => void clear()} className="text-xs font-medium text-ink-muted underline disabled:opacity-50">New conversation</button><button type="submit" disabled={ask.isPending || !question.trim()} className="inline-flex min-h-9 items-center gap-2 rounded-md bg-brand px-3 text-sm font-semibold text-white disabled:opacity-50"><Send size={15} aria-hidden />Ask</button></div>
      </form>
    </section>}
  </>;
}
