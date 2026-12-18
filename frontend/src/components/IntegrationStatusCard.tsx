import React from "react";
import { Card, CardHeader, StatusBadge } from "./ui";

export interface IntegrationEntry {
  key: string;
  label: string;
  status?: string;
  message?: string;
}

export const IntegrationStatusCard: React.FC<{
  items: IntegrationEntry[];
  title?: string;
  subtitle?: string;
}> = ({
  items,
  title = "Integration Health",
  subtitle = "Live connection states",
}) => (
  <Card>
    <CardHeader title={title} subtitle={subtitle} />
    <div className="divide-y divide-line-subtle px-5 py-1">
      {items.map((item) => (
        <div
          key={item.key}
          className="flex items-center justify-between gap-3 py-3"
        >
          <div className="min-w-0">
            <p className="text-[13px] font-medium text-ink-primary">
              {item.label}
            </p>
            <p className="truncate text-[11.5px] text-ink-secondary">
              {item.message || "Not checked yet"}
            </p>
          </div>
          <StatusBadge status={item.status || "Unknown"} />
        </div>
      ))}
    </div>
  </Card>
);
