import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { Card, EmptyState, ErrorState, inputClass, LoadingState, PageHeader, buttonPrimary } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { dateText, moneyText } from "../lib/incidents";
import { useAuth } from "../lib/auth";

const TYPES = ["Bank Account", "Beneficiary Account", "Telephone Number", "Email Address", "Device Identifier", "IP Address", "Digital Wallet", "Card Reference", "Transaction Reference", "Merchant Identifier", "Other"] as const;
interface Result {
  found: boolean; indicator_id: string | null; indicator_type: string; value: string | null;
  incident_count: number; incident_refs: string[]; incident_links: { id: string; incident_ref: string; relationship_sources: string[] }[];
  first_observed_date: string | null; last_observed_date: string | null;
  entities: { id: string; entity_ref: string; entity_type: string }[]; victims: string[];
  victim_profiles: { id: string; victim_ref: string }[];
  related_indicators: { id: string; indicator_type: string; value: string }[];
  financial_exposure_by_currency: { currency: string | null; total_exposure: string | null }[];
}
interface Ref { id: string; incident_ref?: string; entity_ref?: string; entity_type?: string; victim_ref?: string }

function relationshipLabel(source: string) {
  if (source === "Direct incident link") return "Direct indicator link";
  if (source === "Through linked person or organization") return "Through person or organization";
  if (source === "Through linked victim") return "Through victim profile";
  return source;
}

