import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { ErrorState, LoadingState, buttonPrimary, buttonSecondary, inputClass } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { useAuth } from "../lib/auth";

export interface OwnershipFraudType { id: string; name: string; }
interface DepartmentChoice { id: string; code: string; name: string; is_active: boolean; }
interface OwnershipDepartment { id: string; code: string; name: string; }
interface OwnershipResult {
  primary_department_id: string | null;
  primary_department_name: string | null;
  supporting_departments: OwnershipDepartment[];
  needs_review: boolean;
  legacy_mappings: { primary_department_name: string; legacy_source: string | null }[];
}
interface OwnershipHistory {
  id: string;
  primary_department_name: string;
  supporting_departments: OwnershipDepartment[];
  effective_from: string;
  effective_to: string | null;
  change_reason: string;
  legacy_source: string | null;
}
const localDate = () => { const now = new Date(); return now.getFullYear() + "-" + String(now.getMonth() + 1).padStart(2, "0") + "-" + String(now.getDate()).padStart(2, "0"); };

export default function FraudTypeOwnershipPanel({ type, onClose }: { type: OwnershipFraudType; onClose: () => void }) {
  const qc = useQueryClient();
  const { can } = useAuth();
  const [primary, setPrimary] = useState("");
  const [supporting, setSupporting] = useState<string[]>([]);
  const [effectiveFrom, setEffectiveFrom] = useState(localDate());
  const [reason, setReason] = useState("");
  const ownership = useQuery({ queryKey: ["fraud-type-ownership", type.id], queryFn: async () => (await api.get<OwnershipResult>("/organization/fraud-types/" + type.id + "/ownership")).data });
  const history = useQuery({ queryKey: ["fraud-type-ownership-history", type.id], queryFn: async () => (await api.get<OwnershipHistory[]>("/organization/fraud-types/" + type.id + "/ownership-history")).data });
  const departments = useQuery({ queryKey: ["organization-departments", "ownership"], queryFn: async () => (await api.get<DepartmentChoice[]>("/organization/departments")).data });
  useEffect(() => {
    if (!ownership.data) return;
    setPrimary(ownership.data.primary_department_id ?? "");
    setSupporting(ownership.data.supporting_departments.map((item) => item.id));
  }, [ownership.data]);
  const save = useMutation({
    mutationFn: async () => api.put("/organization/fraud-types/" + type.id + "/ownership", { primary_department_id: primary, supporting_department_ids: supporting, effective_from: effectiveFrom, reason }),
    onSuccess: async () => {
      setReason("");
      await Promise.all([
        qc.invalidateQueries({ queryKey: ["fraud-type-ownership", type.id] }),
        qc.invalidateQueries({ queryKey: ["fraud-type-ownership-history", type.id] }),
        qc.invalidateQueries({ queryKey: ["organization-departments"] }),
        qc.invalidateQueries({ queryKey: ["ref-types"] }),
      ]);
    },
  });
  return <div className="mt-4 rounded-lg border border-line bg-white p-4" aria-label={type.name + " department ownership"}>
    <div className="flex items-start justify-between gap-3"><div><h3 className="font-semibold text-ink-strong">{type.name} · Department ownership</h3><p className="mt-1 text-xs text-ink-muted">One effective mapping applies to this Fraud Incident Type. No incident is assigned or changed automatically.</p></div><button type="button" className={buttonSecondary} onClick={onClose}>Close</button></div>
    {ownership.isLoading || departments.isLoading ? <LoadingState label="Loading ownership" /> : ownership.error || departments.error ? <ErrorState message={errorMessage(ownership.error ?? departments.error)} onRetry={() => { void ownership.refetch(); void departments.refetch(); }} /> : <>
      {ownership.data?.needs_review ? <div className="my-3 rounded border border-warning/30 bg-warning/5 p-3 text-sm text-warning"><strong>Legacy mappings conflict.</strong> Existing mappings are preserved. Record a new effective mapping to resolve the conflict: {ownership.data.legacy_mappings.map((item) => item.primary_department_name + (item.legacy_source ? " (legacy " + item.legacy_source.slice(0, 8) + ")" : "")).join("; ")}</div> : <p className="my-3 text-sm">Current mapping: <strong>{ownership.data?.primary_department_name ?? "No primary department configured"}</strong>{ownership.data?.supporting_departments.length ? " · Supporting: " + ownership.data.supporting_departments.map((item) => item.name).join(", ") : ""}</p>}
      {can("reference.manage") && <form className="grid gap-2 border-y border-line py-3 sm:grid-cols-2 lg:grid-cols-4" onSubmit={(event) => { event.preventDefault(); save.mutate(); }}>
        <label className="text-xs font-medium">Primary department<select required className={inputClass + " mt-1"} value={primary} onChange={(event) => { setPrimary(event.target.value); setSupporting((current) => current.filter((id) => id !== event.target.value)); }}><option value="">Select department</option>{departments.data?.filter((item) => item.is_active).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
        <label className="text-xs font-medium">Supporting departments<select multiple className={inputClass + " mt-1 min-h-24"} value={supporting} onChange={(event) => setSupporting([...event.target.selectedOptions].map((item) => item.value))}>{departments.data?.filter((item) => item.is_active && item.id !== primary).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
        <label className="text-xs font-medium">Effective from<input required type="date" className={inputClass + " mt-1"} value={effectiveFrom} onChange={(event) => setEffectiveFrom(event.target.value)} /></label>
        <label className="text-xs font-medium">Reason for change<input required minLength={5} maxLength={500} className={inputClass + " mt-1"} value={reason} onChange={(event) => setReason(event.target.value)} /></label>
        <div className="flex items-end lg:col-span-4"><button className={buttonPrimary} disabled={save.isPending || !primary}>{save.isPending ? "Saving…" : "Save ownership"}</button></div>
        {save.error && <div className="lg:col-span-4"><ErrorState message={errorMessage(save.error)} /></div>}{save.isSuccess && <p role="status" className="text-sm text-success lg:col-span-4">Ownership saved and audited.</p>}
      </form>}
      <details className="mt-3"><summary className="cursor-pointer text-sm font-medium">Ownership history ({history.data?.length ?? 0})</summary>{history.isLoading ? <LoadingState label="Loading ownership history" /> : history.error ? <p className="mt-2 text-sm text-danger">{errorMessage(history.error)}</p> : history.data?.length ? <div className="mt-2 overflow-x-auto"><table className="w-full min-w-[600px] text-left text-xs"><thead><tr className="text-ink-muted"><th className="py-2">Effective period</th><th>Primary</th><th>Supporting</th><th>Change reason</th><th>Source</th></tr></thead><tbody>{history.data.map((row) => <tr key={row.id} className="border-t border-line"><td className="py-2">{row.effective_from} – {row.effective_to ?? "Current"}</td><td>{row.primary_department_name}</td><td>{row.supporting_departments.map((item) => item.name).join(", ") || "None"}</td><td>{row.change_reason}</td><td>{row.legacy_source ? "Preserved scenario mapping" : "Fraud type ownership"}</td></tr>)}</tbody></table></div> : <p className="mt-2 text-sm text-ink-muted">No ownership history.</p>}</details>
    </>}
  </div>;
}
