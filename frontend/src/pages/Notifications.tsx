import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { MailCheck, RefreshCw, Send, ShieldCheck } from "lucide-react";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { Link } from "react-router-dom";

import { Card, EmptyState, ErrorState, inputClass, PageHeader, Pagination, StatusBadge, buttonPrimary, buttonSecondary } from "../components/ui";
import { api, errorMessage } from "../lib/api";

type EmailSettings = {
  sender_email: string; sender_name: string; smtp_host: string; smtp_port: number;
  transport_security: "starttls" | "smtps"; authentication_required: boolean;
  auth_method: "none" | "basic" | "oauth2"; smtp_username: string | null; enabled: boolean;
};
type EmailStatus = {
  settings: EmailSettings | null; credential_configured: boolean; credential_source: string;
  connection_state: string; last_successful_test: string | null;
};
type Delivery = { id: string; event_type: string; event_reference: string | null; recipient_email: string; template_key: string; status: string; attempt_count: number; max_attempts: number; retryable: boolean; next_retry_at: string | null; last_attempt_at: string | null; sent_at: string | null; failure_reason: string | null; created_at: string };
type DeliveryPage = { items: Delivery[]; total: number; page: number; page_size: number };
type EmailTestResult = { state: "available" | "sent"; checked_at: string; message: string };
type Section = "Email Settings" | "Notification Rules" | "Email Templates" | "Delivery History";
const sections: Section[] = ["Email Settings", "Notification Rules", "Email Templates", "Delivery History"];
const stamp = (value?: string | null) => value ? new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(value)) : "Not available";

function Field({ id, label, children }: { id: string; label: string; children: ReactNode }) {
  return <div><label htmlFor={id} className="mb-1 block text-xs font-semibold text-ink">{label}</label>{children}</div>;
}

