import React from "react";
import { cn } from "./ui";

interface DateRangePickerProps {
  startDate: string;
  endDate: string;
  onStartChange: (v: string) => void;
  onEndChange: (v: string) => void;
  className?: string;
}

export const DateRangePicker: React.FC<DateRangePickerProps> = ({
  startDate,
  endDate,
  onStartChange,
  onEndChange,
  className,
}) => (
  <div className={cn("flex flex-wrap items-center gap-2", className)}>
    <input
      type="date"
      value={startDate}
      onChange={(e) => onStartChange(e.target.value)}
      className="rounded-lg border border-line-subtle bg-surface-card px-2.5 py-1.5 text-xs text-ink-primary focus:border-brand focus:outline-none"
    />
    <span className="text-xs text-ink-secondary">to</span>
    <input
      type="date"
      value={endDate}
      onChange={(e) => onEndChange(e.target.value)}
      className="rounded-lg border border-line-subtle bg-surface-card px-2.5 py-1.5 text-xs text-ink-primary focus:border-brand focus:outline-none"
    />
  </div>
);
