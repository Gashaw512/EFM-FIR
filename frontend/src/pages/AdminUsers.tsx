import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus, UserCheck, UserX as UserOff, X } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";

import { Card, EmptyState, ErrorState, LoadingState, PageHeader, Pagination, buttonPrimary, buttonSecondary, inputClass } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { useAuth } from "../lib/auth";

type Category = "EFM" | "DEPARTMENT";
interface User { id: string; username: string; full_name: string; email: string | null; is_active: boolean; roles: string[]; user_category: Category | null; department_ids: string[]; department_names: string[]; created_at: string; last_login_at: string | null; }
interface UserPage { items: User[]; total: number; page: number; page_size: number; }
interface Role { id: string; name: string; description: string | null; category: Category; is_active: boolean; is_system: boolean; permissions: string[]; }
interface Permission { code: string; description: string; }
interface Department { id: string; code: string; name: string; is_active: boolean; }

const PAGE_SIZE = 15;
const passwordValid = (value: string) => value.length >= 12 && value !== value.toLowerCase() && value !== value.toUpperCase() && /\d/.test(value);

function UserDialog({ user, roles, departments, departmentsLoading, departmentsError, retryDepartments, onClose }: { user: User | null; roles: Role[]; departments: Department[]; departmentsLoading: boolean; departmentsError: string | null; retryDepartments: () => void; onClose: () => void }) {
  const { user: currentUser } = useAuth();
  const client = useQueryClient();
  const edit = Boolean(user);
  const editingSelf = Boolean(user && user.id === currentUser?.id);
  const [category, setCategory] = useState<Category>(user?.user_category ?? "EFM");
  const [roleNames, setRoleNames] = useState<string[]>(user?.roles ?? []);
  const [departmentId, setDepartmentId] = useState(user?.department_ids[0] ?? "");
  const [departmentSearch, setDepartmentSearch] = useState("");
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const [form, setForm] = useState({ username: user?.username ?? "", full_name: user?.full_name ?? "", email: user?.email ?? "", password: "", is_active: user?.is_active ?? true });
  const availableRoles = roles.filter((role) => role.is_active && role.category === category);
  const save = useMutation({
    mutationFn: async () => {
      const payload = { ...form, email: form.email || null, roles: roleNames, user_category: category,
        department_id: category === "DEPARTMENT" ? departmentId || null : null, reason: reason || undefined };
      if (edit) {
        const update: Record<string, unknown> = { ...payload };
        if (!form.password) delete update.password;
        return api.patch(`/users/${user!.id}`, update);
      }
      return api.post("/users", payload);
    },
    onSuccess: async () => { await client.invalidateQueries({ queryKey: ["users"] }); await client.invalidateQueries({ queryKey: ["roles"] }); onClose(); },
    onError: (cause) => setError(errorMessage(cause)),
  });
  useEffect(() => { const handler = (event: KeyboardEvent) => { if (event.key === "Escape") onClose(); }; window.addEventListener("keydown", handler); return () => window.removeEventListener("keydown", handler); }, [onClose]);
  const change = (key: keyof typeof form, value: string | boolean) => setForm((previous) => ({ ...previous, [key]: value }));
  const submit = (event: FormEvent) => {
    event.preventDefault(); setError("");
    if (!form.full_name.trim() || !roleNames.length) { setError("Enter the user name and select a role."); return; }
    if (!edit && !/^[a-z0-9._-]{3,100}$/.test(form.username.trim().toLowerCase())) { setError("Use 3–100 lowercase letters, digits, dots, underscores, or hyphens for the username."); return; }
    if ((!edit || form.password) && !passwordValid(form.password)) { setError("Password must be at least 12 characters and include upper-case, lower-case, and a digit."); return; }
    if (edit && (category !== user?.user_category || roleNames.slice().sort().join() !== user?.roles.slice().sort().join() || departmentId !== user?.department_ids[0]) && reason.trim().length < 5) { setError("Enter a reason for changing role, category, or department access."); return; }
    save.mutate();
  };

  return <div className="fixed inset-0 z-50 flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-label={edit ? "Edit user" : "Create user"}>
    <button type="button" aria-label="Close dialog" className="absolute inset-0 cursor-default bg-ink-strong/50" onClick={onClose} />
    <form onSubmit={submit} noValidate className="relative max-h-full w-full max-w-xl space-y-4 overflow-y-auto rounded-lg bg-white p-6 shadow-xl">
      <div className="flex items-center justify-between"><h2 className="text-base font-semibold text-ink-strong">{edit ? "Edit user" : "Create user"}</h2><button type="button" aria-label="Close" onClick={onClose}><X size={18} /></button></div>
      {error && <div role="alert" className="rounded-md border border-danger/30 bg-danger/5 px-3 py-2 text-sm text-danger">{error}</div>}
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="text-sm font-medium">Username<input required disabled={edit} className={`${inputClass} mt-1 disabled:bg-surface-alt`} value={form.username} onChange={(e) => change("username", e.target.value)} /></label>
        <label className="text-sm font-medium">Full name<input required className={`${inputClass} mt-1`} value={form.full_name} onChange={(e) => change("full_name", e.target.value)} /></label>
        <label className="text-sm font-medium">Email (optional)<input type="email" className={`${inputClass} mt-1`} value={form.email} onChange={(e) => change("email", e.target.value)} /></label>
        <label className="text-sm font-medium">{edit ? "New password (optional)" : "Initial password"}<input type="password" autoComplete="new-password" required={!edit} className={`${inputClass} mt-1`} value={form.password} onChange={(e) => change("password", e.target.value)} /></label>
      </div>
      <label className="block text-sm font-medium">User category<select disabled={editingSelf} className={`${inputClass} mt-1 disabled:bg-surface-alt`} value={category} onChange={(event) => { const next = event.target.value as Category; setCategory(next); setRoleNames([]); setDepartmentId(""); }}><option value="EFM">EFM User</option><option value="DEPARTMENT">Department User</option></select></label>
      {category === "DEPARTMENT" && <div className="text-sm font-medium">Department membership <span className="font-normal text-ink-muted">(optional)</span><input aria-label="Search active departments" placeholder="Search departments" className={`${inputClass} mt-1`} value={departmentSearch} onChange={(event) => setDepartmentSearch(event.target.value)} />{departmentsLoading ? <p className="mt-1 text-xs font-normal text-ink-muted">Loading active departments…</p> : departmentsError ? <p role="alert" className="mt-1 text-xs font-normal text-danger">{departmentsError} <button type="button" className="underline" onClick={retryDepartments}>Retry</button></p> : departments.filter((item) => item.is_active).length === 0 ? <p className="mt-1 text-xs font-normal text-ink-muted">No active departments are configured. You can create the account without membership.</p> : null}<select disabled={editingSelf || departmentsLoading || Boolean(departmentsError)} className={`${inputClass} mt-1 disabled:bg-surface-alt`} value={departmentId} onChange={(event) => setDepartmentId(event.target.value)}><option value="">No department assigned yet</option>{departments.filter((item) => item.is_active && item.name.toLocaleLowerCase().includes(departmentSearch.trim().toLocaleLowerCase())).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select><span className="mt-1 block text-xs font-normal text-ink-muted">{edit && user?.department_names.length ? `Current memberships: ${user.department_names.join(", ")}. Add or end memberships in Reference Data → Departments & Membership.` : "Department access becomes available after an active department membership is assigned."}</span></div>}
      <fieldset><legend className="mb-2 text-sm font-medium">Role{availableRoles.length > 1 ? "s" : ""}</legend><div className="grid gap-2 sm:grid-cols-2">{availableRoles.map((role) => <label key={role.id} className="flex items-start gap-2 rounded border border-line p-2 text-sm"><input type="checkbox" disabled={editingSelf} checked={roleNames.includes(role.name)} onChange={(event) => setRoleNames((current) => event.target.checked ? [...current, role.name] : current.filter((name) => name !== role.name))} /><span><span className="block font-medium">{role.name}</span>{role.description && <span className="text-xs text-ink-muted">{role.description}</span>}</span></label>)}</div>{!availableRoles.length && <p className="text-sm text-ink-muted">No active roles are configured for this category.</p>}{editingSelf && <p className="mt-2 text-xs text-ink-muted">You cannot change your own role or department access.</p>}</fieldset>
      {edit && <label className="block text-sm font-medium">Reason for access changes (required only when changing role, category, or department)<input maxLength={500} className={`${inputClass} mt-1`} value={reason} onChange={(event) => setReason(event.target.value)} /></label>}
      <label className="flex items-center gap-2 text-sm"><input type="checkbox" disabled={editingSelf} checked={form.is_active} onChange={(event) => change("is_active", event.target.checked)} /> Account active</label>
      <div className="flex justify-end gap-2 border-t border-line pt-3"><button type="button" onClick={onClose} className={buttonSecondary}>Cancel</button><button type="submit" disabled={save.isPending || !roleNames.length} className={buttonPrimary}>{save.isPending ? "Saving…" : "Save user"}</button></div>
    </form>
  </div>;
}

function RoleDialog({ role, onClose }: { role: Role | null; onClose: () => void }) {
  const client = useQueryClient();
  const [category, setCategory] = useState<Category>(role?.category ?? "EFM");
  const [name, setName] = useState(role?.name ?? "");
  const [description, setDescription] = useState(role?.description ?? "");
  const [permissions, setPermissions] = useState<string[]>(role?.permissions ?? []);
  const [reason, setReason] = useState("");
  const [active, setActive] = useState(role?.is_active ?? true);
  const [error, setError] = useState("");
  const catalog = useQuery({ queryKey: ["permission-catalog", category], queryFn: async () => (await api.get<Permission[]>("/users/permissions", { params: { category } })).data });
  const save = useMutation({ mutationFn: async () => role
    ? api.patch(`/users/roles/${role.id}`, { description: description || null, permissions, is_active: active, reason })
    : api.post("/users/roles", { name: name.trim(), description: description || null, category, permissions }),
    onSuccess: async () => { await client.invalidateQueries({ queryKey: ["roles"] }); onClose(); }, onError: (cause) => setError(errorMessage(cause)) });
  const submit = (event: FormEvent) => { event.preventDefault(); setError(""); if (!permissions.length) { setError("Select at least one permission."); return; } if (role && reason.trim().length < 5) { setError("Enter a reason for the role change."); return; } save.mutate(); };
  const protectedRole = role?.name === "System Administrator";
  return <div className="fixed inset-0 z-50 flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-label={role ? "Edit role" : "Create role"}>
    <button type="button" aria-label="Close dialog" className="absolute inset-0 cursor-default bg-ink-strong/50" onClick={onClose} />
    <form onSubmit={submit} className="relative max-h-full w-full max-w-2xl space-y-4 overflow-y-auto rounded-lg bg-white p-6 shadow-xl">
      <div className="flex items-center justify-between"><h2 className="text-base font-semibold text-ink-strong">{role ? `Edit ${role.name}` : "Create role"}</h2><button type="button" aria-label="Close" onClick={onClose}><X size={18} /></button></div>
      {error && <div role="alert" className="rounded border border-danger/30 bg-danger/5 px-3 py-2 text-sm text-danger">{error}</div>}
      <div className="grid gap-3 sm:grid-cols-2"><label className="text-sm font-medium">Role name<input required disabled={Boolean(role)} minLength={3} maxLength={64} className={`${inputClass} mt-1 disabled:bg-surface-alt`} value={name} onChange={(e) => setName(e.target.value)} /></label><label className="text-sm font-medium">User category<select disabled={Boolean(role)} className={`${inputClass} mt-1 disabled:bg-surface-alt`} value={category} onChange={(e) => { setCategory(e.target.value as Category); setPermissions([]); }}><option value="EFM">EFM User</option><option value="DEPARTMENT">Department User</option></select></label></div>
      <label className="block text-sm font-medium">Description<input maxLength={255} className={`${inputClass} mt-1`} value={description} onChange={(e) => setDescription(e.target.value)} /></label>
      <fieldset><legend className="mb-1 text-sm font-medium">Permissions</legend><p className="mb-3 text-xs text-ink-muted">Available permissions are controlled by the application. Administrative and sensitive access is protected.</p>{catalog.isLoading ? <LoadingState label="Loading available permissions" /> : catalog.error ? <ErrorState message={errorMessage(catalog.error)} onRetry={() => void catalog.refetch()} /> : <div className="grid gap-2 sm:grid-cols-2">{catalog.data?.map((permission) => <label key={permission.code} className="flex gap-2 rounded border border-line p-2 text-sm"><input type="checkbox" disabled={protectedRole} checked={permissions.includes(permission.code)} onChange={(event) => setPermissions((current) => event.target.checked ? [...current, permission.code] : current.filter((code) => code !== permission.code))} /><span>{permission.description}</span></label>)}</div>}</fieldset>
      {role && <><label className="block text-sm font-medium">Reason<input required minLength={5} maxLength={500} disabled={protectedRole} className={`${inputClass} mt-1`} value={reason} onChange={(e) => setReason(e.target.value)} /></label><label className="flex items-center gap-2 text-sm"><input type="checkbox" disabled={protectedRole} checked={active} onChange={(e) => setActive(e.target.checked)} /> Role active</label></>}
      {protectedRole && <p className="rounded bg-surface-alt px-3 py-2 text-xs text-ink-muted">This protected role cannot be edited or deactivated.</p>}
      <div className="flex justify-end gap-2 border-t border-line pt-3"><button type="button" onClick={onClose} className={buttonSecondary}>Cancel</button><button type="submit" className={buttonPrimary} disabled={protectedRole || save.isPending || catalog.isLoading || !permissions.length}>{save.isPending ? "Saving…" : "Save role"}</button></div>
    </form>
  </div>;
}

export default function AdminUsers() {
  const { user: currentUser } = useAuth();
  const client = useQueryClient();
  const [section, setSection] = useState<"users" | "roles">("users");
  const [searchInput, setSearchInput] = useState(""); const [search, setSearch] = useState("");
  const [roleFilter, setRoleFilter] = useState(""); const [active, setActive] = useState(""); const [page, setPage] = useState(1);
  const [userDialog, setUserDialog] = useState<User | null | undefined>(undefined); const [roleDialog, setRoleDialog] = useState<Role | null | undefined>(undefined);
  const [actionError, setActionError] = useState("");
  useEffect(() => { const timer = setTimeout(() => { setSearch(searchInput.trim()); setPage(1); }, 300); return () => clearTimeout(timer); }, [searchInput]);
  const roles = useQuery({ queryKey: ["roles"], queryFn: async () => (await api.get<Role[]>("/users/roles")).data });
  const departments = useQuery({ queryKey: ["admin-user-departments"], queryFn: async () => (await api.get<Department[]>("/users/departments")).data });
  const users = useQuery({ queryKey: ["users", search, roleFilter, active, page], queryFn: async () => (await api.get<UserPage>("/users", { params: { search: search || undefined, role: roleFilter || undefined, is_active: active === "" ? undefined : active === "true", page, page_size: PAGE_SIZE } })).data, placeholderData: (previous) => previous });
  const toggle = useMutation({ mutationFn: async (user: User) => api.patch(`/users/${user.id}`, { is_active: !user.is_active }), onSuccess: () => { setActionError(""); void client.invalidateQueries({ queryKey: ["users"] }); }, onError: (cause) => setActionError(errorMessage(cause)) });
  const fmt = (value: string | null) => value ? new Date(value).toLocaleString() : "Never";
  return <div>
    <PageHeader title="User and Role Management" description="Create EFM and departmental accounts, and configure access roles." actions={section === "users" ? <button type="button" onClick={() => setUserDialog(null)} disabled={!roles.data} className={buttonPrimary}><Plus size={16} aria-hidden /> New user</button> : <button type="button" onClick={() => setRoleDialog(null)} className={buttonPrimary}><Plus size={16} aria-hidden /> New role</button>} />
    <div className="mb-4 flex border-b border-line" role="tablist" aria-label="Administration sections"><button role="tab" aria-selected={section === "users"} onClick={() => setSection("users")} className={`border-b-2 px-4 py-2 text-sm font-medium ${section === "users" ? "border-brand-orange text-ink-strong" : "border-transparent text-ink-muted"}`}>Users</button><button role="tab" aria-selected={section === "roles"} onClick={() => setSection("roles")} className={`border-b-2 px-4 py-2 text-sm font-medium ${section === "roles" ? "border-brand-orange text-ink-strong" : "border-transparent text-ink-muted"}`}>Roles</button></div>
    {section === "users" ? <Card>
      <div className="mb-4 grid gap-3 sm:grid-cols-3"><label className="text-xs font-medium text-ink-muted">Search<input value={searchInput} onChange={(e) => setSearchInput(e.target.value)} placeholder="Name, username or email" className={`${inputClass} mt-1`} /></label><label className="text-xs font-medium text-ink-muted">Role<select value={roleFilter} onChange={(e) => { setRoleFilter(e.target.value); setPage(1); }} className={`${inputClass} mt-1`}><option value="">All roles</option>{roles.data?.map((role) => <option key={role.id} value={role.name}>{role.name}</option>)}</select></label><label className="text-xs font-medium text-ink-muted">Status<select value={active} onChange={(e) => { setActive(e.target.value); setPage(1); }} className={`${inputClass} mt-1`}><option value="">All</option><option value="true">Active</option><option value="false">Inactive</option></select></label></div>
      {actionError && <div className="mb-3"><ErrorState message={actionError} /></div>}{users.isError ? <ErrorState message={errorMessage(users.error)} onRetry={() => void users.refetch()} /> : users.isLoading || !users.data ? <LoadingState label="Loading users" /> : !users.data.items.length ? <EmptyState title="No users found" description="Adjust the search or filters." /> : <div className="-mx-4 -mb-4 overflow-x-auto border-t border-line"><table className="w-full min-w-[820px] text-left text-sm"><thead className="bg-surface-alt text-xs uppercase text-ink-muted"><tr>{["User", "Category", "Department", "Roles", "Status", "Created", "Last sign-in", ""].map((label) => <th key={label} className="px-3 py-2">{label}</th>)}</tr></thead><tbody>{users.data.items.map((user) => <tr key={user.id} className="border-t border-line"><td className="px-3 py-2"><strong>{user.full_name}</strong><div className="text-xs text-ink-muted">{user.username}{user.email ? ` · ${user.email}` : ""}</div></td><td className="px-3 py-2">{user.user_category === "DEPARTMENT" ? "Department User" : user.user_category === "EFM" ? "EFM User" : "Unassigned"}</td><td className="px-3 py-2">{user.department_names.join(", ") || "—"}</td><td className="px-3 py-2">{user.roles.join(", ")}</td><td className="px-3 py-2">{user.is_active ? "Active" : "Inactive"}</td><td className="whitespace-nowrap px-3 py-2">{new Date(user.created_at).toLocaleDateString()}</td><td className="whitespace-nowrap px-3 py-2">{fmt(user.last_login_at)}</td><td className="whitespace-nowrap px-3 py-2 text-right"><button type="button" aria-label={`Edit ${user.username}`} onClick={() => setUserDialog(user)} className="mr-2 rounded border border-line p-1.5 hover:bg-surface-alt"><Pencil size={14} /></button><button type="button" aria-label={`${user.is_active ? "Deactivate" : "Activate"} ${user.username}`} disabled={toggle.isPending || user.id === currentUser?.id} title={user.id === currentUser?.id ? "You cannot deactivate your own account" : user.is_active ? "Deactivate account" : "Activate account"} onClick={() => { if (!user.is_active || window.confirm(`Deactivate ${user.full_name}?`)) toggle.mutate(user); }} className="rounded border border-line p-1.5 hover:bg-surface-alt disabled:opacity-40">{user.is_active ? <UserOff size={14} /> : <UserCheck size={14} />}</button></td></tr>)}</tbody></table><Pagination page={page} pageSize={PAGE_SIZE} total={users.data.total} onChange={setPage} /></div>}
    </Card> : <Card><p className="mb-4 text-sm text-ink-muted">Roles are built from the application's approved permission catalogue. Department roles are limited to scoped request work.</p>{roles.isLoading ? <LoadingState label="Loading roles" /> : roles.error ? <ErrorState message={errorMessage(roles.error)} onRetry={() => void roles.refetch()} /> : <div className="overflow-x-auto"><table className="w-full min-w-[650px] text-left text-sm"><thead className="bg-surface-alt text-xs uppercase text-ink-muted"><tr>{["Role", "User category", "Permissions", "Status", ""].map((label) => <th key={label} className="px-3 py-2">{label}</th>)}</tr></thead><tbody>{roles.data?.map((role) => <tr key={role.id} className="border-t border-line"><td className="px-3 py-2"><strong>{role.name}</strong>{role.description && <div className="text-xs text-ink-muted">{role.description}</div>}{role.is_system && <span className="mt-1 inline-block rounded bg-surface-alt px-2 py-0.5 text-xs text-ink-muted">Starting template</span>}</td><td className="px-3 py-2">{role.category === "DEPARTMENT" ? "Department User" : "EFM User"}</td><td className="px-3 py-2">{role.permissions.length}</td><td className="px-3 py-2">{role.is_active ? "Active" : "Inactive"}</td><td className="px-3 py-2 text-right"><button type="button" aria-label={`Edit ${role.name}`} disabled={role.name === "System Administrator"} onClick={() => setRoleDialog(role)} className="rounded border border-line p-1.5 hover:bg-surface-alt disabled:opacity-40"><Pencil size={14} /></button></td></tr>)}</tbody></table></div>}</Card>}
    {userDialog !== undefined && roles.data && <UserDialog key={userDialog?.id ?? "new-user"} user={userDialog} roles={roles.data} departments={departments.data ?? []} departmentsLoading={departments.isLoading} departmentsError={departments.isError ? errorMessage(departments.error) : null} retryDepartments={() => void departments.refetch()} onClose={() => setUserDialog(undefined)} />}
    {roleDialog !== undefined && <RoleDialog key={roleDialog?.id ?? "new-role"} role={roleDialog} onClose={() => setRoleDialog(undefined)} />}
  </div>;
}
