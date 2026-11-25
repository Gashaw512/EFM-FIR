import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";

import { Card, EmptyState, ErrorState, inputClass, LoadingState, PageHeader, Pagination, buttonPrimary } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { moneyText } from "../lib/incidents";
import { useAuth } from "../lib/auth";

interface LinkItem { incident_id: string; incident_ref: string; currency: string | null; reported_exposure: string | null; actual_loss: string | null; recovered_amount: string | null; net_loss: string | null }
interface Victim { id: string; victim_ref: string; full_name: string | null; customer_reference: string | null; account_reference: string | null; telephone_number: string | null; email: string | null; address: string | null; contact_reference: string | null; notes: string | null; branch: string | null; branch_id: string | null; customer_segment: string | null; claim_status: string | null; notification_status: string | null; links: LinkItem[] }
interface VictimPage { items: Victim[]; total: number; page: number; page_size: number }
interface Ref { id: string; name: string }
interface IncidentRef { id: string; incident_ref: string }
interface VictimForm { full_name: string; customer_reference: string; account_reference: string; telephone_number: string; email: string; address: string; branch_id: string; customer_segment: string; contact_reference: string; notes: string }
const EMPTY: VictimForm = { full_name: "", customer_reference: "", account_reference: "", telephone_number: "", email: "", address: "", branch_id: "", customer_segment: "", contact_reference: "", notes: "" };
const PAGE_SIZE = 20;
const linkedMoneyText = (value: string | null) => value === null ? "Not recorded" : moneyText(value);

