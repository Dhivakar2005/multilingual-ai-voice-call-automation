import React from "react";
import { useTheme } from "../contexts/ThemeContext";
import { Card, CardHeader } from "./ui";

export function useChartTheme() {
  const { isDark } = useTheme();
  return {
    accent: isDark ? "#F08453" : "#D9683B",
    success: isDark ? "#34D399" : "#16A36A",
    warning: isDark ? "#FBBF24" : "#D99A24",
    error: isDark ? "#F87171" : "#DC4545",
    info: isDark ? "#60A5FA" : "#3B82F6",
    grid: isDark ? "#293548" : "#E2E8F0",
    axis: isDark ? "#94A3B8" : "#64748B",
  };
}

export const CustomChartTooltip: React.FC<{
  active?: boolean;
  payload?: any[];
  label?: string;
}> = ({ active, payload, label }) => {
  if (!active || !payload || payload.length === 0) return null;
  return (
    <div className="rounded-lg border border-line-subtle bg-surface-card px-3 py-2 text-xs shadow-lg">
      {label && (
        <p className="mb-1 font-semibold text-ink-primary">{label}</p>
      )}
      <div className="space-y-1">
        {payload.map((entry, idx) => (
          <div key={idx} className="flex items-center justify-between gap-4">
            <span className="flex items-center gap-1.5 text-ink-secondary">
              <span
                className="h-2 w-2 rounded-full"
                style={{ backgroundColor: entry.color }}
              />
              {entry.name}
            </span>
            <span className="font-semibold text-ink-primary">
              {entry.value}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
};

export const ChartCard: React.FC<{
  title: string;
  subtitle?: string;
  action?: React.ReactNode;
  heightClass?: string;
  children: React.ReactNode;
}> = ({ title, subtitle, action, heightClass = "h-64", children }) => (
  <Card>
    <CardHeader title={title} subtitle={subtitle} action={action} />
    <div className={`p-4 ${heightClass}`}>{children}</div>
  </Card>
);
