import { ChevronDown, ChevronRight, LogOut, Menu, PanelLeftClose, PanelLeftOpen, X } from "lucide-react";
import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";

import { useAuth } from "../lib/auth";
import WegagenLogo from "./WegagenLogo";
import GlobalIntelligenceAssistant from "./GlobalIntelligenceAssistant";
import { NAV_ITEMS, resolveNavPath } from "./navigation";

export default function Layout() {
  const { user, logout, can } = useAuth();
  const { pathname } = useLocation();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [collapsedGroups, setCollapsedGroups] = useState<Record<string, boolean>>({ Administration: true });

  const items = NAV_ITEMS.filter((n) => n.permission ? can(n.permission) : n.anyPermissions ? n.anyPermissions.some(can) : true);
  const matchesPath = (item: (typeof NAV_ITEMS)[number]) => [item.path, ...(item.routePaths?.map((entry) => entry.path) ?? [])].some((path) => path === "/" ? pathname === "/" : pathname === path || pathname.startsWith(`${path}/`));
  const current = NAV_ITEMS.find(matchesPath);
  const crumb = pathname.startsWith("/efm-intelligence/demo") ? "EFM Intelligence Demonstration" : pathname.startsWith("/audit") ? "Audit Trail" : pathname.startsWith("/status") ? "System Status" : pathname.startsWith("/entities") ? "People & Organizations" : pathname.startsWith("/victims") ? "Victim Registry" : pathname.startsWith("/indicators") ? "Indicator Search" : current?.label ?? "Page";
  const groups = items.reduce<Array<{ label: string; items: typeof items }>>((result, item) => {
    let group = result.find((entry) => entry.label === item.group);
    if (!group) { group = { label: item.group, items: [] }; result.push(group); }
    group.items.push(item);
    return result;
  }, []);

  useEffect(() => {
    const active = groups.find((group) => group.items.some(matchesPath));
    if (active) setCollapsedGroups((value) => value[active.label] ? { ...value, [active.label]: false } : value);
  }, [pathname]);

  const nav = (compact: boolean, instance: "desktop" | "mobile") => (
    <nav className="min-h-0 flex-1 space-y-2 overflow-y-auto overscroll-contain p-2" aria-label="Primary">
      {groups.map((group) => <section key={group.label} aria-label={group.label}>
        {compact ? <h2 className="sr-only">{group.label}</h2> : <button
          type="button"
          aria-expanded={!collapsedGroups[group.label]}
          aria-controls={`${instance}-nav-group-${group.label.toLowerCase().replace(/[^a-z0-9]+/g, "-")}`}
          onClick={() => setCollapsedGroups((value) => ({ ...value, [group.label]: !value[group.label] }))}
          title={group.label}
          className="mb-1 flex w-full items-center justify-between rounded px-3 py-1.5 text-left text-[10px] font-semibold uppercase tracking-wider text-white/55 hover:bg-white/5 hover:text-white focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-accent"
        ><span>{group.label}</span>{collapsedGroups[group.label] ? <ChevronRight size={14} aria-hidden /> : <ChevronDown size={14} aria-hidden />}</button>}
        <div id={`${instance}-nav-group-${group.label.toLowerCase().replace(/[^a-z0-9]+/g, "-")}`} className={`space-y-1 ${!compact && collapsedGroups[group.label] ? "hidden" : ""}`}>{group.items.map((item) => {
          const { label, icon: Icon, description } = item;
          const path = resolveNavPath(item, can);
          return (
          <NavLink
            key={path}
            to={path}
            end={path === "/"}
            title={compact ? `${label} — ${description}` : undefined}
            onClick={() => setMobileOpen(false)}
            className={() =>
              `flex min-h-9 items-center gap-3 rounded-md border-l-4 px-3 py-2 text-sm transition-colors ${
                matchesPath(item) ? "border-brand-accent bg-white/10 font-semibold text-white" : "border-transparent text-white/80 hover:bg-white/5"
              }`
            }
          >
            <Icon size={18} aria-hidden className="shrink-0" />
            <span className={compact ? "sr-only" : "min-w-0"}>{label}</span>
          </NavLink>
        );})}</div>
      </section>)}
    </nav>
  );

  const brand = (compact: boolean, mobile = false) => (
    <div className={`flex shrink-0 items-center border-b border-white/10 ${compact ? "gap-1 px-1 py-3" : "gap-3 px-4 py-4"}`}>
      <WegagenLogo className={compact ? "h-6 w-6" : "h-10 w-20"} />
      <div className={`${compact ? "sr-only" : "min-w-0"}`}>
        <div className="text-base font-semibold leading-tight tracking-wide">EFM-FIR</div>
        <div className="text-[11px] leading-tight text-white/70">Enterprise Fraud Management</div>
      </div>
      <button
        type="button"
        onClick={() => mobile ? setMobileOpen(false) : setCollapsed((value) => !value)}
        aria-label={mobile ? "Close navigation" : compact ? "Expand sidebar" : "Collapse sidebar"}
        title={mobile ? "Close navigation" : compact ? "Expand sidebar" : "Collapse sidebar"}
        className={`ml-auto inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-md text-white/75 transition-colors hover:bg-white/10 hover:text-white focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-accent ${compact ? "h-6 w-6" : ""}`}
      >
        {mobile ? <X size={18} aria-hidden /> : compact ? <PanelLeftOpen size={18} aria-hidden /> : <PanelLeftClose size={18} aria-hidden />}
      </button>
    </div>
  );

  return (
    <div className="h-dvh overflow-hidden">
      <aside className={`fixed inset-y-0 left-0 z-30 hidden h-dvh shrink-0 flex-col overflow-hidden bg-ink-strong text-white md:flex ${collapsed ? "w-16" : "w-64"}`}>
        {brand(collapsed)}
        {nav(collapsed, "desktop")}
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-40 md:hidden" role="dialog" aria-modal="true" aria-label="Navigation">
          <div className="absolute inset-0 bg-ink-strong/50" onClick={() => setMobileOpen(false)} />
          <aside className="relative flex h-dvh w-64 flex-col overflow-hidden bg-ink-strong text-white">
            {brand(false, true)}
            {nav(false, "mobile")}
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
          {(pathname.startsWith("/intelligence") || pathname.startsWith("/entities") || pathname.startsWith("/victims") || pathname.startsWith("/indicators")) && <ContextLinks label="Historical records" links={[
            { label: "Historical Intelligence", path: "/intelligence", allowed: ["incident.view", "incident.oversight.view", "entity.view", "victim.view", "victim.search", "indicator.search"].some(can) },
            { label: "People & Organizations", path: "/entities", allowed: can("entity.view") },
            { label: "Victim Registry", path: "/victims", allowed: can("victim.view") || can("victim.search") },
            { label: "Indicator Search", path: "/indicators", allowed: can("indicator.search") },
          ]} pathname={pathname} />}
          {(pathname.startsWith("/status") || pathname.startsWith("/audit")) && <ContextLinks label="Administration records" links={[
            { label: "System Status", path: "/status", allowed: can("system.health.manage") },
            { label: "Audit Trail", path: "/audit", allowed: can("audit.view") },
          ]} pathname={pathname} />}
          <Outlet />
        </main>
      </div>
      <GlobalIntelligenceAssistant />
    </div>
  );
}

function ContextLinks({ label, links, pathname }: { label: string; links: { label: string; path: string; allowed: boolean }[]; pathname: string }) {
  const available = links.filter((link) => link.allowed);
  if (available.length < 2) return null;
  return <nav aria-label={label} className="mb-5 flex flex-wrap gap-2 border-b border-line pb-3">{available.map((link) => <NavLink key={link.path} to={link.path} aria-current={pathname === link.path || pathname.startsWith(`${link.path}/`) ? "page" : undefined} className={({ isActive }) => `rounded-md px-3 py-1.5 text-sm ${isActive || pathname.startsWith(`${link.path}/`) ? "bg-brand/10 font-semibold text-brand" : "text-ink-muted hover:bg-surface-alt hover:text-ink"}`}>{link.label}</NavLink>)}</nav>;
}