export default function VictimRegistry() {
  const { victimId } = useParams();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const incidentFromQuery = searchParams.get("incidentId") ?? "";
  const { can } = useAuth();
  const sensitive = can("victim.sensitive.view");
  const qc = useQueryClient();
  const [draft, setDraft] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [form, setForm] = useState<VictimForm>(EMPTY);
  const [showCreate, setShowCreate] = useState(false);
  const [editing, setEditing] = useState(false);
  const [selectedIncident, setSelectedIncident] = useState("");
  const [claimStatus, setClaimStatus] = useState("");
  const [notificationStatus, setNotificationStatus] = useState("");
  const [reviewReason, setReviewReason] = useState("");
  const [editReason, setEditReason] = useState("");
  const [error, setError] = useState("");
  useEffect(() => {
    if (incidentFromQuery && can("victim.create")) {
      setSelectedIncident(incidentFromQuery);
      setShowCreate(true);
    }
  }, [incidentFromQuery, can]);
  const list = useQuery({ queryKey: ["victims", search, page, sensitive, can("victim.view"), can("victim.search")],
    enabled: !victimId && (can("victim.view") || (!!search && can("victim.search"))),
    queryFn: async () => search && can("victim.search")
      ? (await api.post<VictimPage>("/victims/search", { value: search }, { params: { page, page_size: PAGE_SIZE } })).data
      : (await api.get<VictimPage>("/victims", { params: { ...(search ? { search } : {}), page, page_size: PAGE_SIZE } })).data });
  const detail = useQuery({ queryKey: ["victim", victimId], enabled: !!victimId,
    queryFn: async () => (await api.get<Victim>(`/victims/${victimId}`)).data });
  const branches = useQuery({ queryKey: ["ref-branches"], enabled: showCreate || !!victimId,
    queryFn: async () => (await api.get<Ref[]>("/reference/branches")).data });
  const incidents = useQuery({ queryKey: ["incident-options"], enabled: !!victimId || showCreate,
    queryFn: async () => (await api.get<{ items: IncidentRef[] }>("/incidents", { params: { page: 1, page_size: 100, sort_by: "created_at" } })).data.items });
  const create = useMutation({ mutationFn: async () => {
      const body = { ...form, incident_id: selectedIncident || null, branch_id: form.branch_id || null, customer_reference: form.customer_reference || null,
        account_reference: form.account_reference || null, telephone_number: form.telephone_number || null,
        email: form.email || null, address: form.address || null, customer_segment: form.customer_segment || null,
        contact_reference: form.contact_reference || null, notes: form.notes || null };
      return (await api.post<Victim>("/victims", body)).data;
    }, onSuccess: (data) => { setError(""); setShowCreate(false); setForm(EMPTY); void qc.invalidateQueries({ queryKey: ["victims"] }); void qc.invalidateQueries({ queryKey: ["incident", selectedIncident] }); navigate(incidentFromQuery ? `/incidents/${incidentFromQuery}` : `/victims/${data.id}`); setSelectedIncident(""); },
    onError: (e) => setError(errorMessage(e)) });
  const update = useMutation({ mutationFn: async () => api.patch(`/victims/${victimId}`, { ...form,
      branch_id: form.branch_id || null, customer_reference: form.customer_reference || null,
      account_reference: form.account_reference || null, telephone_number: form.telephone_number || null,
      email: form.email || null, address: form.address || null, customer_segment: form.customer_segment || null,
      contact_reference: form.contact_reference || null, notes: form.notes || null,
      reason: editReason }),
    onSuccess: () => { setError(""); setEditing(false); setEditReason(""); void qc.invalidateQueries({ queryKey: ["victim", victimId] }); }, onError: (e) => setError(errorMessage(e)) });
  const link = useMutation({ mutationFn: async () => api.post(`/victims/${victimId}/incidents/${selectedIncident}`),
    onSuccess: () => { setError(""); setSelectedIncident(""); void qc.invalidateQueries({ queryKey: ["victim", victimId] }); }, onError: (e) => setError(errorMessage(e)) });
  const review = useMutation({ mutationFn: async () => api.patch(`/victims/${victimId}/review`, { claim_status: claimStatus || undefined,
      notification_status: notificationStatus || undefined, reason: reviewReason }),
    onSuccess: () => { setError(""); setReviewReason(""); void qc.invalidateQueries({ queryKey: ["victim", victimId] }); }, onError: (e) => setError(errorMessage(e)) });
  const applySearch = (e: FormEvent) => { e.preventDefault(); setSearch(draft.trim()); setPage(1); };
  const updateForm = (key: keyof VictimForm) => (e: { target: { value: string } }) => setForm((f) => ({ ...f, [key]: e.target.value }));

  const profileForm = (editing: boolean) => <form onSubmit={(e) => { e.preventDefault(); if (editing) update.mutate(); else create.mutate(); }} className="grid gap-3 sm:grid-cols-2">
    <label className="text-sm">Customer name<input required className={inputClass} value={form.full_name} onChange={updateForm("full_name")} /></label>
    <label className="text-sm">Customer reference<input className={inputClass} value={form.customer_reference} onChange={updateForm("customer_reference")} /></label>
    <label className="text-sm">Account reference<input className={inputClass} value={form.account_reference} onChange={updateForm("account_reference")} /></label>
    <label className="text-sm">Telephone<input className={inputClass} value={form.telephone_number} onChange={updateForm("telephone_number")} /></label>
    <label className="text-sm">Email<input type="email" className={inputClass} value={form.email} onChange={updateForm("email")} /></label>
    <label className="text-sm">Branch<select className={inputClass} value={form.branch_id} onChange={updateForm("branch_id")}><option value="">Not specified</option>{branches.data?.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}</select></label>
    <details className="sm:col-span-2"><summary className="cursor-pointer text-sm font-medium text-ink-strong">Additional victim information</summary><div className="mt-3 grid gap-3 sm:grid-cols-2"><label className="text-sm">Customer segment<input className={inputClass} value={form.customer_segment} onChange={updateForm("customer_segment")} /></label><label className="text-sm">Contact reference<input className={inputClass} value={form.contact_reference} onChange={updateForm("contact_reference")} /></label><label className="text-sm">Address<textarea rows={2} className={inputClass} value={form.address} onChange={updateForm("address")} /></label><label className="text-sm">Notes<textarea rows={2} className={inputClass} value={form.notes} onChange={updateForm("notes")} /></label></div></details>
    {!editing && <label className="text-sm sm:col-span-2">Initial incident association (optional)<select className={inputClass} value={selectedIncident} onChange={(e) => setSelectedIncident(e.target.value)}><option value="">No incident selected</option>{incidents.data?.map((i) => <option key={i.id} value={i.id}>{i.incident_ref}</option>)}</select></label>}
    {editing && <label className="text-sm sm:col-span-2">Reason for correction<input required minLength={5} className={inputClass} value={editReason} onChange={(e) => setEditReason(e.target.value)} /></label>}
    <button className={`${buttonPrimary} sm:col-span-2`} disabled={create.isPending || update.isPending}>{editing ? "Save victim profile" : "Register victim"}</button>
  </form>;

  if (victimId) {
    if (detail.isLoading || !detail.data) return detail.error ? <ErrorState message={errorMessage(detail.error)} /> : <LoadingState label="Loading victim profile" />;
    const victim = detail.data;
    return <div className="space-y-5"><PageHeader title={victim.victim_ref} description="Affected customer or person profile and its associated incident history. Personal details depend on your access." actions={<div className="flex flex-wrap gap-2"><Link to="/intelligence?kind=victim" className="rounded border px-3 py-2 text-sm">Search historical records</Link><Link to="/victims" className="rounded border px-3 py-2 text-sm">Back to Victim Registry</Link></div>} />
      {error && <ErrorState message={error} />}
      <Card title="Victim profile">{sensitive && editing ? <>{profileForm(true)}<button type="button" onClick={() => setEditing(false)} className="mt-2 rounded border px-3 py-2 text-sm">Cancel</button></> : <div className="grid gap-3 sm:grid-cols-2"><div><span className="text-xs text-ink-muted">Customer name</span><p>{victim.full_name}</p></div><div><span className="text-xs text-ink-muted">Customer reference</span><p>{victim.customer_reference}</p></div><div><span className="text-xs text-ink-muted">Account reference</span><p>{victim.account_reference}</p></div><div><span className="text-xs text-ink-muted">Telephone</span><p>{victim.telephone_number}</p></div><div><span className="text-xs text-ink-muted">Branch</span><p>{victim.branch ?? "—"}</p></div><div><span className="text-xs text-ink-muted">Customer segment</span><p>{victim.customer_segment ?? "—"}</p></div>{sensitive && <><div><span className="text-xs text-ink-muted">Email</span><p>{victim.email ?? "—"}</p></div><div><span className="text-xs text-ink-muted">Address</span><p>{victim.address ?? "—"}</p></div><div><span className="text-xs text-ink-muted">Contact reference</span><p>{victim.contact_reference ?? "—"}</p></div><div className="sm:col-span-2"><span className="text-xs text-ink-muted">Notes</span><p>{victim.notes ?? "—"}</p></div></>}{!sensitive && <p className="text-xs text-ink-muted sm:col-span-2">Some personal details are hidden based on your access.</p>}{can("victim.edit") && sensitive && <button type="button" className="w-fit rounded border px-3 py-2 text-sm" onClick={() => { setForm({ full_name: victim.full_name ?? "", customer_reference: victim.customer_reference ?? "", account_reference: victim.account_reference ?? "", telephone_number: victim.telephone_number ?? "", email: victim.email ?? "", address: victim.address ?? "", branch_id: victim.branch_id ?? "", customer_segment: victim.customer_segment ?? "", contact_reference: victim.contact_reference ?? "", notes: victim.notes ?? "" }); setEditReason(""); setEditing(true); }}>Edit victim profile</button>}</div>}</Card>
      <Card title="Associated incidents"><div className="mb-3 text-xs text-ink-muted">Financial figures below are read from the linked incident, grouped by its original currency; they are not stored as duplicate victim totals.</div>{(can("victim.create") || can("victim.edit")) && <form onSubmit={(e) => { e.preventDefault(); link.mutate(); }} className="mb-4 flex gap-2"><select required className={inputClass} value={selectedIncident} onChange={(e) => setSelectedIncident(e.target.value)}><option value="">Select incident to associate</option>{incidents.data?.map((i) => <option key={i.id} value={i.id}>{i.incident_ref}</option>)}</select><button className={buttonPrimary} disabled={link.isPending}>Associate</button></form>}{victim.links.length === 0 ? <EmptyState title="No associated incidents" description="Link this victim to an incident to display its history." /> : <div className="overflow-x-auto"><table className="w-full min-w-[680px] text-left text-sm"><thead className="bg-surface-alt text-xs uppercase text-ink-muted"><tr>{["Incident", "Currency", "Financial loss", "Recovered", "Net loss"].map((x, index) => <th key={x} className={`px-3 py-2 ${index > 1 ? "text-right" : ""}`}>{x}</th>)}</tr></thead><tbody>{victim.links.map((l) => <tr className="border-t border-line" key={l.incident_id}><td className="px-3 py-2"><Link className="text-ink-strong" to={`/incidents/${l.incident_id}`}>{l.incident_ref}</Link></td><td className="px-3 py-2">{l.currency ?? "Unspecified"}</td><td className="px-3 py-2 text-right tabular-nums">{linkedMoneyText(l.actual_loss)}</td><td className="px-3 py-2 text-right tabular-nums">{linkedMoneyText(l.recovered_amount)}</td><td className="px-3 py-2 text-right tabular-nums">{linkedMoneyText(l.net_loss)}</td></tr>)}</tbody></table></div>}</Card>
      {can("victim.review") && <Card title="Claim and notification review"><form onSubmit={(e) => { e.preventDefault(); review.mutate(); }} className="grid gap-3 sm:grid-cols-3"><label className="text-sm">Claim status<input className={inputClass} value={claimStatus} onChange={(e) => setClaimStatus(e.target.value)} placeholder={victim.claim_status ?? "Enter approved status"} /></label><label className="text-sm">Notification status<input className={inputClass} value={notificationStatus} onChange={(e) => setNotificationStatus(e.target.value)} placeholder={victim.notification_status ?? "Enter approved status"} /></label><label className="text-sm">Reason<input required minLength={5} className={inputClass} value={reviewReason} onChange={(e) => setReviewReason(e.target.value)} /></label><button className={buttonPrimary}>Save review</button></form></Card>}
    </div>;
  }

  return <div className="space-y-5"><PageHeader title="Victim Registry" description="Find and maintain records of customers or people affected by fraud, then review their associated incidents. Personal details depend on your access." actions={<div className="flex flex-wrap gap-2"><Link to="/intelligence?kind=victim" className="rounded border px-3 py-2 text-sm font-medium">Search historical records</Link>{can("victim.create") && <button className={buttonPrimary} onClick={() => setShowCreate((x) => !x)}>Register victim</button>}</div>} />
    {error && <ErrorState message={error} />}
    {showCreate && <Card title="Register victim profile"><p className="mb-3 text-sm text-ink-muted">Search for an existing profile before creating a new one. Personal details are protected according to your access.</p>{profileForm(false)}</Card>}
    <Card title="Find existing victim"><form onSubmit={applySearch} className="flex gap-2"><input disabled={!can("victim.search")} className={`${inputClass} max-w-lg`} value={draft} onChange={(e) => setDraft(e.target.value)} placeholder={can("victim.search") ? "Exact customer, account, telephone or email reference" : "Search unavailable for this account"} /><button disabled={!can("victim.search")} className={buttonPrimary}>Search</button><button type="button" className="rounded border px-3" onClick={() => { setDraft(""); setSearch(""); setPage(1); }}>Clear</button></form></Card>
    {!can("victim.view") && !search ? <EmptyState title="Search for a victim" description="Enter a customer, account, telephone, or email reference to find a record." /> : list.isLoading ? <LoadingState label="Loading victim records" /> : list.error ? <ErrorState message={errorMessage(list.error)} onRetry={() => void list.refetch()} /> : list.data?.items.length === 0 ? <EmptyState title="No victims found" description="No records match this search." /> : <Card title="Victim records"><div className="overflow-x-auto"><table className="w-full min-w-[720px] text-left text-sm"><thead className="bg-surface-alt text-xs uppercase text-ink-muted"><tr>{["Victim ID", "Customer name", "Customer reference", "Branch", "Incidents", "Claim status", "Notification status"].map((x) => <th key={x} className="px-3 py-3">{x}</th>)}</tr></thead><tbody>{list.data?.items.map((v) => <tr key={v.id} className="border-t border-line"><td className="px-3 py-3"><Link className="text-ink-strong" to={`/victims/${v.id}`}>{v.victim_ref}</Link></td><td className="px-3 py-3">{v.full_name ?? "Restricted"}</td><td className="px-3 py-3">{v.customer_reference ?? "—"}</td><td className="px-3 py-3">{v.branch ?? "—"}</td><td className="px-3 py-3">{v.links.length}</td><td className="px-3 py-3">{v.claim_status ?? "—"}</td><td className="px-3 py-3">{v.notification_status ?? "—"}</td></tr>)}</tbody></table></div>{list.data && <Pagination page={page} pageSize={PAGE_SIZE} total={list.data.total} onChange={setPage} />}</Card>}
  </div>;
}
