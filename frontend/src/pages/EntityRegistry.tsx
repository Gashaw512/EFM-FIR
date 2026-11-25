import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";

import { Card, EmptyState, ErrorState, inputClass, LoadingState, PageHeader, Pagination, buttonPrimary } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { dateText } from "../lib/incidents";
import { useAuth } from "../lib/auth";

interface EntityRow { id: string; entity_ref: string; entity_type: string; full_name: string | null; alias: string | null; association_status: string; first_observed_date: string | null; last_observed_date: string | null; incident_count: number }
interface EntityPageData { items: EntityRow[]; total: number; page: number; page_size: number }
interface Association { incident_id: string; incident_ref: string; detection_date: string; role: string | null; association_status: string; source: string | null; evidence_reference: string | null; confidence: string | null; history: { previous_status: string | null; new_status: string; reason: string; evidence_reference: string | null; changed_by: string; changed_at: string }[] }
interface EntityIndicatorItem { indicator_id: string; indicator_type: string; value: string }
interface EntityDetail extends EntityRow { identifiers: Record<string, string[]>; associated_indicators: EntityIndicatorItem[]; associations: Association[]; notes: string | null }
interface IndicatorMatch { found: boolean; indicator_id: string | null; indicator_type: string; entities: { id: string; entity_ref: string; entity_type: string }[] }
const INDICATOR_TYPES = ["Bank Account", "Beneficiary Account", "Telephone Number", "Email Address", "Device Identifier", "IP Address", "Digital Wallet", "Card Reference", "Transaction Reference", "Merchant Identifier", "Other"];
interface IncidentRef { id: string; incident_ref: string }
type EntitySection = "profile" | "incidents" | "identifiers" | "history";
interface ProfileForm { entity_type: string; full_name: string; alias: string; identification_reference: string; telephone_number: string; email: string; bank_account_references: string; address: string; country_region: string; notes: string; reason: string }
const EMPTY: ProfileForm = { entity_type: "Individual", full_name: "", alias: "", identification_reference: "", telephone_number: "", email: "", bank_account_references: "", address: "", country_region: "", notes: "", reason: "" };
const STATUSES = ["Suspected", "Confirmed", "Reported", "Unknown", "Cleared"];
const PAGE_SIZE = 20;

function profileBody(form: ProfileForm, create: boolean, incidentId?: string, source?: string, evidence?: string, associationRole?: string) {
  const body: Record<string, unknown> = { entity_type: form.entity_type, full_name: form.full_name || null, alias: form.alias || null,
    identification_reference: form.identification_reference || null, telephone_number: form.telephone_number || null,
    email: form.email || null, bank_account_references: form.bank_account_references.split("\n").map((x) => x.trim()).filter(Boolean),
    address: form.address || null, country_region: form.country_region || null, notes: form.notes || null };
  if (create && incidentId) Object.assign(body, { incident_id: incidentId, source, evidence_reference: evidence || null, association_role: associationRole?.trim() || null });
  if (!create) body.reason = form.reason;
  return body;
}

