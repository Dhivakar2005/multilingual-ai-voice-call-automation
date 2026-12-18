import React, { useEffect, useState } from "react";
import { FileClock } from "lucide-react";
import { api } from "../services/api";
import { Card, StatusBadge } from "../components/ui";
import { DataTable, TableColumn } from "../components/DataTable";
import { FilterDropdown } from "../components/FilterDropdown";

export const SchemaHistoryPage: React.FC = () => {
  const [items, setItems] = useState<any[]>([]);
  const [sheetFilter, setSheetFilter] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    api
      .get("/api/schema/history", { params: { sheet_name: sheetFilter || undefined } })
      .then((res) => setItems(res.data.items || []))
      .finally(() => setLoading(false));
  }, [sheetFilter]);

  const columns: TableColumn<any>[] = [
    {
      key: "sheet",
      header: "Sheet",
      render: (h) => <span className="font-semibold text-ink-primary">{h.sheet_name}</span>,
    },
    {
      key: "col",
      header: "Column",
      render: (h) => <span className="font-mono text-ink-primary">{h.column_name}</span>,
    },
    {
      key: "change",
      header: "Change Type",
      render: (h) => <StatusBadge status={h.change_type} />,
    },
    {
      key: "prev",
      header: "Previous",
      className: "max-w-[160px] truncate text-ink-secondary",
      render: (h) => JSON.stringify(h.previous_value),
    },
    {
      key: "next",
      header: "New",
      className: "max-w-[180px] truncate text-ink-primary",
      render: (h) => JSON.stringify(h.new_value),
    },
    { key: "source", header: "Source", render: (h) => h.change_source },
    {
      key: "at",
      header: "Changed At",
      className: "text-ink-secondary whitespace-nowrap",
      render: (h) => h.changed_at,
    },
  ];

  return (
    <div className="space-y-4">
      <Card className="p-4 flex items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-ink-primary">
            Schema Change Audit Log
          </h2>
          <p className="text-xs text-ink-secondary">
            Permanent record of detected and dashboard-created schema changes
          </p>
        </div>
        <FilterDropdown
          value={sheetFilter}
          onChange={setSheetFilter}
          placeholder="All Sheets"
          options={[
            "Menu",
            "Orders",
            "Order_Items",
            "Customers",
            "Delivery_Areas",
            "Sync_Failures",
          ].map((s) => ({ value: s, label: s }))}
        />
      </Card>

      <DataTable
        columns={columns}
        data={items}
        rowKey={(h, i) => h.id || String(i)}
        loading={loading}
        emptyTitle="No schema changes recorded"
        emptyDescription="Column additions, removals, and type changes will appear here."
        emptyIcon={<FileClock className="h-5 w-5" />}
      />
    </div>
  );
};
