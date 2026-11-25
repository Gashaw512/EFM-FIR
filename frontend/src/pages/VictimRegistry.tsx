import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";

import { Card, EmptyState, ErrorState, inputClass, LoadingState, PageHeader, Pagination, buttonPrimary } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { moneyText } from "../lib/incidents";
import { useAuth } from "../lib/auth";

interface LinkItem { incident_id: string; incident_ref: string; currency: string | null; reported_exposure: string | null; actual_loss: string | null; recovered_amount: string | null; net_loss: string | null }
interface VictimIndicator { indicator_id: string; indicator_type: string; value: string }
interface IndicatorLookup { found: boolean; indicator_id: string | null; indicator_type: string; value: string | null; incident_count: number; incident_refs: string[] }
interface Victim { id: string; victim_ref: string; full_name: string | null; customer_reference: string | null; account_reference: string | null; telephone_number: string | null; email: string | null; address: string | null; contact_reference: string | null; notes: string | null; branch: string | null; branch_id: string | null; customer_segment: string | null; claim_status: string | null; notification_status: string | null; links: LinkItem[]; associated_indicators: VictimIndicator[] }
interface VictimPage { items: Victim[]; total: number; page: number; page_size: number }
interface Ref { id: string; name: string }
interface IncidentRef { id: string; incident_ref: string }
type VictimSection = "information" | "incidents" | "identifiers" | "claims" | "history";
interface VictimForm { full_name: string; customer_reference: string; account_reference: string; telephone_number: string; email: string; address: string; branch_id: string; customer_segment: string; contact_reference: string; notes: string }
const EMPTY: VictimForm = { full_name: "", customer_reference: "", account_reference: "", telephone_number: "", email: "", address: "", branch_id: "", customer_segment: "", contact_reference: "", notes: "" };
const PAGE_SIZE = 20;
const INDICATOR_TYPES = ["Bank Account", "Beneficiary Account", "Telephone Number", "Email Address", "Device Identifier", "IP Address", "Digital Wallet", "Card Reference", "Transaction Reference", "Merchant Identifier", "Other"] as const;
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
  const [section, setSection] = useState<VictimSection>("information");
  const [showIncidentLink, setShowIncidentLink] = useState(false);
  const [showIdentifierLink, setShowIdentifierLink] = useState(false);
  const [showClaimReview, setShowClaimReview] = useState(false);
  const [selectedIncident, setSelectedIncident] = useState("");
  const [claimStatus, setClaimStatus] = useState("");
  const [notificationStatus, setNotificationStatus] = useState("");
  const [reviewReason, setReviewReason] = useState("");
  const [editReason, setEditReason] = useState("");
  const [indicatorType, setIndicatorType] = useState<(typeof INDICATOR_TYPES)[number]>(INDICATOR_TYPES[0]);
  const [indicatorValue, setIndicatorValue] = useState("");
  const [indicatorNotice, setIndicatorNotice] = useState("");
  const [notice, setNotice] = useState("");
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
  const detail = useQuery({ queryKey: ["victim", victimId, can("indicator.search"), can("indicator.reveal")], enabled: !!victimId,
    queryFn: async () => (await api.get<Victim>(`/victims/${victimId}`)).data });
  const audit = useQuery({ queryKey: ["victim-audit", victimId, detail.data?.victim_ref], enabled: !!victimId && !!detail.data?.victim_ref && can("audit.view"),
    queryFn: async () => (await api.get<{ items: { id: string; occurred_at: string; actor: string | null; action: string; record_type: string; record_ref: string | null }[] }>("/audit", { params: { record_ref: detail.data?.victim_ref, page: 1, page_size: 50 } })).data });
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
    onSuccess: () => { setError(""); setNotice("Victim profile updated."); setEditing(false); setEditReason(""); void qc.invalidateQueries({ queryKey: ["victim", victimId] }); void qc.invalidateQueries({ queryKey: ["victim-audit", victimId] }); }, onError: (e) => setError(errorMessage(e)) });
  const link = useMutation({ mutationFn: async () => api.post(`/victims/${victimId}/incidents/${selectedIncident}`),
    onSuccess: () => { setError(""); setNotice("Incident associated with this victim."); setSelectedIncident(""); setShowIncidentLink(false); void qc.invalidateQueries({ queryKey: ["victim", victimId] }); void qc.invalidateQueries({ queryKey: ["victim-audit", victimId] }); }, onError: (e) => setError(errorMessage(e)) });
  const review = useMutation({ mutationFn: async () => api.patch(`/victims/${victimId}/review`, { claim_status: claimStatus || undefined,
      notification_status: notificationStatus || undefined, reason: reviewReason }),
    onSuccess: () => { setError(""); setNotice("Claim and notification information updated."); setReviewReason(""); setShowClaimReview(false); void qc.invalidateQueries({ queryKey: ["victim", victimId] }); void qc.invalidateQueries({ queryKey: ["victim-audit", victimId] }); }, onError: (e) => setError(errorMessage(e)) });
  const indicatorLookup = useMutation({
    mutationFn: async () => (await api.post<IndicatorLookup>("/indicators/search", { indicator_type: indicatorType, value: indicatorValue.trim() })).data,
    onMutate: () => { setError(""); setIndicatorNotice(""); },
    onError: (e) => setError(errorMessage(e)),
  });
  const linkIndicator = useMutation({
    mutationFn: async () => {
      if (!victimId || !indicatorValue.trim()) throw new Error("Enter the exact identifier value to check.");
      return api.post("/indicators", { indicator_type: indicatorType, value: indicatorValue.trim(), victim_ids: [victimId] });
    },
    onSuccess: async () => {
      setError(""); setIndicatorNotice("The reusable identifier is now associated with this victim profile.");
      setShowIdentifierLink(false);
      await Promise.all([qc.invalidateQueries({ queryKey: ["victim", victimId] }), qc.invalidateQueries({ queryKey: ["incident"] }), qc.invalidateQueries({ queryKey: ["victim-audit", victimId] })]);
      indicatorLookup.reset(); setIndicatorValue("");
    },
    onError: (e) => setError(errorMessage(e)),
  });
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
    <div className="flex gap-2 sm:col-span-2"><button className={buttonPrimary} disabled={create.isPending || update.isPending}>{editing ? (update.isPending ? "Saving victim…" : "Save victim profile") : (create.isPending ? "Registering victim…" : "Register victim")}</button>{editing && <button type="button" className="rounded border px-3 py-2 text-sm" onClick={() => { setEditing(false); setForm(EMPTY); }}>Cancel</button>}</div>
  </form>;

  if (victimId) {
    if (detail.isLoading || !detail.data) return detail.error ? <ErrorState message={errorMessage(detail.error)} /> : <LoadingState label="Loading victim profile" />;
    const victim = detail.data;
    const beginEdit = () => { setForm({ full_name: victim.full_name ?? "", customer_reference: victim.customer_reference ?? "", account_reference: victim.account_reference ?? "", telephone_number: victim.telephone_number ?? "", email: victim.email ?? "", address: victim.address ?? "", branch_id: victim.branch_id ?? "", customer_segment: victim.customer_segment ?? "", contact_reference: victim.contact_reference ?? "", notes: victim.notes ?? "" }); setEditReason(""); setEditing(true); setSection("information"); };
    return <div className="space-y-5"><PageHeader title={sensitive && victim.full_name && victim.full_name !== "[restricted]" ? victim.full_name : victim.victim_ref} description={`${victim.victim_ref} · Affected customer or person · ${victim.links.length} associated incident(s)`} actions={<div className="flex flex-wrap gap-2">{can("victim.edit") && sensitive && !editing && section === "information" && <button type="button" className={buttonPrimary} onClick={beginEdit}>Edit profile</button>}<Link to="/intelligence?kind=victim" className="rounded border px-3 py-2 text-sm">Historical search</Link><Link to="/victims" className="rounded border px-3 py-2 text-sm">Back to registry</Link></div>} />
      {error && <ErrorState message={error} />}
      {notice && <p role="status" className="rounded-md border border-success/30 bg-success/5 p-3 text-sm text-success">{notice}</p>}
      <nav aria-label="Victim profile sections" className="sticky top-0 z-10 flex gap-1 overflow-x-auto rounded-lg border border-line bg-white p-2 text-sm">
        {([["information", "Victim information"], ["incidents", "Associated incidents"], ["identifiers", "Identifiers"], ["claims", "Claims & notifications"], ["history", "History"]] as [VictimSection, string][]).map(([id, label]) => id === "identifiers" && !can("indicator.search") ? null : <button key={id} type="button" aria-pressed={section === id} aria-controls={`victim-panel-${id}`} onClick={() => setSection(id)} className={`shrink-0 rounded-md px-3 py-2 font-medium ${section === id ? "bg-brand text-ink-strong" : "text-ink-muted hover:bg-surface-alt"}`}>{label}</button>)}
      </nav>
      <div id="victim-panel-information" role="tabpanel" hidden={section !== "information"}>
      <Card title={editing ? "Edit victim profile" : "Victim information"}>{sensitive && editing ? profileForm(true) : <div className="grid gap-3 sm:grid-cols-2"><div><span className="text-xs text-ink-muted">Customer name</span><p>{victim.full_name}</p></div><div><span className="text-xs text-ink-muted">Customer reference</span><p>{victim.customer_reference}</p></div><div><span className="text-xs text-ink-muted">Account reference</span><p>{victim.account_reference}</p></div><div><span className="text-xs text-ink-muted">Telephone</span><p>{victim.telephone_number}</p></div><div><span className="text-xs text-ink-muted">Branch</span><p>{victim.branch ?? "—"}</p></div><div><span className="text-xs text-ink-muted">Customer segment</span><p>{victim.customer_segment ?? "—"}</p></div>{sensitive && <><div><span className="text-xs text-ink-muted">Email</span><p>{victim.email ?? "—"}</p></div><div><span className="text-xs text-ink-muted">Address</span><p>{victim.address ?? "—"}</p></div><div><span className="text-xs text-ink-muted">Contact reference</span><p>{victim.contact_reference ?? "—"}</p></div><div className="sm:col-span-2"><span className="text-xs text-ink-muted">Notes</span><p>{victim.notes ?? "—"}</p></div></>}{!sensitive && <p className="text-xs text-ink-muted sm:col-span-2">Some personal details are hidden based on your access.</p>}</div>}</Card>
      </div>
      <div id="victim-panel-incidents" role="tabpanel" hidden={section !== "incidents"}>
      <Card title="Associated incidents"><div className="mb-3 flex flex-wrap items-center justify-between gap-2"><p className="text-xs text-ink-muted">Victim-specific financial exposure is read from each incident and remains grouped by its original currency.</p>{(can("victim.create") || can("victim.edit")) && <button type="button" className="rounded border px-3 py-2 text-sm" aria-expanded={showIncidentLink} onClick={() => setShowIncidentLink((value) => !value)}>{showIncidentLink ? "Close form" : "Add incident"}</button>}</div>{(can("victim.create") || can("victim.edit")) && showIncidentLink && <form onSubmit={(e) => { e.preventDefault(); link.mutate(); }} className="mb-4 flex flex-wrap gap-2 rounded-md border border-line bg-surface-alt p-3"><select required className={`${inputClass} min-w-0 flex-1`} value={selectedIncident} onChange={(e) => setSelectedIncident(e.target.value)}><option value="">Select incident to associate</option>{incidents.data?.filter((item) => !victim.links.some((linkItem) => linkItem.incident_id === item.id)).map((i) => <option key={i.id} value={i.id}>{i.incident_ref}</option>)}</select><button className={buttonPrimary} disabled={link.isPending}>{link.isPending ? "Associating…" : "Associate"}</button></form>}{victim.links.length === 0 ? <EmptyState title="No associated incidents" description="Use Add incident to connect this victim to a relevant incident." /> : <div className="overflow-x-auto"><table className="w-full min-w-[680px] text-left text-sm"><thead className="bg-surface-alt text-xs uppercase text-ink-muted"><tr>{["Incident", "Currency", "Financial loss", "Recovered", "Net loss"].map((x, index) => <th key={x} className={`px-3 py-2 ${index > 1 ? "text-right" : ""}`}>{x}</th>)}</tr></thead><tbody>{victim.links.map((l) => <tr className="border-t border-line" key={l.incident_id}><td className="px-3 py-2"><Link className="text-ink-strong underline" to={`/incidents/${l.incident_id}`}>{l.incident_ref}</Link></td><td className="px-3 py-2">{l.currency ?? "Unspecified"}</td><td className="px-3 py-2 text-right tabular-nums">{linkedMoneyText(l.actual_loss)}</td><td className="px-3 py-2 text-right tabular-nums">{linkedMoneyText(l.recovered_amount)}</td><td className="px-3 py-2 text-right tabular-nums">{linkedMoneyText(l.net_loss)}</td></tr>)}</tbody></table></div>}</Card>
      </div>
      <div id="victim-panel-identifiers" role="tabpanel" hidden={section !== "identifiers"}>
      {can("indicator.search") && <Card title="Identifiers">
        <p className="mb-3 text-sm text-ink-muted">These are reusable historical references connected to this victim record. An association does not prove ownership or wrongdoing; values are shown only when your role permits.</p>
        {victim.associated_indicators.length ? <ul className="mb-4 divide-y divide-line">{victim.associated_indicators.map((indicator) => <li key={indicator.indicator_id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm"><span><span className="font-medium text-ink-strong">{indicator.indicator_type}</span><span className="ml-2 text-ink-muted">{indicator.value}</span></span><Link className="text-brand underline" to={`/indicators/${indicator.indicator_id}`}>Review indicator history</Link></li>)}</ul> : <EmptyState title="No reusable indicators linked" description="No reusable historical indicator is associated with this victim profile." />}
        {indicatorNotice && <p role="status" className="mb-3 text-sm text-success">{indicatorNotice}</p>}
        {can("indicator.create") && (can("victim.create") || can("victim.edit")) && <>
          <div className="border-t border-line pt-4"><button type="button" className="rounded border px-3 py-2 text-sm" aria-expanded={showIdentifierLink} onClick={() => setShowIdentifierLink((value) => !value)}>{showIdentifierLink ? "Close identifier form" : "Link identifier"}</button>
          {showIdentifierLink && <><p className="mt-2 text-xs text-ink-muted">Search by exact value. A new reusable indicator is created only after you choose to associate it.</p>
          <form onSubmit={(event) => { event.preventDefault(); indicatorLookup.mutate(); }} className="mt-3 grid gap-2 sm:grid-cols-[220px_1fr_auto]">
            <select aria-label="Identifier type" className={inputClass} value={indicatorType} onChange={(event) => { setIndicatorType(event.target.value as (typeof INDICATOR_TYPES)[number]); setIndicatorNotice(""); indicatorLookup.reset(); }}>
              {INDICATOR_TYPES.map((type) => <option key={type}>{type}</option>)}
            </select>
            <input aria-label="Exact identifier value" autoComplete="off" required className={inputClass} value={indicatorValue} onChange={(event) => { setIndicatorValue(event.target.value); setIndicatorNotice(""); indicatorLookup.reset(); }} placeholder="Enter an exact value" />
            <button type="submit" className="rounded-md border border-line px-3 py-2 text-sm font-medium text-ink" disabled={indicatorLookup.isPending}>{indicatorLookup.isPending ? "Checking" : "Check history"}</button>
          </form>
          {indicatorLookup.data && <div className="mt-3 rounded-md border border-line bg-surface-alt p-3 text-sm">
            {indicatorLookup.data.found ? <>
              <p><span className="font-medium">Historical value found.</span> {indicatorLookup.data.incident_count} related incident(s). {indicatorLookup.data.value ?? "Value restricted"}</p>
              {indicatorLookup.data.indicator_id && victim.associated_indicators.some((item) => item.indicator_id === indicatorLookup.data?.indicator_id)
                ? <p className="mt-2 flex flex-wrap items-center gap-2 text-success">Already associated with this profile.<Link className="text-brand underline" to={`/indicators/${indicatorLookup.data.indicator_id}`}>Open indicator profile</Link></p>
                : <button type="button" className={`${buttonPrimary} mt-2`} disabled={linkIndicator.isPending} onClick={() => linkIndicator.mutate()}>{linkIndicator.isPending ? "Associating" : "Associate existing value"}</button>}
            </> : <><p>No exact historical match was found.</p><button type="button" className={`${buttonPrimary} mt-2`} disabled={linkIndicator.isPending} onClick={() => linkIndicator.mutate()}>{linkIndicator.isPending ? "Registering" : "Register and associate value"}</button></>}
          </div>}
          </>}
          </div>
        </>}
      </Card>}
      </div>
      <div id="victim-panel-claims" role="tabpanel" hidden={section !== "claims"}>
      <Card title="Claims and notifications"><div className="grid gap-3 sm:grid-cols-2"><div><div className="text-xs text-ink-muted">Claim status</div><div className="mt-1 text-sm font-medium">{victim.claim_status ?? "Not recorded"}</div></div><div><div className="text-xs text-ink-muted">Notification status</div><div className="mt-1 text-sm font-medium">{victim.notification_status ?? "Not recorded"}</div></div></div>
        {can("victim.review") && <div className="mt-4 border-t border-line pt-4"><button type="button" className="rounded border px-3 py-2 text-sm" aria-expanded={showClaimReview} onClick={() => setShowClaimReview((value) => !value)}>{showClaimReview ? "Close review form" : "Update claim or notification"}</button>{showClaimReview && <form onSubmit={(e) => { e.preventDefault(); review.mutate(); }} className="mt-3 grid gap-3 rounded-md border border-line bg-surface-alt p-3 sm:grid-cols-3"><label className="text-sm">Claim status<input className={inputClass} value={claimStatus} onChange={(e) => setClaimStatus(e.target.value)} placeholder={victim.claim_status ?? "Enter approved status"} /></label><label className="text-sm">Notification status<input className={inputClass} value={notificationStatus} onChange={(e) => setNotificationStatus(e.target.value)} placeholder={victim.notification_status ?? "Enter approved status"} /></label><label className="text-sm sm:col-span-2">Reason<input required minLength={5} className={inputClass} value={reviewReason} onChange={(e) => setReviewReason(e.target.value)} /></label><button className={`${buttonPrimary} self-end`} disabled={review.isPending}>{review.isPending ? "Saving…" : "Save review"}</button></form>}</div>}
      </Card>
      </div>
      <div id="victim-panel-history" role="tabpanel" hidden={section !== "history"}>
        <Card title="History"><p className="mb-3 text-sm text-ink-muted">Profile edits, incident associations, claim/notification reviews, and indicator associations are recorded in the audit trail. Sensitive values are not shown in this history summary.</p>{can("audit.view") ? audit.isLoading ? <LoadingState label="Loading victim history" /> : audit.error ? <ErrorState message={errorMessage(audit.error)} onRetry={() => void audit.refetch()} /> : audit.data?.items.length ? <><ul className="divide-y divide-line">{audit.data.items.map((item) => <li key={item.id} className="flex flex-wrap justify-between gap-2 py-2 text-sm"><span><strong>{item.action.replace(/_/g, " ")}</strong> · {item.actor ?? "System"}</span><time className="text-xs text-ink-muted">{new Date(item.occurred_at).toLocaleString()}</time></li>)}</ul><Link className="mt-3 inline-block text-sm text-brand underline" to={`/audit?search=${encodeURIComponent(victim.victim_ref)}`}>Open full Audit Trail</Link></> : <EmptyState title="No history recorded" description="No audit events are recorded for this victim profile." /> : <p className="text-sm text-ink-muted">Audit history is not available for your access level.</p>}</Card>
      </div>
    </div>;
  }

  return <div className="space-y-5"><PageHeader title="Victim Registry" description="Maintain records of customers or people affected by fraud and review their associated incidents. Personal details depend on your access." actions={<div className="flex flex-wrap gap-2"><Link to="/intelligence?kind=victim" className="rounded border px-3 py-2 text-sm font-medium">Historical search</Link>{can("victim.create") && <button aria-expanded={showCreate} className={buttonPrimary} onClick={() => setShowCreate((x) => !x)}>{showCreate ? "Close form" : "Register victim"}</button>}</div>} />
    {error && <ErrorState message={error} />}
    <Card title="Find a victim"><form onSubmit={applySearch} className="flex flex-wrap gap-2"><input disabled={!can("victim.search")} className={`${inputClass} min-w-0 flex-1 sm:max-w-lg`} value={draft} onChange={(e) => setDraft(e.target.value)} placeholder={can("victim.search") ? "Exact customer, account, telephone, or email reference" : "Search unavailable for this account"} /><button disabled={!can("victim.search")} className={buttonPrimary}>Search</button><button type="button" className="rounded border px-3" onClick={() => { setDraft(""); setSearch(""); setPage(1); }}>Clear</button></form></Card>
    {showCreate && <Card title="Register victim profile"><p className="mb-3 text-sm text-ink-muted">Search for an existing record before creating a new one. Personal details are protected according to your access.</p>{profileForm(false)}</Card>}
    {!can("victim.view") && !search ? <EmptyState title="Search for a victim" description="Enter an exact customer, account, telephone, or email reference to find a permitted record." /> : list.isLoading ? <LoadingState label="Loading victim records" /> : list.error ? <ErrorState message={errorMessage(list.error)} onRetry={() => void list.refetch()} /> : list.data?.items.length === 0 ? <EmptyState title="No victims found" description="No records match this search." /> : <Card title="Victim records"><div className="overflow-x-auto"><table className="w-full min-w-[580px] text-left text-sm"><thead className="bg-surface-alt text-xs uppercase text-ink-muted"><tr>{["Victim", "Branch", "Incidents", "Claim / notification"].map((x) => <th key={x} className="px-3 py-3">{x}</th>)}</tr></thead><tbody>{list.data?.items.map((v) => <tr key={v.id} className="border-t border-line"><td className="px-3 py-3"><Link className="font-medium text-ink-strong underline" to={`/victims/${v.id}`}>{v.full_name ?? "Restricted"}</Link><div className="text-xs text-ink-muted">{v.victim_ref}{v.customer_reference ? ` · ${v.customer_reference}` : ""}</div></td><td className="px-3 py-3">{v.branch ?? "Not specified"}</td><td className="px-3 py-3 tabular-nums">{v.links.length}</td><td className="px-3 py-3"><div>Claim: {v.claim_status ?? "Not recorded"}</div><div className="text-xs text-ink-muted">Notification: {v.notification_status ?? "Not recorded"}</div></td></tr>)}</tbody></table></div>{list.data && <Pagination page={page} pageSize={PAGE_SIZE} total={list.data.total} onChange={setPage} />}</Card>}
  </div>;
}