export default function EntityRegistry() {
  const { entityId } = useParams();
  const [searchParams] = useSearchParams();
  const { can } = useAuth();
  const canCreateEntity = can("entity.create");
  const incidentFromQuery = searchParams.get("incidentId") ?? "";
  const sensitive = can("entity.sensitive.view");
  const qc = useQueryClient();
  const navigate = useNavigate();
  const [searchDraft, setSearchDraft] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [createOpen, setCreateOpen] = useState(false);
  const [editing, setEditing] = useState(false);
  const [section, setSection] = useState<EntitySection>("profile");
  const [showIncidentForm, setShowIncidentForm] = useState(false);
  const [showIdentifierForm, setShowIdentifierForm] = useState(false);
  const [editingRelationshipId, setEditingRelationshipId] = useState("");
  const [reviewingRelationshipId, setReviewingRelationshipId] = useState("");
  const [form, setForm] = useState<ProfileForm>(EMPTY);
  const [incidentId, setIncidentId] = useState("");
  const [createIncidentId, setCreateIncidentId] = useState("");
  const [createAssociationRole, setCreateAssociationRole] = useState("");
  const [linkRole, setLinkRole] = useState("");
  const [linkSource, setLinkSource] = useState("");
  const [linkEvidence, setLinkEvidence] = useState("");
  const [reviewStatus, setReviewStatus] = useState("Suspected");
  const [reviewReason, setReviewReason] = useState("");
  const [reviewSource, setReviewSource] = useState("");
  const [reviewEvidence, setReviewEvidence] = useState("");
  const [confidence, setConfidence] = useState("");
  const [associationRoles, setAssociationRoles] = useState<Record<string, string>>({});
  const [associationRoleReasons, setAssociationRoleReasons] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [associationNotice, setAssociationNotice] = useState("");
  const [linkIndicatorType, setLinkIndicatorType] = useState(INDICATOR_TYPES[0]);
  const [linkIndicatorValue, setLinkIndicatorValue] = useState("");
  const [checkedIndicatorKey, setCheckedIndicatorKey] = useState("");
  const [indicatorNotice, setIndicatorNotice] = useState("");

  useEffect(() => {
    if (incidentFromQuery && canCreateEntity) {
      setCreateOpen(true);
      setCreateIncidentId(incidentFromQuery);
    }
  }, [incidentFromQuery, canCreateEntity]);

  const list = useQuery({ queryKey: ["entities", search, page, sensitive], enabled: !entityId,
    queryFn: async () => search && sensitive
      ? (await api.post<EntityPageData>("/entities/search", { value: search }, { params: { page, page_size: PAGE_SIZE } })).data
      : (await api.get<EntityPageData>("/entities", { params: { ...(search ? { search } : {}), page, page_size: PAGE_SIZE } })).data });
  const detail = useQuery({ queryKey: ["entity", entityId], enabled: !!entityId,
    queryFn: async () => (await api.get<EntityDetail>(`/entities/${entityId}`)).data,
    refetchOnWindowFocus: false,
  });
  const audit = useQuery({ queryKey: ["entity-audit", entityId, detail.data?.entity_ref], enabled: !!entityId && !!detail.data?.entity_ref && can("audit.view"),
    queryFn: async () => (await api.get<{ items: { id: string; occurred_at: string; actor: string | null; action: string; record_type: string; record_ref: string | null }[] }>("/audit", { params: { record_ref: detail.data?.entity_ref, page: 1, page_size: 50 } })).data,
  });
  const sourceIncident = useQuery({ queryKey: ["incident-option", incidentFromQuery], enabled: !!incidentFromQuery && canCreateEntity,
    queryFn: async () => (await api.get<IncidentRef>(`/incidents/${incidentFromQuery}`)).data });
  const incidents = useQuery({ queryKey: ["incident-options"], enabled: can("entity.edit"),
    queryFn: async () => (await api.get<{ items: IncidentRef[] }>("/incidents", { params: { page: 1, page_size: 100, sort_by: "created_at" } })).data.items });

  const create = useMutation({ mutationFn: async (body: Record<string, unknown>) => (await api.post<EntityDetail>("/entities", body)).data,
    onSuccess: (data) => { setError(""); setCreateOpen(false); setCreateAssociationRole(""); void qc.invalidateQueries({ queryKey: ["entities"] }); navigate(incidentFromQuery ? `/incidents/${incidentFromQuery}` : `/entities/${data.id}`); },
    onError: (e) => setError(errorMessage(e)) });
  const update = useMutation({ mutationFn: async () => api.patch(`/entities/${entityId}`, profileBody(form, false)),
    onSuccess: () => { setError(""); setAssociationNotice("Profile updated."); setEditing(false); void qc.invalidateQueries({ queryKey: ["entity", entityId] }); void qc.invalidateQueries({ queryKey: ["entities"] }); void qc.invalidateQueries({ queryKey: ["entity-audit", entityId] }); },
    onError: (e) => setError(errorMessage(e)) });
  const associate = useMutation({ mutationFn: async () => api.post(`/entities/${entityId}/incidents/${incidentId}`, { role: linkRole.trim() || null, source: linkSource, evidence_reference: linkEvidence || null }),
    onSuccess: () => { setError(""); setIncidentId(""); setLinkRole(""); setLinkSource(""); setLinkEvidence(""); setShowIncidentForm(false); void qc.invalidateQueries({ queryKey: ["entity", entityId] }); void qc.invalidateQueries({ queryKey: ["entities"] }); void qc.invalidateQueries({ queryKey: ["entity-audit", entityId] }); },
    onError: (e) => setError(errorMessage(e)) });
  const updateAssociationRole = useMutation({ mutationFn: async (change: { incidentId: string; role: string; reason: string }) => api.patch(
      `/entities/${entityId}/incidents/${change.incidentId}`, { role: change.role.trim() || null, reason: change.reason.trim() }),
    onSuccess: () => { setError(""); setAssociationNotice("Incident relationship role updated. The change was recorded in audit history."); setEditingRelationshipId(""); void qc.invalidateQueries({ queryKey: ["entity", entityId] }); void qc.invalidateQueries({ queryKey: ["entities"] }); void qc.invalidateQueries({ queryKey: ["entity-audit", entityId] }); },
    onError: (e) => { setAssociationNotice(""); setError(errorMessage(e)); } });
  const review = useMutation({ mutationFn: async (associationId: string) => api.patch(`/entities/${entityId}/incidents/${associationId}/review`, {
      association_status: reviewStatus, reason: reviewReason, source: reviewSource || null,
      evidence_reference: reviewEvidence || null, confidence: confidence || null }),
    onSuccess: () => { setError(""); setReviewReason(""); setReviewingRelationshipId(""); void qc.invalidateQueries({ queryKey: ["entity", entityId] }); void qc.invalidateQueries({ queryKey: ["entities"] }); void qc.invalidateQueries({ queryKey: ["entity-audit", entityId] }); },
    onError: (e) => setError(errorMessage(e)) });
  const indicatorCheck = useMutation({
    mutationFn: async () => (await api.post<IndicatorMatch>("/indicators/search", { indicator_type: linkIndicatorType, value: linkIndicatorValue.trim() })).data,
    onSuccess: () => { setError(""); setCheckedIndicatorKey(`${linkIndicatorType}:${linkIndicatorValue.trim()}`); setIndicatorNotice(""); },
    onError: (e) => setError(errorMessage(e)),
  });
  const linkIndicator = useMutation({
    mutationFn: async () => {
      const checked = indicatorCheck.data;
      if (!entityId || !checked || checkedIndicatorKey !== `${linkIndicatorType}:${linkIndicatorValue.trim()}`) throw new Error("Check this identifier before linking it.");
      if (checked.indicator_id) return api.post(`/indicators/${checked.indicator_id}/entities/${entityId}`);
      const matchingEntities = checked.entities.map((match) => match.id);
      return api.post("/indicators", { indicator_type: linkIndicatorType, value: linkIndicatorValue.trim(),
        entity_ids: Array.from(new Set([entityId, ...matchingEntities])) });
    },
    onSuccess: () => {
      setError(""); setIndicatorNotice("The identifier is now linked to this profile."); setLinkIndicatorValue(""); setCheckedIndicatorKey(""); indicatorCheck.reset();
      setShowIdentifierForm(false);
      void qc.invalidateQueries({ queryKey: ["entity", entityId] });
    },
    onError: (e) => setError(errorMessage(e)),
  });

  const onCreate = (e: FormEvent<HTMLFormElement>) => { e.preventDefault(); const data = new FormData(e.currentTarget);
    create.mutate(profileBody(form, true, createIncidentId || undefined,
      String(data.get("source") || ""), String(data.get("evidence") || ""), createAssociationRole)); };
  const bind = (key: keyof ProfileForm) => ({ value: form[key], onChange: (e: { target: { value: string } }) => setForm((f) => ({ ...f, [key]: e.target.value })) });

  if (entityId) {
    if (detail.isLoading) return <LoadingState label="Loading entity profile" />;
    if (detail.error || !detail.data) return <ErrorState message={errorMessage(detail.error)} onRetry={() => void detail.refetch()} />;
    const entity = detail.data;
    const beginEdit = () => { setForm({ ...EMPTY, entity_type: entity.entity_type,
      full_name: entity.full_name ?? "", alias: entity.alias ?? "", identification_reference: entity.identifiers["Identification Reference"]?.[0] ?? "",
      telephone_number: entity.identifiers["Telephone Number"]?.[0] ?? "", email: entity.identifiers["Email Address"]?.[0] ?? "",
      bank_account_references: (entity.identifiers["Bank Account"] ?? []).join("\n"), address: entity.identifiers.Address?.[0] ?? "",
      country_region: entity.identifiers["Country/Region"]?.[0] ?? "", notes: entity.notes ?? "" }); setEditing(true); };
    return <div className="space-y-5">
      <PageHeader title={sensitive && entity.full_name ? entity.full_name : entity.entity_ref} description={`${entity.entity_ref} · ${entity.entity_type} · ${entity.association_status} · ${entity.incident_count} associated incident(s)`} actions={<div className="flex flex-wrap gap-2">{can("entity.edit") && sensitive && !editing && section === "profile" && <button type="button" className={buttonPrimary} onClick={beginEdit}>Edit profile</button>}<Link to="/intelligence?kind=entity" className="rounded-md border border-line px-3 py-2 text-sm">Historical search</Link><Link to="/entities" className="rounded-md border border-line px-3 py-2 text-sm">Back to directory</Link></div>} />
      {error && <ErrorState message={error} />}
      {associationNotice && <p role="status" className="rounded-md border border-success/30 bg-success/5 p-3 text-sm text-success">{associationNotice}</p>}
      <nav aria-label="Profile sections" className="sticky top-0 z-10 flex gap-1 overflow-x-auto rounded-lg border border-line bg-white p-2 text-sm">
        {([ ["profile", "Profile"], ["incidents", "Associated incidents"], ["identifiers", "Identifiers"], ["history", "History"] ] as [EntitySection, string][]).map(([id, label]) => id === "identifiers" && !can("indicator.search") ? null : <button key={id} type="button" aria-pressed={section === id} aria-controls={`entity-panel-${id}`} onClick={() => setSection(id)} className={`shrink-0 rounded-md px-3 py-2 font-medium ${section === id ? "bg-brand text-ink-strong" : "text-ink-muted hover:bg-surface-alt"}`}>{label}</button>)}
      </nav>
      <div id="entity-panel-profile" role="tabpanel" hidden={section !== "profile"}>
      <Card title="Profile">
        <p className="mb-3 text-xs text-ink-muted">Association status describes the recorded relationship and its review state. It does not establish ownership, responsibility, or wrongdoing.</p>
        {!sensitive && <p className="mb-3 text-sm text-ink-muted">Some personal details are hidden based on your access.</p>}
        {editing ? <><h3 className="mb-3 text-sm font-semibold text-ink-strong">Edit profile</h3><form onSubmit={(e) => { e.preventDefault(); update.mutate(); }} className="grid gap-3 sm:grid-cols-2">
          <label className="text-sm">Entity type<select className={inputClass} {...bind("entity_type")}><option>Individual</option><option>Organization</option><option>Unknown</option></select></label>
          <label className="text-sm">{form.entity_type === "Organization" ? "Organization name" : form.entity_type === "Unknown" ? "Name or description (if known)" : "Full name"}<input className={inputClass} {...bind("full_name")} /></label>
          <label className="text-sm">{form.entity_type === "Organization" ? "Trading name or alias (optional)" : "Alias (optional)"}<input className={inputClass} {...bind("alias")} /></label>
          <label className="text-sm sm:col-span-2">{form.entity_type === "Organization" ? "Registration or other reference (optional)" : "Identification reference (optional)"}<input className={inputClass} {...bind("identification_reference")} /><span className="mt-1 block text-xs text-ink-muted">A source-provided reference, such as an official ID or organization registration number. Leave blank if unavailable.</span></label>
          {form.entity_type === "Unknown" ? <details className="sm:col-span-2"><summary className="cursor-pointer text-sm font-medium text-ink-strong">Known contact details (optional)</summary><div className="mt-3 grid gap-3 sm:grid-cols-2"><label className="text-sm">Telephone<input className={inputClass} {...bind("telephone_number")} /></label><label className="text-sm">Email<input className={inputClass} type="email" {...bind("email")} /></label><label className="text-sm">Address<textarea rows={2} className={inputClass} {...bind("address")} /></label><label className="text-sm">Country / Region<input className={inputClass} {...bind("country_region")} /></label></div></details> : <><label className="text-sm">Telephone<input className={inputClass} {...bind("telephone_number")} /></label><label className="text-sm">Email<input className={inputClass} type="email" {...bind("email")} /></label><details className="sm:col-span-2"><summary className="cursor-pointer text-sm font-medium text-ink-strong">Additional profile details</summary><div className="mt-3 grid gap-3 sm:grid-cols-2"><label className="text-sm">Address<textarea rows={2} className={inputClass} {...bind("address")} /></label><label className="text-sm">Country / Region<input className={inputClass} {...bind("country_region")} /></label></div></details></>}
          <label className="text-sm sm:col-span-2">Bank account references, one per line<textarea rows={3} className={inputClass} {...bind("bank_account_references")} /></label>
          <label className="text-sm sm:col-span-2">Notes<textarea rows={3} className={inputClass} {...bind("notes")} /></label>
          <label className="text-sm sm:col-span-2">Reason for change<input className={inputClass} required minLength={5} {...bind("reason")} /></label>
          <div className="sm:col-span-2 flex gap-2"><button className={buttonPrimary} disabled={update.isPending}>{update.isPending ? "Saving profile…" : "Save profile"}</button><button type="button" className="rounded border px-3" onClick={() => setEditing(false)}>Cancel</button></div>
        </form></> : <div className="grid gap-3 sm:grid-cols-2"><div><div className="text-xs text-ink-muted">{entity.entity_type === "Organization" ? "Organization name" : entity.entity_type === "Unknown" ? "Known name or description" : "Full name"}</div><div>{entity.full_name ?? (sensitive ? "Not recorded" : "Restricted")}</div></div><div><div className="text-xs text-ink-muted">Alias</div><div>{entity.alias ?? (sensitive ? "Not recorded" : "Restricted")}</div></div><div><div className="text-xs text-ink-muted">Observed period</div><div>{entity.first_observed_date || entity.last_observed_date ? `${dateText(entity.first_observed_date)} to ${dateText(entity.last_observed_date)}` : "Not recorded"}</div></div>{Object.entries(entity.identifiers).filter(([k]) => !["Full Name", "Alias"].includes(k)).map(([kind, values]) => <div key={kind}><div className="text-xs text-ink-muted">{kind}</div><div className="break-all">{values.join(", ")}</div></div>)}{entity.notes && <div className="sm:col-span-2"><div className="text-xs text-ink-muted">Notes</div><div>{entity.notes}</div></div>}</div>}
      </Card>
      </div>
      <div id="entity-panel-identifiers" role="tabpanel" hidden={section !== "identifiers"}>
      {can("indicator.search") && <Card title="Identifiers">
        <p className="mb-3 text-sm text-ink-muted">These reusable values are associated with this profile and may also appear in other incident records. An association is historical information, not a finding of wrongdoing.</p>
        {entity.associated_indicators.length === 0 ? <EmptyState title="No reusable indicators linked" description="Identifiers entered in profile details remain there unless an authorized user links a reusable indicator." /> : <ul className="mb-4 divide-y divide-line">{entity.associated_indicators.map((item) => <li key={item.indicator_id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm"><span>{item.indicator_type}<span className="ml-2 text-ink-muted">{item.value}</span></span><Link className="text-brand underline" to={`/indicators/${item.indicator_id}`}>View history</Link></li>)}</ul>}
        {can("entity.edit") && can("indicator.create") && <div className="border-t border-line pt-4"><button type="button" className="rounded border px-3 py-2 text-sm" aria-expanded={showIdentifierForm} onClick={() => setShowIdentifierForm((value) => !value)}>{showIdentifierForm ? "Close identifier form" : "Link identifier"}</button>{showIdentifierForm && <form onSubmit={(event) => { event.preventDefault(); if (checkedIndicatorKey !== `${linkIndicatorType}:${linkIndicatorValue.trim()}`) indicatorCheck.mutate(); else linkIndicator.mutate(); }} className="mt-3 grid gap-3 sm:grid-cols-[minmax(150px,0.7fr)_minmax(200px,1fr)_auto]">
          <label className="text-sm">Identifier type<select className={inputClass} value={linkIndicatorType} onChange={(event) => { setLinkIndicatorType(event.target.value); setCheckedIndicatorKey(""); indicatorCheck.reset(); }}>{INDICATOR_TYPES.map((kind) => <option key={kind}>{kind}</option>)}</select></label>
          <label className="text-sm">Exact identifier value<input className={inputClass} autoComplete="off" required value={linkIndicatorValue} onChange={(event) => { setLinkIndicatorValue(event.target.value); setCheckedIndicatorKey(""); indicatorCheck.reset(); }} /></label>
          <button className={`${buttonPrimary} self-end`} disabled={indicatorCheck.isPending || linkIndicator.isPending}>{checkedIndicatorKey === `${linkIndicatorType}:${linkIndicatorValue.trim()}` ? (indicatorCheck.data?.indicator_id ? "Link existing indicator" : "Add and link indicator") : "Check for match"}</button>
          {checkedIndicatorKey === `${linkIndicatorType}:${linkIndicatorValue.trim()}` && <div className="text-xs text-ink-muted sm:col-span-3">{indicatorCheck.data?.found ? <><p>{indicatorCheck.data.indicator_id ? "An exact reusable indicator exists. Linking it will reuse that record." : "This exact value is already present on one or more profiles but has no reusable indicator record. Continuing will create one and associate it with the profiles listed below."}</p>{indicatorCheck.data.entities.length > 0 && <ul className="mt-1 list-inside list-disc">{indicatorCheck.data.entities.map((match) => <li key={match.id}>{match.entity_ref} · {match.entity_type}</li>)}</ul>}</> : <p>No exact match was found. Continuing will create a reusable indicator record and link it here.</p>}</div>}
          {indicatorNotice && <p role="status" className="text-sm text-success sm:col-span-3">{indicatorNotice}</p>}
        </form>}</div>}
      </Card>}
      </div>
      <div id="entity-panel-incidents" role="tabpanel" hidden={section !== "incidents"}>
      <Card title="Associated incidents">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2"><p className="text-xs text-ink-muted">Each association is specific to that incident and is not proof of wrongdoing.</p>{can("entity.edit") && <button type="button" className="rounded border px-3 py-2 text-sm" aria-expanded={showIncidentForm} onClick={() => setShowIncidentForm((value) => !value)}>{showIncidentForm ? "Close form" : "Add incident"}</button>}</div>
        {can("entity.edit") && showIncidentForm && <form onSubmit={(e) => { e.preventDefault(); associate.mutate(); }} className="mb-4 grid gap-2 rounded-md border border-line bg-surface-alt p-3 sm:grid-cols-4">
          <select className={inputClass} required value={incidentId} onChange={(e) => setIncidentId(e.target.value)}><option value="">Select incident</option>{incidents.data?.filter((i) => !entity.associations.some((association) => association.incident_id === i.id)).map((i) => <option key={i.id} value={i.id}>{i.incident_ref}</option>)}</select>
          <input className={inputClass} maxLength={100} placeholder="Role in this incident (optional)" value={linkRole} onChange={(e) => setLinkRole(e.target.value)} />
          <input className={inputClass} required maxLength={255} placeholder="Information source" value={linkSource} onChange={(e) => setLinkSource(e.target.value)} />
          <input className={inputClass} maxLength={255} placeholder="Evidence reference (optional)" value={linkEvidence} onChange={(e) => setLinkEvidence(e.target.value)} />
          <button className={`${buttonPrimary} sm:col-span-4 sm:justify-self-end`} disabled={associate.isPending}>Associate incident</button>
        </form>}
        {entity.associations.length === 0 ? <EmptyState title="No related incidents" description="This profile has no incident associations." /> : <div className="space-y-4">{entity.associations.map((a) => <div key={a.incident_id} className="rounded-md border border-line p-3"><div className="flex flex-wrap justify-between gap-2"><div><Link className="font-semibold text-ink-strong" to={`/incidents/${a.incident_id}`}>{a.incident_ref}</Link><div className="text-xs text-ink-muted">{a.detection_date} · {a.role ?? "Association"}</div></div><span className="rounded bg-surface-alt px-2 py-1 text-xs font-medium">{a.association_status}</span></div><div className="mt-2 text-xs text-ink-muted">Source: {a.source ?? "Not recorded"} · Evidence: {a.evidence_reference ?? "Not recorded"} · Confidence: {a.confidence ?? "Not assessed"}</div>
          {can("entity.edit") && <button type="button" className="mt-3 rounded border px-3 py-2 text-xs" aria-expanded={editingRelationshipId === a.incident_id} onClick={() => setEditingRelationshipId((id) => id === a.incident_id ? "" : a.incident_id)}>Edit role</button>}
          {can("entity.edit") && editingRelationshipId === a.incident_id && <form onSubmit={(e) => { e.preventDefault(); updateAssociationRole.mutate({ incidentId: a.incident_id, role: associationRoles[a.incident_id] ?? a.role ?? "", reason: associationRoleReasons[a.incident_id] ?? "" }); }} className="mt-3 grid gap-2 rounded-md border border-line bg-surface-alt p-3 sm:grid-cols-[1fr_1fr_auto]">
            <label className="text-xs text-ink-muted">Role in this incident<input className={`${inputClass} mt-1 text-sm text-ink`} maxLength={100} value={associationRoles[a.incident_id] ?? a.role ?? ""} onChange={(e) => setAssociationRoles({ ...associationRoles, [a.incident_id]: e.target.value })} placeholder="Optional; e.g. intermediary" /></label>
            <label className="text-xs text-ink-muted">Reason for correction<input className={`${inputClass} mt-1 text-sm text-ink`} required minLength={5} value={associationRoleReasons[a.incident_id] ?? ""} onChange={(e) => setAssociationRoleReasons({ ...associationRoleReasons, [a.incident_id]: e.target.value })} placeholder="Required; recorded in audit history" /></label>
            <button className="self-end rounded border px-3 py-2 text-sm" disabled={updateAssociationRole.isPending}>Save role</button>
          </form>}
          {can("entity.review") && <button type="button" className="mt-3 ml-2 rounded border px-3 py-2 text-xs" aria-expanded={reviewingRelationshipId === a.incident_id} onClick={() => setReviewingRelationshipId((id) => id === a.incident_id ? "" : a.incident_id)}>Review association</button>}
          {can("entity.review") && reviewingRelationshipId === a.incident_id && <form onSubmit={(e) => { e.preventDefault(); review.mutate(a.incident_id); }} className="mt-3 grid gap-2 rounded-md border border-line bg-surface-alt p-3 sm:grid-cols-5"><select className={inputClass} value={reviewStatus} onChange={(e) => setReviewStatus(e.target.value)}>{STATUSES.filter((s) => s !== a.association_status).map((s) => <option key={s}>{s}</option>)}</select><input className={inputClass} required minLength={5} placeholder="Review reason" value={reviewReason} onChange={(e) => setReviewReason(e.target.value)} /><input className={inputClass} required={reviewStatus === "Confirmed"} placeholder="Source" value={reviewSource} onChange={(e) => setReviewSource(e.target.value)} /><input className={inputClass} required={reviewStatus === "Confirmed"} placeholder="Evidence reference" value={reviewEvidence} onChange={(e) => setReviewEvidence(e.target.value)} /><div className="flex gap-2"><input className={inputClass} type="number" min="0" max="100" step="0.01" required={reviewStatus === "Confirmed"} placeholder="Confidence %" value={confidence} onChange={(e) => setConfidence(e.target.value)} /><button className="rounded border px-2 text-sm" disabled={review.isPending}>Review status</button></div></form>}
        </div>)}</div>}
      </Card>
      </div>
      <div id="entity-panel-history" role="tabpanel" hidden={section !== "history"}>
        <Card title="Relationship history">
          {entity.associations.some((association) => association.history.length > 0) ? <div className="space-y-3">{entity.associations.flatMap((association) => association.history.map((entry, index) => ({ association, entry, key: `${association.incident_id}-${entry.changed_at}-${index}` }))).map(({ association, entry, key }) => <article key={key} className="rounded-md border border-line p-3"><div className="flex flex-wrap justify-between gap-2"><Link className="font-medium text-brand underline" to={`/incidents/${association.incident_id}`}>{association.incident_ref}</Link><time className="text-xs text-ink-muted">{new Date(entry.changed_at).toLocaleString()}</time></div><p className="mt-1 text-sm"><span className="font-medium">{entry.previous_status ?? "Initial"} → {entry.new_status}</span> · {entry.changed_by}</p><p className="mt-1 text-sm text-ink-muted">{entry.reason}{entry.evidence_reference ? ` · Evidence: ${entry.evidence_reference}` : ""}</p></article>)}</div> : <EmptyState title="No association changes recorded" description="Relationship history will appear here when an association is reviewed or updated." />}
        </Card>
        {can("audit.view") && <Card title="Profile audit history"><p className="mb-3 text-sm text-ink-muted">Audit events record profile and relationship actions without displaying protected field values here.</p>{audit.isLoading ? <LoadingState label="Loading profile audit history" /> : audit.error ? <ErrorState message={errorMessage(audit.error)} onRetry={() => void audit.refetch()} /> : audit.data?.items.length ? <ul className="divide-y divide-line">{audit.data.items.map((item) => <li key={item.id} className="flex flex-wrap justify-between gap-2 py-2 text-sm"><span><strong>{item.action.replace(/_/g, " ")}</strong> · {item.actor ?? "System"}</span><time className="text-xs text-ink-muted">{new Date(item.occurred_at).toLocaleString()}</time></li>)}</ul> : <EmptyState title="No profile audit events" description="No audit events are recorded for this profile." />}<Link className="mt-3 inline-block text-sm text-brand underline" to={`/audit?search=${encodeURIComponent(entity.entity_ref)}`}>Open full Audit Trail</Link></Card>}
      </div>
    </div>;
  }

  return <div className="space-y-5">
    <PageHeader title="People & Organizations" description="Maintain reusable profiles for individuals, organizations, and unidentified parties linked to incidents. A profile association is not a finding of wrongdoing." actions={<div className="flex flex-wrap gap-2"><Link to="/intelligence?kind=entity" className="rounded-md border border-line px-3 py-2 text-sm font-medium text-ink">Historical search</Link>{canCreateEntity && <button aria-expanded={createOpen} className={buttonPrimary} onClick={() => { setForm(EMPTY); setCreateAssociationRole(""); setCreateOpen((v) => !v); }}>{createOpen ? "Close form" : "Add profile"}</button>}</div>} />
    {error && <ErrorState message={error} />}
    <Card title="Find a person or organization"><form onSubmit={(e) => { e.preventDefault(); setSearch(searchDraft.trim()); setPage(1); }} className="flex flex-wrap gap-2"><input className={`${inputClass} min-w-0 flex-1 sm:max-w-lg`} value={searchDraft} onChange={(e) => setSearchDraft(e.target.value)} placeholder={sensitive ? "Name, alias, identifier, or profile ID" : "Profile ID"} /><button className={buttonPrimary}>Search</button><button type="button" className="rounded border px-3" onClick={() => { setSearch(""); setSearchDraft(""); setPage(1); }}>Clear</button></form></Card>
    {createOpen && <Card title="Add person or organization"><p className="mb-3 text-sm text-ink-muted">Choose Unknown when the party has not been identified. A profile association records reported information; it does not establish wrongdoing.</p><form onSubmit={onCreate} className="grid gap-3 sm:grid-cols-2">
      <label className="text-sm">Entity type<select className={inputClass} {...bind("entity_type")}><option>Individual</option><option>Organization</option><option>Unknown</option></select></label>
      <label className="text-sm">{form.entity_type === "Organization" ? "Organization name" : form.entity_type === "Unknown" ? "Name or description (if known)" : "Full name"}<input className={inputClass} {...bind("full_name")} /></label>
      <label className="text-sm">Alias or trading name (optional)<input className={inputClass} {...bind("alias")} /></label>
      <label className="text-sm">{form.entity_type === "Organization" ? "Registration or other reference (optional)" : "Identification reference (optional)"}<input className={inputClass} {...bind("identification_reference")} /><span className="mt-1 block text-xs text-ink-muted">Use a source-provided reference, such as an official ID or organization registration number. Leave blank if unavailable.</span></label>
      {form.entity_type === "Unknown" ? <details className="sm:col-span-2"><summary className="cursor-pointer text-sm font-medium text-ink-strong">Known contact details (optional)</summary><div className="mt-3 grid gap-3 sm:grid-cols-2"><label className="text-sm">Telephone<input className={inputClass} {...bind("telephone_number")} /></label><label className="text-sm">Email<input className={inputClass} type="email" {...bind("email")} /></label><label className="text-sm">Address<textarea rows={2} className={inputClass} {...bind("address")} /></label><label className="text-sm">Country / Region<input className={inputClass} {...bind("country_region")} /></label></div></details> : <><label className="text-sm">Telephone<input className={inputClass} {...bind("telephone_number")} /></label><label className="text-sm">Email<input className={inputClass} type="email" {...bind("email")} /></label><details className="sm:col-span-2"><summary className="cursor-pointer text-sm font-medium text-ink-strong">Additional profile details</summary><div className="mt-3 grid gap-3 sm:grid-cols-2"><label className="text-sm">Bank account references, one per line<textarea rows={3} className={inputClass} {...bind("bank_account_references")} /></label><label className="text-sm">Address<textarea rows={2} className={inputClass} {...bind("address")} /></label><label className="text-sm">Country / Region<input className={inputClass} {...bind("country_region")} /></label><label className="text-sm">Notes<textarea rows={2} className={inputClass} {...bind("notes")} /></label></div></details></>}
      <details className="sm:col-span-2" open={!!createIncidentId}><summary className="cursor-pointer text-sm font-medium text-ink-strong">Link to an incident (optional)</summary><div className="mt-3 grid gap-3 sm:grid-cols-2"><select className={inputClass} value={createIncidentId} onChange={(event) => setCreateIncidentId(event.target.value)}><option value="">No incident selected</option>{sourceIncident.data && <option value={sourceIncident.data.id}>{sourceIncident.data.incident_ref}</option>}{incidents.data?.filter((i) => i.id !== sourceIncident.data?.id).map((i) => <option key={i.id} value={i.id}>{i.incident_ref}</option>)}</select>{createIncidentId && <><label className="text-sm">Role in this incident <span className="text-ink-muted">(optional)</span><input className={`${inputClass} mt-1`} maxLength={100} value={createAssociationRole} onChange={(event) => setCreateAssociationRole(event.target.value)} placeholder="For example: suspected perpetrator" /></label><label className="text-sm">Information source <span className="text-danger">*</span><input className={`${inputClass} mt-1`} name="source" required maxLength={255} placeholder="Where this association was reported" /></label><label className="text-sm">Evidence reference <span className="text-ink-muted">(optional)</span><input className={`${inputClass} mt-1`} name="evidence" maxLength={255} placeholder="Reference only; attachments not supported here" /></label></>}</div></details>
      <div className="sm:col-span-2 flex gap-2"><button className={buttonPrimary} disabled={create.isPending}>{create.isPending ? "Saving profile…" : "Save profile"}</button><button type="button" className="rounded border px-3" onClick={() => setCreateOpen(false)}>Cancel</button></div>
    </form></Card>}
    {list.isLoading ? <LoadingState label="Loading profiles" /> : list.error ? <ErrorState message={errorMessage(list.error)} onRetry={() => void list.refetch()} /> : list.data?.items.length === 0 ? <EmptyState title="No profiles found" description="Try another search or add a person or organization." /> : <Card title="People and organizations"><div className="overflow-x-auto"><table className="w-full min-w-[600px] text-left text-sm"><thead className="bg-surface-alt text-xs uppercase text-ink-muted"><tr>{["Profile", "Type", "Relationship status", "Incidents", "Observed period"].map((h) => <th key={h} className="px-3 py-3">{h}</th>)}</tr></thead><tbody>{list.data?.items.map((row) => <tr key={row.id} className="border-t border-line"><td className="px-3 py-3"><Link className="font-medium text-ink-strong underline" to={`/entities/${row.id}`}>{row.full_name ?? (sensitive ? row.entity_ref : "Restricted profile")}</Link><div className="text-xs text-ink-muted">{row.entity_ref}{row.alias ? ` · Alias: ${row.alias}` : ""}</div></td><td className="px-3 py-3">{row.entity_type}</td><td className="px-3 py-3">{row.association_status}</td><td className="px-3 py-3 tabular-nums">{row.incident_count}</td><td className="px-3 py-3">{row.first_observed_date || row.last_observed_date ? `${dateText(row.first_observed_date)} – ${dateText(row.last_observed_date)}` : "Not recorded"}</td></tr>)}</tbody></table></div>{list.data && <Pagination page={page} pageSize={PAGE_SIZE} total={list.data.total} onChange={setPage} />}</Card>}
  </div>;
}
