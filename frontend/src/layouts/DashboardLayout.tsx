import React, { useState } from "react";
import { Link, Outlet, useLocation } from "react-router-dom";
import { ChevronRight } from "lucide-react";
import { ALL_NAV_ITEMS, Sidebar } from "../components/Sidebar";
import { TopNavbar } from "../components/TopNavbar";
import { useAuth } from "../contexts/AuthContext";

export const DashboardLayout: React.FC = () => {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const { logout } = useAuth();
  const location = useLocation();

  const currentNav =
    ALL_NAV_ITEMS.find((n) => n.path === location.pathname) || ALL_NAV_ITEMS[0];

  return (
    <div className="flex h-screen overflow-hidden bg-surface-main text-ink-primary">
      <Sidebar
        collapsed={collapsed}
        onToggleCollapse={() => setCollapsed(!collapsed)}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
        onLogout={logout}
      />

      <div className="flex flex-1 flex-col overflow-hidden">
        <TopNavbar onOpenMobileMenu={() => setMobileOpen(true)} />
        <main className="flex-1 overflow-y-auto p-4 lg:p-6">
          <div className="mx-auto max-w-[1440px]">
            <nav
              aria-label="Breadcrumb"
              className="mb-4 flex items-center gap-1.5 text-xs font-medium text-ink-secondary"
            >
              <Link to="/" className="transition-colors hover:text-ink-primary">
                Dum Biryani House
              </Link>
              <ChevronRight className="h-3.5 w-3.5 opacity-60" />
              <span>{currentNav.group}</span>
              <ChevronRight className="h-3.5 w-3.5 opacity-60" />
              <span className="text-ink-primary">{currentNav.label}</span>
            </nav>
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
};
