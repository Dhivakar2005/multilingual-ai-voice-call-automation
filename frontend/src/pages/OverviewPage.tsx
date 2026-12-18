import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  IndianRupee,
  PhoneCall,
  RefreshCw,
  ShoppingBag,
  Users,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../services/api";
import {
  Card,
  CardHeader,
  EmptyState,
  LoadingSkeleton,
  StatusBadge,
  btnSecondaryClass,
  cn,
  formatINR,
} from "../components/ui";
import { StatCard } from "../components/StatCard";
import { ChartCard, CustomChartTooltip, useChartTheme } from "../components/ChartCard";
import { DateRangePicker } from "../components/DateRangePicker";
import { IntegrationStatusCard } from "../components/IntegrationStatusCard";

const PERIODS = [
  { value: "today", label: "Today" },
  { value: "yesterday", label: "Yesterday" },
  { value: "last_7_days", label: "Last 7 Days" },
  { value: "last_30_days", label: "Last 30 Days" },
  { value: "all", label: "All Time" },
  { value: "custom", label: "Custom" },
];

export const OverviewPage: React.FC = () => {
  const [period, setPeriod] = useState("today");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const chartColors = useChartTheme();

  const fetchSummary = async () => {
    setLoading(true);
    setError("");
    try {
      const params: any = { period };
      if (period === "custom" && startDate) {
        params.start_date = startDate;
        if (endDate) params.end_date = endDate;
      }
      const res = await api.get("/api/dashboard/summary", { params });
      setData(res.data);
    } catch (err: any) {
      setError(err?.response?.data?.detail || "Failed to load restaurant overview");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (period !== "custom" || startDate) {
      fetchSummary();
    }
  }, [period, startDate, endDate]);

  if (loading && !data) return <LoadingSkeleton rows={8} />;

  if (error && !data) {
    return (
      <EmptyState
        title="Unable to load overview"
        description={error}
        icon={<AlertCircle className="h-5 w-5 text-status-error" />}
        action={
          <button onClick={fetchSummary} className={btnSecondaryClass}>
            Retry
          </button>
        }
      />
    );
  }

  const kpis = data?.kpis || {};
  const voice = data?.voice_overview || {};
  const ops = data?.operations || {};
  const sync = data?.sync_summary || {};
  const charts = data?.charts || {};
  const health = data?.integration_health || {};
  const alerts = data?.alerts || [];

  const statusPieColors = [chartColors.info, chartColors.warning, chartColors.success];

  const integrationItems = [
    { key: "mongodb", label: "MongoDB", ...health.mongodb },
    { key: "google_sheets", label: "Google Sheets", ...health.google_sheets },
    { key: "n8n", label: "n8n Workflow", ...health.n8n },
    { key: "sarvam_ai", label: "Sarvam AI", ...health.sarvam_ai },
    { key: "whatsapp", label: "WhatsApp API", ...health.whatsapp },
  ];

  return (
    <div className="space-y-6">
      {/* Period Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-1.5 rounded-xl border border-line-subtle bg-surface-card p-1">
          {PERIODS.map((p) => (
            <button
              key={p.value}
              type="button"
              onClick={() => setPeriod(p.value)}
              className={cn(
                "rounded-lg px-3 py-1.5 text-xs font-medium transition-colors",
                period === p.value
                  ? "bg-brand text-white"
                  : "text-ink-secondary hover:bg-surface-hover hover:text-ink-primary"
              )}
            >
              {p.label}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {period === "custom" && (
            <DateRangePicker
              startDate={startDate}
              endDate={endDate}
              onStartChange={setStartDate}
              onEndChange={setEndDate}
            />
          )}
          <button
            type="button"
            onClick={fetchSummary}
            className={btnSecondaryClass}
          >
            <RefreshCw className={cn("h-3.5 w-3.5", loading && "animate-spin")} />
            <span className="text-xs">Refresh</span>
          </button>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        <StatCard
          title="Total Orders"
          value={kpis.total_orders ?? 0}
          subtitle={`All time: ${kpis.all_time_orders ?? 0}`}
          icon={<ShoppingBag className="h-4 w-4" />}
          accent="brand"
        />
        <StatCard
          title="Total Revenue"
          value={formatINR(kpis.total_revenue)}
          subtitle="From verified orders"
          icon={<IndianRupee className="h-4 w-4" />}
          accent="success"
        />
        <StatCard
          title="Voice Calls"
          value={kpis.total_voice_calls ?? 0}
          subtitle={`Conversion: ${voice.conversion_rate ?? 0}%`}
          icon={<PhoneCall className="h-4 w-4" />}
          accent="neutral"
        />
        <StatCard
          title="Total Customers"
          value={kpis.total_customers ?? 0}
          subtitle="Normalized profiles"
          icon={<Users className="h-4 w-4" />}
          accent="neutral"
        />
        <StatCard
          title="Processing Orders"
          value={kpis.processing_orders ?? 0}
          subtitle={`Awaiting: ${kpis.awaiting_processing ?? 0}`}
          icon={<Clock className="h-4 w-4" />}
          accent="warning"
        />
        <StatCard
          title="Completed Orders"
          value={kpis.completed_orders ?? 0}
          subtitle="Ready / delivered"
          icon={<CheckCircle2 className="h-4 w-4" />}
          accent="success"
        />
      </div>

      {/* Analytics Section */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <ChartCard
          title="Daily Orders & Revenue"
          subtitle="Actual database records"
        >
          {(charts.daily_series || []).length === 0 ? (
            <EmptyState
              title="No daily trend data"
              description="Switch to 'Last 30 Days' or 'All Time' to inspect historical orders."
            />
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={charts.daily_series}>
                <CartesianGrid strokeDasharray="3 3" stroke={chartColors.grid} vertical={false} />
                <XAxis dataKey="date" tick={{ fontSize: 11, fill: chartColors.axis }} stroke={chartColors.grid} />
                <YAxis tick={{ fontSize: 11, fill: chartColors.axis }} stroke={chartColors.grid} />
                <Tooltip content={<CustomChartTooltip />} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Line
                  type="monotone"
                  dataKey="orders"
                  stroke={chartColors.accent}
                  name="Orders"
                  strokeWidth={2}
                  dot={{ r: 3 }}
                />
                <Line
                  type="monotone"
                  dataKey="revenue"
                  stroke={chartColors.success}
                  name="Revenue (INR)"
                  strokeWidth={2}
                  dot={{ r: 3 }}
                />
              </LineChart>
            </ResponsiveContainer>
          )}
        </ChartCard>

        <ChartCard
          title="Top-Selling Menu Items"
          subtitle="Ranked by quantity ordered"
        >
          {(charts.top_selling_items || []).length === 0 ? (
            <EmptyState
              title="No item sales data"
              description="Item quantities appear here once Order_Items are synced."
            />
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.top_selling_items}>
                <CartesianGrid strokeDasharray="3 3" stroke={chartColors.grid} vertical={false} />
                <XAxis dataKey="item_name" tick={{ fontSize: 11, fill: chartColors.axis }} stroke={chartColors.grid} />
                <YAxis tick={{ fontSize: 11, fill: chartColors.axis }} stroke={chartColors.grid} />
                <Tooltip content={<CustomChartTooltip />} />
                <Bar
                  dataKey="quantity"
                  fill={chartColors.accent}
                  radius={[6, 6, 0, 0]}
                  name="Qty Sold"
                />
              </BarChart>
            </ResponsiveContainer>
          )}
        </ChartCard>
      </div>

      {/* Peak Time Distribution Chart */}
      <ChartCard
        title="Peak Time Distribution (Hourly IST)"
        subtitle={
          charts.busiest_hour
            ? `Busiest hour: ${charts.busiest_hour.label} (${charts.busiest_hour.orders} orders, ${charts.busiest_hour.calls} calls)`
            : "Order and voice-call volume by hour of day"
        }
        heightClass="h-72"
      >
        {(charts.peak_hours || []).length === 0 ? (
          <EmptyState
            title="No hourly activity data"
            description="Switch to 'Last 30 Days' or 'All Time' to inspect peak ordering hours."
          />
        ) : (
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={charts.peak_hours}>
              <CartesianGrid strokeDasharray="3 3" stroke={chartColors.grid} vertical={false} />
              <XAxis
                dataKey="label"
                interval={0}
                angle={-35}
                textAnchor="end"
                height={46}
                tick={{ fontSize: 10, fill: chartColors.axis }}
                stroke={chartColors.grid}
              />
              <YAxis
                allowDecimals={false}
                tick={{ fontSize: 11, fill: chartColors.axis }}
                stroke={chartColors.grid}
              />
              <Tooltip content={<CustomChartTooltip />} />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Bar
                dataKey="orders"
                name="Orders"
                fill={chartColors.accent}
                radius={[4, 4, 0, 0]}
              />
              <Bar
                dataKey="calls"
                name="Voice Calls"
                fill={chartColors.info}
                radius={[4, 4, 0, 0]}
              />
            </BarChart>
          </ResponsiveContainer>
        )}
      </ChartCard>

      {/* Order Status + Voice Agent Summary */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <ChartCard
          title="Order Status Distribution"
          subtitle="Order Taken → Processing → Completed"
        >
          {(data?.order_status_distribution || []).every((d: any) => d.count === 0) ? (
            <EmptyState
              title="No orders in selected period"
              description="Orders will appear here once synced from Google Sheets or n8n."
            />
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={data?.order_status_distribution || []}
                  dataKey="count"
                  nameKey="status"
                  cx="50%"
                  cy="50%"
                  innerRadius={52}
                  outerRadius={82}
                  paddingAngle={3}
                >
                  {(data?.order_status_distribution || []).map((_: any, idx: number) => (
                    <Cell key={idx} fill={statusPieColors[idx % statusPieColors.length]} />
                  ))}
                </Pie>
                <Tooltip content={<CustomChartTooltip />} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
              </PieChart>
            </ResponsiveContainer>
          )}
        </ChartCard>

        <Card>
          <CardHeader
            title="Voice Agent Overview"
            subtitle="Sarvam AI + n8n call metrics"
            action={<StatusBadge status={health.sarvam_ai?.status || "Unknown"} />}
          />
          <div className="grid grid-cols-2 gap-3 p-5 sm:grid-cols-3">
            {[
              ["Total Calls", voice.total_calls ?? 0],
              ["Successful", voice.successful_calls ?? 0],
              ["Failed", voice.failed_calls ?? 0],
              ["Avg Duration", `${voice.avg_duration_seconds ?? 0}s`],
              ["Orders Created", voice.orders_from_calls ?? 0],
              ["Conversion Rate", `${voice.conversion_rate ?? 0}%`],
            ].map(([label, val]) => (
              <div
                key={String(label)}
                className="rounded-xl border border-line-subtle bg-surface-main p-3.5"
              >
                <p className="text-[11.5px] font-medium text-ink-secondary">{label}</p>
                <p className="mt-1 text-xl font-bold text-ink-primary">{val}</p>
              </div>
            ))}
          </div>
        </Card>
      </div>

      {/* Health, Alerts & Sync Summary */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <IntegrationStatusCard items={integrationItems} />

        <Card>
          <CardHeader
            title="Alerts & Attention Required"
            subtitle="Operational & integration notices"
          />
          <div className="space-y-2.5 p-5">
            {alerts.length === 0 ? (
              <p className="text-xs text-ink-secondary">
                No active operational alerts.
              </p>
            ) : (
              alerts.map((a: any, i: number) => (
                <div
                  key={i}
                  className={cn(
                    "rounded-lg border p-3 text-xs",
                    a.severity === "error"
                      ? "border-rose-500/30 bg-rose-500/10 text-ink-primary"
                      : a.severity === "warning"
                      ? "border-amber-500/30 bg-amber-500/10 text-ink-primary"
                      : "border-sky-500/30 bg-sky-500/10 text-ink-primary"
                  )}
                >
                  <p className="font-semibold">{a.title}</p>
                  <p className="mt-0.5 text-ink-secondary">{a.message}</p>
                </div>
              ))
            )}
          </div>
        </Card>

        <Card>
          <CardHeader
            title="Synchronization Summary"
            subtitle="Google Sheets & Voice checkpoints"
            action={<StatusBadge status={sync.is_stale ? "Stale" : "Fresh"} />}
          />
          <div className="divide-y divide-line-subtle px-5 py-1 text-xs">
            {[
              [
                "Last Google Sheets Sync",
                sync.last_sheets_sync
                  ? new Date(sync.last_sheets_sync).toLocaleString()
                  : "Never",
              ],
              [
                "Last Voice History Sync",
                sync.last_voice_sync
                  ? new Date(sync.last_voice_sync).toLocaleString()
                  : "Never",
              ],
              [
                "Next Scheduled Sync",
                sync.next_scheduled_sync
                  ? new Date(sync.next_scheduled_sync).toLocaleTimeString()
                  : "—",
              ],
              ["Records Synchronized", sync.records_synchronized ?? 0],
              ["Failed Sync Attempts", sync.failed_sync_attempts ?? 0],
              ["Pending Outbox Writes", sync.pending_outbox ?? 0],
            ].map(([label, val]) => (
              <div key={String(label)} className="flex items-center justify-between py-2.5">
                <span className="text-ink-secondary">{label}</span>
                <span className="font-semibold text-ink-primary">{val}</span>
              </div>
            ))}
          </div>
        </Card>
      </div>

      {/* Lower Operations Tables */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader
            title="Recent Orders"
            subtitle="Latest orders in MongoDB"
            action={
              <Link to="/orders" className="text-xs font-medium text-brand hover:underline">
                View all
              </Link>
            }
          />
          <div className="divide-y divide-line-subtle px-5 py-1">
            {(ops.recent_orders || []).length === 0 ? (
              <p className="py-6 text-center text-xs text-ink-secondary">
                No recent orders.
              </p>
            ) : (
              ops.recent_orders.map((o: any) => (
                <div
                  key={o.order_id}
                  className="flex items-center justify-between gap-3 py-3 text-xs"
                >
                  <div className="min-w-0">
                    <p className="truncate font-semibold text-ink-primary">
                      {o.order_id} • {o.customer_name}
                    </p>
                    <p className="truncate text-ink-secondary">{o.items_summary}</p>
                  </div>
                  <div className="shrink-0 text-right">
                    <p className="font-semibold text-ink-primary">
                      {formatINR(o.total_amount)}
                    </p>
                    <StatusBadge status={o.status} className="mt-1" />
                  </div>
                </div>
              ))
            )}
          </div>
        </Card>

        <Card>
          <CardHeader
            title="Latest WhatsApp & Execution Logs"
            subtitle="Recent outbound messages and errors"
            action={
              <div className="flex items-center gap-3">
                {(ops.latest_errors || []).length > 0 && (
                  <button
                    type="button"
                    onClick={async () => {
                      await api.post("/api/logs/clear");
                      fetchSummary();
                    }}
                    className="text-xs font-medium text-ink-secondary hover:text-ink-primary"
                  >
                    Clear errors
                  </button>
                )}
                <Link to="/logs" className="text-xs font-medium text-brand hover:underline">
                  View logs
                </Link>
              </div>
            }
          />
          <div className="divide-y divide-line-subtle px-5 py-1">
            {(ops.latest_whatsapp || []).slice(0, 3).map((w: any, i: number) => (
              <div key={i} className="flex items-center justify-between gap-3 py-3 text-xs">
                <div className="min-w-0">
                  <p className="truncate font-medium text-ink-primary">
                    WhatsApp • {w.order_id} ({w.message_type})
                  </p>
                  <p className="text-ink-secondary">{w.customer_phone}</p>
                </div>
                <StatusBadge status={w.delivery_status} />
              </div>
            ))}
            {(ops.latest_errors || []).slice(0, 3).map((e: any, i: number) => (
              <div key={`err-${i}`} className="flex items-center justify-between gap-3 py-3 text-xs">
                <div className="min-w-0">
                  <p className="truncate font-medium text-status-error">{e.failed_step}</p>
                  <p className="truncate text-ink-secondary">{e.error_message}</p>
                </div>
                <StatusBadge status={e.status || "error"} />
              </div>
            ))}
            {(ops.latest_whatsapp || []).length === 0 &&
              (ops.latest_errors || []).length === 0 && (
                <p className="py-6 text-center text-xs text-ink-secondary">
                  No recent WhatsApp activity or execution errors.
                </p>
              )}
          </div>
        </Card>
      </div>
    </div>
  );
};
