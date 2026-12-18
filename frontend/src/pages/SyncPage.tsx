import React, { useEffect, useState } from "react";
import { Clock, Database, RefreshCw, RotateCcw, UploadCloud } from "lucide-react";
import { api } from "../services/api";
import {
  Card,
  LoadingSkeleton,
  StatusBadge,
  btnPrimaryClass,
  btnSecondaryClass,
  cn,
} from "../components/ui";
import { StatCard } from "../components/StatCard";
import { DataTable, TableColumn } from "../components/DataTable";
import { useToast } from "../contexts/ToastContext";

export const SyncPage: React.FC = () => {
  const [statusData, setStatusData] = useState<any>(null);
  const [logs, setLogs] = useState<any[]>([]);
  const [outbox, setOutbox] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const { showToast } = useToast();

  const fetchSyncData = async () => {
    setLoading(true);
    try {
      const [sRes, lRes] = await Promise.all([
        api.get("/api/sync/status"),
        api.get("/api/sync/logs"),
      ]);
      setStatusData(sRes.data);
      setLogs(lRes.data.items || []);
      setOutbox(lRes.data.pending_outbox || []);
    } catch {
      showToast("Failed to load sync status", "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSyncData();
  }, []);

  const handleSyncNow = async () => {
    setSyncing(true);
    try {
      const res = await api.post("/api/sync");
      showToast(
        `Sync ${res.data.status}: ${res.data.records_processed} records`,
        "success"
      );
      fetchSyncData();
    } catch (err: any) {
      showToast(err?.response?.data?.detail || "Sync failed", "error");
    } finally {
      setSyncing(false);
    }
  };

  const handleRetryOutbox = async () => {
    try {
      const res = await api.post("/api/sync/retry-outbox");
      showToast(`Retried outbox: ${res.data.processed} succeeded`, "info");
      fetchSyncData();
    } catch {
      showToast("Outbox retry failed", "error");
    }
  };

  if (loading && !statusData) return <LoadingSkeleton rows={6} />;

  const columns: TableColumn<any>[] = [
    { key: "started_at", header: "Started At", render: (l) => l.started_at },
    { key: "triggered_by", header: "Trigger", render: (l) => l.triggered_by },
    { key: "status", header: "Status", render: (l) => <StatusBadge status={l.status} /> },
    { key: "processed", header: "Processed", render: (l) => l.records_processed },
    {
      key: "delta",
      header: "Inserted / Updated",
      render: (l) => `${l.records_inserted} / ${l.records_updated}`,
    },
    { key: "schema", header: "Schema Changes", render: (l) => l.schema_changes },
  ];

  return (
    <div className="space-y-4">
      <Card className="p-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1">
            <h2 className="text-[17px] font-semibold text-ink-primary">
              Google Sheets ↔ MongoDB Sync
            </h2>
            <p className="text-xs text-ink-secondary">
              Interval: Every {statusData?.sync_interval_minutes ?? 30} minutes • Auth Mode:{" "}
              <StatusBadge status={statusData?.sheets_auth_mode || "unknown"} />
            </p>
          </div>
          <div className="flex gap-2">
            {outbox.length > 0 && (
              <button
                type="button"
                onClick={handleRetryOutbox}
                className={btnSecondaryClass}
              >
                <RotateCcw className="h-3.5 w-3.5" /> Retry Outbox ({outbox.length})
              </button>
            )}
            <button
              type="button"
              onClick={handleSyncNow}
              disabled={syncing}
              className={btnPrimaryClass}
            >
              <RefreshCw className={cn("h-3.5 w-3.5", syncing && "animate-spin")} />
              {syncing ? "Syncing..." : "Sync Now"}
            </button>
          </div>
        </div>
      </Card>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <StatCard
          title="Last Google Sheets Sync"
          value={
            statusData?.google_sheets_checkpoint?.last_success_at
              ? new Date(statusData.google_sheets_checkpoint.last_success_at).toLocaleTimeString()
              : "Never"
          }
          subtitle={statusData?.google_sheets_checkpoint?.last_success_at || "No checkpoint"}
          icon={<Database className="h-4 w-4" />}
          accent="success"
        />
        <StatCard
          title="Next Scheduled Sync"
          value={
            statusData?.next_scheduled_sync
              ? new Date(statusData.next_scheduled_sync).toLocaleTimeString()
              : "—"
          }
          subtitle={`Every ${statusData?.sync_interval_minutes ?? 30}m`}
          icon={<Clock className="h-4 w-4" />}
          accent="neutral"
        />
        <StatCard
          title="Pending Outbox Writes"
          value={statusData?.pending_outbox_count ?? 0}
          subtitle="Queued outbound updates"
          icon={<UploadCloud className="h-4 w-4" />}
          accent={statusData?.pending_outbox_count ? "warning" : "neutral"}
        />
      </div>

      <DataTable
        columns={columns}
        data={logs}
        rowKey={(l, i) => l.id || String(i)}
        loading={loading}
        emptyTitle="No sync runs yet"
        emptyDescription="Click Sync Now to run the initial synchronization."
        emptyIcon={<RefreshCw className="h-5 w-5" />}
      />
    </div>
  );
};
