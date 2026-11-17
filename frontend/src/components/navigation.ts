import {
  BarChart3,
  FileText,
  Fingerprint,
  LayoutDashboard,
  ListChecks,
  Search,
  type LucideIcon,
  ScrollText,
  Settings,
  ShieldCheck,
  UserRound,
  Users,
} from "lucide-react";

export interface NavItem {
  label: string;
  path: string;
  icon: LucideIcon;
  permission?: string;
  anyPermissions?: string[];
}

// Items are shown only when the signed-in user holds the permission. The backend enforces the same rules independently.
export const NAV_ITEMS: NavItem[] = [
  { label: "Dashboard", path: "/", icon: LayoutDashboard, anyPermissions: ["incident.view", "incident.oversight.view"] },
  { label: "Fraud Incident Registry", path: "/incidents", icon: FileText, anyPermissions: ["incident.view", "incident.oversight.view"] },
  { label: "Historical Intelligence", path: "/intelligence", icon: Search, anyPermissions: ["incident.view", "incident.oversight.view", "entity.view", "victim.view", "victim.search", "indicator.search"] },
  { label: "People & Organizations", path: "/entities", icon: UserRound, permission: "entity.view" },
  { label: "Victim Registry", path: "/victims", icon: Users, anyPermissions: ["victim.view", "victim.search"] },
  { label: "Identifiers & Indicators", path: "/indicators", icon: Fingerprint, permission: "indicator.search" },
  { label: "Reports & Analytics", path: "/reports", icon: BarChart3, permission: "report.view" },
  { label: "Reference Data", path: "/references", icon: ListChecks, permission: "reference.manage" },
  { label: "Audit Trail", path: "/audit", icon: ScrollText, permission: "audit.view" },
  { label: "User and Role Management", path: "/admin", icon: Settings, permission: "user.manage" },
  { label: "System Status", path: "/status", icon: ShieldCheck },
];
