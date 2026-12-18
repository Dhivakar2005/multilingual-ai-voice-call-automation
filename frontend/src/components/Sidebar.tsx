import React from "react";
import { Link, useLocation } from "react-router-dom";
import {
  AlertTriangle,
  BarChart3,
  ChevronLeft,
  ChevronRight,
  Database,
  FileClock,
  LayoutDashboard,
  LogOut,
  MapPin,
  MessageSquare,
  PhoneCall,
  RefreshCw,
  Settings,
  ShoppingBag,
  Users,
  UtensilsCrossed,
  X,
} from "lucide-react";
import { useAuth } from "../contexts/AuthContext";
import { cn } from "./ui";

export interface NavItem {
  path: string;
  label: string;
  group: string;
  icon: React.ComponentType<{ className?: string }>;
}

export const NAV_GROUPS: Array<{ title: string; items: NavItem[] }> = [
  {
    title: "OVERVIEW",
    items: [
      {
        path: "/",
        label: "Restaurant Overview",
        group: "Overview",
        icon: LayoutDashboard,
      },
    ],
  },
  {
    title: "OPERATIONS",
    items: [
      {
        path: "/orders",
        label: "Order Management",
        group: "Operations",
        icon: ShoppingBag,
      },
      {
        path: "/delivery",
        label: "Delivery Management",
        group: "Operations",
        icon: MapPin,
      },
      {
        path: "/menu",
        label: "Menu Management",
        group: "Operations",
        icon: UtensilsCrossed,
      },
      {
        path: "/customers",
        label: "Customer Management",
        group: "Operations",
        icon: Users,
      },
    ],
  },
  {
    title: "AI & COMMUNICATION",
    items: [
      {
        path: "/calls",
        label: "Voice Call Management",
        group: "AI & Communication",
        icon: PhoneCall,
      },
      {
        path: "/whatsapp",
        label: "WhatsApp Management",
        group: "AI & Communication",
        icon: MessageSquare,
      },
      {
        path: "/analytics",
        label: "AI Analytics",
        group: "AI & Communication",
        icon: BarChart3,
      },
    ],
  },
  {
    title: "SYSTEM",
    items: [
      {
        path: "/explorer",
        label: "Database Explorer",
        group: "System",
        icon: Database,
      },
      {
        path: "/sync",
        label: "Synchronization",
        group: "System",
        icon: RefreshCw,
      },
      {
        path: "/schema-history",
        label: "Schema History",
        group: "System",
        icon: FileClock,
      },
      {
        path: "/logs",
        label: "Execution Logs",
        group: "System",
        icon: AlertTriangle,
      },
      {
        path: "/settings",
        label: "Settings",
        group: "System",
        icon: Settings,
      },
    ],
  },
];

export const ALL_NAV_ITEMS: NavItem[] = NAV_GROUPS.flatMap((g) => g.items);

interface SidebarProps {
  collapsed: boolean;
  onToggleCollapse: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
  onLogout: () => void;
}

export const Sidebar: React.FC<SidebarProps> = ({
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onCloseMobile,
  onLogout,
}) => {
  const location = useLocation();
  const { user } = useAuth();
  const logoSrc = user?.logo_url || "/dbh-logo.jpg";

  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-950/50 backdrop-blur-[1px] lg:hidden"
          onClick={onCloseMobile}
        />
      )}

      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-40 flex flex-col border-r border-line-subtle bg-surface-sidebar transition-all duration-200 lg:static",
          collapsed ? "w-[74px]" : "w-64",
          mobileOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0"
        )}
      >
        {/* Brand Section */}
        <div className="flex h-16 shrink-0 items-center justify-between border-b border-line-subtle px-4">
          <Link
            to="/"
            onClick={onCloseMobile}
            className="flex min-w-0 items-center gap-2.5"
          >
            <img
              src={logoSrc}
              alt="Dum Biryani House"
              className="h-9 w-9 shrink-0 rounded-xl border border-line-subtle object-cover"
            />
            {!collapsed && (
              <div className="min-w-0">
                <p className="truncate text-[13.5px] font-bold tracking-tight text-ink-primary">
                  Dum Biryani House
                </p>
                <p className="truncate text-[11px] font-medium text-ink-secondary">
                  Restaurant Operations
                </p>
              </div>
            )}
          </Link>

          <button
            type="button"
            onClick={onToggleCollapse}
            className="hidden rounded-lg p-1.5 text-ink-secondary transition-colors hover:bg-surface-hover hover:text-ink-primary lg:inline-flex"
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? (
              <ChevronRight className="h-4 w-4" />
            ) : (
              <ChevronLeft className="h-4 w-4" />
            )}
          </button>

          <button
            type="button"
            onClick={onCloseMobile}
            className="rounded-lg p-1.5 text-ink-secondary hover:bg-surface-hover lg:hidden"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Grouped Navigation */}
        <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
          {NAV_GROUPS.map((group) => (
            <div key={group.title}>
              {!collapsed && (
                <p className="mb-1.5 px-3 text-[10.5px] font-semibold uppercase tracking-wider text-ink-secondary/80">
                  {group.title}
                </p>
              )}
              <div className="space-y-0.5">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  const active = location.pathname === item.path;
                  return (
                    <Link
                      key={item.path}
                      to={item.path}
                      onClick={onCloseMobile}
                      title={collapsed ? item.label : undefined}
                      className={cn(
                        "group flex items-center gap-3 rounded-lg px-3 py-2 text-[13px] font-medium transition-colors",
                        collapsed && "justify-center px-2",
                        active
                          ? "bg-brand-soft text-brand"
                          : "text-ink-secondary hover:bg-surface-hover hover:text-ink-primary"
                      )}
                    >
                      <Icon
                        className={cn(
                          "h-4 w-4 shrink-0 transition-colors",
                          active
                            ? "text-brand"
                            : "text-ink-secondary group-hover:text-ink-primary"
                        )}
                      />
                      {!collapsed && (
                        <span className="truncate">{item.label}</span>
                      )}
                    </Link>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        {/* Sign Out */}
        <div className="border-t border-line-subtle p-3">
          <button
            type="button"
            onClick={onLogout}
            title={collapsed ? "Sign Out" : undefined}
            className={cn(
              "flex w-full items-center gap-3 rounded-lg px-3 py-2 text-[13px] font-medium text-ink-secondary transition-colors hover:bg-rose-500/10 hover:text-status-error",
              collapsed && "justify-center px-2"
            )}
          >
            <LogOut className="h-4 w-4 shrink-0" />
            {!collapsed && <span>Sign Out</span>}
          </button>
        </div>
      </aside>
    </>
  );
};
