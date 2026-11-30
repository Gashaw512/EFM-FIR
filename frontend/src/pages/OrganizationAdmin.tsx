import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useState } from "react";

import { Card, EmptyState, ErrorState, LoadingState, PageHeader, buttonPrimary, buttonSecondary, inputClass } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { useAuth } from "../lib/auth";

type Department = { id: string; code: string; name: string; description: string | null; source: string; is_active: boolean; effective_from: string; effective_to: string | null; active_member_count: number };
type Member = { id: string; user_id: string; username: string; full_name: string; is_active: boolean; effective_from: string; effective_to: string | null };
type User = { id: string; username: string; full_name: string };
const today = () => { const now = new Date(); return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`; };

export default function OrganizationAdmin({ embedded = false }: { embedded?: boolean }) {
  const { can } = useAuth();
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const [selectedDepartment, setSelectedDepartment] = useState("");
  const [historyId, setHistoryId] = useState("");
  const [candidateSearch, setCandidateSearch] = useState("");
  const [editing, setEditing] = useState<Department | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [departmentForm, setDepartmentForm] = useState({ code: "", name: "", description: "", effective_from: today(), effective_to: "" });
  const [membershipForm, setMembershipForm] = useState({ user_id: "", effective_from: today(), reason: "" });
  const [endForm, setEndForm] = useState({ membership_id: "", effective_to: today(), reason: "" });
  const [showMemberForm, setShowMemberForm] = useState(false);

  const departments = useQuery({ queryKey: ["organization-departments", search], enabled: can("department.manage") || can("department.membership.manage"), queryFn: async () => (await api.get<Department[]>("/organization/departments", { params: { search: search || undefined, include_inactive: can("department.manage") } })).data });
  const members = useQuery({ queryKey: ["department-members", selectedDepartment], enabled: Boolean(selectedDepartment && can("department.membership.manage")), queryFn: async () => (await api.get<Member[]>(`/organization/departments/${selectedDepartment}/members`)).data });
  const candidates = useQuery({ queryKey: ["organization-membership-candidates", candidateSearch], enabled: can("department.membership.manage") && showMemberForm, queryFn: async () => (await api.get<User[]>("/organization/membership-candidates", { params: { search: candidateSearch || undefined } })).data });
  const history = useQuery({ queryKey: ["department-membership-history", selectedDepartment, historyId], enabled: Boolean(selectedDepartment && historyId), queryFn: async () => (await api.get<any[]>(`/organization/departments/${selectedDepartment}/members/${historyId}/history`)).data });
  const refresh = async () => Promise.all([qc.invalidateQueries({ queryKey: ["organization-departments"] }), qc.invalidateQueries({ queryKey: ["department-members"] }), qc.invalidateQueries({ queryKey: ["department-membership-history"] })]);
  const saveDepartment = useMutation({ mutationFn: async () => {
    const body = { ...departmentForm, description: departmentForm.description || null, effective_to: departmentForm.effective_to || null };
    return editing ? api.patch(`/organization/departments/${editing.id}`, { ...body, reason: notice || "Administrative department update" }) : api.post("/organization/departments", body);
  }, onSuccess: async () => { setError(""); setNotice("Department saved."); setShowForm(false); setEditing(null); await refresh(); }, onError: (e) => { setNotice(""); setError(errorMessage(e)); } });
  const addMember = useMutation({ mutationFn: async () => api.post(`/organization/departments/${selectedDepartment}/members`, membershipForm), onSuccess: async () => { setError(""); setNotice("Existing EFM-FIR user added to the department."); setMembershipForm({ user_id: "", effective_from: today(), reason: "" }); setShowMemberForm(false); await refresh(); }, onError: (e) => { setNotice(""); setError(errorMessage(e)); } });
  const endMember = useMutation({ mutationFn: async () => api.patch(`/organization/departments/${selectedDepartment}/members/${endForm.membership_id}`, { effective_to: endForm.effective_to, reason: endForm.reason }), onSuccess: async () => { setError(""); setNotice("Membership end date recorded."); setEndForm({ membership_id: "", effective_to: today(), reason: "" }); await refresh(); }, onError: (e) => { setNotice(""); setError(errorMessage(e)); } });

  if (departments.isLoading) return <LoadingState label="Loading departments" />;
  if (departments.error) return <ErrorState message={errorMessage(departments.error)} onRetry={() => void departments.refetch()} />;
  const selected = departments.data?.find((department) => department.id === selectedDepartment);
  const content = <div className="space-y-4">
    {error && <ErrorState message={error} />}{notice && <p role="status" className="rounded border border-success/30 bg-success/5 p-3 text-sm text-success">{notice}</p>}
    <div className="flex flex-col gap-2 sm:flex-row"><input className={`${inputClass} sm:max-w-sm`} type="search" aria-label="Search departments" placeholder="Search by department code or name" value={search} onChange={(event) => setSearch(event.target.value)} />{can("department.manage") && <button className={buttonPrimary} onClick={() => { setEditing(null); setDepartmentForm({ code: "", name: "", description: "", effective_from: today(), effective_to: "" }); setShowForm((value) => !value); }}><Plus size={16} />Add department</button>}</div>
    {showForm && can("department.manage") && <Card title={editing ? "Edit department" : "Add department"}><form className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3" onSubmit={(event) => { event.preventDefault(); saveDepartment.mutate(); }}>
      <label className="text-sm">Code<input required maxLength={40} className={`${inputClass} mt-1`} value={departmentForm.code} disabled={Boolean(editing)} onChange={(event) => setDepartmentForm({ ...departmentForm, code: event.target.value.toUpperCase() })} /></label>
      <label className="text-sm">Name<input required maxLength={150} className={`${inputClass} mt-1`} value={departmentForm.name} onChange={(event) => setDepartmentForm({ ...departmentForm, name: event.target.value })} /></label>
      <label className="text-sm">Effective from<input required type="date" className={`${inputClass} mt-1`} value={departmentForm.effective_from} onChange={(event) => setDepartmentForm({ ...departmentForm, effective_from: event.target.value })} /></label>
      <label className="text-sm">Effective to (optional)<input type="date" className={`${inputClass} mt-1`} value={departmentForm.effective_to} onChange={(event) => setDepartmentForm({ ...departmentForm, effective_to: event.target.value })} /></label>
      <label className="text-sm sm:col-span-2">Description (optional)<input maxLength={4000} className={`${inputClass} mt-1`} value={departmentForm.description} onChange={(event) => setDepartmentForm({ ...departmentForm, description: event.target.value })} /></label>
      {editing && <label className="text-sm sm:col-span-2">Reason for change<input required minLength={5} maxLength={500} className={`${inputClass} mt-1`} value={notice} onChange={(event) => setNotice(event.target.value)} /></label>}
      <div className="flex gap-2 sm:col-span-2 lg:col-span-3"><button className={buttonPrimary} disabled={saveDepartment.isPending}>Save</button><button type="button" className={buttonSecondary} onClick={() => { setShowForm(false); setEditing(null); }}>Cancel</button></div>
    </form></Card>}
    {!departments.data?.length ? <EmptyState title="No departments configured" description="Add approved department records before setting type ownership or departmental memberships." /> : <div className="overflow-x-auto rounded-lg border border-line bg-white"><table className="w-full min-w-[680px] text-left text-sm"><thead className="bg-surface-alt text-xs uppercase text-ink-muted"><tr>{["Code", "Department", "Members", "Effective", "Status", "Actions"].map((label) => <th key={label} className="px-3 py-2">{label}</th>)}</tr></thead><tbody>{departments.data.map((department) => <tr key={department.id} className="border-t border-line"><td className="px-3 py-2 font-medium">{department.code}</td><td className="px-3 py-2"><button className="font-medium text-ink-strong underline" onClick={() => setSelectedDepartment(selectedDepartment === department.id ? "" : department.id)}>{department.name}</button><div className="text-xs text-ink-muted">{department.description || "No description"}</div></td><td className="px-3 py-2">{department.active_member_count}</td><td className="px-3 py-2">{department.effective_from} – {department.effective_to ?? "Current"}</td><td className="px-3 py-2">{department.is_active ? "Active" : "Inactive"}</td><td className="px-3 py-2"><div className="flex gap-2">{can("department.manage") && <><button className="text-xs underline" onClick={() => { setEditing(department); setDepartmentForm({ code: department.code, name: department.name, description: department.description ?? "", effective_from: department.effective_from, effective_to: department.effective_to ?? "" }); setNotice(""); setShowForm(true); }}>Edit</button><button className="text-xs underline" onClick={async () => { const next = !department.is_active; if (!next && !window.confirm(`Deactivate ${department.name}? Existing history will be retained.`)) return; try { await api.patch(`/organization/departments/${department.id}`, { is_active: next, reason: `Department ${next ? "reactivated" : "deactivated"}` }); setError(""); setNotice(`Department ${next ? "reactivated" : "deactivated"}.`); await refresh(); } catch (e) { setError(errorMessage(e)); setNotice(""); } }}>{department.is_active ? "Deactivate" : "Reactivate"}</button></>}</div></td></tr>)}</tbody></table></div>}
    {selected && <Card title={`${selected.code} · ${selected.name} membership`} actions={can("department.membership.manage") ? <button className={buttonSecondary} onClick={() => setShowMemberForm((value) => !value)}>{showMemberForm ? "Cancel" : "Add existing user"}</button> : undefined}>
      <p className="mb-3 text-xs text-ink-muted">Membership uses existing EFM-FIR user accounts and does not grant application roles or permissions.</p>
      {showMemberForm && can("department.membership.manage") && <form className="mb-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-4" onSubmit={(event) => { event.preventDefault(); addMember.mutate(); }}>
        <input className={inputClass} type="search" placeholder="Find existing user" value={candidateSearch} onChange={(event) => setCandidateSearch(event.target.value)} aria-label="Find existing EFM-FIR user" />
        <select required className={inputClass} value={membershipForm.user_id} onChange={(event) => setMembershipForm({ ...membershipForm, user_id: event.target.value })}><option value="">Select user</option>{candidates.data?.map((user) => <option key={user.id} value={user.id}>{user.full_name} · {user.username}</option>)}</select>
        <input required type="date" className={inputClass} value={membershipForm.effective_from} onChange={(event) => setMembershipForm({ ...membershipForm, effective_from: event.target.value })} aria-label="Membership effective from" />
        <input required minLength={5} maxLength={500} className={inputClass} placeholder="Reason" value={membershipForm.reason} onChange={(event) => setMembershipForm({ ...membershipForm, reason: event.target.value })} />
        <button className={buttonPrimary} disabled={addMember.isPending}>Add membership</button>
      </form>}
      {members.isLoading ? <LoadingState label="Loading department members" /> : !members.data?.length ? <EmptyState title="No members" description="Add existing active EFM-FIR users to this department." /> : <div className="overflow-x-auto"><table className="w-full min-w-[560px] text-left text-sm"><thead className="text-xs text-ink-muted"><tr><th className="py-2">User</th><th>Effective dates</th><th>Status</th><th>History</th><th>Action</th></tr></thead><tbody>{members.data.map((member) => <tr key={member.id} className="border-t border-line"><td className="py-2">{member.full_name}<div className="text-xs text-ink-muted">{member.username}</div></td><td>{member.effective_from} – {member.effective_to ?? "Current"}</td><td>{member.is_active ? "Active" : "Inactive"}</td><td><button className="text-xs underline" onClick={() => setHistoryId(historyId === member.id ? "" : member.id)}>View history</button></td><td>{can("department.membership.manage") && member.is_active && <button className="text-xs underline" onClick={() => setEndForm({ membership_id: member.id, effective_to: today(), reason: "" })}>End membership</button>}</td></tr>)}</tbody></table></div>}
      {endForm.membership_id && <form className="mt-3 flex flex-wrap items-end gap-2" onSubmit={(event) => { event.preventDefault(); endMember.mutate(); }}><label className="text-xs">Effective to<input required type="date" className={`${inputClass} mt-1`} value={endForm.effective_to} onChange={(event) => setEndForm({ ...endForm, effective_to: event.target.value })} /></label><label className="min-w-52 flex-1 text-xs">Reason<input required minLength={5} className={`${inputClass} mt-1`} value={endForm.reason} onChange={(event) => setEndForm({ ...endForm, reason: event.target.value })} /></label><button className={buttonPrimary} disabled={endMember.isPending}>Record end date</button><button type="button" className={buttonSecondary} onClick={() => setEndForm({ membership_id: "", effective_to: today(), reason: "" })}>Cancel</button></form>}
      {historyId && <div className="mt-3 rounded border border-line p-3 text-xs">{history.isLoading ? "Loading membership history…" : history.error ? errorMessage(history.error) : history.data?.map((event: any) => <p key={event.id} className="py-1">{event.occurred_at} · {event.action} · {event.reason}</p>)}</div>}
    </Card>}
  </div>;
  return <div className="space-y-4">{!embedded && <PageHeader title="Departments" description="Maintain departments and membership using existing EFM-FIR user accounts." />}{content}</div>;
}
