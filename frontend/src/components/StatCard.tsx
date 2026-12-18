import React from "react";
import { Card, cn } from "./ui";

interface StatCardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  icon: React.ReactNode;
  accent?: "brand" | "success" | "warning" | "error" | "neutral";
  trend?: string;
}

export const StatCard: React.FC<StatCardProps> = ({
  title,
  value,
  subtitle,
  icon,
  accent = "neutral",
  trend,
}) => {
  const iconStyle =
    accent === "brand"
      ? "bg-brand-soft text-brand"
      : accent === "success"
      ? "bg-emerald-500/10 text-status-success"
      : accent === "warning"
      ? "bg-amber-500/10 text-status-warning"
      : accent === "error"
      ? "bg-rose-500/10 text-status-error"
      : "bg-surface-muted text-ink-secondary";

  return (
    <Card className="p-4 transition-all duration-150 hover:border-brand/40">
      <div className="flex items-center justify-between gap-2">
        <span className="text-[12.5px] font-medium text-ink-secondary">
          {title}
        </span>
        <div className={cn("flex h-8 w-8 items-center justify-center rounded-lg", iconStyle)}>
          {icon}
        </div>
      </div>
      <div className="mt-2.5 flex items-baseline justify-between gap-2">
        <p className="text-[28px] font-bold leading-tight tracking-tight text-ink-primary">
          {value}
        </p>
        {trend && (
          <span className="text-[11px] font-medium text-status-success">
            {trend}
          </span>
        )}
      </div>
      {subtitle && (
        <p className="mt-1 text-[12px] text-ink-secondary">{subtitle}</p>
      )}
    </Card>
  );
};
