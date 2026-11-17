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
  description: string;
  path: string;
  icon: LucideIcon;
  permission?: string;
  anyPermissions?: string[];
}

// Items are shown only when the signed-in user holds the permission. The backend enforces the same rules independently.
export const NAV_ITEMS: NavItem[] = [
  { label: "Dashboard", description: "Incident volumes and financial overview", path: "/", icon: LayoutDashboard, anyPermissions: ["incident.view", "incident.oversight.view"] },
  { label: "Fraud Incident Registry", description: "Register, update and find incidents", path: "/incidents", icon: FileText, anyPermissions: ["incident.view", "incident.oversight.view"] },
  { label: "Historical Intelligence", description: "Search incidents and linked records", path: "/intelligence", icon: Search, anyPermissions: ["incident.view", "incident.oversight.view", "entity.view", "victim.view", "victim.search", "indicator.search"] },
  { label: "People & Organizations", description: "Reusable profiles linked to incidents", path: "/entities", icon: UserRound, permission: "entity.view" },
  { label: "Victim Registry", description: "People or customers affected by incidents", path: "/victims", icon: Users, anyPermissions: ["victim.view", "victim.search"] },
  { label: "Identifiers & Indicators", description: "Reusable identifiers linked to records", path: "/indicators", icon: Fingerprint, permission: "indicator.search" },
  { label: "Reports & Analytics", description: "Management and operational summaries", path: "/reports", icon: BarChart3, permission: "report.view" },
  { label: "Reference Data", description: "Maintain approved form and report values", path: "/references", icon: ListChecks, permission: "reference.manage" },
  { label: "Audit Trail", description: "Recorded user and data changes", path: "/audit", icon: ScrollText, permission: "audit.view" },
  { label: "User and Role Management", description: "Manage accounts and role assignments", path: "/admin", icon: Settings, permission: "user.manage" },
  { label: "System Status", description: "Application and database availability", path: "/status", icon: ShieldCheck },
];
