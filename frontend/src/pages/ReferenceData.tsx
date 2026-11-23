import { useQueries, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { Card, ErrorState, inputClass, PageHeader, buttonPrimary } from "../components/ui";
import { api, errorMessage } from "../lib/api";

interface Ref { id: string; name: string; code?: string | null; description?: string | null; is_active: boolean; can_register?: boolean | null }
interface Branch extends Ref { code?: string | null }
interface TypeDraft { name: string; code: string; description: string }
interface BranchDraft { name: string; code: string }

export default function ReferenceData() {
  const qc = useQueryClient();
  const categories = useQuery({ queryKey: ["ref-types", "admin"], queryFn: async () => (await api.get<Ref[]>("/reference/fraud-types", { params: { include_inactive: true } })).data });
  const branches = useQuery({ queryKey: ["ref-branches", "admin"], queryFn: async () => (await api.get<Branch[]>("/reference/branches", { params: { include_inactive: true } })).data });
  const channels = useQuery({ queryKey: ["ref-channels"], queryFn: async () => (await api.get<string[]>("/reference/channels")).data });
  const subtypeQueries = useQueries({ queries: (categories.data ?? []).map((item) => ({
    queryKey: ["ref-subtypes", item.id],
    queryFn: async () => (await api.get<Ref[]>("/reference/fraud-subtypes", { params: { fraud_type_id: item.id, include_inactive: true } })).data,
  })) });
  const [newType, setNewType] = useState<TypeDraft>({ name: "", code: "", description: "" });
  const [newSubtype, setNewSubtype] = useState<Record<string, string>>({});
  const [typeDrafts, setTypeDrafts] = useState<Record<string, TypeDraft>>({});
  const [subtypeDrafts, setSubtypeDrafts] = useState<Record<string, string>>({});
  const [newBranch, setNewBranch] = useState<BranchDraft>({ name: "", code: "" });
  const [branchDrafts, setBranchDrafts] = useState<Record<string, BranchDraft>>({});
  const [channelsText, setChannelsText] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (categories.data) setTypeDrafts(Object.fromEntries(categories.data.map((item) => [item.id, { name: item.name, code: item.code ?? "", description: item.description ?? "" }])));
  }, [categories.data]);
  useEffect(() => {
    if (branches.data) setBranchDrafts(Object.fromEntries(branches.data.map((item) => [item.id, { name: item.name, code: item.code ?? "" }])));
  }, [branches.data]);

  const invalidate = async (...keys: string[]) => Promise.all(keys.map((key) => qc.invalidateQueries({ queryKey: [key] })));
  const submit = async (action: () => Promise<unknown>, keys: string[], message = "Reference data saved."): Promise<boolean> => {
    setError(""); setSuccess(""); setBusy(true);
    try { await action(); await invalidate(...keys); setSuccess(message); return true; }
    catch (e) { setError(errorMessage(e)); return false; }
    finally { setBusy(false); }
  };
  const createType = () => submit(() => api.post("/reference/fraud-types", { ...newType, code: newType.code.trim().toUpperCase(), description: newType.description || null }), ["ref-types"]).then((saved) => { if (saved) setNewType({ name: "", code: "", description: "" }); });
  const saveChannels = () => {
    const values = (channelsText ?? channels.data?.join("\n") ?? "").split("\n").map((value) => value.trim()).filter(Boolean);
    const removed = (channels.data ?? []).filter((value) => !values.some((next) => next.toLocaleLowerCase() === value.toLocaleLowerCase()));
    if (removed.length && !window.confirm(`Remove ${removed.length} channel${removed.length === 1 ? "" : "s"} from the active selection? Historical incidents keep their recorded channel values.`)) return;
    return submit(() => api.put("/reference/channels", { values }), ["ref-channels", "incident-channels"], "Reporting channels saved; historical records are unchanged.").then((saved) => { if (saved) setChannelsText(null); });
  };
  const createBranch = () => submit(() => api.post("/reference/branches", { name: newBranch.name, code: newBranch.code || null }), ["ref-branches", "incident-branches"]).then((saved) => { if (saved) setNewBranch({ name: "", code: "" }); });
  const confirmDeactivation = (label: string) => window.confirm(`Deactivate ${label}? It will no longer be offered for new registrations. Existing historical records will remain unchanged.`);

  if (categories.isLoading || branches.isLoading || channels.isLoading) return <p className="text-sm text-ink-muted">Loading reference values…</p>;
  const loadError = categories.error ?? branches.error ?? channels.error;
  if (loadError) return <ErrorState message={errorMessage(loadError)} onRetry={() => { void categories.refetch(); void branches.refetch(); void channels.refetch(); }} />;

  return <div className="space-y-5">
    <PageHeader title="Reference Data" description="Maintain approved incident types, branches, and reporting channels. Values in use are deactivated rather than deleted." />
    {error && <ErrorState message={error} />}
    {success && <p role="status" className="rounded-md border border-success/30 bg-success/5 p-3 text-sm text-success">{success}</p>}
    <div className="grid gap-4 xl:grid-cols-2">
      <Card title="Fraud incident types and ID codes">
        <form onSubmit={(e) => { e.preventDefault(); void createType(); }} className="grid gap-2 sm:grid-cols-2">
          <input aria-label="Incident type name" className={inputClass} maxLength={150} required placeholder="Approved incident type" value={newType.name} onChange={(e) => setNewType({ ...newType, name: e.target.value })} />
          <div className="sm:col-span-2">
            <input aria-label="Unique incident ID code" className={inputClass} minLength={2} maxLength={14} pattern="(WEG-)?[A-Za-z0-9]{2,10}" title="Enter an approved code such as WEG-SC or MBF." required placeholder="Approved code, e.g. WEG-SC" value={newType.code} onChange={(e) => setNewType({ ...newType, code: e.target.value.toUpperCase() })} />
            <p className="mt-1 text-xs text-ink-muted">Enter the approved code, such as WEG-SC. New incident IDs will follow WEG-SC-001; the number is assigned when an incident is saved.</p>
          </div>
          <input aria-label="Incident type description" className={`${inputClass} sm:col-span-2`} maxLength={2000} placeholder="Description (optional)" value={newType.description} onChange={(e) => setNewType({ ...newType, description: e.target.value })} />
          <button className={`${buttonPrimary} sm:col-span-2`} disabled={busy}>Add incident type</button>
        </form>
        <div className="mt-4 space-y-3">{(categories.data ?? []).map((item, index) => {
          const draft = typeDrafts[item.id] ?? { name: item.name, code: item.code ?? "", description: item.description ?? "" };
          const subtypes = subtypeQueries[index]?.data ?? [];
          return <section key={item.id} className="rounded-md border border-line p-3">
            <div className="mb-2 flex flex-wrap items-center justify-between gap-2"><div><div className="font-medium text-ink-strong">{item.name}</div><div className="text-xs text-ink-muted">{item.code ? `ID code: WEG-${item.code.replace(/^WEG-/, "")}` : "ID code not configured"} · {item.is_active ? "Active" : "Inactive"}</div></div>
              <button type="button" disabled={busy} className="rounded border px-3 py-1.5 text-xs" onClick={() => { if (item.is_active && !confirmDeactivation(`incident type “${item.name}”`)) return; void submit(() => api.patch(`/reference/fraud-types/${item.id}`, { is_active: !item.is_active }), ["ref-types"], item.is_active ? "Incident type deactivated; historical records are unchanged." : "Incident type reactivated."); }}>{item.is_active ? "Deactivate" : "Reactivate"}</button></div>
            <form onSubmit={(e) => { e.preventDefault(); void submit(() => api.patch(`/reference/fraud-types/${item.id}`, { ...draft, code: draft.code.trim().toUpperCase() || null }), ["ref-types", "incident-categories"]); }} className="grid gap-2 sm:grid-cols-2">
              <input aria-label={`Name for ${item.name}`} className={inputClass} maxLength={150} required value={draft.name} onChange={(e) => setTypeDrafts({ ...typeDrafts, [item.id]: { ...draft, name: e.target.value } })} />
              <div>
                <input aria-label={`ID code for ${item.name}`} className={inputClass} minLength={2} maxLength={14} pattern="(WEG-)?[A-Za-z0-9]{2,10}" title="Enter an approved code such as WEG-SC or MBF." value={draft.code ? `WEG-${draft.code.replace(/^WEG-/, "")}` : ""} onChange={(e) => setTypeDrafts({ ...typeDrafts, [item.id]: { ...draft, code: e.target.value.toUpperCase() } })} placeholder="Approved code, e.g. WEG-SC" />
                <p className="mt-1 text-xs text-ink-muted">The code is locked after it has been used for incident IDs.</p>
              </div>
              <input aria-label={`Description for ${item.name}`} className={`${inputClass} sm:col-span-2`} maxLength={2000} value={draft.description} onChange={(e) => setTypeDrafts({ ...typeDrafts, [item.id]: { ...draft, description: e.target.value } })} placeholder="Description" />
              <button className="rounded border px-3 py-2 text-sm sm:col-span-2" disabled={busy}>Save type details</button>
            </form>
            <details className="mt-3 border-t border-line pt-2"><summary className="cursor-pointer text-sm font-medium">Subtypes ({subtypes.length})</summary>
              <form onSubmit={(e) => { e.preventDefault(); void submit(() => api.post("/reference/fraud-subtypes", { name: newSubtype[item.id], fraud_type_id: item.id }), ["ref-subtypes"] ).then((saved) => { if (saved) setNewSubtype({ ...newSubtype, [item.id]: "" }); }); }} className="mt-2 flex gap-2">
                <input aria-label={`New subtype under ${item.name}`} className={inputClass} maxLength={150} required placeholder="Subtype name" value={newSubtype[item.id] ?? ""} onChange={(e) => setNewSubtype({ ...newSubtype, [item.id]: e.target.value })} />
                <button className="rounded border px-3 text-sm" disabled={busy}>Add subtype</button>
              </form>
              <ul className="mt-2 divide-y divide-line">{subtypes.map((subtype) => <li key={subtype.id} className="flex flex-wrap items-center gap-2 py-2">
                <input className={`${inputClass} min-w-[12rem] flex-1`} maxLength={150} value={subtypeDrafts[subtype.id] ?? subtype.name} onChange={(e) => setSubtypeDrafts({ ...subtypeDrafts, [subtype.id]: e.target.value })} />
                <span className="text-xs text-ink-muted">{subtype.is_active ? "Active" : "Inactive"}</span>
                <button type="button" className="rounded border px-2 py-1 text-xs" disabled={busy} onClick={() => void submit(() => api.patch(`/reference/fraud-subtypes/${subtype.id}`, { name: subtypeDrafts[subtype.id] ?? subtype.name }), ["ref-subtypes"])}>Save</button>
                <button type="button" className="rounded border px-2 py-1 text-xs" disabled={busy} onClick={() => { if (subtype.is_active && !confirmDeactivation(`fraud subtype “${subtype.name}”`)) return; void submit(() => api.patch(`/reference/fraud-subtypes/${subtype.id}`, { is_active: !subtype.is_active }), ["ref-subtypes"], subtype.is_active ? "Fraud subtype deactivated; historical records are unchanged." : "Fraud subtype reactivated."); }}>{subtype.is_active ? "Deactivate" : "Reactivate"}</button>
              </li>)}</ul>
            </details>
          </section>;
        })}</div>
        {categories.data?.length === 0 && <p className="mt-3 text-sm text-ink-muted">No incident types are configured.</p>}
      </Card>
      <Card title="Reporting channels">
        <p className="mb-2 text-sm text-ink-muted">Maintain the approved active list, one channel per line. Removing a value does not change historical incident records.</p>
        <textarea aria-label="Approved reporting channels" className={inputClass} rows={8} value={channelsText ?? channels.data?.join("\n") ?? ""} onChange={(e) => setChannelsText(e.target.value)} />
        <button type="button" className={`${buttonPrimary} mt-3`} disabled={busy} onClick={() => void saveChannels()}>Save active channels</button>
      </Card>
      <Card title="Responsible branches">
        <form onSubmit={(e) => { e.preventDefault(); void createBranch(); }} className="grid gap-2 sm:grid-cols-[1fr_1fr_auto]"><input aria-label="Branch name" className={inputClass} maxLength={200} required placeholder="Approved branch name" value={newBranch.name} onChange={(e) => setNewBranch({ ...newBranch, name: e.target.value })} /><input aria-label="Branch code" className={inputClass} maxLength={50} placeholder="Branch code (optional)" value={newBranch.code} onChange={(e) => setNewBranch({ ...newBranch, code: e.target.value })} /><button className={buttonPrimary} disabled={busy}>Add branch</button></form>
        <ul className="mt-4 divide-y divide-line">{(branches.data ?? []).map((item) => { const draft = branchDrafts[item.id] ?? { name: item.name, code: item.code ?? "" }; return <li key={item.id} className="grid gap-2 py-2 sm:grid-cols-[1fr_1fr_auto_auto]">
          <input aria-label={`Branch name ${item.name}`} className={inputClass} maxLength={200} value={draft.name} onChange={(e) => setBranchDrafts({ ...branchDrafts, [item.id]: { ...draft, name: e.target.value } })} />
          <input aria-label={`Branch code ${item.name}`} className={inputClass} maxLength={50} value={draft.code} onChange={(e) => setBranchDrafts({ ...branchDrafts, [item.id]: { ...draft, code: e.target.value } })} />
          <button type="button" className="rounded border px-3 py-2 text-xs" disabled={busy} onClick={() => void submit(() => api.patch(`/reference/branches/${item.id}`, { ...draft, code: draft.code || null }), ["ref-branches", "incident-branches"])}>Save</button>
          <button type="button" className="rounded border px-3 py-2 text-xs" disabled={busy} onClick={() => { if (item.is_active && !confirmDeactivation(`branch “${item.name}”`)) return; void submit(() => api.patch(`/reference/branches/${item.id}`, { is_active: !item.is_active }), ["ref-branches", "incident-branches"], item.is_active ? "Branch deactivated; historical records are unchanged." : "Branch reactivated."); }}>{item.is_active ? "Deactivate" : "Reactivate"}</button>
        </li>; })}</ul>
        {branches.data?.length === 0 && <p className="mt-3 text-sm text-ink-muted">No branches are configured.</p>}
      </Card>
      <Card title="Controlled workflow values"><p className="text-sm text-ink-muted">Severity levels are Low, Medium, High, and Critical. Incident statuses follow the approved workflow and are not editable here. Reference values in historical records are retained; hard deletion is not offered.</p></Card>
    </div>
  </div>;
}
