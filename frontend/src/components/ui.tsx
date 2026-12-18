import React from "react";
import { AlertCircle, CheckCircle2, Info, Loader2, X } from "lucide-react";

export function cn(...classes: Array<string | false | null | undefined>) {
  return classes.filter(Boolean).join(" ");
}

export const inputClass =
  "w-full rounded-lg border border-line-subtle bg-surface-card px-3 py-2 text-sm text-ink-primary placeholder:text-ink-secondary/70 transition-colors focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/20";

export const selectClass =
  "rounded-lg border border-line-subtle bg-surface-card px-3 py-2 text-sm text-ink-primary transition-colors focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/20";

export const btnPrimaryClass =
  "inline-flex items-center justify-center gap-1.5 rounded-lg bg-brand px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-brand-hover disabled:cursor-not-allowed disabled:opacity-60";

export const btnSecondaryClass =
  "inline-flex items-center justify-center gap-1.5 rounded-lg border border-line-subtle bg-surface-card px-3.5 py-2 text-sm font-medium text-ink-primary transition-colors hover:bg-surface-hover disabled:cursor-not-allowed disabled:opacity-60";

export const Card: React.FC<{
  children: React.ReactNode;
  className?: string;
}> = ({ children, className }) => (
  <div
    className={cn(
      "rounded-xl border border-line-subtle bg-surface-card transition-colors",
      className
    )}
  >
    {children}
  </div>
);

export const CardHeader: React.FC<{
  title: string;
  subtitle?: string;
  action?: React.ReactNode;
}> = ({ title, subtitle, action }) => (
  <div className="flex items-start justify-between gap-4 border-b border-line-subtle px-5 py-3.5">
    <div className="min-w-0">
      <h3 className="text-[13.5px] font-semibold text-ink-primary">{title}</h3>
      {subtitle && (
        <p className="mt-0.5 text-xs text-ink-secondary">{subtitle}</p>
      )}
    </div>
    {action && <div className="shrink-0">{action}</div>}
  </div>
);

export const StatusBadge: React.FC<{ status: string; className?: string }> = ({
  status,
  className,
}) => {
  const s = (status || "Unknown").toLowerCase();
  let style =
    "bg-surface-muted text-ink-secondary border-line-subtle";
  let dot = "bg-ink-secondary";

  if (
    [
      "completed",
      "connected",
      "success",
      "delivered",
      "read",
      "accepted",
      "resolved",
      "available",
      "fresh",
      "oauth2",
      "service_account",
    ].includes(s)
  ) {
    style =
      "bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 border-emerald-500/25";
    dot = "bg-emerald-500";
  } else if (["processing", "partial", "pending", "stale", "public_readonly"].includes(s)) {
    style =
      "bg-amber-500/10 text-amber-700 dark:text-amber-400 border-amber-500/25";
    dot = "bg-amber-500";
  } else if (["order taken", "confirmed", "sent", "column_added", "dashboard_column_created"].includes(s)) {
    style =
      "bg-sky-500/10 text-sky-700 dark:text-sky-400 border-sky-500/25";
    dot = "bg-sky-500";
  } else if (
    ["error", "failed", "disconnected", "unavailable", "disabled", "column_removed"].includes(s)
  ) {
    style =
      "bg-rose-500/10 text-rose-700 dark:text-rose-400 border-rose-500/25";
    dot = "bg-rose-500";
  }

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium whitespace-nowrap",
        style,
        className
      )}
    >
      <span className={cn("h-1.5 w-1.5 rounded-full", dot)} />
      {status}
    </span>
  );
};

export const EmptyState: React.FC<{
  title: string;
  description: string;
  icon?: React.ReactNode;
  action?: React.ReactNode;
}> = ({ title, description, icon, action }) => (
  <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-line-subtle bg-surface-muted/40 px-6 py-10 text-center">
    <div className="mb-3 rounded-full border border-line-subtle bg-surface-card p-3 text-ink-secondary">
      {icon || <Info className="h-5 w-5" />}
    </div>
    <h4 className="text-sm font-semibold text-ink-primary">{title}</h4>
    <p className="mt-1 max-w-md text-xs text-ink-secondary">{description}</p>
    {action && <div className="mt-4">{action}</div>}
  </div>
);

