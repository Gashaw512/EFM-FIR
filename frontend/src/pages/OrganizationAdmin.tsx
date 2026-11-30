import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useMemo, useState } from "react";

import { Card, EmptyState, ErrorState, LoadingState, PageHeader, buttonPrimary, buttonSecondary, inputClass } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { useAuth } from "../lib/auth";

type Department = { id: string; code: string; name: string; description: string | null; source: string; is_active: boolean; effective_from: string; effective_to: string | null; active_member_count: number };
type Member = { id: string; user_id: string; username: string; full_name: string; is_active: boolean; effective_from: string; effective_to: string | null };
type Scenario = { id: string; code: string; name: string; description: string | null; fraud_type_id: string; fraud_type_name: string; fraud_subtype_id: string | null; fraud_subtype_name: string | null; is_active: boolean; effective_from: string; effective_to: string | null; handling_guidance: string | null; primary_department_id: string | null; primary_department_name: string | null; supporting_departments: { id: string; code: string; name: string }[] };
type Ref = { id: string; name: string };
type User = { id: string; username: string; full_name: string };
type Section = "departments" | "scenarios";

const today = () => {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
};

export default function OrganizationAdmin() {
  const { can } = useAuth();
  const qc = useQueryClient();
  const [section, setSection] = useState<Section>(can("department.manage") || can("department.membership.manage") ? "departments" : "scenarios");
  const [search, setSearch] = useState("");
  const [selectedDepartment, setSelectedDepartment] = useState("");
  const [selectedScenario, setSelectedScenario] = useState("");
  const [membershipHistoryId, setMembershipHistoryId] = useState("");
  const [candidateSearch, setCandidateSearch] = useState("");
  const [editingDepartment, setEditingDepartment] = useState<Department | null>(null);
  const [editingScenario, setEditingScenario] = useState<Scenario | null>(null);
  const [changeReason, setChangeReason] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [departmentForm, setDepartmentForm] = useState({ code: "", name: "", description: "", effective_from: today(), effective_to: "" });
  const [scenarioForm, setScenarioForm] = useState({ code: "", name: "", description: "", fraud_type_id: "", fraud_subtype_id: "", effective_from: today(), effective_to: "", handling_guidance: "" });
  const [membershipForm, setMembershipForm] = useState({ user_id: "", effective_from: today(), reason: "" });
  const [ownershipForm, setOwnershipForm] = useState({ primary_department_id: "", supporting_department_ids: [] as string[], effective_from: today(), reason: "" });
  const [showNewDepartment, setShowNewDepartment] = useState(false);
  const [showNewScenario, setShowNewScenario] = useState(false);

  const canSeeDepartments = can("department.manage") || can("department.membership.manage") || can("fraud_scenario.manage") || can("fraud_scenario.ownership.manage");
  const departments = useQuery({ queryKey: ["organization-departments", search], enabled: canSeeDepartments, queryFn: async () => (await api.get<Department[]>("/organization/departments", { params: { search: search || undefined, include_inactive: can("department.manage") } })).data });
  const scenarios = useQuery({ queryKey: ["organization-scenarios", search, can("fraud_scenario.manage")], enabled: can("fraud_scenario.manage") || can("fraud_scenario.ownership.manage"), queryFn: async () => (await api.get<Scenario[]>("/organization/scenarios", { params: { search: search || undefined, include_inactive: can("fraud_scenario.manage") } })).data });
  const types = useQuery({ queryKey: ["incident-categories"], queryFn: async () => (await api.get<Ref[]>("/reference/fraud-types")).data });
  const subtypes = useQuery({ queryKey: ["scenario-subtypes", scenarioForm.fraud_type_id], enabled: Boolean(scenarioForm.fraud_type_id), queryFn: async () => (await api.get<Ref[]>("/reference/fraud-subtypes", { params: { fraud_type_id: scenarioForm.fraud_type_id } })).data });
  const members = useQuery({ queryKey: ["department-members", selectedDepartment], enabled: Boolean(selectedDepartment && can("department.membership.manage")), queryFn: async () => (await api.get<Member[]>(`/organization/departments/${selectedDepartment}/members`)).data });
  const membershipHistory = useQuery({ queryKey: ["department-membership-history", selectedDepartment, membershipHistoryId], enabled: Boolean(selectedDepartment && membershipHistoryId), queryFn: async () => (await api.get<any[]>(`/organization/departments/${selectedDepartment}/members/${membershipHistoryId}/history`)).data });
  const userQuery = useQuery({ queryKey: ["organization-membership-candidates", candidateSearch], enabled: can("department.membership.manage"), queryFn: async () => (await api.get<User[]>("/organization/membership-candidates", { params: { search: candidateSearch || undefined } })).data });
  const history = useQuery({ queryKey: ["scenario-ownership-history", selectedScenario], enabled: Boolean(selectedScenario), queryFn: async () => (await api.get<any[]>(`/organization/scenarios/${selectedScenario}/ownership-history`)).data });

  const refresh = async () => { await Promise.all([qc.invalidateQueries({ queryKey: ["organization-departments"] }), qc.invalidateQueries({ queryKey: ["organization-scenarios"] }), qc.invalidateQueries({ queryKey: ["department-members"] }), qc.invalidateQueries({ queryKey: ["scenario-ownership-history"] })]); };
  const createDepartment = useMutation({ mutationFn: async (input: { body: typeof departmentForm; id?: string; reason?: string }) => {
    const body = { ...input.body, description: input.body.description || null, effective_to: input.body.effective_to || null };
    return input.id ? api.patch(`/organization/departments/${input.id}`, { ...body, reason: input.reason }) : api.post("/organization/departments", body);
  }, onSuccess: async () => { setError(""); setNotice("Changes saved."); await refresh(); }, onError: (e) => { setNotice(""); setError(errorMessage(e)); } });
  const createScenario = useMutation({ mutationFn: async (input: { body: typeof scenarioForm; id?: string; reason?: string }) => {
    const body = { ...input.body, description: input.body.description || null, handling_guidance: input.body.handling_guidance || null, fraud_subtype_id: input.body.fraud_subtype_id || null, effective_to: input.body.effective_to || null };
    return input.id ? api.patch(`/organization/scenarios/${input.id}`, { ...body, reason: input.reason }) : api.post("/organization/scenarios", body);
  }, onSuccess: async () => { setError(""); setNotice("Changes saved."); await refresh(); }, onError: (e) => { setNotice(""); setError(errorMessage(e)); } });
  const addMember = useMutation({ mutationFn: async (body: typeof membershipForm) => api.post(`/organization/departments/${selectedDepartment}/members`, body), onSuccess: async () => { setError(""); setNotice("Changes saved."); await refresh(); }, onError: (e) => { setNotice(""); setError(errorMessage(e)); } });
  const setOwnership = useMutation({ mutationFn: async (body: typeof ownershipForm) => api.put(`/organization/scenarios/${selectedScenario}/ownership`, body), onSuccess: async () => { setError(""); setNotice("Changes saved."); await refresh(); }, onError: (e) => { setNotice(""); setError(errorMessage(e)); } });
  const activeDepartment = useMemo(() => departments.data?.find((item) => item.id === selectedDepartment), [departments.data, selectedDepartment]);
  const selectedScenarioRecord = scenarios.data?.find((item) => item.id === selectedScenario);

  async function updateDepartment(item: Department) {
    const reason = window.prompt(`${item.is_active ? "Deactivate" : "Reactivate"} ${item.name}. Enter the administrative reason:`);
    if (!reason?.trim()) return;
    const body = item.is_active ? { is_active: false, effective_to: today(), reason: reason.trim() } : { is_active: true, effective_to: null, reason: reason.trim() };
    try { await api.patch(`/organization/departments/${item.id}`, body); setNotice("Department status updated."); setError(""); await refresh(); }
    catch (e) { setError(errorMessage(e)); setNotice(""); }
  }
  async function updateScenario(item: Scenario) {
    const reason = window.prompt(`${item.is_active ? "Deactivate" : "Reactivate"} ${item.name}. Enter the administrative reason:`);
    if (!reason?.trim()) return;
    const body = item.is_active ? { is_active: false, effective_to: today(), reason: reason.trim() } : { is_active: true, effective_to: null, reason: reason.trim() };
    try { await api.patch(`/organization/scenarios/${item.id}`, body); setNotice("Scenario status updated."); setError(""); await refresh(); }
    catch (e) { setError(errorMessage(e)); setNotice(""); }
  }

  return <div className="mx-auto max-w-7xl space-y-4">
    <PageHeader title="Departments & fraud scenarios" description="Configure the organizational references used for scenario ownership and incident registration." />
    <div className="flex flex-wrap gap-2 border-b border-line" role="tablist" aria-label="Organization administration">
      {(can("department.manage") || can("department.membership.manage")) && <button role="tab" aria-selected={section === "departments"} onClick={() => setSection("departments")} className={`border-b-2 px-3 py-2 text-sm font-medium ${section === "departments" ? "border-brand text-ink-strong" : "border-transparent text-ink-muted"}`}>Departments & membership</button>}
      {(can("fraud_scenario.manage") || can("fraud_scenario.ownership.manage")) && <button role="tab" aria-selected={section === "scenarios"} onClick={() => setSection("scenarios")} className={`border-b-2 px-3 py-2 text-sm font-medium ${section === "scenarios" ? "border-brand text-ink-strong" : "border-transparent text-ink-muted"}`}>Fraud scenarios & ownership</button>}
    </div>
    {error && <div role="alert"><ErrorState message={error} /></div>}{notice && <p role="status" className="rounded border border-success/30 bg-success/5 px-3 py-2 text-sm text-success">{notice}</p>}

    {section === "departments" && <div className="space-y-4">
      <Card title="Departments" actions={can("department.manage") ? <button type="button" className={buttonPrimary} onClick={() => setShowNewDepartment((v) => !v)}><Plus size={15} />{showNewDepartment ? "Close" : "Add department"}</button> : undefined}>
        {showNewDepartment && can("department.manage") && <form className="mb-4 grid gap-3 rounded border border-line bg-surface-alt p-3 sm:grid-cols-2 lg:grid-cols-4" onSubmit={(e) => { e.preventDefault(); if (editingDepartment && !changeReason.trim()) { setError("Enter a reason for the department change."); return; } createDepartment.mutate({ body: departmentForm, id: editingDepartment?.id, reason: changeReason }, { onSuccess: () => { setDepartmentForm({ code: "", name: "", description: "", effective_from: today(), effective_to: "" }); setShowNewDepartment(false); setEditingDepartment(null); setChangeReason(""); } }); }}>
          <input required maxLength={40} readOnly={Boolean(editingDepartment)} value={departmentForm.code} onChange={(e) => setDepartmentForm({ ...departmentForm, code: e.target.value.toUpperCase() })} className={`${inputClass} read-only:bg-surface-alt`} placeholder="Department code" aria-label="Department code" />
          <input required maxLength={150} value={departmentForm.name} onChange={(e) => setDepartmentForm({ ...departmentForm, name: e.target.value })} className={inputClass} placeholder="Department name" aria-label="Department name" />
          <input maxLength={4000} value={departmentForm.description} onChange={(e) => setDepartmentForm({ ...departmentForm, description: e.target.value })} className={inputClass} placeholder="Description (optional)" aria-label="Department description" />
          <input required type="date" value={departmentForm.effective_from} onChange={(e) => setDepartmentForm({ ...departmentForm, effective_from: e.target.value })} className={inputClass} aria-label="Department effective from" />
          <input type="date" value={departmentForm.effective_to} onChange={(e) => setDepartmentForm({ ...departmentForm, effective_to: e.target.value })} className={inputClass} aria-label="Department effective to (optional)" />
          {editingDepartment && <input required minLength={5} maxLength={500} className={`${inputClass} lg:col-span-2`} placeholder="Reason for change" value={changeReason} onChange={(e) => setChangeReason(e.target.value)} />}
          <div className="flex gap-2 sm:col-span-2 lg:col-span-4"><button className={buttonPrimary} disabled={createDepartment.isPending}>{editingDepartment ? "Save changes" : "Save department"}</button><button type="button" className={buttonSecondary} onClick={() => { setShowNewDepartment(false); setEditingDepartment(null); setChangeReason(""); setDepartmentForm({ code: "", name: "", description: "", effective_from: today(), effective_to: "" }); }}>Cancel</button></div>
        </form>}
        <input className={`${inputClass} mb-3 max-w-md`} value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search departments" aria-label="Search departments" />
        {departments.isLoading ? <LoadingState label="Loading departments" /> : departments.error ? <ErrorState message={errorMessage(departments.error)} onRetry={() => void departments.refetch()} /> : !departments.data?.length ? <EmptyState title="No departments configured" description="Add approved department records to configure membership and scenario ownership." /> : <div className="overflow-x-auto"><table className="w-full min-w-[760px] text-left text-sm"><thead className="bg-surface-alt text-xs uppercase text-ink-muted"><tr>{["Code", "Department", "Members", "Effective", "Status", "Actions"].map((item) => <th key={item} className="px-3 py-2">{item}</th>)}</tr></thead><tbody>{departments.data.map((item) => <tr key={item.id} className="border-t border-line"><td className="px-3 py-2 font-medium">{item.code}</td><td className="px-3 py-2"><button className="text-left font-medium text-ink-strong underline" onClick={() => setSelectedDepartment(selectedDepartment === item.id ? "" : item.id)}>{item.name}</button><div className="text-xs text-ink-muted">{item.description || "No description"}</div></td><td className="px-3 py-2">{item.active_member_count}</td><td className="px-3 py-2">{item.effective_from}{item.effective_to ? ` – ${item.effective_to}` : " – Current"}</td><td className="px-3 py-2">{item.is_active ? "Active" : "Inactive"}</td><td className="px-3 py-2"><div className="flex gap-2">{can("department.manage") && <><button className="text-xs underline" onClick={() => { setEditingDepartment(item); setDepartmentForm({ code: item.code, name: item.name, description: item.description ?? "", effective_from: item.effective_from, effective_to: item.effective_to ?? "" }); setChangeReason(""); setShowNewDepartment(true); }}>Edit</button><button className="text-xs underline" onClick={() => void updateDepartment(item)}>{item.is_active ? "Deactivate" : "Reactivate"}</button></>}</div></td></tr>)}</tbody></table></div>}
      </Card>
      {activeDepartment && <Card title={`${activeDepartment.name} · Staff membership`} actions={<button className={buttonSecondary} onClick={() => setSelectedDepartment("")}>Close</button>}>
        {can("department.membership.manage") && <>
        <form className="mb-4 grid gap-2 sm:grid-cols-[1fr_180px_1fr_auto]" onSubmit={(e) => { e.preventDefault(); addMember.mutate(membershipForm, { onSuccess: () => setMembershipForm({ user_id: "", effective_from: today(), reason: "" }) }); }}>
          <div className="space-y-2"><input className={inputClass} value={candidateSearch} onChange={(e) => setCandidateSearch(e.target.value)} placeholder="Search active application users" aria-label="Search active application users" /><select required className={inputClass} value={membershipForm.user_id} onChange={(e) => setMembershipForm({ ...membershipForm, user_id: e.target.value })}><option value="">Select active user</option>{userQuery.data?.map((user) => <option key={user.id} value={user.id}>{user.full_name} ({user.username})</option>)}</select></div>
          <input required type="date" className={inputClass} value={membershipForm.effective_from} onChange={(e) => setMembershipForm({ ...membershipForm, effective_from: e.target.value })} aria-label="Membership effective from" />
          <input required minLength={5} maxLength={500} className={inputClass} value={membershipForm.reason} onChange={(e) => setMembershipForm({ ...membershipForm, reason: e.target.value })} placeholder="Reason for membership change" />
          <button className={buttonPrimary} disabled={addMember.isPending}>Add member</button>
        </form>
        {userQuery.isLoading && <LoadingState label="Loading active users" />}{userQuery.error && <ErrorState message={errorMessage(userQuery.error)} onRetry={() => void userQuery.refetch()} />}
        </>}
        {members.isLoading ? <LoadingState label="Loading department members" /> : members.error ? <ErrorState message={errorMessage(members.error)} onRetry={() => void members.refetch()} /> : !members.data?.length ? <EmptyState title="No membership history" description="Add an existing application user to this department." /> : <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead className="bg-surface-alt text-xs uppercase text-ink-muted"><tr>{["User", "Effective from", "Effective to", "Status", "Action"].map((v) => <th key={v} className="px-3 py-2">{v}</th>)}</tr></thead><tbody>{members.data.map((member) => <tr key={member.id} className="border-t border-line"><td className="px-3 py-2">{member.full_name}<div className="text-xs text-ink-muted">{member.username}</div></td><td className="px-3 py-2">{member.effective_from}</td><td className="px-3 py-2">{member.effective_to ?? "Current"}</td><td className="px-3 py-2">{member.is_active ? "Active" : "Ended"}</td><td className="px-3 py-2"><div className="flex gap-2">{can("department.membership.manage") && <><button className="text-xs underline" onClick={() => setMembershipHistoryId(membershipHistoryId === member.id ? "" : member.id)}>History</button>{!member.effective_to && <EndMembership member={member} departmentId={selectedDepartment} onDone={refresh} onError={setError} />}</>}</div></td></tr>)}</tbody></table></div>}
        {membershipHistoryId && <div className="mt-3 rounded border border-line p-3"><h3 className="text-sm font-semibold">Membership change history</h3>{membershipHistory.isLoading ? <LoadingState label="Loading membership history" /> : membershipHistory.error ? <ErrorState message={errorMessage(membershipHistory.error)} /> : <ul className="mt-2 divide-y divide-line">{membershipHistory.data?.map((row: any) => <li key={row.id} className="py-2 text-xs"><strong>{row.action}</strong> · {row.actor} · {new Date(row.occurred_at).toLocaleString()}<p className="text-ink-muted">{row.reason}</p></li>)}</ul>}</div>}
      </Card>}
    </div>}

    {section === "scenarios" && <div className="space-y-4">
      <Card title="Fraud scenarios" actions={can("fraud_scenario.manage") ? <button type="button" className={buttonPrimary} onClick={() => setShowNewScenario((v) => !v)}><Plus size={15} />{showNewScenario ? "Close" : "Add scenario"}</button> : undefined}>
        {showNewScenario && can("fraud_scenario.manage") && <form className="mb-4 grid gap-3 rounded border border-line bg-surface-alt p-3 sm:grid-cols-2 lg:grid-cols-3" onSubmit={(e) => { e.preventDefault(); if (editingScenario && !changeReason.trim()) { setError("Enter a reason for the scenario change."); return; } createScenario.mutate({ body: scenarioForm, id: editingScenario?.id, reason: changeReason }, { onSuccess: () => { setScenarioForm({ code: "", name: "", description: "", fraud_type_id: "", fraud_subtype_id: "", effective_from: today(), effective_to: "", handling_guidance: "" }); setShowNewScenario(false); setEditingScenario(null); setChangeReason(""); } }); }}>
          <input required maxLength={40} readOnly={Boolean(editingScenario)} className={`${inputClass} read-only:bg-surface-alt`} placeholder="Scenario code" aria-label="Scenario code" value={scenarioForm.code} onChange={(e) => setScenarioForm({ ...scenarioForm, code: e.target.value.toUpperCase() })} />
          <input required maxLength={160} className={inputClass} placeholder="Scenario name" value={scenarioForm.name} onChange={(e) => setScenarioForm({ ...scenarioForm, name: e.target.value })} />
          <select required className={inputClass} value={scenarioForm.fraud_type_id} onChange={(e) => setScenarioForm({ ...scenarioForm, fraud_type_id: e.target.value, fraud_subtype_id: "" })}><option value="">Select fraud category</option>{editingScenario && !types.data?.some((item) => item.id === editingScenario.fraud_type_id) && <option value={editingScenario.fraud_type_id}>{editingScenario.fraud_type_name} (inactive reference)</option>}{types.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select>
          <select className={inputClass} disabled={!scenarioForm.fraud_type_id} value={scenarioForm.fraud_subtype_id} onChange={(e) => setScenarioForm({ ...scenarioForm, fraud_subtype_id: e.target.value })}><option value="">Category-wide (no subtype)</option>{editingScenario?.fraud_subtype_id && !subtypes.data?.some((item) => item.id === editingScenario.fraud_subtype_id) && <option value={editingScenario.fraud_subtype_id}>{editingScenario.fraud_subtype_name} (inactive reference)</option>}{subtypes.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select>
          <input required type="date" className={inputClass} aria-label="Scenario effective from" value={scenarioForm.effective_from} onChange={(e) => setScenarioForm({ ...scenarioForm, effective_from: e.target.value })} />
          <input type="date" className={inputClass} aria-label="Scenario effective to (optional)" value={scenarioForm.effective_to} onChange={(e) => setScenarioForm({ ...scenarioForm, effective_to: e.target.value })} />
          <input maxLength={4000} className={inputClass} placeholder="Description (optional)" value={scenarioForm.description} onChange={(e) => setScenarioForm({ ...scenarioForm, description: e.target.value })} />
          <textarea maxLength={8000} className={`${inputClass} sm:col-span-2 lg:col-span-3`} rows={2} placeholder="Handling guidance (optional)" value={scenarioForm.handling_guidance} onChange={(e) => setScenarioForm({ ...scenarioForm, handling_guidance: e.target.value })} />
          {editingScenario && <input required minLength={5} maxLength={500} className={inputClass} placeholder="Reason for change" value={changeReason} onChange={(e) => setChangeReason(e.target.value)} />}
          <button className={`${buttonPrimary} justify-self-start`} disabled={createScenario.isPending}>{editingScenario ? "Save changes" : "Save scenario"}</button><button type="button" className={`${buttonSecondary} justify-self-start`} onClick={() => { setShowNewScenario(false); setEditingScenario(null); setChangeReason(""); setScenarioForm({ code: "", name: "", description: "", fraud_type_id: "", fraud_subtype_id: "", effective_from: today(), effective_to: "", handling_guidance: "" }); }}>Cancel</button>
        </form>}
        <input className={`${inputClass} mb-3 max-w-md`} value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search scenarios" aria-label="Search scenarios" />
        {scenarios.isLoading ? <LoadingState label="Loading scenarios" /> : scenarios.error ? <ErrorState message={errorMessage(scenarios.error)} onRetry={() => void scenarios.refetch()} /> : !scenarios.data?.length ? <EmptyState title="No fraud scenarios configured" description="Create approved scenario definitions linked to existing fraud categories and optional subtypes." /> : <div className="overflow-x-auto"><table className="w-full min-w-[900px] text-left text-sm"><thead className="bg-surface-alt text-xs uppercase text-ink-muted"><tr>{["Scenario", "Fraud category / subtype", "Primary owner", "Supporting", "Status", "Actions"].map((v) => <th key={v} className="px-3 py-2">{v}</th>)}</tr></thead><tbody>{scenarios.data.map((item) => <tr key={item.id} className="border-t border-line"><td className="px-3 py-2"><button className="font-medium text-ink-strong underline" onClick={() => setSelectedScenario(selectedScenario === item.id ? "" : item.id)}>{item.code} · {item.name}</button><div className="text-xs text-ink-muted">{item.effective_from}{item.effective_to ? ` – ${item.effective_to}` : " – Current"}</div></td><td className="px-3 py-2">{item.fraud_type_name}{item.fraud_subtype_name ? ` · ${item.fraud_subtype_name}` : " · All subtypes"}</td><td className="px-3 py-2">{item.primary_department_name ?? "Not assigned"}</td><td className="px-3 py-2">{item.supporting_departments.map((d) => d.name).join(", ") || "None"}</td><td className="px-3 py-2">{item.is_active ? "Active" : "Inactive"}</td><td className="px-3 py-2"><div className="flex gap-2">{can("fraud_scenario.manage") && <><button className="text-xs underline" onClick={() => { setEditingScenario(item); setScenarioForm({ code: item.code, name: item.name, description: item.description ?? "", fraud_type_id: item.fraud_type_id, fraud_subtype_id: item.fraud_subtype_id ?? "", effective_from: item.effective_from, effective_to: item.effective_to ?? "", handling_guidance: item.handling_guidance ?? "" }); setChangeReason(""); setShowNewScenario(true); }}>Edit</button><button className="text-xs underline" onClick={() => void updateScenario(item)}>{item.is_active ? "Deactivate" : "Reactivate"}</button></>}</div></td></tr>)}</tbody></table></div>}
      </Card>
      {selectedScenarioRecord && <Card title={`${selectedScenarioRecord.code} · Department ownership`} actions={<button className={buttonSecondary} onClick={() => setSelectedScenario("")}>Close</button>}>
        <p className="mb-3 text-xs text-ink-muted">Ownership changes create dated snapshots. Prior assignments remain in the history.</p>
        {can("fraud_scenario.ownership.manage") && <form className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4" onSubmit={(e) => { e.preventDefault(); setOwnership.mutate(ownershipForm, { onSuccess: () => setOwnershipForm({ primary_department_id: "", supporting_department_ids: [], effective_from: today(), reason: "" }) }); }}>
          <select required className={inputClass} value={ownershipForm.primary_department_id} onChange={(e) => setOwnershipForm({ ...ownershipForm, primary_department_id: e.target.value })}><option value="">Primary department</option>{departments.data?.filter((d) => d.is_active).map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select>
          <select multiple className={`${inputClass} min-h-24`} aria-label="Supporting departments" value={ownershipForm.supporting_department_ids} onChange={(e) => setOwnershipForm({ ...ownershipForm, supporting_department_ids: [...e.target.selectedOptions].map((o) => o.value) })}>{departments.data?.filter((d) => d.is_active && d.id !== ownershipForm.primary_department_id).map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select>
          <input required type="date" className={inputClass} aria-label="Ownership effective from" value={ownershipForm.effective_from} onChange={(e) => setOwnershipForm({ ...ownershipForm, effective_from: e.target.value })} />
          <input required minLength={5} maxLength={500} className={inputClass} placeholder="Ownership change reason" value={ownershipForm.reason} onChange={(e) => setOwnershipForm({ ...ownershipForm, reason: e.target.value })} />
          <button className={`${buttonPrimary} justify-self-start`} disabled={setOwnership.isPending}>Save ownership</button>
        </form>}
        {history.isLoading ? <LoadingState label="Loading ownership history" /> : history.error ? <ErrorState message={errorMessage(history.error)} onRetry={() => void history.refetch()} /> : !history.data?.length ? <EmptyState title="Ownership not configured" description="No primary or supporting department has been assigned to this scenario." /> : <ol className="divide-y divide-line">{history.data.map((row: any) => <li key={row.id} className="py-3 text-sm"><div className="font-medium">{row.primary_department_name} <span className="text-xs text-ink-muted">(Primary)</span></div><div className="text-xs text-ink-muted">Supporting: {row.supporting_departments.map((d: { name: string }) => d.name).join(", ") || "None"} · {row.effective_from} to {row.effective_to ?? "Current"}</div><div className="mt-1 text-xs text-ink-muted">{row.change_reason} · {row.changed_by}</div></li>)}</ol>}
      </Card>}
    </div>}
  </div>;
}

function EndMembership({ member, departmentId, onDone, onError }: { member: Member; departmentId: string; onDone: () => Promise<void>; onError: (message: string) => void }) {
  const [busy, setBusy] = useState(false);
  return <button className="text-xs underline" disabled={busy} onClick={async () => {
    const reason = window.prompt(`End ${member.full_name}'s department membership. Enter a reason:`);
    if (!reason?.trim()) return;
    setBusy(true);
    try { await api.patch(`/organization/departments/${departmentId}/members/${member.id}`, { effective_to: today(), reason: reason.trim() }); await onDone(); }
    catch (error) { onError(errorMessage(error)); }
    finally { setBusy(false); }
  }}>{busy ? "Ending…" : "End membership"}</button>;
}