export default function IndicatorSearch() {
  const { can } = useAuth();
  const { indicatorId } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [type, setType] = useState<(typeof TYPES)[number]>("Bank Account");
  const [value, setValue] = useState("");
  const [result, setResult] = useState<Result | null>(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [createType, setCreateType] = useState<(typeof TYPES)[number]>("Bank Account");
  const [createValue, setCreateValue] = useState("");
  const [incidentId, setIncidentId] = useState("");
  const [entityId, setEntityId] = useState("");
  const [victimId, setVictimId] = useState("");
  const [role, setRole] = useState("");
  const [createCheckKey, setCreateCheckKey] = useState("");
  const [error, setError] = useState("");
  const [profileLoading, setProfileLoading] = useState(false);
  const [linkEntityId, setLinkEntityId] = useState("");
  const [linkNotice, setLinkNotice] = useState("");
  const incidents = useQuery({ queryKey: ["incident-options"], enabled: createOpen,
    queryFn: async () => (await api.get<{ items: Ref[] }>("/incidents", { params: { page: 1, page_size: 100, sort_by: "created_at" } })).data.items });
  const entities = useQuery({ queryKey: ["entity-options"], enabled: createOpen,
    queryFn: async () => (await api.get<{ items: Ref[] }>("/entities", { params: { page: 1, page_size: 100 } })).data.items });
  const victims = useQuery({ queryKey: ["victim-options"], enabled: createOpen && can("victim.search"),
    queryFn: async () => (await api.get<{ items: Ref[] }>("/victims", { params: { page: 1, page_size: 100 } })).data.items });
  const profileEntities = useQuery({ queryKey: ["entity-options", "associate"], enabled: !!indicatorId && can("entity.view") && can("entity.edit") && can("indicator.create"),
    queryFn: async () => (await api.get<{ items: Ref[] }>("/entities", { params: { page: 1, page_size: 100 } })).data.items });
  const search = useMutation({ mutationFn: async () => (await api.post<Result>("/indicators/search", { indicator_type: type, value })).data,
    onSuccess: (data) => { setError(""); setResult(data); }, onError: (e) => setError(errorMessage(e)) });
  const createLookup = useMutation({
    mutationFn: async (request: { indicator_type: string; value: string }) =>
      (await api.post<Result>("/indicators/search", request)).data,
    onSuccess: (_data, request) => { setError(""); setCreateCheckKey(`${request.indicator_type}:${request.value}`); },
    onError: (e) => setError(errorMessage(e)),
  });
  useEffect(() => {
    if (!indicatorId) return;
    let active = true;
    setProfileLoading(true); setError(""); setResult(null);
    api.get<Result>(`/indicators/${indicatorId}`).then((response) => { if (active) setResult(response.data); })
      .catch((reason) => { if (active) setError(errorMessage(reason)); })
      .finally(() => { if (active) setProfileLoading(false); });
    return () => { active = false; };
  }, [indicatorId]);
  const create = useMutation({ mutationFn: async () => api.post<{ id: string }>("/indicators", {
      indicator_type: createType, value: createValue, incident_ids: incidentId ? [incidentId] : [],
      entity_ids: entityId ? [entityId] : [], victim_ids: victimId ? [victimId] : [], role: role || null,
    }), onSuccess: async (response) => {
      setError(""); setCreateOpen(false); setCreateValue(""); setIncidentId(""); setEntityId(""); setVictimId("");
      setCreateCheckKey(""); createLookup.reset();
      await queryClient.invalidateQueries({ queryKey: ["indicator"] });
      navigate(`/indicators/${response.data.id}`);
    },
    onError: (e) => setError(errorMessage(e)) });
  const associateEntity = useMutation({
    mutationFn: async () => {
      if (!indicatorId || !linkEntityId) throw new Error("Select a person or organization profile.");
      return api.post(`/indicators/${indicatorId}/entities/${linkEntityId}`);
    },
    onSuccess: async () => {
      setError(""); setLinkNotice("The profile is now associated with this historical indicator."); setLinkEntityId("");
      const response = await api.get<Result>(`/indicators/${indicatorId}`);
      setResult(response.data);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["entity"] }),
        queryClient.invalidateQueries({ queryKey: ["entities"] }),
      ]);
    },
    onError: (e) => setError(errorMessage(e)),
  });
  const submitSearch = (e: FormEvent) => { e.preventDefault(); if (!value.trim()) return; setError(""); setResult(null); search.mutate(); };
  const createKey = `${createType}:${createValue.trim()}`;
  const createWasChecked = Boolean(createValue.trim()) && createCheckKey === createKey && createLookup.data;
  const submitCreate = (event: FormEvent) => {
    event.preventDefault();
    setError("");
    if (!createWasChecked) {
      setCreateCheckKey("");
      createLookup.mutate({ indicator_type: createType, value: createValue.trim() });
      return;
    }
    create.mutate();
  };

  return <div className="space-y-5">
    <PageHeader title="Identifiers & Indicators" description="Register reusable account, contact, device, and transaction references; open an indicator to review its linked incidents and profiles. Historical links are not findings of ownership or wrongdoing."
      actions={<div className="flex flex-wrap gap-2"><Link className="rounded-md border border-line px-3 py-2 text-sm font-medium text-ink hover:bg-surface-alt" to="/intelligence">Search all historical records</Link>{can("indicator.create") && <button className={buttonPrimary} onClick={() => setCreateOpen((x) => !x)}>Add identifier or indicator</button>}</div>} />
    {error && <ErrorState message={error} />}
    {createOpen && <Card title="Register or link an identifier"><p className="mb-3 text-sm text-ink-muted">Check the exact type and value first. If it is already registered, EFM-FIR reuses that record when you confirm the selected links. If no record exists, you can register it and link it in the same step.</p><form onSubmit={submitCreate} className="grid gap-3 sm:grid-cols-2"><label className="text-sm">Identifier type<select className={inputClass} value={createType} onChange={(e) => { setCreateType(e.target.value as (typeof TYPES)[number]); setCreateCheckKey(""); createLookup.reset(); }}>{TYPES.map((v) => <option key={v}>{v}</option>)}</select></label><label className="text-sm">Exact identifier value<input required autoComplete="off" className={inputClass} value={createValue} onChange={(e) => { setCreateValue(e.target.value); setCreateCheckKey(""); createLookup.reset(); }} /></label><label className="text-sm">Link to incident (optional)<select className={inputClass} value={incidentId} onChange={(e) => setIncidentId(e.target.value)}><option value="">No direct incident</option>{incidents.data?.map((i) => <option key={i.id} value={i.id}>{i.incident_ref}</option>)}</select></label><label className="text-sm">Link to person or organization (optional)<select className={inputClass} value={entityId} onChange={(e) => setEntityId(e.target.value)}><option value="">No profile selected</option>{entities.data?.map((x) => <option key={x.id} value={x.id}>{x.entity_ref} · {x.entity_type}</option>)}</select></label>{can("victim.search") && <label className="text-sm">Link to victim profile (optional)<select className={inputClass} value={victimId} onChange={(e) => setVictimId(e.target.value)}><option value="">No victim selected</option>{victims.data?.map((x) => <option key={x.id} value={x.id}>{x.victim_ref}</option>)}</select></label>}<label className="text-sm">Relationship note (optional)<input maxLength={100} className={inputClass} value={role} onChange={(e) => setRole(e.target.value)} /></label>
      {createWasChecked && <div role="status" className="rounded-md border border-line bg-surface-alt p-3 text-sm sm:col-span-2">{createLookup.data.found ? <><p className="font-medium">An exact historical value is already recorded.</p>{createLookup.data.indicator_id ? <p>EFM-FIR will reuse the existing indicator record and add only the selected relationships that are not already present.</p> : <p>The exact value appears in an existing profile, but no reusable indicator profile exists yet. Confirm to create the reusable record and link it.</p>}{createLookup.data.incident_links.length > 0 && <p className="mt-2">Linked incidents: {createLookup.data.incident_links.map((item) => item.incident_ref).join(", ")}</p>}{createLookup.data.entities.length > 0 && <p>Linked people/organizations: {createLookup.data.entities.map((item) => `${item.entity_ref} (${item.entity_type})`).join(", ")}</p>}{createLookup.data.victim_profiles.length > 0 && <p>Linked victim profiles: {createLookup.data.victim_profiles.map((item) => item.victim_ref).join(", ")}</p>}</> : <p>No exact match found. Confirm to register a reusable indicator and add the selected links.</p>}<p className="mt-2 text-xs text-ink-muted">A recorded association is historical reference information; it does not establish ownership or wrongdoing.</p></div>}
      <div className="sm:col-span-2 flex flex-wrap gap-2"><button className={buttonPrimary} disabled={create.isPending || createLookup.isPending}>{createLookup.isPending ? "Checking exact value" : create.isPending ? "Saving links" : createWasChecked ? createLookup.data.found ? "Confirm reuse and link" : "Confirm register and link" : "Check for existing value"}</button><button type="button" className="rounded border px-3" onClick={() => { setCreateOpen(false); setCreateCheckKey(""); createLookup.reset(); }}>Cancel</button></div></form></Card>}
    <Card title="Search identifier history"><p className="mb-3 text-xs text-ink-muted">Search one known identifier by its type and exact value. Use Historical Intelligence to search incidents, people, organizations, victims, and indicators together.</p><form onSubmit={submitSearch} className="grid gap-3 sm:grid-cols-[220px_1fr_auto]"><label className="text-sm">Identifier type<select className={inputClass} value={type} onChange={(e) => { setType(e.target.value as (typeof TYPES)[number]); if (!indicatorId) setResult(null); }}>{TYPES.map((v) => <option key={v}>{v}</option>)}</select></label><label className="text-sm">Exact value<input required className={inputClass} autoComplete="off" value={value} onChange={(e) => { setValue(e.target.value); if (!indicatorId) setResult(null); }} /></label><button className={`${buttonPrimary} self-end`} disabled={search.isPending}>{search.isPending ? "Searching" : "Search identifier history"}</button></form></Card>
    {(search.isPending || profileLoading) && <LoadingState label={profileLoading ? "Loading indicator history" : "Searching recorded indicators"} />}
    {result && (result.found ? <div className="grid gap-4 xl:grid-cols-2">
      <Card title="Historical indicator"><dl className="grid gap-3 sm:grid-cols-2">
        <div><dt className="text-xs text-ink-muted">Type</dt><dd>{result.indicator_type}</dd></div>
        <div><dt className="text-xs text-ink-muted">Value</dt><dd className="break-all">{result.value ?? "Restricted"}</dd></div>
        <div><dt className="text-xs text-ink-muted">Related incidents</dt><dd>{result.incident_count}</dd></div>
        <div><dt className="text-xs text-ink-muted">First / last observed</dt><dd>{dateText(result.first_observed_date)} / {dateText(result.last_observed_date)}</dd></div>
      </dl>
      {!indicatorId && result.indicator_id && <Link className="mt-3 inline-block text-sm font-medium text-brand underline" to={`/indicators/${result.indicator_id}`}>Open indicator profile</Link>}
      <p className="mt-3 text-xs text-ink-muted">These are recorded historical links. They do not establish ownership, responsibility, or wrongdoing.</p>
      <h3 className="mt-4 text-sm font-semibold">Related incidents</h3>
      {result.incident_links.length ? <ul className="mt-2 space-y-3 text-sm">{result.incident_links.map((item) => <li key={item.id}><Link className="text-brand underline" to={`/incidents/${item.id}`}>{item.incident_ref}</Link><div className="mt-1 flex flex-wrap gap-1">{(item.relationship_sources.length ? item.relationship_sources : ["Recorded historical link"]).map((source) => <span key={source} className="rounded bg-surface-alt px-2 py-0.5 text-xs text-ink-muted">{relationshipLabel(source)}</span>)}</div></li>)}</ul> : <p className="mt-1 text-sm text-ink-muted">No related incidents are recorded.</p>}
      <h3 className="mt-4 text-sm font-semibold">Associated people and organizations</h3>
      {result.entities.length ? <ul className="mt-2 space-y-1 text-sm">{result.entities.map((entity) => <li key={entity.id}><Link className="text-brand underline" to={`/entities/${entity.id}`}>{entity.entity_ref}</Link><span className="ml-2 text-ink-muted">{entity.entity_type}</span></li>)}</ul> : <p className="mt-1 text-sm text-ink-muted">{can("entity.view") ? "No people or organization profiles are linked." : "Profile associations are not available for your role."}</p>}
      {indicatorId && can("indicator.create") && can("entity.edit") && <form onSubmit={(event) => { event.preventDefault(); associateEntity.mutate(); }} className="mt-3 flex flex-wrap items-end gap-2 border-t border-line pt-3">
        <label className="min-w-56 flex-1 text-sm">Associate an existing profile<select className={inputClass} value={linkEntityId} onChange={(event) => setLinkEntityId(event.target.value)}><option value="">Select a person or organization</option>{profileEntities.data?.filter((entity) => !result.entities.some((linked) => linked.id === entity.id)).map((entity) => <option key={entity.id} value={entity.id}>{entity.entity_ref} · {entity.entity_type}</option>)}</select></label>
        <button className={buttonPrimary} disabled={!linkEntityId || associateEntity.isPending || profileEntities.isLoading}>{associateEntity.isPending ? "Associating…" : "Associate profile"}</button>
      </form>}
      {linkNotice && <p role="status" className="mt-2 text-sm text-success">{linkNotice}</p>}
      <h3 className="mt-4 text-sm font-semibold">Associated victims</h3>
      {result.victim_profiles.length ? <ul className="mt-2 space-y-1 text-sm">{result.victim_profiles.map((victim) => <li key={victim.id}><Link className="text-brand underline" to={`/victims/${victim.id}`}>{victim.victim_ref}</Link></li>)}</ul> : <p className="mt-1 text-sm text-ink-muted">{can("victim.view") || can("victim.search") ? "No victim profiles are linked." : "Victim associations are not available for your role."}</p>}</Card>
      <div className="space-y-4">
        <Card title="Financial exposure by currency">{result.financial_exposure_by_currency.length ? <ul className="divide-y divide-line">{result.financial_exposure_by_currency.map((x) => <li key={x.currency ?? "currency-not-recorded"} className="flex justify-between py-2"><span>{x.currency ?? "Currency not recorded"}</span><span className="text-right tabular-nums">{x.total_exposure === null ? "Not recorded" : moneyText(x.total_exposure)}</span></li>)}</ul> : <p className="text-sm text-ink-muted">No financial records are associated.</p>}</Card>
        <Card title="Related indicators">{result.related_indicators.length ? <ul className="divide-y divide-line">{result.related_indicators.map((x) => <li key={x.id} className="py-2 text-sm"><Link className="font-medium text-brand underline" to={`/indicators/${x.id}`}>{x.indicator_type}</Link><span className="ml-2 text-ink-muted">{x.value}</span></li>)}</ul> : <EmptyState title="No related indicators" description="Related values appear when they are linked to these records." />}</Card>
      </div>
    </div> : <EmptyState title="No historical match" description="No indicator has been recorded with this value." />)}
  </div>;
}
