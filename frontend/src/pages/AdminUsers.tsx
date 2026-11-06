import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus, UserCheck, UserX as UserOff, X } from "lucide-react";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Card, EmptyState, ErrorState, LoadingState, PageHeader, Pagination, buttonPrimary, buttonSecondary, inputClass } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { useAuth } from "../lib/auth";

interface User {
  id: string;
  username: string;
  full_name: string;
  email: string | null;
  is_active: boolean;
  roles: string[];
  created_at: string;
  last_login_at: string | null;
}
interface UserPage {
  items: User[];
  total: number;
  page: number;
  page_size: number;
}
interface Role {
  id: string;
  name: string;
}

const PAGE_SIZE = 15;
const passwordRule = z
  .string()
  .min(12, "At least 12 characters")
  .refine((v) => v !== v.toLowerCase() && v !== v.toUpperCase() && /\d/.test(v), "Use upper-case and lower-case letters and a digit");

function makeSchema(isEdit: boolean) {
  return z.object({
    username: isEdit ? z.string() : z.string().trim().toLowerCase().regex(/^[a-z0-9._-]{3,100}$/, "3-100 characters: letters, digits, dot, underscore, hyphen"),
    full_name: z.string().trim().min(1, "Full name is required"),
    email: z.string().trim().refine((v) => v === "" || /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v), "Invalid email address"),
    password: isEdit ? z.union([z.literal(""), passwordRule]) : passwordRule,
    roles: z.array(z.string()).min(1, "Select at least one role"),
    is_active: z.boolean(),
  });
}
type FormValues = z.infer<ReturnType<typeof makeSchema>>;

function UserDialog({ user, roles, onClose }: { user: User | null; roles: Role[]; onClose: () => void }) {
  const isEdit = user !== null;
  const qc = useQueryClient();
  const [serverError, setServerError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<FormValues>({
    resolver: zodResolver(makeSchema(isEdit)),
    defaultValues: { username: user?.username ?? "", full_name: user?.full_name ?? "", email: user?.email ?? "", password: "", roles: user?.roles ?? [], is_active: user?.is_active ?? true },
  });

  const save = useMutation({
    mutationFn: async (v: FormValues) => {
      if (isEdit) {
        const body: Record<string, unknown> = { full_name: v.full_name, email: v.email, roles: v.roles, is_active: v.is_active };
        if (v.password) body.password = v.password;
        return api.patch(`/users/${user.id}`, body);
      }
      return api.post("/users", { ...v, email: v.email || null });
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["users"] });
      onClose();
    },
    onError: (e) => setServerError(errorMessage(e)),
  });

  useEffect(() => {
    const h = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [onClose]);

  const field = (id: string, label: string, error?: string, children?: React.ReactNode) => (
    <div>
      <label htmlFor={id} className="mb-1 block text-sm font-medium text-ink">{label}</label>
      {children}
      {error && <p className="mt-1 text-xs text-danger">{error}</p>}
    </div>
  );

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-label={isEdit ? "Edit user" : "Create user"}>
      <div className="absolute inset-0 bg-ink-strong/50" onClick={onClose} />
      <form onSubmit={handleSubmit((v) => { setServerError(null); save.mutate(v); })} noValidate className="relative max-h-full w-full max-w-md space-y-4 overflow-y-auto rounded-lg bg-white p-6">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-ink-strong">{isEdit ? "Edit user" : "Create user"}</h2>
          <button type="button" aria-label="Close" onClick={onClose}><X size={18} /></button>
        </div>
        {serverError && <div role="alert" className="rounded-md border border-danger/30 bg-danger/5 px-3 py-2 text-sm text-danger">{serverError}</div>}
        {field("u-username", "Username", errors.username?.message, <input id="u-username" disabled={isEdit} className={`${inputClass} disabled:bg-surface-alt`} {...register("username")} />)}
        {field("u-name", "Full name", errors.full_name?.message, <input id="u-name" className={inputClass} {...register("full_name")} />)}
        {field("u-email", "Email (optional)", errors.email?.message, <input id="u-email" type="email" className={inputClass} {...register("email")} />)}
        {field("u-pass", isEdit ? "New password (leave blank to keep current)" : "Initial password", errors.password?.message, <input id="u-pass" type="password" autoComplete="new-password" className={inputClass} {...register("password")} />)}
        <fieldset>
          <legend className="mb-1 text-sm font-medium text-ink">Roles</legend>
          <div className="space-y-1">
            {roles.map((r) => (
              <label key={r.id} className="flex items-center gap-2 text-sm text-ink">
                <input type="checkbox" value={r.name} {...register("roles")} /> {r.name}
              </label>
            ))}
          </div>
          {errors.roles && <p className="mt-1 text-xs text-danger">{errors.roles.message}</p>}
        </fieldset>
        <label className="flex items-center gap-2 text-sm text-ink"><input type="checkbox" {...register("is_active")} /> Account active</label>
        <div className="flex justify-end gap-2 pt-2">
          <button type="button" onClick={onClose} className={buttonSecondary}>Cancel</button>
          <button type="submit" disabled={save.isPending} className={buttonPrimary}>{save.isPending ? "Saving" : "Save"}</button>
        </div>
      </form>
    </div>
  );
}

