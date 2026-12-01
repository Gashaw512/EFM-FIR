import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { GitBranch, ListChecks, Pencil, Plus, Radio, ShieldCheck, Tags, Users, X } from "lucide-react";
import type { ReactNode } from "react";

import { EmptyState, ErrorState, inputClass, LoadingState, PageHeader, buttonPrimary, buttonSecondary } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { useAuth } from "../lib/auth";
import OrganizationAdmin from "./OrganizationAdmin";
import FraudTypeOwnershipPanel from "./FraudTypeOwnershipPanel";

interface RefItem {
  id: string;
  name: string;
  code?: string | null;
  description?: string | null;
  is_active: boolean;
  can_register?: boolean | null;
  subtype_count?: number | null;
  code_locked?: boolean | null;
  fraud_type_id?: string | null;
}
interface ManagedChannel { name: string; is_active: boolean }
type Section = "types" | "subtypes" | "channels" | "branches" | "workflow" | "departments";
type StatusFilter = "all" | "active" | "inactive";
type TypeForm = { name: string; code: string; description: string; primaryDepartmentId: string; supportingDepartmentIds: string[]; ownershipEffectiveFrom: string; ownershipReason: string; ownershipDirty: boolean };
type DepartmentChoice = { id: string; name: string; code: string; is_active: boolean };
type BranchForm = { name: string; code: string };
type ModalState =
  | { kind: "type"; id?: string; value: TypeForm; codeLocked: boolean }
  | { kind: "subtype"; id?: string; parentId: string; value: string }
  | { kind: "branch"; id?: string; value: BranchForm }
  | { kind: "channel"; originalName?: string; value: string; isActive: boolean };

const sections: { id: Section; label: string; icon: typeof Tags }[] = [
  { id: "types", label: "Fraud Incident Types", icon: Tags },
  { id: "subtypes", label: "Incident Subtypes", icon: GitBranch },
  { id: "channels", label: "Reporting Channels", icon: Radio },
  { id: "branches", label: "Responsible Branches", icon: ListChecks },
  { id: "workflow", label: "Controlled Workflow Values", icon: ShieldCheck },
  { id: "departments", label: "Departments & Membership", icon: Users },
];

