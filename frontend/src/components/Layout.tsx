import { ChevronsLeft, ChevronsRight, LogOut, Menu, X } from "lucide-react";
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

  const nav = (compact: boolean) => (
    <nav className="flex-1 space-y-1 p-3" aria-label="Primary">
      {items.map(({ label, path, icon: Icon }) => (
        <NavLink
          key={path}
          to={path}
          end={path === "/"}
          title={compact ? label : undefined}
          onClick={() => setMobileOpen(false)}
          className={({ isActive }) =>
            `flex items-center gap-3 rounded-md border-l-4 px-3 py-2 text-sm transition-colors ${
              isActive ? "border-brand-accent bg-white/10 font-semibold text-white" : "border-transparent text-white/80 hover:bg-white/5"
            }`
          }
        >
          <Icon size={18} aria-hidden className="shrink-0" />
          {!compact && <span>{label}</span>}
        </NavLink>
      ))}
    </nav>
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
    <div className="flex min-h-screen">
      <aside className={`hidden shrink-0 flex-col bg-ink-strong text-white md:flex ${collapsed ? "w-16" : "w-64"}`}>
        {brand(collapsed)}
        {nav(collapsed)}
        <button
          type="button"
          onClick={() => setCollapsed((c) => !c)}
          aria-label={collapsed ? "Expand navigation" : "Collapse navigation"}
          className="flex items-center gap-2 border-t border-white/10 px-5 py-3 text-xs text-white/70 hover:text-white"
        >
          {collapsed ? <ChevronsRight size={16} /> : <ChevronsLeft size={16} />}
          {!collapsed && "Collapse"}
        </button>
        {!collapsed && <div className="border-t border-white/10 px-5 py-3 text-xs text-white/60">Confidential - Internal Use Only</div>}
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-40 md:hidden" role="dialog" aria-modal="true" aria-label="Navigation">
          <div className="absolute inset-0 bg-ink-strong/50" onClick={() => setMobileOpen(false)} />
          <aside className="relative flex h-full w-64 flex-col bg-ink-strong text-white">
            <button type="button" aria-label="Close navigation" onClick={() => setMobileOpen(false)} className="absolute right-3 top-4 text-white/80">
              <X size={20} />
            </button>
            {brand(false)}
            {nav(false)}
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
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
        <main className="flex-1 p-4 md:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
