import React, { useEffect, useState } from "react";
import { Database, Download, Plus } from "lucide-react";
import { api } from "../services/api";
import {
  Card,
  EmptyState,
  LoadingSkeleton,
  Modal,
  btnPrimaryClass,
  btnSecondaryClass,
  cn,
  inputClass,
  selectClass,
} from "../components/ui";
import { SearchBar } from "../components/SearchBar";
import { useToast } from "../contexts/ToastContext";

const SHEETS = [
  "Menu",
  "Orders",
  "Order_Items",
  "Customers",
  "Delivery_Areas",
  "Sync_Failures",
];

export const ExplorerPage: React.FC = () => {
  const [sheet, setSheet] = useState("Orders");
  const [columns, setColumns] = useState<any[]>([]);
  const [rows, setRows] = useState<any[]>([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [showAddCol, setShowAddCol] = useState(false);
  const [colForm, setColForm] = useState({
    column_name: "",
    data_type: "String",
    editable: true,
  });
  const { showToast } = useToast();

  const fetchExplorer = async () => {
    setLoading(true);
    try {
      const res = await api.get(`/api/explorer/${sheet}`, {
        params: { search: search || undefined, page_size: 100 },
      });
      setColumns(res.data.columns || []);
      setRows(res.data.items || []);
    } catch {
      showToast("Failed to load sheet records", "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchExplorer();
  }, [sheet]);

  const handleAddColumn = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/api/schema/columns", {
        sheet_name: sheet,
        ...colForm,
      });
      showToast(`Column '${colForm.column_name}' added to ${sheet}`, "success");
      setShowAddCol(false);
      setColForm({ column_name: "", data_type: "String", editable: true });
      fetchExplorer();
    } catch (err: any) {
      showToast(err?.response?.data?.detail || "Failed to add column", "error");
    }
  };

  const visibleCols = columns.filter((c) => c.visible !== false);

  const handleExportCsv = () => {
    if (rows.length === 0) return;
    const keys =
      visibleCols.length > 0
        ? visibleCols.map((c) => c.column_name)
        : Object.keys(rows[0]);
    const csv = [
      keys.join(","),
      ...rows.map((r) =>
        keys
          .map((k) => `"${String(r[k] ?? "").replace(/"/g, '""')}"`)
          .join(",")
      ),
    ].join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${sheet}_export.csv`;
    a.click();
  };

  const displayHeaders =
    visibleCols.length > 0
      ? visibleCols.map((c) => c.column_name)
      : rows.length > 0
      ? Object.keys(rows[0]).filter((k) => k !== "_id")
      : [];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-1.5 rounded-xl border border-line-subtle bg-surface-card p-1 w-fit">
        {SHEETS.map((s) => (
          <button
            key={s}
            type="button"
            onClick={() => setSheet(s)}
            className={cn(
              "rounded-lg px-3 py-1.5 text-xs font-medium transition-colors",
              sheet === s
                ? "bg-brand text-white"
                : "text-ink-secondary hover:bg-surface-hover hover:text-ink-primary"
            )}
          >
            {s}
          </button>
        ))}
      </div>

      <Card className="p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex min-w-[220px] flex-1 gap-2">
            <SearchBar
              value={search}
              onChange={setSearch}
              onSubmit={fetchExplorer}
              placeholder={`Search ${sheet} records...`}
              className="flex-1"
            />
            <button type="button" onClick={fetchExplorer} className={btnSecondaryClass}>
              Search
            </button>
          </div>
          <div className="flex gap-2">
            <button type="button" onClick={handleExportCsv} className={btnSecondaryClass}>
              <Download className="h-3.5 w-3.5" /> Export CSV
            </button>
            <button
              type="button"
              onClick={() => setShowAddCol(true)}
              className={btnPrimaryClass}
            >
              <Plus className="h-3.5 w-3.5" /> Add Column
            </button>
          </div>
        </div>
      </Card>

      <Card>
        {loading ? (
          <LoadingSkeleton rows={6} />
        ) : rows.length === 0 ? (
          <div className="p-6">
            <EmptyState
              title={`No records in ${sheet}`}
              description="Run Google Sheets Sync to import records and detect columns automatically."
              icon={<Database className="h-5 w-5" />}
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-line-subtle bg-surface-muted/60 text-ink-secondary">
                <tr>
                  {displayHeaders.map((col) => (
                    <th key={col} className="whitespace-nowrap px-4 py-3 font-semibold">
                      {col}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-line-subtle">
                {rows.map((r, i) => (
                  <tr key={r._id || i} className="hover:bg-surface-hover/60">
                    {displayHeaders.map((col) => (
                      <td
                        key={col}
                        className="max-w-xs truncate px-4 py-2.5 text-ink-primary"
                      >
                        {String(r[col] ?? "")}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Modal
        open={showAddCol}
        title={`Add Column to ${sheet}`}
        onClose={() => setShowAddCol(false)}
      >
        <form onSubmit={handleAddColumn} className="space-y-3">
          <input
            required
            pattern="^[a-zA-Z_][a-zA-Z0-9_]*$"
            placeholder="column_name (snake_case)"
            value={colForm.column_name}
            onChange={(e) => setColForm({ ...colForm, column_name: e.target.value })}
            className={inputClass}
          />
          <select
            value={colForm.data_type}
            onChange={(e) => setColForm({ ...colForm, data_type: e.target.value })}
            className={`${selectClass} w-full`}
          >
            {["String", "Number", "Boolean", "Date", "DateTime", "JSON"].map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
          <label className="flex items-center gap-2 text-xs text-ink-primary">
            <input
              type="checkbox"
              checked={colForm.editable}
              onChange={(e) => setColForm({ ...colForm, editable: e.target.checked })}
              className="rounded border-line-subtle text-brand focus:ring-brand"
            />
            Editable in dashboard
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setShowAddCol(false)}
              className={btnSecondaryClass}
            >
              Cancel
            </button>
            <button type="submit" className={btnPrimaryClass}>
              Create Column
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
