import React, { useEffect, useState } from "react";
import {
  Activity,
  ArrowDownLeft,
  ArrowUpRight,
  Bot,
  Bug,
  CheckCircle2,
  Clock,
  Headphones,
  Languages,
  MessageSquare,
  PhoneCall,
  RefreshCw,
  RotateCw,
  ShieldAlert,
  User,
  XCircle,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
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
  Drawer,
  EmptyState,
  StatusBadge,
  btnPrimaryClass,
  btnSecondaryClass,
  cn,
} from "../components/ui";
import { StatCard } from "../components/StatCard";
import { ChartCard, CustomChartTooltip, useChartTheme } from "../components/ChartCard";
import { DataTable, TableColumn } from "../components/DataTable";
import { SearchBar } from "../components/SearchBar";
import { FilterDropdown } from "../components/FilterDropdown";
import { useToast } from "../contexts/ToastContext";

export const CallsPage: React.FC = () => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [activeTab, setActiveTab] = useState<"overview" | "diagnostics">("overview");
  const [search, setSearch] = useState("");
  const [direction, setDirection] = useState("");
  const [language, setLanguage] = useState("");
  const [callScope, setCallScope] = useState("all");
  const [selectedCall, setSelectedCall] = useState<any>(null);
  const [transcriptTab, setTranscriptTab] = useState<"original" | "translated">("original");
  const { showToast } = useToast();
  const chartColors = useChartTheme();

  const fetchCalls = async () => {
    setLoading(true);
    try {
      const res = await api.get("/api/calls", {
        params: {
          search: search || undefined,
          direction: direction || undefined,
          language: language || undefined,
          call_scope: callScope,
        },
      });
      setData(res.data);
    } catch (err: any) {
      showToast(err?.response?.data?.detail || "Failed to load voice calls", "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchCalls();
  }, [direction, language, callScope]);

  const handleSyncCalls = async () => {
    setSyncing(true);
    try {
      const res = await api.post("/api/calls/sync");
      if (res.data.ok) {
        showToast(`Synced ${res.data.synced} calls from Sarvam AI`, "success");
        fetchCalls();
      } else {
        showToast(res.data.reason || "Sarvam sync unavailable", "info");
        fetchCalls();
      }
    } finally {
      setSyncing(false);
    }
  };

  const analytics = data?.analytics || {};
  const diagnostics = analytics?.diagnostics || {};
  const sarvam = data?.sarvam_status || {};
  const items: any[] = data?.items || [];
  const langOptions: string[] = (analytics.language_distribution || []).map(
    (l: any) => l.language
  );

  const dirColors = [chartColors.accent, chartColors.info, chartColors.warning];

  const mainColumns: TableColumn<any>[] = [
    {
      key: "call_id",
      header: "Interaction ID",
      render: (c) => (
        <div>
          <div className="font-mono text-[11.5px] font-semibold text-ink-primary">
            {c.call_id}
          </div>
          {c.is_debug_call && (
            <span className="mt-0.5 inline-flex items-center gap-1 rounded bg-surface-muted px-1.5 py-0.5 text-[10px] font-medium text-ink-secondary">
              <Bug className="h-2.5 w-2.5" /> Debug
            </span>
          )}
        </div>
      ),
    },
    {
      key: "customer",
      header: "Customer",
      render: (c) => (
        <div>
          <div className="font-medium text-ink-primary">
            {c.customer_name || "Unknown Caller"}
          </div>
          <div className="text-[11px] text-ink-secondary">
            {c.phone || c.user_contact_masked || "—"}
          </div>
        </div>
      ),
    },
    {
      key: "direction",
      header: "Direction",
      render: (c) => {
        const isOut = String(c.channel_direction || "").toLowerCase() === "outbound";
        return (
          <span className="inline-flex items-center gap-1 capitalize text-ink-primary">
            {isOut ? (
              <ArrowUpRight className="h-3.5 w-3.5 text-brand" />
            ) : (
              <ArrowDownLeft className="h-3.5 w-3.5 text-status-success" />
            )}
            {c.channel_direction || "—"}
          </span>
        );
      },
    },
    {
      key: "language",
      header: "Language",
      render: (c) => c.language || "—",
    },
    {
      key: "duration",
      header: "Duration",
      render: (c) => (
        <span className="font-medium">{Number(c.duration_seconds || 0).toFixed(1)}s</span>
      ),
    },
    {
      key: "latency",
      header: "AI / User Latency",
      render: (c) => (
        <span className="text-[11px] text-ink-secondary">
          <strong className="text-ink-primary">
            {Number(c.average_agent_response_time_in_seconds || 0).toFixed(2)}s
          </strong>{" "}
          / {Number(c.average_user_response_time_in_seconds || 0).toFixed(2)}s
        </span>
      ),
    },
    {
      key: "status",
      header: "Outcome",
      render: (c) => (
        <div className="flex flex-col items-start gap-1">
          <StatusBadge status={c.call_status || "unknown"} />
          {c.goal_overall_status && (
            <span className="text-[10.5px] text-ink-secondary">
              Goal: {c.goal_overall_status}
            </span>
          )}
        </div>
      ),
    },
    {
      key: "started_at",
      header: "Start Time",
      className: "text-ink-secondary whitespace-nowrap",
      render: (c) =>
        c.started_at ? new Date(c.started_at).toLocaleString() : "—",
    },
  ];

  const diagnosticColumns: TableColumn<any>[] = [
    {
      key: "call_id",
      header: "Interaction ID",
      render: (c) => (
        <span className="font-mono text-[11px] font-semibold text-ink-primary">
          {c.call_id}
        </span>
      ),
    },
    {
      key: "msgs",
      header: "Messages",
      render: (c) => c.num_messages ?? 0,
    },
    {
      key: "agent_rt",
      header: "AI Resp (s)",
      render: (c) => `${Number(c.average_agent_response_time_in_seconds || 0).toFixed(2)}s`,
    },
    {
      key: "user_rt",
      header: "User Resp (s)",
      render: (c) => `${Number(c.average_user_response_time_in_seconds || 0).toFixed(2)}s`,
    },
    {
      key: "channel",
      header: "Channel / Provider / Protocol",
      render: (c) => (
        <span className="text-[11px] text-ink-secondary">
          {c.channel_type || "—"} • {c.channel_provider || "—"} •{" "}
          {c.channel_protocol || "—"}
        </span>
      ),
    },
    {
      key: "retries",
      header: "Retries (Client / Server)",
      render: (c) => `${c.retry_attempt ?? 1} / ${c.server_retry_attempt ?? 1}`,
    },
    {
      key: "issues",
      header: "Log Issues",
      render: (c) => (
        <StatusBadge status={c.has_log_issues ? "Error" : "Success"} />
      ),
    },
    {
      key: "goal",
      header: "Goal Criteria",
      render: (c) =>
        Array.isArray(c.goal_criteria) && c.goal_criteria.length > 0
          ? `${c.goal_criteria.length} criteria`
          : c.goal_overall_status || "no_criteria",
    },
    {
      key: "debug",
      header: "Debug Call",
      render: (c) => (c.is_debug_call ? "Yes" : "No"),
    },
  ];

  const renderTranscript = (call: any) => {
    const rawTurns =
      transcriptTab === "original"
        ? call.original_transcript
        : call.translate_transcript;

    if (Array.isArray(rawTurns) && rawTurns.length > 0) {
      return (
        <div className="space-y-2.5">
          {rawTurns.map((turn: any, idx: number) => {
            const isAgent = String(turn.role || "").toLowerCase().includes("agent");
            return (
              <div
                key={idx}
                className={cn(
                  "rounded-xl border p-3 text-xs",
                  isAgent
                    ? "border-brand/25 bg-brand-soft"
                    : "border-line-subtle bg-surface-main"
                )}
              >
                <div className="mb-1 flex items-center gap-1.5 text-[11px] font-semibold text-ink-secondary">
                  {isAgent ? (
                    <Bot className="h-3.5 w-3.5 text-brand" />
                  ) : (
                    <User className="h-3.5 w-3.5 text-ink-primary" />
                  )}
                  <span className="capitalize text-ink-primary">
                    {turn.role || "Speaker"}
                  </span>
                </div>
                <p className="leading-relaxed text-ink-primary">{turn.text}</p>
              </div>
            );
          })}
        </div>
      );
    }

    if (transcriptTab === "original" && call.transcript) {
      return (
        <pre className="whitespace-pre-wrap rounded-xl border border-line-subtle bg-surface-main p-3.5 font-sans text-xs text-ink-primary">
          {call.transcript}
        </pre>
      );
    }

    return (
      <EmptyState
        title={`No ${transcriptTab} transcript available`}
        description="Sarvam did not return transcript turns for this interaction."
      />
    );
  };

  return (
    <div className="space-y-5">
      {/* Top Status & Tab Bar */}
      <Card className="p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3">
            <StatusBadge status={sarvam.status || "Unknown"} />
            <span className="text-xs text-ink-secondary">
              {sarvam.message || "Sarvam AI Voice Analytics status"}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="flex rounded-xl border border-line-subtle bg-surface-main p-1">
              <button
                type="button"
                onClick={() => setActiveTab("overview")}
                className={cn(
                  "rounded-lg px-3 py-1.5 text-xs font-medium transition-colors",
                  activeTab === "overview"
                    ? "bg-brand text-white"
                    : "text-ink-secondary hover:text-ink-primary"
                )}
              >
                Main Call Analytics
              </button>
              <button
                type="button"
                onClick={() => setActiveTab("diagnostics")}
                className={cn(
                  "rounded-lg px-3 py-1.5 text-xs font-medium transition-colors",
                  activeTab === "diagnostics"
                    ? "bg-brand text-white"
                    : "text-ink-secondary hover:text-ink-primary"
                )}
              >
                AI Performance & Diagnostics
              </button>
            </div>

            <button
              type="button"
              onClick={handleSyncCalls}
              disabled={syncing}
              className={btnSecondaryClass}
            >
              <RefreshCw className={cn("h-3.5 w-3.5", syncing && "animate-spin")} />
              <span className="text-xs">Sync Sarvam Calls</span>
            </button>
          </div>
        </div>
      </Card>

      {activeTab === "overview" ? (
        <>
          {/* Section 1: Main Dashboard KPIs */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
            <StatCard
              title="Total Calls"
              value={analytics.total_calls ?? 0}
              subtitle="interaction_id count"
              icon={<PhoneCall className="h-4 w-4" />}
              accent="brand"
            />
            <StatCard
              title="Successful Calls"
              value={analytics.successful_calls ?? 0}
              subtitle="Goal / completed"
              icon={<CheckCircle2 className="h-4 w-4" />}
              accent="success"
            />
            <StatCard
              title="Failed Calls"
              value={analytics.failed_calls ?? 0}
              subtitle="From failure_reason"
              icon={<XCircle className="h-4 w-4" />}
              accent="error"
            />
            <StatCard
              title="Avg Call Duration"
              value={`${analytics.avg_duration_seconds ?? 0}s`}
              subtitle="duration_in_seconds"
              icon={<Clock className="h-4 w-4" />}
              accent="neutral"
            />
            <StatCard
              title="Avg AI Response"
              value={`${analytics.avg_agent_response_time_seconds ?? 0}s`}
              subtitle="Agent latency"
              icon={<Bot className="h-4 w-4" />}
              accent="brand"
            />
            <StatCard
              title="Avg Customer Response"
              value={`${analytics.avg_user_response_time_seconds ?? 0}s`}
              subtitle="Caller latency"
              icon={<User className="h-4 w-4" />}
              accent="neutral"
            />
          </div>

          {/* Section 1 Charts: Call Language & Incoming/Outgoing */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <ChartCard
              title="Call Language Distribution"
              subtitle="From Sarvam language_name"
              heightClass="h-60"
            >
              {(analytics.language_distribution || []).length === 0 ? (
                <EmptyState
                  title="No language data"
                  description="Sync Sarvam calls to view language distribution."
                  icon={<Languages className="h-5 w-5" />}
                />
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={analytics.language_distribution}>
                    <CartesianGrid
                      strokeDasharray="3 3"
                      stroke={chartColors.grid}
                      vertical={false}
                    />
                    <XAxis
                      dataKey="language"
                      tick={{ fontSize: 11, fill: chartColors.axis }}
                      stroke={chartColors.grid}
                    />
                    <YAxis
                      allowDecimals={false}
                      tick={{ fontSize: 11, fill: chartColors.axis }}
                      stroke={chartColors.grid}
                    />
                    <Tooltip content={<CustomChartTooltip />} />
                    <Bar
                      dataKey="count"
                      name="Calls"
                      fill={chartColors.accent}
                      radius={[6, 6, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </ChartCard>

            <ChartCard
              title="Incoming vs Outgoing Calls"
              subtitle="From Sarvam channel_direction"
              heightClass="h-60"
            >
              {(analytics.direction_distribution || []).length === 0 ? (
                <EmptyState
                  title="No direction data"
                  description="Sync Sarvam calls to view inbound vs outbound volume."
                />
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={analytics.direction_distribution}
                      dataKey="count"
                      nameKey="direction"
                      cx="50%"
                      cy="50%"
                      innerRadius={48}
                      outerRadius={78}
                      paddingAngle={3}
                    >
                      {analytics.direction_distribution.map((_: any, idx: number) => (
                        <Cell
                          key={idx}
                          fill={dirColors[idx % dirColors.length]}
                        />
                      ))}
                    </Pie>
                    <Tooltip content={<CustomChartTooltip />} />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                  </PieChart>
                </ResponsiveContainer>
              )}
            </ChartCard>
          </div>

          {/* Search & Filters */}
          <Card className="p-4">
            <div className="flex flex-wrap items-center gap-3">
              <SearchBar
                value={search}
                onChange={setSearch}
                onSubmit={fetchCalls}
                placeholder="Search Interaction ID, customer name, phone, order ID..."
                className="min-w-[220px] flex-1"
              />
              <FilterDropdown
                value={direction}
                onChange={setDirection}
                placeholder="All Directions"
                options={[
                  { value: "inbound", label: "Inbound" },
                  { value: "outbound", label: "Outbound" },
                ]}
              />
              <FilterDropdown
                value={language}
                onChange={setLanguage}
                placeholder="All Languages"
                options={langOptions.map((l) => ({ value: l, label: l }))}
              />
              <FilterDropdown
                value={callScope}
                onChange={setCallScope}
                options={[
                  { value: "all", label: "All Calls" },
                  { value: "live", label: "Live Calls Only" },
                  { value: "debug", label: "Debug / Test Calls" },
                ]}
              />
              <button type="button" onClick={fetchCalls} className={btnPrimaryClass}>
                Search
              </button>
            </div>
          </Card>

          <DataTable
            columns={mainColumns}
            data={items}
            rowKey={(c) => c.call_id}
            loading={loading}
            onRowClick={(c) => {
              setTranscriptTab("original");
              setSelectedCall(c);
            }}
            emptyTitle="No voice calls recorded yet"
            emptyDescription="Click 'Sync Sarvam Calls' above to import voice call analytics."
            emptyIcon={<PhoneCall className="h-5 w-5" />}
          />
        </>
      ) : (
        /* Section 3: AI Performance & Diagnostics */
        <div className="space-y-5">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard
              title="Avg Messages / Call"
              value={diagnostics.avg_messages_per_call ?? 0}
              subtitle={`Total messages: ${diagnostics.total_messages ?? 0}`}
              icon={<MessageSquare className="h-4 w-4" />}
              accent="brand"
            />
            <StatCard
              title="Calls with Log Issues"
              value={diagnostics.log_issues_count ?? 0}
              subtitle="has_log_issues monitor"
              icon={<ShieldAlert className="h-4 w-4" />}
              accent={diagnostics.log_issues_count ? "error" : "success"}
            />
            <StatCard
              title="Retried Calls"
              value={diagnostics.retried_calls_count ?? 0}
              subtitle="retry_attempt / server_retry > 1"
              icon={<RotateCw className="h-4 w-4" />}
              accent="warning"
            />
            <StatCard
              title="Debug / Test Calls"
              value={diagnostics.debug_calls_count ?? 0}
              subtitle="is_debug_call flag"
              icon={<Bug className="h-4 w-4" />}
              accent="neutral"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader
                title="Goal Completion Breakdown"
                subtitle="goal_overall_status across interactions"
              />
              <div className="divide-y divide-line-subtle px-5 py-1 text-xs">
                {(diagnostics.goal_status_distribution || []).map((g: any) => (
                  <div
                    key={g.status}
                    className="flex items-center justify-between py-3"
                  >
                    <span className="font-medium text-ink-primary">{g.status}</span>
                    <span className="font-semibold text-ink-primary">{g.count}</span>
                  </div>
                ))}
              </div>
            </Card>

            <Card>
              <CardHeader
                title="Channel & Protocol Details"
                subtitle="channel_type / channel_protocol breakdown"
              />
              <div className="divide-y divide-line-subtle px-5 py-1 text-xs">
                {(diagnostics.channel_breakdown || []).map((ch: any) => (
                  <div
                    key={ch.channel}
                    className="flex items-center justify-between py-3"
                  >
                    <span className="font-mono text-ink-primary">{ch.channel}</span>
                    <span className="font-semibold text-ink-primary">{ch.count}</span>
                  </div>
                ))}
              </div>
            </Card>
          </div>

          <DataTable
            columns={diagnosticColumns}
            data={items}
            rowKey={(c) => c.call_id}
            loading={loading}
            onRowClick={(c) => {
              setTranscriptTab("original");
              setSelectedCall(c);
            }}
            emptyTitle="No diagnostic telemetry yet"
            emptyDescription="Sync Sarvam calls to inspect latency, retries, and channel metrics."
            emptyIcon={<Activity className="h-5 w-5" />}
          />
        </div>
      )}

      {/* Section 2: Call Details Drawer */}
      <Drawer
        open={!!selectedCall}
        onClose={() => setSelectedCall(null)}
        title={selectedCall?.customer_name || "Call Interaction Details"}
        subtitle={`Interaction ID: ${selectedCall?.call_id || ""}`}
      >
        {selectedCall && (
          <div className="space-y-5 text-xs">
            {/* Badges */}
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge status={selectedCall.call_status || "unknown"} />
              {selectedCall.language && (
                <StatusBadge status={selectedCall.language} />
              )}
              {selectedCall.channel_direction && (
                <StatusBadge status={selectedCall.channel_direction} />
              )}
              {selectedCall.is_debug_call && <StatusBadge status="Debug Call" />}
            </div>

            {/* Metadata Grid */}
            <div className="grid grid-cols-1 gap-3 rounded-xl border border-line-subtle bg-surface-main p-4 sm:grid-cols-2">
              <div>
                <span className="text-ink-secondary">Customer Name:</span>{" "}
                <strong className="text-ink-primary">
                  {selectedCall.customer_name || "Unknown"}
                </strong>
              </div>
              <div>
                <span className="text-ink-secondary">Customer Phone / Contact:</span>{" "}
                <strong className="text-ink-primary">
                  {selectedCall.phone || "—"}
                </strong>
              </div>
              <div>
                <span className="text-ink-secondary">Masked Contact:</span>{" "}
                <span className="font-mono text-ink-primary">
                  {selectedCall.user_contact_masked || "—"}
                </span>
              </div>
              <div>
                <span className="text-ink-secondary">Call Duration:</span>{" "}
                <strong className="text-ink-primary">
                  {Number(selectedCall.duration_seconds || 0).toFixed(1)}s
                </strong>
              </div>
              <div>
                <span className="text-ink-secondary">Start Time:</span>{" "}
                <span className="text-ink-primary">
                  {selectedCall.started_at || "—"}
                </span>
              </div>
              <div>
                <span className="text-ink-secondary">End Time:</span>{" "}
                <span className="text-ink-primary">
                  {selectedCall.ended_at || "—"}
                </span>
              </div>
              <div>
                <span className="text-ink-secondary">Total Messages:</span>{" "}
                <strong className="text-ink-primary">
                  {selectedCall.num_messages ?? 0}
                </strong>
              </div>
              <div>
                <span className="text-ink-secondary">Call Ended By:</span>{" "}
                <span className="text-ink-primary">
                  {selectedCall.end_reason || "—"}
                </span>
              </div>
              <div>
                <span className="text-ink-secondary">Goal Status:</span>{" "}
                <span className="text-ink-primary">
                  {selectedCall.goal_overall_status || "—"}
                </span>
              </div>
              <div>
                <span className="text-ink-secondary">Failure Reason:</span>{" "}
                <span className="text-ink-primary">
                  {selectedCall.failure_reason || "NO_FAILURE_REASON"}
                </span>
              </div>
            </div>

            {/* Call Recording Player */}
            {selectedCall.recording_url && (
              <div className="rounded-xl border border-line-subtle bg-surface-main p-4">
                <div className="mb-2 flex items-center justify-between">
                  <span className="flex items-center gap-1.5 text-[13px] font-semibold text-ink-primary">
                    <Headphones className="h-4 w-4 text-brand" />
                    Call Recording
                  </span>
                  <a
                    href={selectedCall.recording_url}
                    target="_blank"
                    rel="noreferrer"
                    className="text-[11px] font-medium text-brand hover:underline"
                  >
                    Open Audio
                  </a>
                </div>
                <audio
                  controls
                  preload="none"
                  src={selectedCall.recording_url}
                  className="w-full"
                />
              </div>
            )}

            {/* AI Call Summary */}
            <div>
              <h4 className="mb-1.5 text-[13px] font-semibold text-ink-primary">
                AI Call Summary
              </h4>
              <div className="rounded-xl border border-line-subtle bg-surface-main p-3.5 text-ink-primary">
                {selectedCall.ai_summary || "No AI summary recorded for this call."}
              </div>
            </div>

            {/* Original & Translated Transcript Tabs */}
            <div>
              <div className="mb-2.5 flex items-center justify-between">
                <h4 className="text-[13px] font-semibold text-ink-primary">
                  Conversation Transcript
                </h4>
                <div className="flex rounded-lg border border-line-subtle bg-surface-main p-0.5">
                  <button
                    type="button"
                    onClick={() => setTranscriptTab("original")}
                    className={cn(
                      "rounded-md px-2.5 py-1 text-[11px] font-medium transition-colors",
                      transcriptTab === "original"
                        ? "bg-brand text-white"
                        : "text-ink-secondary hover:text-ink-primary"
                    )}
                  >
                    Original Transcript
                  </button>
                  <button
                    type="button"
                    onClick={() => setTranscriptTab("translated")}
                    className={cn(
                      "rounded-md px-2.5 py-1 text-[11px] font-medium transition-colors",
                      transcriptTab === "translated"
                        ? "bg-brand text-white"
                        : "text-ink-secondary hover:text-ink-primary"
                    )}
                  >
                    Translated Transcript
                  </button>
                </div>
              </div>
              {renderTranscript(selectedCall)}
            </div>
          </div>
        )}
      </Drawer>
    </div>
  );
};
