import React, { useEffect, useState } from "react";
import { BarChart3, IndianRupee, ShoppingBag, AlertTriangle, MessageSquare } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../services/api";
import { Card, CardHeader, EmptyState, LoadingSkeleton, cn, formatINR } from "../components/ui";
import { StatCard } from "../components/StatCard";
import { ChartCard, CustomChartTooltip, useChartTheme } from "../components/ChartCard";

export const AnalyticsPage: React.FC = () => {
  const [period, setPeriod] = useState("last_30_days");
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const chartColors = useChartTheme();

  useEffect(() => {
    setLoading(true);
    api
      .get("/api/analytics", { params: { period } })
      .then((res) => setData(res.data))
      .finally(() => setLoading(false));
  }, [period]);

  if (loading && !data) return <LoadingSkeleton rows={6} />;

  const ra = data?.restaurant_analytics || {};
  const va = data?.voice_analytics || {};
  const oa = data?.operational_analytics || {};

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-1.5 rounded-xl border border-line-subtle bg-surface-card p-1 w-fit">
        {[
          ["today", "Today"],
          ["last_7_days", "Last 7 Days"],
          ["last_30_days", "Last 30 Days"],
          ["all", "All Time"],
        ].map(([val, label]) => (
          <button
            key={val}
            type="button"
            onClick={() => setPeriod(val)}
            className={cn(
              "rounded-lg px-3 py-1.5 text-xs font-medium transition-colors",
              period === val
                ? "bg-brand text-white"
                : "text-ink-secondary hover:bg-surface-hover hover:text-ink-primary"
            )}
          >
            {label}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          title="Orders in Period"
          value={ra.total_orders ?? 0}
          icon={<ShoppingBag className="h-4 w-4" />}
          accent="brand"
        />
        <StatCard
          title="Revenue in Period"
          value={formatINR(ra.total_revenue)}
          icon={<IndianRupee className="h-4 w-4" />}
          accent="success"
        />
        <StatCard
          title="WhatsApp Failure Rate"
          value={`${oa.whatsapp_failure_rate ?? 0}%`}
          icon={<MessageSquare className="h-4 w-4" />}
          accent="warning"
        />
        <StatCard
          title="Sync Failure Rate"
          value={`${oa.sync_failure_rate ?? 0}%`}
          icon={<AlertTriangle className="h-4 w-4" />}
          accent="error"
        />
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <ChartCard title="Revenue Trends" subtitle="Daily revenue in INR">
          {(ra.daily_trends || []).length === 0 ? (
            <EmptyState
              title="No trend data"
              description="No orders found in the selected period."
              icon={<BarChart3 className="h-5 w-5" />}
            />
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={ra.daily_trends}>
                <CartesianGrid strokeDasharray="3 3" stroke={chartColors.grid} vertical={false} />
                <XAxis dataKey="date" tick={{ fontSize: 11, fill: chartColors.axis }} stroke={chartColors.grid} />
                <YAxis tick={{ fontSize: 11, fill: chartColors.axis }} stroke={chartColors.grid} />
                <Tooltip content={<CustomChartTooltip />} />
                <Line
                  type="monotone"
                  dataKey="revenue"
                  name="Revenue (INR)"
                  stroke={chartColors.accent}
                  strokeWidth={2}
                  dot={{ r: 3 }}
                />
              </LineChart>
            </ResponsiveContainer>
          )}
        </ChartCard>

        <ChartCard title="Top Selling Items" subtitle="By total quantity ordered">
          {(ra.top_selling_items || []).length === 0 ? (
            <EmptyState
              title="No item sales"
              description="Item sales will appear when Order_Items exist."
            />
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={ra.top_selling_items}>
                <CartesianGrid strokeDasharray="3 3" stroke={chartColors.grid} vertical={false} />
                <XAxis dataKey="item_name" tick={{ fontSize: 11, fill: chartColors.axis }} stroke={chartColors.grid} />
                <YAxis tick={{ fontSize: 11, fill: chartColors.axis }} stroke={chartColors.grid} />
                <Tooltip content={<CustomChartTooltip />} />
                <Bar
                  dataKey="quantity"
                  name="Quantity"
                  fill={chartColors.success}
                  radius={[6, 6, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          )}
        </ChartCard>
      </div>

      <Card>
        <CardHeader title="Voice & Operational Summary" subtitle="Aggregated call and workflow telemetry" />
        <div className="grid grid-cols-2 gap-4 p-5 sm:grid-cols-4">
          {[
            ["Total Calls", va.total_calls ?? 0],
            ["Successful Calls", va.successful_calls ?? 0],
            ["Failed Calls", va.failed_calls ?? 0],
            ["n8n Errors", oa.n8n_execution_errors ?? 0],
          ].map(([label, val]) => (
            <div
              key={String(label)}
              className="rounded-xl border border-line-subtle bg-surface-main p-3.5"
            >
              <p className="text-xs text-ink-secondary">{label}</p>
              <p className="mt-1 text-xl font-bold text-ink-primary">{val}</p>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
};
