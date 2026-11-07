import {
  BarChart3,
  FileSpreadsheet,
  FileText,
  LayoutDashboard,
  Link2,
  type LucideIcon,
  ScrollText,
  Search,
  Settings,
  UserX,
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
  { label: "Incident Registry", path: "/incidents", icon: FileText, anyPermissions: ["incident.view", "incident.oversight.view"] },
  { label: "Entity Intelligence", path: "/entities", icon: UserX, permission: "incident.view" },
  { label: "Victim Registry", path: "/victims", icon: Users, permission: "incident.view" },
  { label: "Historical Search", path: "/search", icon: Search, permission: "incident.view" },
  { label: "Related Incidents", path: "/related", icon: Link2, permission: "incident.view" },
  { label: "Reports & Analytics", path: "/reports", icon: BarChart3, permission: "report.view" },
  { label: "Excel Management", path: "/excel", icon: FileSpreadsheet, permission: "export.records" },
  { label: "Audit Trail", path: "/audit", icon: ScrollText, permission: "audit.view" },
  { label: "Administration", path: "/admin", icon: Settings, permission: "user.manage" },
];
