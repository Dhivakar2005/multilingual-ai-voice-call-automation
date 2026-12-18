import React, { useEffect, useState } from "react";
import {
  CheckCheck,
  CheckCircle2,
  Eye,
  MessageSquare,
  RefreshCw,
  Send,
  ShoppingBag,
  XCircle,
} from "lucide-react";
import { api } from "../services/api";
import {
  Card,
  CardHeader,
  StatusBadge,
  btnPrimaryClass,
  cn,
  inputClass,
  selectClass,
} from "../components/ui";
import { StatCard } from "../components/StatCard";
import { DataTable, TableColumn } from "../components/DataTable";
import { useToast } from "../contexts/ToastContext";

export const WhatsAppPage: React.FC = () => {
  const [logs, setLogs] = useState<any[]>([]);
  const [stats, setStats] = useState<any>({});
  const [loading, setLoading] = useState(true);
  const [orderId, setOrderId] = useState("");
  const [msgType, setMsgType] = useState("Processing");
  const [statusFilter, setStatusFilter] = useState("");
  const [viewMode, setViewMode] = useState<"latest" | "all">("latest");
  const [sending, setSending] = useState(false);
  const { showToast } = useToast();

  const fetchLogs = async () => {
    setLoading(true);
    try {
      const res = await api.get("/api/whatsapp/logs", {
        params: {
          status: statusFilter || undefined,
          view: viewMode,
        },
      });
      setLogs(res.data.items || []);
      setStats(res.data.stats || {});
    } catch {
      showToast("Failed to load WhatsApp logs", "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchLogs();
  }, [statusFilter, viewMode]);

  const handleSend = async (
    forceResend = false,
    targetOrderId?: string,
    targetType?: string
  ) => {
    const oid = targetOrderId || orderId.trim();
    const mtype = targetType || msgType;
    if (!oid) return;
    setSending(true);
    try {
      const res = await api.post("/api/whatsapp/send", {
        order_id: oid,
        message_type: mtype,
        force_resend: forceResend,
      });
      if (res.data.already_sent) {
        showToast("Already Sent! Use Explicit Resend if needed.", "info");
      } else if (res.data.sent) {
        showToast(`WhatsApp ${mtype} notification sent successfully`, "success");
        fetchLogs();
      } else {
        showToast(res.data.error || "WhatsApp send failed", "error");
        fetchLogs();
      }
    } catch (err: any) {
      showToast(err?.response?.data?.detail || "Send failed", "error");
    } finally {
      setSending(false);
    }
  };

  const columns: TableColumn<any>[] = [
    {
      key: "order_id",
      header: "Order ID",
      render: (l) => (
        <div>
          <span className="font-semibold text-ink-primary">{l.order_id}</span>
          {l.had_prior_failure && l.delivery_status !== "failed" && (
            <div className="text-[10.5px] font-medium text-status-success">
              Recovered after retry
            </div>
          )}
        </div>
      ),
    },
    { key: "phone", header: "Phone", render: (l) => l.customer_phone },
    { key: "type", header: "Type", render: (l) => l.message_type },
    {
      key: "attempt",
      header: "Attempts",
      render: (l) =>
        viewMode === "latest" && l.total_attempts > 1
          ? `${l.total_attempts} (latest #${l.attempt_number})`
          : `#${l.attempt_number}`,
    },
    {
      key: "msg_id",
      header: "API Msg ID / Error",
      className: "max-w-[200px] truncate font-mono text-[11px] text-ink-secondary",
      render: (l) =>
        l.delivery_status === "failed" && l.error_message ? (
          <span className="font-sans text-status-error" title={l.error_message}>
            {l.error_message}
          </span>
        ) : (
          l.api_message_id || "—"
        ),
    },
    {
      key: "status",
      header: "Status",
      render: (l) => <StatusBadge status={l.delivery_status} />,
    },
    {
      key: "ts",
      header: "Timestamp",
      className: "text-ink-secondary whitespace-nowrap",
      render: (l) => l.timestamp,
    },
    {
      key: "resend",
      header: "Action",
      align: "right",
      render: (l) => (
        <button
          type="button"
          onClick={() => handleSend(true, l.order_id, l.message_type)}
          className={cn(
            "rounded-lg border px-2.5 py-1 text-xs font-medium",
            l.delivery_status === "failed"
              ? "border-rose-500/30 bg-rose-500/10 text-rose-700 dark:text-rose-400 hover:bg-rose-500/20"
              : "border-line-subtle bg-surface-card text-ink-primary hover:bg-surface-hover"
          )}
        >
          {l.delivery_status === "failed" ? "Retry Send" : "Explicit Resend"}
        </button>
      ),
    },
  ];

  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-sky-500/25 bg-sky-500/10 px-4 py-3 text-xs text-ink-primary">
        <strong>Message Ownership:</strong> Initial <em>Order Taken</em> confirmation is sent by the existing <strong>n8n</strong> workflow. This dashboard owns <strong>Processing</strong> and <strong>Completed</strong> notifications with idempotency protection. When a failed message succeeds on retry, it is marked successful and removed from active failures.
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        <StatCard
          title="Total Orders"
          value={stats.total_orders ?? 0}
          subtitle="Unique orders messaged"
          icon={<ShoppingBag className="h-4 w-4" />}
          accent="neutral"
        />
        <StatCard
          title="Total Messages"
          value={stats.total ?? 0}
          subtitle={`${stats.total_attempts ?? stats.total ?? 0} total attempt(s)`}
          icon={<MessageSquare className="h-4 w-4" />}
          accent="brand"
        />
        <StatCard
          title="Successful / Sent"
          value={stats.successful ?? stats.sent ?? 0}
          subtitle="Accepted, delivered & read"
          icon={<CheckCircle2 className="h-4 w-4" />}
          accent="success"
        />
        <StatCard
          title="Delivered"
          value={stats.delivered ?? 0}
          icon={<CheckCheck className="h-4 w-4" />}
          accent="success"
        />
        <StatCard
          title="Read"
          value={stats.read ?? 0}
          icon={<Eye className="h-4 w-4" />}
          accent="success"
        />
        <StatCard
          title="Failed"
          value={stats.failed ?? 0}
          subtitle="Unresolved failures"
          icon={<XCircle className="h-4 w-4" />}
          accent="error"
        />
      </div>

      <Card>
        <CardHeader
          title="Send Order Notification"
          subtitle="Duplicate-protected outbound WhatsApp message"
        />
        <div className="flex flex-wrap items-center gap-3 p-4">
          <input
            value={orderId}
            onChange={(e) => setOrderId(e.target.value)}
            placeholder="Order ID (e.g. DBH-20261215-00099)"
            className={`${inputClass} min-w-[220px] flex-1`}
          />
          <select
            value={msgType}
            onChange={(e) => setMsgType(e.target.value)}
            className={selectClass}
          >
            <option value="Processing">Processing</option>
            <option value="Completed">Completed</option>
          </select>
          <button
            type="button"
            disabled={sending}
            onClick={() => handleSend(false)}
            className={btnPrimaryClass}
          >
            <Send className="h-4 w-4" /> Send Notification
          </button>
        </div>
      </Card>

      <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
        <h2 className="text-[17px] font-semibold text-ink-primary">
          WhatsApp Message Logs
        </h2>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className={selectClass}
          >
            <option value="">All Statuses</option>
            <option value="successful">Successful</option>
            <option value="accepted">Accepted</option>
            <option value="delivered">Delivered</option>
            <option value="read">Read</option>
            <option value="failed">Failed</option>
          </select>
          <select
            value={viewMode}
            onChange={(e) => setViewMode(e.target.value as "latest" | "all")}
            className={selectClass}
          >
            <option value="latest">Current Status per Order</option>
            <option value="all">All Attempts History</option>
          </select>
          <button
            type="button"
            onClick={fetchLogs}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-ink-secondary hover:text-ink-primary"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Refresh
          </button>
        </div>
      </div>

      <DataTable
        columns={columns}
        data={logs}
        rowKey={(l) => l.id || l.idempotency_key}
        loading={loading}
        emptyTitle="No WhatsApp logs yet"
        emptyDescription="Processing and Completed notifications sent from the dashboard will be logged here."
        emptyIcon={<MessageSquare className="h-5 w-5" />}
      />
    </div>
  );
};
