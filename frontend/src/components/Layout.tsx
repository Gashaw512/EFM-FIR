import { ChevronsLeft, ChevronsRight, LogOut, Menu, ShieldCheck, X } from "lucide-react";
import { useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";

import { useAuth } from "../lib/auth";
import WegagenLogo from "./WegagenLogo";
import { NAV_ITEMS } from "./navigation";

export default function Layout() {
  const { user, logout, can } = useAuth();
  const { pathname } = useLocation();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  const items = NAV_ITEMS.filter((n) => n.permission ? can(n.permission) : n.anyPermissions ? n.anyPermissions.some(can) : true);
  const current = NAV_ITEMS.find((n) => (n.path === "/" ? pathname === "/" : pathname.startsWith(n.path)));
  const crumb = current?.label ?? (pathname.startsWith("/status") ? "System Status" : "Page");
  const groups = items.reduce<Array<{ label: string; items: typeof items }>>((result, item) => {
    let group = result.find((entry) => entry.label === item.group);
    if (!group) { group = { label: item.group, items: [] }; result.push(group); }
    group.items.push(item);
    return result;
  }, []);

  const nav = (compact: boolean) => (
    <nav className="min-h-0 flex-1 space-y-4 overflow-y-auto p-3" aria-label="Primary">
      {groups.map((group) => <section key={group.label} aria-label={group.label}>
        <h2 className={`mb-1 px-3 text-[10px] font-semibold uppercase tracking-wider text-white/45 ${compact ? "sr-only" : ""}`}>{group.label}</h2>
        <div className="space-y-1">{group.items.map(({ label, description, path, icon: Icon }) => (
          <NavLink
            key={path}
            to={path}
            end={path === "/"}
            title={compact ? `${label}: ${description}` : undefined}
            onClick={() => setMobileOpen(false)}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-md border-l-4 px-3 py-2 text-sm transition-colors ${
                isActive ? "border-brand-accent bg-white/10 font-semibold text-white" : "border-transparent text-white/80 hover:bg-white/5"
              }`
            }
          >
            <Icon size={18} aria-hidden className="shrink-0" />
            {compact ? <span className="sr-only">{label}: {description}</span> : <span className="min-w-0">{label}</span>}
          </NavLink>
        ))}</div>
      </section>)}
    </nav>
  );

  const sidebarControls = (compact: boolean, mobile = false) => (
    <div className="border-b border-white/10">
      <button
        type="button"
        onClick={() => mobile ? setMobileOpen(false) : setCollapsed((value) => !value)}
        aria-label={mobile ? "Close navigation" : compact ? "Expand navigation" : "Collapse navigation"}
        title={mobile ? undefined : compact ? "Expand navigation" : "Collapse navigation"}
        className={`flex w-full items-center gap-2 px-4 py-3 text-xs text-white/75 hover:bg-white/5 hover:text-white ${compact ? "justify-center px-2" : ""}`}
      >
        {mobile ? <X size={16} aria-hidden /> : compact ? <ChevronsRight size={16} aria-hidden /> : <ChevronsLeft size={16} aria-hidden />}
        {!compact && (mobile ? "Close navigation" : "Collapse")}
      </button>
      <div className={`flex items-center gap-2 px-4 pb-3 text-[10px] text-white/60 ${compact ? "justify-center px-2" : ""}`} title="Confidential - Internal Use Only">
        <ShieldCheck size={14} aria-hidden className="shrink-0" />
        {compact ? <span className="sr-only">Confidential - Internal Use Only</span> : <span>Confidential - Internal Use Only</span>}
      </div>
    </div>
  );

  const brand = (compact: boolean) => (
    <div className={`border-b border-white/10 ${compact ? "flex flex-col items-center gap-2 px-1 py-4" : "flex items-center gap-3 px-4 py-5"}`}>
      <WegagenLogo className={compact ? "h-10 w-12" : "h-12 w-24"} />
      <div className={compact ? "text-center" : "min-w-0"}>
        <div className={`font-semibold tracking-wide ${compact ? "text-[9px]" : "text-lg"}`}>EFM-FIR</div>
        {!compact && <div className="text-xs text-white/70">Enterprise Fraud Management Division</div>}
      </div>
    </div>
  );

  return (
    <div className="h-dvh overflow-hidden">
      <aside className={`fixed inset-y-0 left-0 z-30 hidden h-dvh shrink-0 flex-col overflow-hidden bg-ink-strong text-white md:flex ${collapsed ? "w-16" : "w-64"}`}>
        {sidebarControls(collapsed)}
        {brand(collapsed)}
        {nav(collapsed)}
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-40 md:hidden" role="dialog" aria-modal="true" aria-label="Navigation">
          <div className="absolute inset-0 bg-ink-strong/50" onClick={() => setMobileOpen(false)} />
          <aside className="relative flex h-dvh w-64 flex-col overflow-hidden bg-ink-strong text-white">
            {sidebarControls(false, true)}
            {brand(false)}
            {nav(false)}
          </aside>
        </div>
      )}

      <div className={`ml-0 flex h-dvh min-w-0 flex-col overflow-hidden ${collapsed ? "md:ml-16" : "md:ml-64"}`}>
        <header className="flex h-14 items-center justify-between gap-3 border-b border-line bg-white px-4 md:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <button type="button" aria-label="Open navigation" onClick={() => setMobileOpen(true)} className="text-ink md:hidden">
              <Menu size={20} />
            </button>
            <nav aria-label="Breadcrumb" className="truncate text-sm text-ink-muted">
              <span>EFM-FIR</span>
              <span className="mx-2">/</span>
              <span className="font-medium text-ink">{crumb}</span>
            </nav>
          </div>
          <div className="flex items-center gap-4">
            <div className="hidden text-right sm:block">
              <div className="text-sm font-medium text-ink">{user?.full_name}</div>
              <div className="text-xs text-ink-muted">{user?.roles.join(", ")}</div>
            </div>
            <button
              type="button"
              onClick={() => void logout()}
              className="inline-flex items-center gap-2 rounded-md border border-line px-3 py-1.5 text-sm text-ink hover:bg-surface-alt"
            >
              <LogOut size={16} aria-hidden />
              Log out
            </button>
          </div>
        </header>
        <main className="min-h-0 flex-1 overflow-y-auto p-4 md:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