function StatusBadge({ active }: { active: boolean }) {
  return <span className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-medium ${active ? "bg-success/10 text-success" : "bg-surface-alt text-ink-muted"}`}>
    <span className={`h-1.5 w-1.5 rounded-full ${active ? "bg-success" : "bg-ink-muted"}`} />{active ? "Active" : "Inactive"}
  </span>;
}

function OwnershipSummary({ typeId, onEdit, view }: { typeId: string; onEdit: () => void; view: "primary" | "supporting" }) {
  const ownership = useQuery({ queryKey: ["fraud-type-ownership", typeId], queryFn: async () => (await api.get<any>(`/organization/fraud-types/${typeId}/ownership`)).data });
  if (ownership.isLoading) return <span className="text-xs text-ink-muted">Loading…</span>;
  if (ownership.error) return <button type="button" className="text-xs text-danger underline" onClick={() => void ownership.refetch()}>Retry ownership</button>;
  const data = ownership.data;
  const status = data?.needs_review ? "Needs review" : data?.primary_department_name ? "Configured" : "Not configured";
  if (view === "primary") return <span className="text-xs font-medium text-ink-strong">{data?.needs_review ? "Conflicting legacy mappings" : data?.primary_department_name ?? "Not configured"}</span>;
  return <div className="min-w-40 text-xs">{data?.supporting_departments?.length ? <div className="font-medium text-ink-strong">{data.supporting_departments.map((item: any) => item.name).join(" · ")}</div> : <div className="text-ink-muted">None configured</div>}<div className={`mt-1 inline-block rounded px-1.5 py-0.5 ${status === "Needs review" ? "bg-warning/10 text-warning" : status === "Configured" ? "bg-success/10 text-success" : "bg-surface-alt text-ink-muted"}`}>{status}</div>{data?.needs_review && <p className="mt-1 max-w-52 text-warning">Legacy mappings are preserved. Record a new effective mapping to resolve.</p>}<button type="button" className="ml-2 font-medium text-brand underline" onClick={onEdit}>{data?.needs_review ? "Review" : "Edit"}</button></div>;
}

function FilterControls({ query, setQuery, status, setStatus, placeholder }: {
  query: string; setQuery: (value: string) => void; status: StatusFilter; setStatus: (value: StatusFilter) => void; placeholder: string;
}) {
  return <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
    <input className={`${inputClass} sm:max-w-sm`} type="search" value={query} onChange={(event) => setQuery(event.target.value)} placeholder={placeholder} aria-label={placeholder} />
    <label className="sr-only" htmlFor="reference-status-filter">Filter by status</label>
    <select id="reference-status-filter" className={`${inputClass} sm:w-44`} value={status} onChange={(event) => setStatus(event.target.value as StatusFilter)}>
      <option value="all">All statuses</option><option value="active">Active</option><option value="inactive">Inactive</option>
    </select>
  </div>;
}

function Dialog({ title, description, onClose, children }: { title: string; description: string; onClose: () => void; children: ReactNode }) {
  return <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
    <section role="dialog" aria-modal="true" aria-labelledby="reference-dialog-title" className="max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-lg border border-line bg-white shadow-xl">
      <header className="flex items-start justify-between gap-4 border-b border-line px-5 py-4">
        <div><h2 id="reference-dialog-title" className="text-lg font-semibold text-ink-strong">{title}</h2><p className="mt-1 text-sm text-ink-muted">{description}</p></div>
        <button type="button" className="rounded p-1 text-ink-muted hover:bg-surface-alt" aria-label="Close dialog" onClick={onClose}><X size={18} /></button>
      </header>
      <div className="p-5">{children}</div>
    </section>
  </div>;
}

export default function ReferenceData() {
  const qc = useQueryClient();
  const [searchParams, setSearchParams] = useSearchParams();
  const { can } = useAuth();
  const requestedSection = searchParams.get("section") as Section | null;
  const availableSections = sections.filter((item) => item.id === "departments" ? can("department.manage") || can("department.membership.manage") : can("reference.manage"));
  const initialSection = availableSections.some((item) => item.id === requestedSection) ? requestedSection! : can("reference.manage") ? "types" : "departments";
  const [section, setSection] = useState<Section>(initialSection);
  const [ownershipType, setOwnershipType] = useState<RefItem | null>(null);
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("active");
  const [modal, setModal] = useState<ModalState | null>(null);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [busy, setBusy] = useState(false);
  const [departmentSearch, setDepartmentSearch] = useState("");

  const shouldLoadReferences = can("reference.manage") && section !== "departments";
  const types = useQuery({ queryKey: ["ref-types", "admin"], queryFn: async () => (await api.get<RefItem[]>("/reference/fraud-types", { params: { include_inactive: true } })).data, enabled: shouldLoadReferences });
  const departments = useQuery({ queryKey: ["organization-departments", "ownership"], queryFn: async () => (await api.get<DepartmentChoice[]>("/organization/departments")).data, enabled: shouldLoadReferences && section === "types" });
  const branches = useQuery({ queryKey: ["ref-branches", "admin"], queryFn: async () => (await api.get<RefItem[]>("/reference/branches", { params: { include_inactive: true } })).data, enabled: shouldLoadReferences });
  const channels = useQuery({ queryKey: ["ref-channels", "admin"], queryFn: async () => (await api.get<{ values: ManagedChannel[] }>("/reference/channels/manage")).data.values, enabled: shouldLoadReferences });
  const statuses = useQuery({ queryKey: ["ref-statuses", "admin"], queryFn: async () => (await api.get<RefItem[]>("/reference/statuses")).data, enabled: shouldLoadReferences });

  const subtypes = useQuery({
    queryKey: ["ref-subtypes", "admin"],
    queryFn: async () => (await api.get<RefItem[]>("/reference/fraud-subtypes", { params: { include_inactive: true } })).data,
    enabled: shouldLoadReferences,
  });
  const loadError = types.error ?? subtypes.error ?? branches.error ?? channels.error ?? statuses.error ?? departments.error;
  const isLoading = types.isLoading || subtypes.isLoading || branches.isLoading || channels.isLoading || statuses.isLoading || departments.isLoading;

  const invalidate = async (...keys: (string | readonly unknown[])[]) => Promise.all(keys.map((key) => qc.invalidateQueries({ queryKey: Array.isArray(key) ? key : [key] })));
  const save = async (action: () => Promise<unknown>, keys: (string | readonly unknown[])[], message: string) => {
    setError(""); setSuccess(""); setBusy(true);
    try { await action(); await invalidate(...keys); setSuccess(message); setModal(null); }
    catch (cause) { setError(errorMessage(cause)); }
    finally { setBusy(false); }
  };
  const matchesStatus = (active: boolean) => statusFilter === "all" || (statusFilter === "active" ? active : !active);
  const normalizedQuery = query.trim().toLocaleLowerCase();
  const visibleTypes = useMemo(() => (types.data ?? []).filter((item) => matchesStatus(item.is_active) && `${item.name} ${item.code ?? ""} ${item.description ?? ""}`.toLocaleLowerCase().includes(normalizedQuery)), [types.data, statusFilter, normalizedQuery]);
  const visibleBranches = useMemo(() => (branches.data ?? []).filter((item) => matchesStatus(item.is_active) && `${item.name} ${item.code ?? ""}`.toLocaleLowerCase().includes(normalizedQuery)), [branches.data, statusFilter, normalizedQuery]);
  const visibleChannels = useMemo(() => (channels.data ?? []).filter((item) => matchesStatus(item.is_active) && item.name.toLocaleLowerCase().includes(normalizedQuery)), [channels.data, statusFilter, normalizedQuery]);
  const visibleSubtypes = useMemo(() => (subtypes.data ?? []).filter((item) => matchesStatus(item.is_active) && item.name.toLocaleLowerCase().includes(normalizedQuery)), [subtypes.data, statusFilter, normalizedQuery]);

  const openCreate = () => {
    if (section === "types") setModal({ kind: "type", value: { name: "", code: "", description: "", primaryDepartmentId: "", supportingDepartmentIds: [], ownershipEffectiveFrom: new Date(Date.now() + 86400000).toISOString().slice(0, 10), ownershipReason: "", ownershipDirty: false }, codeLocked: false });
    if (section === "subtypes") setModal({ kind: "subtype", parentId: "", value: "" });
    if (section === "channels") setModal({ kind: "channel", value: "", isActive: true });
    if (section === "branches") setModal({ kind: "branch", value: { name: "", code: "" } });
  };

  const saveType = () => {
    if (!modal || modal.kind !== "type") return;
    const body = { name: modal.value.name.trim(), code: modal.codeLocked ? undefined : modal.value.code.trim().toUpperCase(), description: modal.value.description.trim() || null };
    if (modal.value.supportingDepartmentIds.length && !modal.value.primaryDepartmentId) { setError("Choose a primary department before adding supporting departments."); return; }
    void save(async () => {
      const result = modal.id ? await api.patch(`/reference/fraud-types/${modal.id}`, body) : await api.post<RefItem>("/reference/fraud-types", body);
      const typeId = modal.id ?? result.data.id;
      if (modal.value.ownershipDirty && modal.value.primaryDepartmentId) await api.put(`/organization/fraud-types/${typeId}/ownership`, { primary_department_id: modal.value.primaryDepartmentId, supporting_department_ids: modal.value.supportingDepartmentIds, effective_from: modal.value.ownershipEffectiveFrom, reason: modal.value.ownershipReason });
      return result;
    }, [["ref-types", "admin"], ["ref-types"], ["organization-departments"], ["fraud-type-ownership"]], modal.id ? "Incident type and ownership updated." : "Incident type added.");
  };
  const openTypeEditor = async (item: RefItem) => {
    setError("");
    try {
      const ownership = (await api.get<any>(`/organization/fraud-types/${item.id}/ownership`)).data;
      setModal({ kind: "type", id: item.id, value: { name: item.name, code: item.code ? `WEG-${item.code.replace(/^WEG-/, "")}` : "", description: item.description ?? "", primaryDepartmentId: ownership.needs_review ? "" : ownership.primary_department_id ?? "", supportingDepartmentIds: ownership.needs_review ? [] : (ownership.supporting_departments ?? []).map((row: DepartmentChoice) => row.id), ownershipEffectiveFrom: new Date(Date.now() + 86400000).toISOString().slice(0, 10), ownershipReason: "", ownershipDirty: false }, codeLocked: Boolean(item.code_locked) });
    } catch (cause) { setError(`Could not load current ownership: ${errorMessage(cause)}`); }
  };
  const saveSubtype = () => {
    if (!modal || modal.kind !== "subtype") return;
    const request = modal.id ? api.patch(`/reference/fraud-subtypes/${modal.id}`, { name: modal.value.trim(), fraud_type_id: modal.parentId || null }) : api.post("/reference/fraud-subtypes", { fraud_type_id: modal.parentId || null, name: modal.value.trim() });
    void save(() => request, [["ref-subtypes", "admin"], ["ref-subtypes"]], modal.id ? "Subtype updated." : "Subtype added.");
  };
  const saveBranch = () => {
    if (!modal || modal.kind !== "branch") return;
    const body = { name: modal.value.name.trim(), code: modal.value.code.trim() || null };
    const request = modal.id ? api.patch(`/reference/branches/${modal.id}`, body) : api.post("/reference/branches", body);
    void save(() => request, [["ref-branches", "admin"], ["ref-branches"], ["incident-branches"]], modal.id ? "Branch updated." : "Branch added.");
  };
  const saveChannel = () => {
    if (!modal || modal.kind !== "channel") return;
    const name = modal.value.trim();
    const current = channels.data ?? [];
    const exists = current.some((item) => item.name.toLocaleLowerCase() === name.toLocaleLowerCase() && item.name !== modal.originalName);
    if (exists) { setError("A reporting channel with this name already exists."); return; }
    const next = current.filter((item) => item.name !== modal.originalName);
    next.push({ name, is_active: modal.isActive });
    void save(() => api.put("/reference/channels/manage", { values: next }), [["ref-channels", "admin"], ["ref-channels"], ["incident-channels"]], modal.originalName ? "Reporting channel updated." : "Reporting channel added.");
  };
  const toggleActive = async (item: RefItem, kind: "type" | "subtype" | "branch") => {
    const label = kind === "type" ? "incident type" : kind === "subtype" ? "subtype" : "branch";
    const next = !item.is_active;
    if (!next && !window.confirm(`Deactivate “${item.name}”? It will no longer be offered for new incidents. Historical incident records remain unchanged.`)) return;
    const endpoint = kind === "type" ? `/reference/fraud-types/${item.id}` : kind === "subtype" ? `/reference/fraud-subtypes/${item.id}` : `/reference/branches/${item.id}`;
    const keys: (string | readonly unknown[])[] = kind === "type" ? [["ref-types", "admin"], ["ref-types"], ["incident-categories"]] : kind === "subtype" ? [["ref-subtypes", "admin"], ["ref-subtypes"]] : [["ref-branches", "admin"], ["ref-branches"], ["incident-branches"]];
    await save(() => api.patch(endpoint, { is_active: next }), keys, `${label[0].toUpperCase()}${label.slice(1)} ${next ? "reactivated" : "deactivated"}; historical records are unchanged.`);
  };
  const toggleChannel = async (item: ManagedChannel) => {
    const next = !item.is_active;
    if (!next && !window.confirm(`Deactivate “${item.name}”? It will no longer be offered for new incidents. Historical incident records remain unchanged.`)) return;
    const nextRows = (channels.data ?? []).map((row) => row.name === item.name ? { ...row, is_active: next } : row);
    await save(() => api.put("/reference/channels/manage", { values: nextRows }), [["ref-channels", "admin"], ["ref-channels"], ["incident-channels"]], `Reporting channel ${next ? "reactivated" : "deactivated"}; historical records are unchanged.`);
  };

  if (isLoading) return <LoadingState label="Loading reference data" />;
  if (loadError) return <ErrorState message={errorMessage(loadError)} onRetry={() => { void types.refetch(); void subtypes.refetch(); void branches.refetch(); void channels.refetch(); void statuses.refetch(); }} />;

  const currentSection = availableSections.find((item) => item.id === section) ?? availableSections[0];

  return <div className="space-y-5">
    <PageHeader title={can("reference.manage") ? "Reference Data" : "Departments"} description={can("reference.manage") ? "Maintain approved incident types, department ownership and other controlled values." : "Maintain departments and existing user memberships."} />
    {error && <ErrorState message={error} />}
    {success && <p role="status" className="rounded-md border border-success/30 bg-success/5 p-3 text-sm text-success">{success}</p>}

    <div className="border-b border-line">
      <nav aria-label="Reference data sections" className="flex gap-1 overflow-x-auto">
        {availableSections.map(({ id, label, icon: Icon }) => <button key={id} type="button" role="tab" aria-selected={section === id} onClick={() => { setSection(id); setSearchParams(id === "types" ? {} : { section: id }); setQuery(""); setStatusFilter("active"); setError(""); }} className={`inline-flex shrink-0 items-center gap-2 border-b-2 px-3 py-3 text-sm font-medium ${section === id ? "border-brand text-ink-strong" : "border-transparent text-ink-muted hover:text-ink"}`}>
          <Icon size={16} aria-hidden />{label}
        </button>)}
      </nav>
    </div>

    <section role="tabpanel" aria-label={currentSection.label} className="space-y-4">
      {section === "departments" ? <OrganizationAdmin embedded /> : <>
      <div className="flex flex-col justify-between gap-3 md:flex-row md:items-start">
        <div><h2 className="text-lg font-semibold text-ink-strong">{currentSection.label}</h2><p className="mt-1 max-w-3xl text-sm text-ink-muted">{section === "types" ? "Configure approved incident types and their ID prefixes. Codes cannot be changed after an ID has been issued." : section === "subtypes" ? "Manage subtypes independently. Linking an incident type is optional." : section === "channels" ? "Maintain the channel choices available during registration. Deactivated channels remain available for historical display." : section === "branches" ? "Maintain responsible branch choices. Historical incidents retain their original branch reference." : "Review application-controlled values. Severity and incident statuses are governed by the approved workflow."}</p></div>
        {section !== "workflow" && <button type="button" className={buttonPrimary} onClick={openCreate}><Plus size={16} aria-hidden /><AddLabel section={section} /></button>}
      </div>

      {section !== "workflow" && <FilterControls query={query} setQuery={setQuery} status={statusFilter} setStatus={setStatusFilter} placeholder={`Search ${section === "types" ? "incident types or codes" : section === "subtypes" ? "subtypes" : section === "channels" ? "channels" : "branches"}`} />}

      {section === "types" && <div className="overflow-hidden rounded-lg border border-line bg-white">
        {visibleTypes.length ? <div className="overflow-x-auto"><table className="w-full min-w-[1120px] text-left text-sm"><thead className="bg-surface-alt text-xs uppercase tracking-wide text-ink-muted"><tr><th className="px-4 py-3">Fraud incident type</th><th className="px-4 py-3">Approved ID code</th><th className="px-4 py-3 text-center">Subtypes</th><th className="px-4 py-3">Primary department</th><th className="px-4 py-3">Supporting departments / mapping status</th><th className="px-4 py-3">Type status</th><th className="px-4 py-3 text-right">Actions</th></tr></thead><tbody>{visibleTypes.map((item) => <tr key={item.id} className="border-t border-line"><td className="px-4 py-3"><div className="font-medium text-ink-strong">{item.name}</div>{item.description && <div className="mt-0.5 max-w-md truncate text-xs text-ink-muted" title={item.description}>{item.description}</div>}</td><td className="px-4 py-3">{item.code ? <code className="rounded bg-surface-alt px-2 py-1 text-xs font-semibold text-ink-strong">WEG-{item.code.replace(/^WEG-/, "")}</code> : <span className="font-medium text-warning">Not configured</span>}</td><td className="px-4 py-3 text-center tabular-nums">{item.subtype_count ?? 0}</td><td className="px-4 py-3"><OwnershipSummary typeId={item.id} view="primary" onEdit={() => setOwnershipType(item)} /></td><td className="px-4 py-3"><OwnershipSummary typeId={item.id} view="supporting" onEdit={() => setOwnershipType(item)} /></td><td className="px-4 py-3"><StatusBadge active={item.is_active} />{!item.code && item.is_active && <span className="ml-2 text-xs text-warning">Cannot register</span>}</td><td className="px-4 py-3"><div className="flex justify-end gap-2"><button type="button" className="rounded border border-line p-2 hover:bg-surface-alt" aria-label={`Edit ${item.name}`} onClick={() => void openTypeEditor(item)}><Pencil size={15} /></button><button type="button" className="rounded border border-line px-3 py-2 text-xs hover:bg-surface-alt" disabled={busy} onClick={() => void toggleActive(item, "type")}>{item.is_active ? "Deactivate" : "Reactivate"}</button></div></td></tr>)}</tbody></table></div> : <EmptyState title="No incident types match" description="Try another search or status filter, or add an approved incident type." />}
      </div>}
      {section === "types" && ownershipType && <FraudTypeOwnershipPanel key={ownershipType.id} type={ownershipType} onClose={() => setOwnershipType(null)} />}

      {section === "subtypes" && <div className="overflow-hidden rounded-lg border border-line bg-white">{subtypes.isLoading ? <LoadingState label="Loading subtypes" /> : visibleSubtypes.length ? <div className="overflow-x-auto"><table className="w-full min-w-[680px] text-left text-sm"><thead className="bg-surface-alt text-xs uppercase tracking-wide text-ink-muted"><tr><th className="px-4 py-3">Subtype</th><th className="px-4 py-3">Optional incident type</th><th className="px-4 py-3">Status</th><th className="px-4 py-3 text-right">Actions</th></tr></thead><tbody>{visibleSubtypes.map((item) => <tr key={item.id} className="border-t border-line"><td className="px-4 py-3 font-medium text-ink-strong">{item.name}</td><td className="px-4 py-3 text-ink-muted">{types.data?.find((type) => type.id === item.fraud_type_id)?.name ?? "Independent"}</td><td className="px-4 py-3"><StatusBadge active={item.is_active} /></td><td className="px-4 py-3"><div className="flex justify-end gap-2"><button type="button" className="rounded border border-line p-2 hover:bg-surface-alt" aria-label={`Edit ${item.name}`} onClick={() => setModal({ kind: "subtype", id: item.id, parentId: item.fraud_type_id ?? "", value: item.name })}><Pencil size={15} /></button><button type="button" className="rounded border border-line px-3 py-2 text-xs hover:bg-surface-alt" disabled={busy} onClick={() => void toggleActive(item, "subtype")}>{item.is_active ? "Deactivate" : "Reactivate"}</button></div></td></tr>)}</tbody></table></div> : <EmptyState title="No subtypes match" description="Add a subtype or adjust the search and status filter." />}</div>}

      {section === "channels" && <div className="overflow-hidden rounded-lg border border-line bg-white">{visibleChannels.length ? <div className="overflow-x-auto"><table className="w-full min-w-[580px] text-left text-sm"><thead className="bg-surface-alt text-xs uppercase tracking-wide text-ink-muted"><tr><th className="px-4 py-3">Reporting channel</th><th className="px-4 py-3">Status</th><th className="px-4 py-3 text-right">Actions</th></tr></thead><tbody>{visibleChannels.map((item) => <tr key={item.name} className="border-t border-line"><td className="px-4 py-3 font-medium text-ink-strong">{item.name}</td><td className="px-4 py-3"><StatusBadge active={item.is_active} /></td><td className="px-4 py-3"><div className="flex justify-end gap-2"><button type="button" className="rounded border border-line p-2 hover:bg-surface-alt" aria-label={`Edit ${item.name}`} onClick={() => setModal({ kind: "channel", originalName: item.name, value: item.name, isActive: item.is_active })}><Pencil size={15} /></button><button type="button" className="rounded border border-line px-3 py-2 text-xs hover:bg-surface-alt" disabled={busy} onClick={() => void toggleChannel(item)}>{item.is_active ? "Deactivate" : "Reactivate"}</button></div></td></tr>)}</tbody></table></div> : <EmptyState title="No reporting channels match" description="Add a channel or adjust the search and status filter." />}</div>}

      {section === "branches" && <div className="overflow-hidden rounded-lg border border-line bg-white">{visibleBranches.length ? <div className="overflow-x-auto"><table className="w-full min-w-[680px] text-left text-sm"><thead className="bg-surface-alt text-xs uppercase tracking-wide text-ink-muted"><tr><th className="px-4 py-3">Branch name</th><th className="px-4 py-3">Branch code</th><th className="px-4 py-3">Status</th><th className="px-4 py-3 text-right">Actions</th></tr></thead><tbody>{visibleBranches.map((item) => <tr key={item.id} className="border-t border-line"><td className="px-4 py-3 font-medium text-ink-strong">{item.name}</td><td className="px-4 py-3 text-ink-muted">{item.code || "Not provided"}</td><td className="px-4 py-3"><StatusBadge active={item.is_active} /></td><td className="px-4 py-3"><div className="flex justify-end gap-2"><button type="button" className="rounded border border-line p-2 hover:bg-surface-alt" aria-label={`Edit ${item.name}`} onClick={() => setModal({ kind: "branch", id: item.id, value: { name: item.name, code: item.code ?? "" } })}><Pencil size={15} /></button><button type="button" className="rounded border border-line px-3 py-2 text-xs hover:bg-surface-alt" disabled={busy} onClick={() => void toggleActive(item, "branch")}>{item.is_active ? "Deactivate" : "Reactivate"}</button></div></td></tr>)}</tbody></table></div> : <EmptyState title="No branches match" description="Add an approved responsible branch or adjust the search and status filter." />}</div>}

      {section === "workflow" && <div className="grid gap-4 lg:grid-cols-2">
        <section className="rounded-lg border border-line bg-white"><div className="border-b border-line px-4 py-3"><h3 className="font-semibold text-ink-strong">Severity</h3><p className="mt-1 text-xs text-ink-muted">Controlled values used in incident registration; this page does not change them.</p></div><ul className="divide-y divide-line">{["Low", "Medium", "High", "Critical"].map((value) => <li key={value} className="flex items-center justify-between px-4 py-3 text-sm"><span>{value}</span><span className="text-xs text-ink-muted">Application controlled</span></li>)}</ul></section>
        <section className="rounded-lg border border-line bg-white"><div className="border-b border-line px-4 py-3"><h3 className="font-semibold text-ink-strong">Incident statuses</h3><p className="mt-1 text-xs text-ink-muted">Status values support the approved incident lifecycle and are not editable here.</p></div>{statuses.data?.length ? <ul className="divide-y divide-line">{statuses.data.map((item) => <li key={item.id} className="flex items-center justify-between px-4 py-3 text-sm"><span>{item.name}</span><span className="text-xs text-ink-muted">Controlled workflow</span></li>)}</ul> : <EmptyState title="No active statuses returned" description="Status values are managed by the application workflow." />}</section>
      </div>}
      </>}
    </section>

    {modal && <Dialog title={dialogTitle(modal)} description={dialogDescription(modal)} onClose={() => { if (!busy) setModal(null); }}>
      {modal.kind === "type" && <form className="space-y-4" onSubmit={(event) => { event.preventDefault(); saveType(); }}>
        <label className="block text-sm font-medium text-ink-strong">Incident type name <span className="text-danger">*</span><input autoFocus className={`${inputClass} mt-1 font-normal`} maxLength={150} required value={modal.value.name} onChange={(event) => setModal({ ...modal, value: { ...modal.value, name: event.target.value } })} /></label>
        <label className="block text-sm font-medium text-ink-strong">Approved ID code {!modal.id && <span className="text-danger">*</span>}
          <input className={`${inputClass} mt-1 font-mono font-normal ${modal.codeLocked ? "bg-surface-alt text-ink-muted" : ""}`} maxLength={14} pattern="(WEG-)?[A-Za-z0-9]{2,10}" title="Enter the approved code, such as WEG-GC." required={!modal.id} disabled={modal.codeLocked} value={modal.value.code} onChange={(event) => setModal({ ...modal, value: { ...modal.value, code: event.target.value.toUpperCase() } })} placeholder="For example WEG-GC" />
          <span className="mt-1 block text-xs text-ink-muted">The code forms the Incident Registry ID prefix. Example: WEG-GC-001. The sequence is assigned permanently when an incident is saved; this field does not reserve a number.</span>
          {modal.codeLocked && <span className="mt-2 block rounded border border-warning/30 bg-warning/5 p-2 text-xs text-ink">This code is locked because an incident ID has already been issued for this type. Renaming the type will not change historical IDs.</span>}
        </label>
        <label className="block text-sm font-medium text-ink-strong">Description <span className="font-normal text-ink-muted">(optional)</span><textarea className={`${inputClass} mt-1 font-normal`} maxLength={2000} rows={3} value={modal.value.description} onChange={(event) => setModal({ ...modal, value: { ...modal.value, description: event.target.value } })} /></label>
        <fieldset className="rounded border border-line p-3"><legend className="px-1 text-sm font-medium">Department ownership (optional)</legend><p className="mb-2 text-xs text-ink-muted">Set primary and supporting responsibility now or configure it later. Changes use the same effective-dated ownership history.</p>{departments.isLoading ? <LoadingState label="Loading active departments" /> : departments.error ? <ErrorState message={errorMessage(departments.error)} onRetry={() => void departments.refetch()} /> : <><input type="search" className={`${inputClass} mb-2`} placeholder="Search active departments" aria-label="Search departments" value={departmentSearch} onChange={(event) => setDepartmentSearch(event.target.value)} /><label className="block text-xs font-medium">Primary department<select className={`${inputClass} mt-1 font-normal`} value={modal.value.primaryDepartmentId} onChange={(event) => setModal({ ...modal, value: { ...modal.value, primaryDepartmentId: event.target.value, supportingDepartmentIds: modal.value.supportingDepartmentIds.filter((id) => id !== event.target.value), ownershipDirty: true } })}><option value="">No department association</option>{(departments.data ?? []).filter((item) => item.is_active && item.name.toLocaleLowerCase().includes(departmentSearch.trim().toLocaleLowerCase())).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label><div className="mt-3"><p className="text-xs font-medium">Supporting departments (optional)</p><div className="mt-1 max-h-32 space-y-1 overflow-y-auto rounded border border-line p-2">{(departments.data ?? []).filter((item) => item.is_active && item.id !== modal.value.primaryDepartmentId && item.name.toLocaleLowerCase().includes(departmentSearch.trim().toLocaleLowerCase())).map((item) => <label key={item.id} className="flex items-center gap-2 text-sm"><input type="checkbox" checked={modal.value.supportingDepartmentIds.includes(item.id)} onChange={(event) => setModal({ ...modal, value: { ...modal.value, supportingDepartmentIds: event.target.checked ? [...modal.value.supportingDepartmentIds, item.id] : modal.value.supportingDepartmentIds.filter((id) => id !== item.id), ownershipDirty: true } })} />{item.name}</label>)}{!(departments.data ?? []).some((item) => item.is_active && item.id !== modal.value.primaryDepartmentId) && <p className="text-xs text-ink-muted">No other active departments available.</p>}</div></div>{modal.value.ownershipDirty && modal.value.primaryDepartmentId && <div className="mt-3 grid gap-2 sm:grid-cols-2"><label className="text-xs font-medium">Effective from<input required type="date" className={`${inputClass} mt-1`} value={modal.value.ownershipEffectiveFrom} onChange={(event) => setModal({ ...modal, value: { ...modal.value, ownershipEffectiveFrom: event.target.value } })} /></label><label className="text-xs font-medium">Reason for ownership change<input required minLength={5} maxLength={500} className={`${inputClass} mt-1`} value={modal.value.ownershipReason} onChange={(event) => setModal({ ...modal, value: { ...modal.value, ownershipReason: event.target.value } })} /></label></div>}{modal.value.ownershipDirty && !modal.value.primaryDepartmentId && <p className="mt-2 text-xs text-warning">Ownership is not cleared by leaving this optional field empty. Use the ownership history panel to record a valid successor mapping before ending a current primary assignment.</p>}</>}</fieldset>
        <ModalActions busy={busy} onCancel={() => setModal(null)} />
      </form>}
      {modal.kind === "subtype" && <form className="space-y-4" onSubmit={(event) => { event.preventDefault(); saveSubtype(); }}>
        <label className="block text-sm font-medium text-ink-strong">Incident type <span className="font-normal text-ink-muted">(optional)</span><select className={`${inputClass} mt-1 font-normal`} value={modal.parentId} onChange={(event) => setModal({ ...modal, parentId: event.target.value })}><option value="">Independent subtype</option>{(types.data ?? []).filter((type) => type.is_active).map((type) => <option key={type.id} value={type.id}>{type.name}</option>)}</select></label>
        <label className="block text-sm font-medium text-ink-strong">Subtype name <span className="text-danger">*</span><input autoFocus className={`${inputClass} mt-1 font-normal`} maxLength={150} required value={modal.value} onChange={(event) => setModal({ ...modal, value: event.target.value })} /></label>
        <ModalActions busy={busy} onCancel={() => setModal(null)} />
      </form>}
      {modal.kind === "branch" && <form className="space-y-4" onSubmit={(event) => { event.preventDefault(); saveBranch(); }}>
        <label className="block text-sm font-medium text-ink-strong">Branch name <span className="text-danger">*</span><input autoFocus className={`${inputClass} mt-1 font-normal`} maxLength={200} required value={modal.value.name} onChange={(event) => setModal({ ...modal, value: { ...modal.value, name: event.target.value } })} /></label>
        <label className="block text-sm font-medium text-ink-strong">Branch code <span className="font-normal text-ink-muted">(optional)</span><input className={`${inputClass} mt-1 font-normal`} maxLength={50} value={modal.value.code} onChange={(event) => setModal({ ...modal, value: { ...modal.value, code: event.target.value } })} /></label>
        <ModalActions busy={busy} onCancel={() => setModal(null)} />
      </form>}
      {modal.kind === "channel" && <form className="space-y-4" onSubmit={(event) => { event.preventDefault(); saveChannel(); }}>
        <label className="block text-sm font-medium text-ink-strong">Reporting channel <span className="text-danger">*</span><input autoFocus className={`${inputClass} mt-1 font-normal`} maxLength={100} required value={modal.value} onChange={(event) => setModal({ ...modal, value: event.target.value })} /></label>
        {modal.originalName && <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={modal.isActive} onChange={(event) => setModal({ ...modal, isActive: event.target.checked })} />Active for new registrations</label>}
        <p className="text-xs text-ink-muted">Changing or deactivating a channel affects future selections only. Historical incident channel text is retained.</p>
        <ModalActions busy={busy} onCancel={() => setModal(null)} />
      </form>}
    </Dialog>}
  </div>;
}

function AddLabel({ section }: { section: Section }) {
  if (section === "types") return <>Add incident type</>;
  if (section === "subtypes") return <>Add subtype</>;
  if (section === "channels") return <>Add channel</>;
  return <>Add branch</>;
}

function dialogTitle(modal: ModalState) {
  const isEdit = ("id" in modal && Boolean(modal.id)) || ("originalName" in modal && Boolean(modal.originalName));
  const action = isEdit ? "Edit" : "Add";
  if (modal.kind === "type") return `${action} incident type`;
  if (modal.kind === "subtype") return `${action} subtype`;
  if (modal.kind === "branch") return `${action} responsible branch`;
  return `${action} reporting channel`;
}

function dialogDescription(modal: ModalState) {
  if (modal.kind === "type") return "Use the approved business name and registry code. Changes are recorded in the audit trail.";
  if (modal.kind === "subtype") return "The incident type link is optional. Historical incident selections remain unchanged.";
  if (modal.kind === "branch") return "Branch code is optional. A branch referenced by historical incidents cannot be renamed.";
  return "Maintain one channel value. Existing incident records retain their saved channel.";
}

function ModalActions({ busy, onCancel }: { busy: boolean; onCancel: () => void }) {
  return <div className="flex justify-end gap-2 border-t border-line pt-4"><button type="button" className={buttonSecondary} disabled={busy} onClick={onCancel}>Cancel</button><button type="submit" className={buttonPrimary} disabled={busy}>{busy ? "Saving…" : "Save"}</button></div>;
}