export default function AdminUsers() {
  const { user: me } = useAuth();
  const qc = useQueryClient();
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [role, setRole] = useState("");
  const [active, setActive] = useState("");
  const [page, setPage] = useState(1);
  const [dialog, setDialog] = useState<{ user: User | null } | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  useEffect(() => {
    const t = setTimeout(() => { setSearch(searchInput.trim()); setPage(1); }, 300);
    return () => clearTimeout(t);
  }, [searchInput]);

  const roles = useQuery({ queryKey: ["roles"], queryFn: async () => (await api.get<Role[]>("/users/roles")).data });
  const users = useQuery({
    queryKey: ["users", search, role, active, page],
    queryFn: async () => (await api.get<UserPage>("/users", { params: { search: search || undefined, role: role || undefined, is_active: active === "" ? undefined : active === "true", page, page_size: PAGE_SIZE } })).data,
    placeholderData: (prev) => prev,
  });

  const toggle = useMutation({
    mutationFn: async (u: User) => api.patch(`/users/${u.id}`, { is_active: !u.is_active }),
    onSuccess: () => { setActionError(null); void qc.invalidateQueries({ queryKey: ["users"] }); },
    onError: (e) => setActionError(errorMessage(e)),
  });

  const fmt = (iso: string | null) => (iso ? new Date(iso).toLocaleString() : "Never");

  return (
    <div>
      <PageHeader
        title="Administration"
        description="User accounts and role assignments."
        actions={<button type="button" onClick={() => setDialog({ user: null })} disabled={!roles.data} className={buttonPrimary}><Plus size={16} aria-hidden /> New user</button>}
      />
      <Card>
        <div className="mb-4 grid gap-3 sm:grid-cols-3">
          <div>
            <label htmlFor="user-search" className="mb-1 block text-xs font-medium text-ink-muted">Search</label>
            <input id="user-search" value={searchInput} onChange={(e) => setSearchInput(e.target.value)} placeholder="Name, username or email" className={inputClass} />
          </div>
          <div>
            <label htmlFor="user-role" className="mb-1 block text-xs font-medium text-ink-muted">Role</label>
            <select id="user-role" value={role} onChange={(e) => { setRole(e.target.value); setPage(1); }} className={inputClass}>
              <option value="">All roles</option>
              {roles.data?.map((r) => <option key={r.id} value={r.name}>{r.name}</option>)}
            </select>
          </div>
          <div>
            <label htmlFor="user-active" className="mb-1 block text-xs font-medium text-ink-muted">Status</label>
            <select id="user-active" value={active} onChange={(e) => { setActive(e.target.value); setPage(1); }} className={inputClass}>
              <option value="">All</option>
              <option value="true">Active</option>
              <option value="false">Inactive</option>
            </select>
          </div>
        </div>
        {actionError && <div className="mb-3"><ErrorState message={actionError} /></div>}
        {users.isError ? (
          <ErrorState message={errorMessage(users.error)} onRetry={() => void users.refetch()} />
        ) : users.isLoading || !users.data ? (
          <LoadingState label="Loading users" />
        ) : users.data.items.length === 0 ? (
          <EmptyState title="No users found" description="Adjust the search or filters." />
        ) : (
          <div className="-mx-4 -mb-4 overflow-x-auto border-t border-line">
            <table className="w-full text-left text-sm">
              <thead className="bg-surface-alt text-xs uppercase text-ink-muted">
                <tr>{["User", "Roles", "Status", "Created", "Last sign-in", ""].map((h, i) => <th key={i} scope="col" className="px-4 py-2 font-medium">{h}</th>)}</tr>
              </thead>
              <tbody>
                {users.data.items.map((u) => (
                  <tr key={u.id} className="border-t border-line">
                    <td className="px-4 py-2">
                      <div className="font-medium text-ink-strong">{u.full_name}</div>
                      <div className="text-xs text-ink-muted">{u.username}{u.email ? ` - ${u.email}` : ""}</div>
                    </td>
                    <td className="px-4 py-2">{u.roles.join(", ")}</td>
                    <td className="px-4 py-2">
                      <span className={`inline-block rounded px-2 py-0.5 text-xs font-medium ${u.is_active ? "bg-success/10 text-success" : "bg-surface-alt text-ink-muted"}`}>{u.is_active ? "Active" : "Inactive"}</span>
                    </td>
                    <td className="whitespace-nowrap px-4 py-2">{new Date(u.created_at).toLocaleDateString()}</td>
                    <td className="whitespace-nowrap px-4 py-2">{fmt(u.last_login_at)}</td>
                    <td className="whitespace-nowrap px-4 py-2 text-right">
                      <button type="button" aria-label={`Edit ${u.username}`} onClick={() => setDialog({ user: u })} className="mr-2 rounded border border-line p-1.5 hover:bg-surface-alt"><Pencil size={14} /></button>
                      <button
                        type="button"
                        aria-label={`${u.is_active ? "Deactivate" : "Activate"} ${u.username}`}
                        disabled={toggle.isPending || u.id === me?.id}
                        title={u.id === me?.id ? "You cannot deactivate your own account" : undefined}
                        onClick={() => { if (!u.is_active || window.confirm(`Deactivate ${u.full_name}? They will be signed out and unable to log in.`)) toggle.mutate(u); }}
                        className="rounded border border-line p-1.5 hover:bg-surface-alt disabled:opacity-40"
                      >
                        {u.is_active ? <UserOff size={14} /> : <UserCheck size={14} />}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <Pagination page={page} pageSize={PAGE_SIZE} total={users.data.total} onChange={setPage} />
          </div>
        )}
      </Card>
      {dialog && roles.data && <UserDialog key={dialog.user?.id ?? "new"} user={dialog.user} roles={roles.data} onClose={() => setDialog(null)} />}
    </div>
  );
}