export const LoadingSkeleton: React.FC<{ rows?: number }> = ({ rows = 4 }) => (
  <div className="space-y-3 p-5">
    {Array.from({ length: rows }).map((_, i) => (
      <div
        key={i}
        className="h-10 w-full animate-pulse rounded-lg bg-surface-muted"
      />
    ))}
  </div>
);

export const ConfirmationModal: React.FC<{
  open: boolean;
  title: string;
  description: string;
  confirmLabel?: string;
  loading?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}> = ({
  open,
  title,
  description,
  confirmLabel = "Confirm",
  loading = false,
  onConfirm,
  onCancel,
}) => {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4 backdrop-blur-[1px]">
      <div className="w-full max-w-md rounded-xl border border-line-subtle bg-surface-card p-6 shadow-xl">
        <div className="flex items-start justify-between gap-3">
          <h3 className="text-base font-semibold text-ink-primary">{title}</h3>
          <button
            onClick={onCancel}
            className="rounded-lg p-1 text-ink-secondary hover:bg-surface-hover hover:text-ink-primary"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <p className="mt-2 text-sm text-ink-secondary">{description}</p>
        <div className="mt-6 flex justify-end gap-2.5">
          <button
            onClick={onCancel}
            disabled={loading}
            className={btnSecondaryClass}
          >
            Cancel
          </button>
          <button
            onClick={onConfirm}
            disabled={loading}
            className={btnPrimaryClass}
          >
            {loading && <Loader2 className="h-4 w-4 animate-spin" />}
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
};

export const ConfirmDialog = ConfirmationModal;

export const Modal: React.FC<{
  open: boolean;
  title: string;
  onClose: () => void;
  children: React.ReactNode;
}> = ({ open, title, onClose, children }) => {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4 backdrop-blur-[1px]">
      <div className="w-full max-w-md rounded-xl border border-line-subtle bg-surface-card p-6 shadow-xl">
        <div className="mb-4 flex items-center justify-between">
          <h3 className="text-base font-semibold text-ink-primary">{title}</h3>
          <button
            onClick={onClose}
            className="rounded-lg p-1 text-ink-secondary hover:bg-surface-hover hover:text-ink-primary"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
};

export const Drawer: React.FC<{
  open: boolean;
  title: string;
  subtitle?: string;
  onClose: () => void;
  children: React.ReactNode;
}> = ({ open, title, subtitle, onClose, children }) => {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-950/50 backdrop-blur-[1px]">
      <div className="flex h-full w-full max-w-xl flex-col border-l border-line-subtle bg-surface-card shadow-2xl">
        <div className="flex items-start justify-between border-b border-line-subtle px-6 py-4">
          <div>
            <h2 className="text-base font-semibold text-ink-primary">{title}</h2>
            {subtitle && <p className="mt-0.5 text-xs text-ink-secondary">{subtitle}</p>}
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-ink-secondary hover:bg-surface-hover hover:text-ink-primary"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-6">{children}</div>
      </div>
    </div>
  );
};

export const ToastItem: React.FC<{
  type: "success" | "error" | "info";
  message: string;
  onClose: () => void;
}> = ({ type, message, onClose }) => (
  <div
    className={cn(
      "flex items-center gap-3 rounded-xl border bg-surface-card px-4 py-3 text-sm text-ink-primary shadow-lg",
      type === "success" && "border-emerald-500/40",
      type === "error" && "border-rose-500/40",
      type === "info" && "border-line-subtle"
    )}
  >
    {type === "success" && (
      <CheckCircle2 className="h-4 w-4 shrink-0 text-status-success" />
    )}
    {type === "error" && (
      <AlertCircle className="h-4 w-4 shrink-0 text-status-error" />
    )}
    {type === "info" && <Info className="h-4 w-4 shrink-0 text-brand" />}
    <span className="flex-1 text-xs font-medium">{message}</span>
    <button
      onClick={onClose}
      className="text-ink-secondary hover:text-ink-primary"
    >
      <X className="h-4 w-4" />
    </button>
  </div>
);

export function formatINR(amount: number | string | undefined | null): string {
  const num = Number(amount || 0);
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(num);
}