export default function Notifications() {
  const client = useQueryClient();
  const [section, setSection] = useState<Section>("Email Settings");
  const [draft, setDraft] = useState<EmailSettings>({ sender_email: "", sender_name: "EFM-FIR", smtp_host: "", smtp_port: 587,
    transport_security: "starttls", authentication_required: true, auth_method: "basic", smtp_username: "", enabled: false });
  const [recipient, setRecipient] = useState("");
  const [deliveryPage, setDeliveryPage] = useState(1);
  const [deliveryStatus, setDeliveryStatus] = useState("");
  const status = useQuery({ queryKey: ["email-delivery-status"], retry: false, queryFn: async () => (await api.get<EmailStatus>("/intelligence/email-delivery")).data });
  useEffect(() => { if (status.data?.settings) setDraft(status.data.settings); }, [status.data]);
  const save = useMutation({ mutationFn: async () => (await api.put<EmailStatus>("/intelligence/email-delivery", draft)).data,
    onSuccess: async () => { await client.invalidateQueries({ queryKey: ["email-delivery-status"] }); } });
  const check = useMutation({ mutationFn: async () => (await api.post<EmailTestResult>("/intelligence/email-delivery/test-connection")).data,
    onSuccess: async () => { await client.invalidateQueries({ queryKey: ["email-delivery-status"] }); } });
  const testEmail = useMutation({ mutationFn: async () => (await api.post<EmailTestResult>("/intelligence/email-delivery/test-email", { recipient })).data,
    onSuccess: async () => { setRecipient(""); await client.invalidateQueries({ queryKey: ["email-delivery-status"] }); } });
  const history = useQuery({ queryKey: ["notification-deliveries", deliveryPage, deliveryStatus], enabled: section === "Delivery History", retry: false, queryFn: async () => (await api.get<DeliveryPage>("/notifications/deliveries", { params: { page: deliveryPage, page_size: 50, status: deliveryStatus || undefined } })).data });
  const retry = useMutation({ mutationFn: async (deliveryId: string) => (await api.post(`/notifications/deliveries/${deliveryId}/retry`)).data,
    onSuccess: async () => { await client.invalidateQueries({ queryKey: ["notification-deliveries"] }); } });
  const saved = Boolean(status.data?.settings && Object.keys(draft).every((key) => draft[key as keyof EmailSettings] === status.data?.settings?.[key as keyof EmailSettings]));
  const update = <K extends keyof EmailSettings>(key: K, value: EmailSettings[K]) => setDraft((current) => ({ ...current, [key]: value }));

  return <div className="mx-auto max-w-5xl space-y-5">
    <PageHeader title="Notifications" description="Manage the approved email connection and review notification setup." />
    <div className="flex flex-wrap gap-1 border-b border-line" role="tablist" aria-label="Notification administration sections">
      {sections.map((item) => <button key={item} role="tab" aria-selected={section === item} onClick={() => setSection(item)} className={`border-b-2 px-3 py-2.5 text-sm font-medium ${section === item ? "border-brand text-brand" : "border-transparent text-ink-muted hover:text-ink"}`}>{item}</button>)}
    </div>

    {section === "Email Settings" && <>
      {status.isLoading ? <Card><p className="text-sm text-ink-muted">Loading email settings…</p></Card>
        : status.error ? <Card><ErrorState message={errorMessage(status.error)} onRetry={() => void status.refetch()} /></Card>
          : <Card title="Email connection">
            <div className="mb-5 flex flex-wrap items-center gap-2 text-xs"><span className="font-medium">Connection:</span><StatusBadge status={status.data?.connection_state === "available" ? "Connected" : status.data?.connection_state === "not_configured" ? "Not configured" : status.data?.connection_state === "not_tested" ? "Not tested" : "Needs attention"} /><span className="ml-1 text-ink-muted">Email account: {!draft.authentication_required ? "Approved relay" : status.data?.credential_configured ? "Credential configured" : "Credential not configured"}</span><span className="text-ink-muted">Last successful check: {stamp(status.data?.last_successful_test)}</span></div>
            <form id="notification-email-settings" className="space-y-5" onSubmit={(event: FormEvent) => { event.preventDefault(); save.mutate(); }}>
              <section><h3 className="mb-3 text-sm font-semibold">Email account</h3><div className="grid gap-3 sm:grid-cols-2">
                <Field id="sender-address" label="Sender email address"><input id="sender-address" type="email" required maxLength={254} className={inputClass} value={draft.sender_email} onChange={(event) => update("sender_email", event.target.value)} /></Field>
                <Field id="sender-display-name" label="Sender display name"><input id="sender-display-name" required maxLength={120} className={inputClass} value={draft.sender_name} onChange={(event) => update("sender_name", event.target.value)} /></Field>
                <Field id="email-server" label="Email server"><input id="email-server" required maxLength={253} className={inputClass} value={draft.smtp_host} onChange={(event) => update("smtp_host", event.target.value)} /></Field>
                <Field id="email-port" label="Port"><input id="email-port" type="number" min={1} max={65535} required className={inputClass} value={draft.smtp_port} onChange={(event) => update("smtp_port", Number(event.target.value))} /></Field>
              </div></section>
              <section className="border-t border-line pt-4"><h3 className="mb-3 text-sm font-semibold">Connection security</h3><div className="grid gap-3 sm:grid-cols-2">
                <Field id="email-security" label="Connection security"><select id="email-security" className={inputClass} value={draft.transport_security} onChange={(event) => update("transport_security", event.target.value as EmailSettings["transport_security"])}><option value="starttls">STARTTLS</option><option value="smtps">Implicit TLS (SMTPS)</option></select></Field>
                <label className="flex items-end gap-2 pb-2 text-sm"><input type="checkbox" checked={draft.authentication_required} onChange={(event) => setDraft((current) => ({ ...current, authentication_required: event.target.checked, auth_method: event.target.checked ? (current.auth_method === "none" ? "basic" : current.auth_method) : "none" }))} />Sign-in is required</label>
              </div></section>
              {draft.authentication_required && <section className="border-t border-line pt-4"><h3 className="mb-3 text-sm font-semibold">Account credentials</h3><div className="grid gap-3 sm:grid-cols-2">
                <Field id="email-username" label="Username or service identity"><input id="email-username" required maxLength={254} className={inputClass} value={draft.smtp_username ?? ""} onChange={(event) => update("smtp_username", event.target.value)} /></Field>
                <p className="self-end text-sm text-ink-muted">{status.data?.credential_configured ? "A credential is configured by an authorized server administrator." : "No server credential is configured."} Passwords and tokens are never displayed here.</p>
              </div></section>}
              <details className="border-t border-line pt-4"><summary className="cursor-pointer text-sm font-medium">Advanced settings</summary><div className="mt-3 space-y-3">
                <Field id="email-auth-method" label="Sign-in method"><select id="email-auth-method" disabled={!draft.authentication_required} className={inputClass} value={draft.auth_method} onChange={(event) => update("auth_method", event.target.value as EmailSettings["auth_method"])}><option value="basic">Username and server-managed password</option><option value="oauth2">OAuth2 access token managed by the server</option><option value="none">Approved relay without sign-in</option></select></Field>
                <p className="text-xs leading-5 text-ink-muted">Confirm the approved Microsoft 365 or Exchange method with bank IT. OAuth token issuance and renewal are managed outside this application. Email will not be sent automatically until event delivery is configured.</p>
                <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={draft.enabled} onChange={(event) => update("enabled", event.target.checked)} />Allow administrator-requested test emails</label>
              </div></details>
            </form>
            {save.isError && <div className="mt-3"><ErrorState message={errorMessage(save.error)} /></div>}{save.isSuccess && saved && <p role="status" className="mt-3 text-sm text-success">Settings saved. Check the connection before relying on delivery.</p>}
            <div className="mt-4 flex flex-wrap gap-2"><button type="submit" form="notification-email-settings" className={buttonPrimary} disabled={save.isPending || status.isLoading}>{save.isPending ? "Saving…" : "Save settings"}</button><button type="button" className={buttonSecondary} disabled={check.isPending || !saved} onClick={() => { check.reset(); check.mutate(); }}>{check.isPending ? "Checking…" : "Check connection"}</button><button type="button" className={buttonSecondary} disabled={saved || save.isPending} onClick={() => { if (status.data?.settings) setDraft(status.data.settings); save.reset(); check.reset(); }}>Cancel</button></div>
            {check.isError && <div className="mt-3"><ErrorState message={errorMessage(check.error)} /></div>}{check.data?.state === "available" && saved && <p role="status" className="mt-3 text-sm text-success"><MailCheck className="mr-1 inline" size={15} aria-hidden />{check.data.message} Checked {stamp(check.data.checked_at)}.</p>}
            <div className="mt-5 border-t border-line pt-4"><h3 className="text-sm font-semibold">Send a test email</h3><p className="mt-1 text-xs text-ink-muted">Only an administrator-requested test is sent. It contains no incident or customer information.</p><div className="mt-3 flex flex-wrap gap-2"><input aria-label="Test email recipient" type="email" required placeholder="recipient@example.org" className={`${inputClass} min-w-56 flex-1`} value={recipient} onChange={(event) => { setRecipient(event.target.value); testEmail.reset(); }} /><button type="button" className={buttonSecondary} disabled={!draft.enabled || !saved || !recipient.trim() || testEmail.isPending} onClick={() => testEmail.mutate()}>{testEmail.isPending ? "Sending…" : <><Send size={15} aria-hidden />Send test email</>}</button></div>{testEmail.isError && <div className="mt-3"><ErrorState message={errorMessage(testEmail.error)} /></div>}{testEmail.data?.state === "sent" && <p role="status" className="mt-3 text-sm text-success">{testEmail.data.message} ({stamp(testEmail.data.checked_at)})</p>}</div>
          </Card>}
    </>}

    {section === "Notification Rules" && <Card title="Automatic notification rules"><EmptyState title="Workflow notifications are not active" description="The application can queue and retry email deliveries, but incident, account and coordination actions are not connected to notification events yet." /><p className="mx-auto max-w-xl text-center text-xs text-ink-muted">Approved recipient rules and workflow connections are still required. Department-wide mailing lists are not assumed. Delivery also requires migration 0016 and the notification worker to be enabled.</p></Card>}
    {section === "Email Templates" && <Card title="Email templates"><EmptyState title="Editable email templates are not available" description="Delivery uses a fixed, non-confidential message format. Custom templates and workflow-specific content are not implemented." /></Card>}
    {section === "Delivery History" && <Card title="Delivery history">{history.isLoading ? <p className="text-sm text-ink-muted">Loading delivery history...</p> : history.error ? <ErrorState message={errorMessage(history.error)} onRetry={() => void history.refetch()} /> : <><div className="mb-3 max-w-xs"><label htmlFor="delivery-status-filter" className="mb-1 block text-xs font-semibold">Filter by status</label><select id="delivery-status-filter" className={inputClass} value={deliveryStatus} onChange={(event) => { setDeliveryStatus(event.target.value); setDeliveryPage(1); }}><option value="">All statuses</option><option value="pending">Pending</option><option value="processing">Processing</option><option value="sent">Sent</option><option value="failed">Failed</option><option value="skipped">Skipped</option></select></div>{history.data?.items.length ? <div className="overflow-x-auto"><table className="w-full min-w-[760px] text-left text-sm"><thead><tr className="border-b border-line text-xs text-ink-muted"><th className="py-2 pr-3">Event</th><th className="py-2 pr-3">Recipient</th><th className="py-2 pr-3">Date</th><th className="py-2 pr-3">Status</th><th className="py-2 pr-3">Attempts</th><th>Action</th></tr></thead><tbody>{history.data.items.map((delivery) => <tr key={delivery.id} className="border-b border-line/70"><td className="py-3 pr-3">{delivery.event_type.replace(/[._]/g, " ")}{delivery.event_reference && <span className="block text-xs text-ink-muted">{delivery.event_reference}</span>}</td><td className="py-3 pr-3">{delivery.recipient_email}</td><td className="py-3 pr-3">{stamp(delivery.sent_at ?? delivery.last_attempt_at ?? delivery.created_at)}</td><td className="py-3 pr-3"><StatusBadge status={delivery.status} />{delivery.failure_reason && <span className="block max-w-xs pt-1 text-xs text-danger">{delivery.failure_reason}</span>}</td><td className="py-3 pr-3">{delivery.attempt_count}/{delivery.max_attempts}</td><td>{delivery.status === "failed" && delivery.retryable ? <button type="button" className={buttonSecondary} disabled={retry.isPending} onClick={() => retry.mutate(delivery.id)}><RefreshCw size={14} aria-hidden />Retry</button> : <span className="text-xs text-ink-muted">No action</span>}</td></tr>)}</tbody></table><p className="mt-3 text-xs text-ink-muted">Showing {history.data.items.length} of {history.data.total} deliveries. Message content and credentials are not displayed.</p><Pagination page={history.data.page} pageSize={history.data.page_size} total={history.data.total} onChange={setDeliveryPage} />{retry.error && <div className="mt-3"><ErrorState message={errorMessage(retry.error)} /></div>}{retry.isSuccess && <p role="status" className="mt-3 text-sm text-success">Retry queued.</p>}</div> : <EmptyState title="No notification deliveries found" description={deliveryStatus ? "No deliveries have this status." : "The queue is available, but no business workflow currently creates notification events."} />}</>}<Link to="/audit" className="mt-3 inline-flex items-center gap-2 text-sm font-medium text-brand underline"><ShieldCheck size={15} aria-hidden />Open Audit Trail</Link></Card>}
  </div>;
}
