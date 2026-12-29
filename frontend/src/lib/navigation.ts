import {
  BarChart3,
  CheckSquare,
  Film,
  FolderKanban,
  LayoutDashboard,
  Package,
  Settings,
  type LucideIcon,
} from "lucide-react";

export interface NavItem {
  label: string;
  href: string;
  icon: LucideIcon;
  phase?: string;
}

export const APP_NAV_ITEMS: NavItem[] = [
  { label: "Dashboard", href: "/dashboard", icon: LayoutDashboard },
  { label: "Products", href: "/products", icon: Package, phase: "Phase 3" },
  { label: "Creative Projects", href: "/projects", icon: FolderKanban, phase: "Phase 4" },
  { label: "Video Library", href: "/library", icon: Film, phase: "Phase 3" },
  { label: "Approvals", href: "/approvals", icon: CheckSquare, phase: "Phase 5" },
  { label: "Analytics", href: "/analytics", icon: BarChart3, phase: "Phase 7" },
];

export const APP_SECONDARY_NAV_ITEMS: NavItem[] = [
  { label: "Settings", href: "/settings", icon: Settings },
];
