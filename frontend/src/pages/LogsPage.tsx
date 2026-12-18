import React, { useEffect, useState } from "react";
import { AlertTriangle, Archive, CheckCircle2, RotateCcw } from "lucide-react";
import { api } from "../services/api";
import {
  Card,
  ConfirmationModal,
  StatusBadge,
  btnPrimaryClass,
  btnSecondaryClass,
} from "../components/ui";
import { DataTable, TableColumn } from "../components/DataTable";
import { SearchBar } from "../components/SearchBar";
import { FilterDropdown } from "../components/FilterDropdown";
import { useToast } from "../contexts/ToastContext";

export const LogsPage: React.FC = () => {
  const [items, setItems] = useState<any[]>([]);
  const [archivedTotal, setArchivedTotal] = useState(0);
  const [search, setSearch] = useState("");
  const [source, setSource] = useState("");
  const [includeCleared, setIncludeCleared] = useState(false);
  const [loading, setLoading] = useState(true);
  const [confirmClearAll, setConfirmClearAll] = useState(false);
  const [clearing, setClearing] = useState(false);
  const { showToast } = useToast();

  const fetchLogs = () => {
    setLoading(true);
    api
      .get("/api/logs", {
        params: {
          search: search || undefined,
          source: source || undefined,
          include_cleared: includeCleared,
        },
      })
      .then((res) => {
        setItems(res.data.items || []);
        setArchivedTotal(res.data.archived_total || 0);
      })
      .catch(() => showToast("Failed to load execution logs", "error"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    fetchLogs();
  }, [source, includeCleared]);

  const handleClearSingle = async (logId: string) => {
    try {
      await api.post(`/api/logs/${logId}/clear`);
      showToast("Log cleared from dashboard (preserved in MongoDB)", "success");
      fetchLogs();
    } catch {
      showToast("Failed to clear log", "error");
    }
  };

  const handleRestoreSingle = async (logId: string) => {
    try {
      await api.post(`/api/logs/${logId}/restore`);
      showToast("Log restored to active dashboard view", "info");
      fetchLogs();
    } catch {
      showToast("Failed to restore log", "error");
    }
  };

  const handleClearAll = async () => {
    setClearing(true);
    try {
      const res = await api.post("/api/logs/clear");
      showToast(
        `Cleared ${res.data.cleared || 0} log(s) from dashboard. All records remain stored in MongoDB.`,
        "success"
      );
      setConfirmClearAll(false);
      fetchLogs();
    } catch {
      showToast("Failed to clear dashboard logs", "error");
    } finally {
      setClearing(false);
    }
  };

  const columns: TableColumn<any>[] = [
    {
      key: "ts",
      header: "Timestamp",
      className: "text-ink-secondary whitespace-nowrap",
      render: (l) => l.timestamp,
    },
    {
      key: "source",
      header: "Source",
      render: (l) => <span className="font-semibold text-ink-primary">{l.source}</span>,
    },
    {
      key: "ref",
      header: "Order ID / Phone",
      render: (l) => l.order_id || l.phone || "—",
    },
    {
      key: "step",
      header: "Failed Step",
      render: (l) => <span className="font-mono text-ink-primary">{l.failed_step}</span>,
    },
    {
      key: "msg",
      header: "Error Message",
      className: "max-w-md truncate text-status-error",
      render: (l) => <span title={l.error_message}>{l.error_message}</span>,
    },
    {
      key: "status",
      header: "Status",
      render: (l) => (
        <div className="flex items-center gap-1.5">
          <StatusBadge status={l.status || "error"} />
          {l.dismissed_from_dashboard && (
            <StatusBadge status="Archived" />
          )}
        </div>
      ),
    },
    {
      key: "action",
      header: "Action",
      align: "right",
      render: (l) =>
        l.dismissed_from_dashboard ? (
          <button
            type="button"
            onClick={() => handleRestoreSingle(l.id)}
            className="inline-flex items-center gap-1 rounded-lg border border-line-subtle bg-surface-card px-2.5 py-1 text-xs font-medium text-ink-primary hover:bg-surface-hover"
          >
            <RotateCcw className="h-3 w-3" /> Restore
          </button>
        ) : (
          <button
            type="button"
            onClick={() => handleClearSingle(l.id)}
            className="rounded-lg border border-line-subtle bg-surface-card px-2.5 py-1 text-xs font-medium text-ink-secondary hover:bg-surface-hover hover:text-ink-primary"
          >
            Clear
          </button>
        ),
    },
  ];

  const activeItemsCount = items.filter((i) => !i.dismissed_from_dashboard).length;

  return (
    <div className="space-y-4">
      <Card className="p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex min-w-[220px] flex-1 flex-wrap items-center gap-3">
            <SearchBar
              value={search}
              onChange={setSearch}
              onSubmit={fetchLogs}
              placeholder="Search order ID, phone, error message..."
              className="min-w-[220px] flex-1"
            />
            <FilterDropdown
              value={source}
              onChange={setSource}
              placeholder="All Sources"
              options={[
                { value: "n8n_sheet", label: "n8n Sync_Failures" },
                { value: "google_sheets_sync", label: "Google Sheets Sync" },
                { value: "google_sheets_write", label: "Google Sheets Write" },
                { value: "whatsapp_api", label: "WhatsApp API" },
                { value: "sarvam_ai", label: "Sarvam AI" },
              ]}
            />
            <button type="button" onClick={fetchLogs} className={btnPrimaryClass}>
              Filter
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <label className="flex cursor-pointer items-center gap-2 text-xs font-medium text-ink-secondary">
              <input
                type="checkbox"
                checked={includeCleared}
                onChange={(e) => setIncludeCleared(e.target.checked)}
                className="rounded border-line-subtle text-brand focus:ring-brand"
              />
              <Archive className="h-3.5 w-3.5" />
              Show Cleared ({archivedTotal})
            </label>

            {activeItemsCount > 0 && (
              <button
                type="button"
                onClick={() => setConfirmClearAll(true)}
                className={btnSecondaryClass}
              >
                <CheckCircle2 className="h-3.5 w-3.5" />
                Clear Dashboard Logs
              </button>
            )}
          </div>
        </div>
      </Card>

      <DataTable
        columns={columns}
        data={items}
        rowKey={(l, i) => l.id || String(i)}
        loading={loading}
        emptyTitle="No active execution errors"
        emptyDescription="Active alerts are clear. Enable 'Show Cleared' above to inspect historical logs stored in MongoDB."
        emptyIcon={<AlertTriangle className="h-5 w-5" />}
      />

      <ConfirmationModal
        open={confirmClearAll}
        title="Clear Execution Logs from Dashboard?"
        description="This hides active error logs from the dashboard Overview, Notifications, and active Log view. Every record stays permanently stored in MongoDB (execution_errors) and can be viewed anytime with 'Show Cleared'."
        confirmLabel="Clear from Dashboard"
        loading={clearing}
        onConfirm={handleClearAll}
        onCancel={() => setConfirmClearAll(false)}
      />
    </div>
  );
};
