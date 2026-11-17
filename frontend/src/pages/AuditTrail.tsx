import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useSearchParams } from "react-router-dom";

import { EmptyState, ErrorState, inputClass, LoadingState, PageHeader, Pagination } from "../components/ui";
import { api, errorMessage } from "../lib/api";

interface Entry { id: string; occurred_at: string; actor: string | null; action: string; record_type: string; record_ref: string | null }
interface PageData { items: Entry[]; total: number; page: number; page_size: number }
const PAGE_SIZE = 50;

export default function AuditTrail() {
  const [searchParams] = useSearchParams();
  const initialSearch = searchParams.get("search") ?? "";
  const [draft, setDraft] = useState(initialSearch);
  const [search, setSearch] = useState(initialSearch);
  const [page, setPage] = useState(1);
  const query = useQuery({
    queryKey: ["audit", search, page],
    queryFn: async () => (await api.get<PageData>("/audit", { params: { ...(search ? { search } : {}), page, page_size: PAGE_SIZE } })).data,
    placeholderData: (previous) => previous,
  });
  return <div>
    <PageHeader title="Audit Trail" description="History of user and system actions. Sensitive field values are not shown." />
    <form onSubmit={(e) => { e.preventDefault(); setSearch(draft.trim()); setPage(1); }} className="mb-4 flex max-w-xl gap-2">
      <input className={inputClass} aria-label="Search audit history" maxLength={100} value={draft} onChange={(e) => setDraft(e.target.value)} placeholder="Search action, record type or reference" />
      <button type="submit" className="rounded-md bg-brand px-4 py-2 text-sm font-semibold text-ink-strong">Search</button>
    </form>
    {query.isLoading ? <LoadingState label="Loading audit history" /> : query.error ? <ErrorState message={errorMessage(query.error)} onRetry={() => void query.refetch()} /> : query.data?.items.length === 0 ? <EmptyState title="No audit events found" description="No events match the current search." /> : <section className="overflow-hidden rounded-lg border border-line bg-white">
      <div className="overflow-x-auto"><table className="w-full min-w-[720px] text-left text-sm"><thead className="bg-surface-alt text-xs uppercase text-ink-muted"><tr>{["Date and time", "User", "Action", "Record type", "Record reference"].map((h) => <th key={h} className="px-4 py-3 font-medium">{h}</th>)}</tr></thead><tbody>
        {query.data?.items.map((entry) => <tr key={entry.id} className="border-t border-line"><td className="whitespace-nowrap px-4 py-3">{new Date(entry.occurred_at).toLocaleString()}</td><td className="px-4 py-3">{entry.actor ?? "System"}</td><td className="px-4 py-3 font-medium">{entry.action}</td><td className="px-4 py-3">{entry.record_type}</td><td className="px-4 py-3">{entry.record_ref ?? "—"}</td></tr>)}
      </tbody></table></div>
      {query.data && <Pagination page={page} pageSize={PAGE_SIZE} total={query.data.total} onChange={setPage} />}
    </section>}
  </div>;
}
