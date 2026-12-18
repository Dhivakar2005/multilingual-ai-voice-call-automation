import React, { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  Bell,
  ChevronDown,
  LogOut,
  Menu as MenuIcon,
  RefreshCw,
  Search,
  Settings,
  X,
} from "lucide-react";
import { ALL_NAV_ITEMS } from "./Sidebar";
import { ThemeToggle } from "./ThemeToggle";
import { StatusBadge, cn } from "./ui";
import { api } from "../services/api";
import { useAuth } from "../contexts/AuthContext";
import { useToast } from "../contexts/ToastContext";

interface TopNavbarProps {
  onOpenMobileMenu: () => void;
}

export const TopNavbar: React.FC<TopNavbarProps> = ({ onOpenMobileMenu }) => {
  const location = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const { showToast } = useToast();

  const [globalSearch, setGlobalSearch] = useState("");
  const [syncing, setSyncing] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [recentErrors, setRecentErrors] = useState<any[]>([]);
  const [dismissedIds, setDismissedIds] = useState<string[]>(() => {
    try {
      const raw = localStorage.getItem("dbh_dismissed_notifications");
      return raw ? JSON.parse(raw) : [];
    } catch {
      return [];
    }
  });

  const notifRef = useRef<HTMLDivElement>(null);
  const profileRef = useRef<HTMLDivElement>(null);

  const currentNav =
    ALL_NAV_ITEMS.find((n) => n.path === location.pathname) || ALL_NAV_ITEMS[0];

  const getNotifKey = (err: any) =>
    String(err.id || `${err.timestamp || ""}:${err.failed_step || ""}:${err.error_message || ""}`);

  const visibleAlerts = recentErrors.filter(
    (err) => !dismissedIds.includes(getNotifKey(err))
  );

  const fetchAlerts = async () => {
    try {
      const res = await api.get("/api/logs", { params: { page_size: 8 } });
      setRecentErrors(res.data.items || []);
    } catch {
      setRecentErrors([]);
    }
  };

  useEffect(() => {
    fetchAlerts();
  }, []);

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (notifRef.current && !notifRef.current.contains(e.target as Node)) {
        setNotifOpen(false);
      }
      if (profileRef.current && !profileRef.current.contains(e.target as Node)) {
        setProfileOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const toggleNotifications = async () => {
    const next = !notifOpen;
    setNotifOpen(next);
    if (next) {
      await fetchAlerts();
    }
  };

  const persistDismissed = (ids: string[]) => {
    const trimmed = ids.slice(-200);
    setDismissedIds(trimmed);
    try {
      localStorage.setItem("dbh_dismissed_notifications", JSON.stringify(trimmed));
    } catch {
      // ignore storage errors
    }
  };

  const dismissOneNotification = async (err: any) => {
    const key = getNotifKey(err);
    if (!dismissedIds.includes(key)) {
      persistDismissed([...dismissedIds, key]);
    }
    if (err.id) {
      try {
        await api.post(`/api/logs/${err.id}/clear`);
      } catch {
        // local dismiss still keeps UI clean
      }
    }
  };

  const clearAllNotifications = async () => {
    const keys = visibleAlerts.map(getNotifKey);
    persistDismissed(Array.from(new Set([...dismissedIds, ...keys])));
    const ids = visibleAlerts.map((e) => e.id).filter(Boolean);
    if (ids.length > 0) {
      try {
        await api.post("/api/logs/clear", { log_ids: ids });
      } catch {
        // local dismiss still keeps UI clean
      }
    }
  };

  const handleGlobalSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (!globalSearch.trim()) return;
    navigate(`/orders?search=${encodeURIComponent(globalSearch.trim())}`);
  };

  const handleQuickSync = async () => {
    setSyncing(true);
    try {
      const res = await api.post("/api/sync");
      showToast(
        `Sync ${res.data.status}: ${res.data.records_processed || 0} records processed`,
        res.data.status === "failed" ? "error" : "success"
      );
    } catch (err: any) {
      showToast(err?.response?.data?.detail || "Sync failed", "error");
    } finally {
      setSyncing(false);
    }
  };

  return (
    <header className="flex h-16 shrink-0 items-center justify-between gap-4 border-b border-line-subtle bg-surface-sidebar px-4 transition-colors lg:px-6">
      {/* Left: Mobile Menu + Page Title */}
      <div className="flex min-w-0 items-center gap-3">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-line-subtle text-ink-secondary hover:bg-surface-hover lg:hidden"
          aria-label="Open navigation"
        >
          <MenuIcon className="h-4 w-4" />
        </button>

        <h1 className="truncate text-[18px] font-semibold tracking-tight text-ink-primary sm:text-[22px]">
          {currentNav.label}
        </h1>
      </div>

      {/* Right: Search, Sync Now, Notifications, Theme Toggle, Profile */}
      <div className="flex items-center gap-2">
        <form onSubmit={handleGlobalSearch} className="hidden md:block">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-ink-secondary" />
            <input
              type="text"
              value={globalSearch}
              onChange={(e) => setGlobalSearch(e.target.value)}
              placeholder="Search order ID, phone..."
              className="h-9 w-48 rounded-lg border border-line-subtle bg-surface-main pl-8 pr-3 text-xs text-ink-primary placeholder:text-ink-secondary focus:border-brand focus:bg-surface-card focus:outline-none lg:w-60"
            />
          </div>
        </form>

        <button
          type="button"
          onClick={handleQuickSync}
          disabled={syncing}
          className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-line-subtle bg-surface-card px-3 text-xs font-medium text-ink-primary transition-colors hover:bg-surface-hover disabled:opacity-60"
          title="Synchronize Google Sheets Now"
        >
          <RefreshCw className={cn("h-3.5 w-3.5", syncing && "animate-spin")} />
          <span className="hidden sm:inline">{syncing ? "Syncing..." : "Sync Now"}</span>
        </button>

        {/* Notifications Panel */}
        <div className="relative" ref={notifRef}>
          <button
            type="button"
            onClick={toggleNotifications}
            className="relative inline-flex h-9 w-9 items-center justify-center rounded-lg border border-line-subtle bg-surface-card text-ink-secondary transition-colors hover:bg-surface-hover hover:text-ink-primary"
            title="Notifications & Alerts"
          >
            <Bell className="h-4 w-4" />
            {visibleAlerts.length > 0 && (
              <span className="absolute -right-1 -top-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-brand px-1 text-[10px] font-bold text-white">
                {visibleAlerts.length}
              </span>
            )}
          </button>

          {notifOpen && (
            <div className="absolute right-0 z-50 mt-2 w-80 rounded-xl border border-line-subtle bg-surface-card p-3 shadow-xl">
              <div className="mb-2 flex items-center justify-between border-b border-line-subtle pb-2">
                <span className="text-xs font-semibold text-ink-primary">
                  Recent Execution Alerts
                </span>
                <div className="flex items-center gap-3">
                  {visibleAlerts.length > 0 && (
                    <button
                      type="button"
                      onClick={clearAllNotifications}
                      className="text-[11px] font-medium text-ink-secondary transition-colors hover:text-ink-primary"
                    >
                      Clear all
                    </button>
                  )}
                  <Link
                    to="/logs"
                    onClick={() => setNotifOpen(false)}
                    className="text-[11px] font-medium text-brand hover:underline"
                  >
                    View all
                  </Link>
                </div>
              </div>
              {visibleAlerts.length === 0 ? (
                <p className="py-4 text-center text-xs text-ink-secondary">
                  No unread notifications.
                </p>
              ) : (
                <div className="max-h-72 space-y-2 overflow-y-auto pr-0.5">
                  {visibleAlerts.map((err, i) => (
                    <div
                      key={getNotifKey(err) || i}
                      className="rounded-lg border border-line-subtle bg-surface-main p-2.5 text-xs"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="flex min-w-0 items-center gap-1.5 font-medium text-ink-primary">
                          <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-status-warning" />
                          <span className="truncate">{err.failed_step}</span>
                        </span>
                        <div className="flex shrink-0 items-center gap-1.5">
                          <StatusBadge status={err.status || "error"} />
                          <button
                            type="button"
                            onClick={() => dismissOneNotification(err)}
                            className="rounded p-0.5 text-ink-secondary hover:bg-surface-hover hover:text-ink-primary"
                            title="Dismiss notification"
                          >
                            <X className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </div>
                      <p className="mt-1 line-clamp-2 text-[11px] text-ink-secondary">
                        {err.error_message}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        {/* Theme Switcher */}
        <ThemeToggle />

        {/* User Profile Menu */}
        <div className="relative" ref={profileRef}>
          <button
            type="button"
            onClick={() => setProfileOpen(!profileOpen)}
            className="inline-flex h-9 items-center gap-2 rounded-lg border border-line-subtle bg-surface-card px-2.5 text-xs transition-colors hover:bg-surface-hover"
          >
            <div className="flex h-6 w-6 items-center justify-center rounded-full bg-brand-soft text-[11px] font-semibold text-brand">
              {(user?.full_name || "A")[0].toUpperCase()}
            </div>
            <div className="hidden text-left sm:block">
              <p className="max-w-[96px] truncate font-medium leading-none text-ink-primary">
                {user?.full_name || "Admin"}
              </p>
              <p className="mt-0.5 text-[10px] capitalize leading-none text-ink-secondary">
                {user?.role || "owner"}
              </p>
            </div>
            <ChevronDown className="hidden h-3.5 w-3.5 text-ink-secondary sm:block" />
          </button>

          {profileOpen && (
            <div className="absolute right-0 z-50 mt-2 w-48 rounded-xl border border-line-subtle bg-surface-card p-1.5 shadow-xl">
              <div className="border-b border-line-subtle px-2.5 py-2">
                <p className="text-xs font-semibold text-ink-primary">
                  {user?.full_name || "Admin"}
                </p>
                <p className="text-[11px] text-ink-secondary">
                  @{user?.username || "admin"}
                </p>
              </div>
              <Link
                to="/settings"
                onClick={() => setProfileOpen(false)}
                className="mt-1 flex items-center gap-2 rounded-lg px-2.5 py-2 text-xs font-medium text-ink-primary hover:bg-surface-hover"
              >
                <Settings className="h-3.5 w-3.5 text-ink-secondary" />
                Settings
              </Link>
              <button
                type="button"
                onClick={() => {
                  setProfileOpen(false);
                  logout();
                }}
                className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-xs font-medium text-status-error hover:bg-rose-500/10"
              >
                <LogOut className="h-3.5 w-3.5" />
                Sign Out
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
};
