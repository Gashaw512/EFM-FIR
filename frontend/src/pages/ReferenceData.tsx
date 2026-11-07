import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { Card, ErrorState, inputClass, PageHeader, buttonPrimary } from "../components/ui";
import { api, errorMessage } from "../lib/api";

interface Ref { id: string; name: string }

export default function ReferenceData() {
  const qc = useQueryClient();
  const categories = useQuery({ queryKey: ["ref-types"], queryFn: async () => (await api.get<Ref[]>("/reference/fraud-types")).data });
  const channels = useQuery({ queryKey: ["ref-channels"], queryFn: async () => (await api.get<string[]>("/reference/channels")).data });
  const branches = useQuery({ queryKey: ["ref-branches"], queryFn: async () => (await api.get<Ref[]>("/reference/branches")).data });
  const [category, setCategory] = useState("");
  const [subtype, setSubtype] = useState("");
  const [branch, setBranch] = useState("");
  const [branchCode, setBranchCode] = useState("");
  const [channelsText, setChannelsText] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const invalidate = async (...keys: string[]) => Promise.all(keys.map((key) => qc.invalidateQueries({ queryKey: [key] })));
  const submit = async (action: () => Promise<unknown>, keys: string[]) => {
    setError(""); setBusy(true);
    try { await action(); await invalidate(...keys); }
    catch (e) { setError(errorMessage(e)); }
    finally { setBusy(false); }
  };
  const addCategory = () => submit(() => api.post("/reference/fraud-types", { name: category }), ["ref-types"]).then(() => setCategory(""));
  const addBranch = () => submit(() => api.post("/reference/branches", { name: branch, code: branchCode || null }), ["ref-branches"]).then(() => { setBranch(""); setBranchCode(""); });
  const saveChannels = () => submit(() => api.put("/reference/channels", { values: (channelsText ?? channels.data?.join("\n") ?? "").split("\n") }), ["ref-channels"]).then(() => setChannelsText(null));

  return <div>
    <PageHeader title="Reference Data" description="Manage approved values used by incident registration. Changes are recorded in the audit trail." />
    {error && <div className="mb-4"><ErrorState message={error} /></div>}
    <div className="grid gap-4 xl:grid-cols-2">
      <Card title="Fraud categories and types">
        <form onSubmit={(e) => { e.preventDefault(); void addCategory(); }} className="flex gap-2"><input aria-label="New fraud category" className={inputClass} maxLength={150} required value={category} onChange={(e) => setCategory(e.target.value)} placeholder="Approved category name" /><button className={buttonPrimary} disabled={busy}>Add category</button></form>
        <div className="mt-4 space-y-3">{categories.data?.map((item) => <div key={item.id} className="rounded-md border border-line p-3"><div className="font-medium text-ink-strong">{item.name}</div><form onSubmit={(e) => { e.preventDefault(); void submit(() => api.post("/reference/fraud-subtypes", { name: subtype, fraud_type_id: item.id }), ["ref-types"]).then(() => setSubtype("")); }} className="mt-2 flex gap-2"><input aria-label={`New fraud type under ${item.name}`} className={inputClass} maxLength={150} required value={subtype} onChange={(e) => setSubtype(e.target.value)} placeholder="Add fraud type" /><button className="rounded-md border border-line px-3 py-2 text-sm text-ink" disabled={busy}>Add type</button></form></div>)}</div>
        {categories.data?.length === 0 && <p className="mt-3 text-sm text-ink-muted">No categories are configured.</p>}
      </Card>
      <Card title="Detection channels">
        <p className="mb-2 text-sm text-ink-muted">Enter one approved channel per line. Previously recorded channel values remain visible.</p>
        <textarea aria-label="Approved detection channels" className={inputClass} rows={7} value={channelsText ?? channels.data?.join("\n") ?? ""} onChange={(e) => setChannelsText(e.target.value)} />
        <button type="button" className={`${buttonPrimary} mt-3`} disabled={busy} onClick={() => void saveChannels()}>Save channels</button>
      </Card>
      <Card title="Branches">
        <form onSubmit={(e) => { e.preventDefault(); void addBranch(); }} className="grid gap-2 sm:grid-cols-[1fr_1fr_auto]"><input aria-label="Branch name" className={inputClass} maxLength={200} required value={branch} onChange={(e) => setBranch(e.target.value)} placeholder="Approved branch name" /><input aria-label="Branch code" className={inputClass} maxLength={50} value={branchCode} onChange={(e) => setBranchCode(e.target.value)} placeholder="Branch code (optional)" /><button className={buttonPrimary} disabled={busy}>Add</button></form>
        <ul className="mt-4 divide-y divide-line">{branches.data?.map((item) => <li key={item.id} className="py-2 text-sm text-ink">{item.name}</li>)}</ul>
        {branches.data?.length === 0 && <p className="mt-3 text-sm text-ink-muted">No branch values are configured.</p>}
      </Card>
      <Card title="Fixed workflow values">
        <p className="text-sm text-ink-muted">Severity is validated by the backend as Low, Medium, High or Critical. Incident statuses are fixed to the approved lifecycle transition rules so administrator edits cannot create invalid workflows.</p>
      </Card>
    </div>
  </div>;
}
