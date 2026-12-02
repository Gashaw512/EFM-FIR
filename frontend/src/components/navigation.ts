import {
  BarChart3,
  BellRing,
  BrainCircuit,
  FileText,
  LayoutDashboard,
  ListChecks,
  Search,
  type LucideIcon,
  Settings,
  ShieldCheck,
  Building2,
} from "lucide-react";

export interface NavItem {
  label: string;
  description: string;
  group: string;
  path: string;
  icon: LucideIcon;
  permission?: string;
  anyPermissions?: string[];
  routePaths?: { permission: string; path: string }[];
}

export const resolveNavPath = (item: NavItem, can: (permission: string) => boolean) =>
  item.routePaths?.find((entry) => can(entry.permission))?.path ?? item.path;

// Items are shown only when the signed-in user holds the permission. The backend enforces the same rules independently.
export const NAV_ITEMS: NavItem[] = [
  { group: "Workspace", label: "Dashboard", description: "Incident volumes and financial overview", path: "/", icon: LayoutDashboard, anyPermissions: ["incident.view", "incident.oversight.view"] },
  { group: "Workspace", label: "Incident Registry", description: "Register, update, and find fraud incidents", path: "/incidents", icon: FileText, anyPermissions: ["incident.view", "incident.oversight.view"] },
  { group: "Workspace", label: "Departmental Coordination", description: "Respond to requests within your authorized department", path: "/coordination", icon: Building2, permission: "coordination.request.view" },
  { group: "Workspace", label: "Historical Intelligence", description: "Search authorized historical records", path: "/intelligence", icon: Search, anyPermissions: ["incident.view", "incident.oversight.view", "entity.view", "victim.view", "victim.search", "indicator.search"] },
  { group: "Workspace", label: "EFM Intelligence", description: "Ask questions about recorded EFM-FIR information", path: "/efm-intelligence", icon: BrainCircuit, anyPermissions: ["incident.view", "incident.oversight.view", "report.view", "coordination.request.view"] },
  { group: "Workspace", label: "Reports & Analytics", description: "Approved incident and historical summaries", path: "/reports", icon: BarChart3, permission: "report.view" },
  { group: "Administration", label: "Reference Data", description: "Maintain approved incident types, departments and related values", path: "/references", icon: ListChecks, anyPermissions: ["reference.manage", "department.manage", "department.membership.manage"] },
  { group: "Administration", label: "User and Role Management", description: "Manage user accounts and role assignments", path: "/admin", icon: Settings, permission: "user.manage" },
  { group: "Administration", label: "Notifications", description: "Manage email connection and notification setup", path: "/notifications", icon: BellRing, permission: "system.health.manage" },
  { group: "Administration", label: "AI Intelligence Administration", description: "Manage AI service and approved information access", path: "/ai-governance", icon: BrainCircuit, permission: "system.health.manage" },
  { group: "Administration", label: "System Status & Audit", description: "Review system health and recorded changes", path: "/status", icon: ShieldCheck, anyPermissions: ["system.health.manage", "audit.view"], routePaths: [{ permission: "system.health.manage", path: "/status" }, { permission: "audit.view", path: "/audit" }] },
];
