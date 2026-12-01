import {
  BarChart3,
  BellRing,
  BrainCircuit,
  FileText,
  LayoutDashboard,
  ListChecks,
  Search,
  type LucideIcon,
  ScrollText,
  Settings,
  ShieldCheck,
  UserRound,
  Users,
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
}

// Items are shown only when the signed-in user holds the permission. The backend enforces the same rules independently.
export const NAV_ITEMS: NavItem[] = [
  { group: "Workspace", label: "Dashboard", description: "Incident volumes and financial overview", path: "/", icon: LayoutDashboard, anyPermissions: ["incident.view", "incident.oversight.view"] },
  { group: "Workspace", label: "EFM Intelligence", description: "Ask questions about recorded EFM-FIR information", path: "/efm-intelligence", icon: BrainCircuit, anyPermissions: ["incident.view", "incident.oversight.view", "report.view", "coordination.request.view"] },
  { group: "Incident Work", label: "Incident Registry", description: "Register, update, and find fraud incidents", path: "/incidents", icon: FileText, anyPermissions: ["incident.view", "incident.oversight.view"] },
  { group: "Incident Work", label: "Department Requests", description: "Respond to requests within your authorized scope", path: "/coordination", icon: Building2, permission: "coordination.request.view" },
  { group: "Historical Records", label: "Historical Intelligence", description: "Search incidents and connected records", path: "/intelligence", icon: Search, anyPermissions: ["incident.view", "incident.oversight.view", "entity.view", "victim.view", "victim.search", "indicator.search"] },
  { group: "Historical Records", label: "People & Organizations", description: "Maintain reusable individual and organization profiles", path: "/entities", icon: UserRound, permission: "entity.view" },
  { group: "Historical Records", label: "Victim Registry", description: "Records of people or customers affected by fraud", path: "/victims", icon: Users, anyPermissions: ["victim.view", "victim.search"] },
  // Identifier search is part of Historical Intelligence; the register remains available from its contextual links.
  { group: "Management", label: "Reports & Analytics", description: "Approved incident and historical summaries", path: "/reports", icon: BarChart3, permission: "report.view" },
  { group: "Administration", label: "Reference Data", description: "Maintain approved incident types, departments and related values", path: "/references", icon: ListChecks, anyPermissions: ["reference.manage", "department.manage", "department.membership.manage"] },
  { group: "Administration", label: "Audit Trail", description: "Review recorded user and data changes", path: "/audit", icon: ScrollText, permission: "audit.view" },
  { group: "Administration", label: "User and Role Management", description: "Manage user accounts and role assignments", path: "/admin", icon: Settings, permission: "user.manage" },
  { group: "Administration", label: "System Status", description: "Run application and server diagnostics", path: "/status", icon: ShieldCheck, permission: "system.health.manage" },
  { group: "Administration", label: "Notifications", description: "Manage email connection and notification setup", path: "/notifications", icon: BellRing, permission: "system.health.manage" },
  { group: "Administration", label: "AI Intelligence Administration", description: "Manage AI service and approved information access", path: "/ai-governance", icon: BrainCircuit, permission: "system.health.manage" },
];
