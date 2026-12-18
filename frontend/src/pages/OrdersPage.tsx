import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Eye, ShoppingBag } from "lucide-react";
import { api } from "../services/api";
import {
  Card,
  ConfirmationModal,
  Drawer,
  LoadingSkeleton,
  StatusBadge,
  btnPrimaryClass,
  btnSecondaryClass,
  formatINR,
} from "../components/ui";
import { DataTable, TableColumn } from "../components/DataTable";
import { SearchBar } from "../components/SearchBar";
import { FilterDropdown } from "../components/FilterDropdown";
import { useToast } from "../contexts/ToastContext";

export const OrdersPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const [orders, setOrders] = useState<any[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState(searchParams.get("search") || "");
  const [statusFilter, setStatusFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [selectedOrder, setSelectedOrder] = useState<any>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [detailLoading, setDetailLoading] = useState(false);
  const [confirmTarget, setConfirmTarget] = useState<{
    order: any;
    nextStatus: "Processing" | "Completed";
  } | null>(null);
  const [updatingStatus, setUpdatingStatus] = useState(false);
  const { showToast } = useToast();

  const fetchOrders = async () => {
    setLoading(true);
    try {
      const res = await api.get("/api/orders", {
        params: {
          search: search || undefined,
          status: statusFilter || undefined,
          order_type: typeFilter || undefined,
          page,
          page_size: 20,
        },
      });
      setOrders(res.data.items || []);
      setTotal(res.data.total || 0);
    } catch (err: any) {
      showToast(err?.response?.data?.detail || "Failed to load orders", "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchOrders();
  }, [page, statusFilter, typeFilter]);

  const openOrderDetail = async (orderId: string) => {
    setDrawerOpen(true);
    setDetailLoading(true);
    try {
      const res = await api.get(`/api/orders/${orderId}`);
      setSelectedOrder(res.data);
    } catch (err: any) {
      showToast(err?.response?.data?.detail || "Failed to load order detail", "error");
      setDrawerOpen(false);
    } finally {
      setDetailLoading(false);
    }
  };

  const handleStatusConfirm = async () => {
    if (!confirmTarget) return;
    setUpdatingStatus(true);
    try {
      const { order, nextStatus } = confirmTarget;
      const res = await api.patch(`/api/orders/${order.order_id}/status`, {
        status: nextStatus,
        expected_version: order.version,
      });
      const wa = res.data.whatsapp_notification;
      showToast(
        `Order ${order.order_id} moved to ${nextStatus}. WhatsApp: ${
          wa?.sent ? "Sent" : wa?.already_sent ? "Already Sent" : wa?.error || "Skipped"
        }`,
        wa?.sent || wa?.already_sent ? "success" : "info"
      );
      setConfirmTarget(null);
      fetchOrders();
      if (selectedOrder?.order?.order_id === order.order_id) {
        openOrderDetail(order.order_id);
      }
    } catch (err: any) {
      showToast(err?.response?.data?.detail || "Status update failed", "error");
    } finally {
      setUpdatingStatus(false);
    }
  };

  const columns: TableColumn<any>[] = [
    {
      key: "order_id",
      header: "Order ID",
      render: (o) => (
        <div>
          <span className="font-semibold text-ink-primary">{o.order_id}</span>
          <div className="text-[11px] text-ink-secondary">{o.request_id}</div>
        </div>
      ),
    },
    {
      key: "customer",
      header: "Customer",
      render: (o) => (
        <div>
          <div className="font-medium text-ink-primary">{o.customer_name}</div>
          <div className="text-[11px] text-ink-secondary">{o.phone}</div>
        </div>
      ),
    },
    {
      key: "order_type",
      header: "Type",
      render: (o) => <span className="capitalize">{o.order_type}</span>,
    },
    {
      key: "items",
      header: "Items",
      className: "max-w-[220px] truncate text-ink-secondary",
      render: (o) => o.items_summary,
    },
    {
      key: "amount",
      header: "Amount",
      render: (o) => <span className="font-semibold">{formatINR(o.total_amount)}</span>,
    },
    {
      key: "status",
      header: "Status",
      render: (o) => <StatusBadge status={o.status} />,
    },
    {
      key: "created_at",
      header: "Created At",
      className: "text-ink-secondary whitespace-nowrap",
      render: (o) => (o.created_at ? new Date(o.created_at).toLocaleString() : "—"),
    },
    {
      key: "actions",
      header: "Actions",
      align: "right",
      render: (o) => (
        <div className="inline-flex items-center gap-1.5">
          {o.status === "Order Taken" && (
            <button
              type="button"
              onClick={() => setConfirmTarget({ order: o, nextStatus: "Processing" })}
              className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-2.5 py-1 text-[11px] font-medium text-amber-700 dark:text-amber-400 hover:bg-amber-500/20"
            >
              Mark Processing
            </button>
          )}
          {o.status === "Processing" && (
            <button
              type="button"
              onClick={() => setConfirmTarget({ order: o, nextStatus: "Completed" })}
              className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 text-[11px] font-medium text-emerald-700 dark:text-emerald-400 hover:bg-emerald-500/20"
            >
              Mark Completed
            </button>
          )}
          <button
            type="button"
            onClick={() => openOrderDetail(o.order_id)}
            className="rounded-lg p-1.5 text-ink-secondary hover:bg-surface-hover hover:text-ink-primary"
            title="View Order Details"
          >
            <Eye className="h-4 w-4" />
          </button>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-4">
      <Card className="p-4">
        <div className="flex flex-wrap items-center gap-3">
          <SearchBar
            value={search}
            onChange={setSearch}
            onSubmit={() => {
              setPage(1);
              fetchOrders();
            }}
            placeholder="Search Order ID, customer name, phone, request ID..."
            className="min-w-[220px] flex-1"
          />
          <FilterDropdown
            value={statusFilter}
            onChange={(v) => {
              setPage(1);
              setStatusFilter(v);
            }}
            placeholder="All Statuses"
            options={[
              { value: "Order Taken", label: "Order Taken" },
              { value: "Processing", label: "Processing" },
              { value: "Completed", label: "Completed" },
            ]}
          />
          <FilterDropdown
            value={typeFilter}
            onChange={(v) => {
              setPage(1);
              setTypeFilter(v);
            }}
            placeholder="All Order Types"
            options={[
              { value: "delivery", label: "Delivery" },
              { value: "takeaway", label: "Takeaway" },
            ]}
          />
          <button
            type="button"
            onClick={() => {
              setPage(1);
              fetchOrders();
            }}
            className={btnPrimaryClass}
          >
            Search
          </button>
        </div>
      </Card>

      <DataTable
        columns={columns}
        data={orders}
        rowKey={(o) => o.order_id}
        loading={loading}
        emptyTitle="No orders found"
        emptyDescription="Orders created by n8n or synced from Google Sheets will appear here."
        emptyIcon={<ShoppingBag className="h-5 w-5" />}
        pagination={{ page, pageSize: 20, total, onPageChange: setPage }}
      />

      <Drawer
        open={drawerOpen}
        onClose={() => {
          setDrawerOpen(false);
          setSelectedOrder(null);
        }}
        title={`Order ${selectedOrder?.order?.order_id || ""}`}
        subtitle={selectedOrder?.order?.request_id || "Order details & lifecycle"}
      >
        {detailLoading ? (
          <LoadingSkeleton rows={6} />
        ) : (
          selectedOrder && (
            <div className="space-y-5 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line-subtle bg-surface-main p-4">
                <div>
                  <p className="text-ink-secondary">Current Status</p>
                  <div className="mt-1.5">
                    <StatusBadge status={selectedOrder.order.status} />
                  </div>
                </div>
                <div className="flex gap-2">
                  {selectedOrder.order.status === "Order Taken" && (
                    <button
                      type="button"
                      onClick={() =>
                        setConfirmTarget({
                          order: selectedOrder.order,
                          nextStatus: "Processing",
                        })
                      }
                      className={btnPrimaryClass}
                    >
                      Move to Processing
                    </button>
                  )}
                  {selectedOrder.order.status === "Processing" && (
                    <button
                      type="button"
                      onClick={() =>
                        setConfirmTarget({
                          order: selectedOrder.order,
                          nextStatus: "Completed",
                        })
                      }
                      className={btnPrimaryClass}
                    >
                      Move to Completed
                    </button>
                  )}
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3 rounded-xl border border-line-subtle p-4">
                <div>
                  <span className="text-ink-secondary">Customer:</span>{" "}
                  <span className="font-semibold text-ink-primary">
                    {selectedOrder.order.customer_name}
                  </span>
                </div>
                <div>
                  <span className="text-ink-secondary">Phone:</span>{" "}
                  <span className="font-semibold text-ink-primary">
                    {selectedOrder.order.phone}
                  </span>
                </div>
                <div className="col-span-2">
                  <span className="text-ink-secondary">Address / Type:</span>{" "}
                  <span className="font-medium capitalize text-ink-primary">
                    {selectedOrder.order.order_type} — {selectedOrder.order.address}
                  </span>
                </div>
              </div>

              <div>
                <h4 className="mb-2 text-[13px] font-semibold text-ink-primary">
                  Ordered Items
                </h4>
                <div className="overflow-hidden rounded-xl border border-line-subtle">
                  <table className="w-full text-left">
                    <thead className="border-b border-line-subtle bg-surface-muted/60 text-ink-secondary">
                      <tr>
                        <th className="p-2.5">Item</th>
                        <th className="p-2.5">Qty</th>
                        <th className="p-2.5">Unit Price</th>
                        <th className="p-2.5 text-right">Subtotal</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-line-subtle">
                      {(selectedOrder.items || []).map((it: any, idx: number) => (
                        <tr key={idx}>
                          <td className="p-2.5">{it.item_name}</td>
                          <td className="p-2.5">{it.quantity}</td>
                          <td className="p-2.5">{formatINR(it.unit_price)}</td>
                          <td className="p-2.5 text-right font-semibold">
                            {formatINR(it.subtotal)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <div className="mt-2.5 text-right text-sm font-bold text-ink-primary">
                  Total: {formatINR(selectedOrder.order.total_amount)}
                </div>
              </div>

              <div>
                <h4 className="mb-2 text-[13px] font-semibold text-ink-primary">
                  Status History
                </h4>
                <div className="space-y-2">
                  {(selectedOrder.order.status_history || []).map((h: any, i: number) => (
                    <div
                      key={i}
                      className="flex items-center justify-between rounded-lg border border-line-subtle bg-surface-main p-2.5"
                    >
                      <span>
                        <strong>{h.status}</strong> by {h.changed_by}
                      </span>
                      <span className="text-ink-secondary">{h.changed_at}</span>
                    </div>
                  ))}
                </div>
              </div>

              <div>
                <h4 className="mb-2 text-[13px] font-semibold text-ink-primary">
                  WhatsApp Notification History
                </h4>
                {(selectedOrder.whatsapp_history || []).length === 0 ? (
                  <p className="text-ink-secondary">
                    Initial confirmation is handled by n8n. Dashboard notifications appear here.
                  </p>
                ) : (
                  <div className="space-y-2">
                    {selectedOrder.whatsapp_history.map((w: any, i: number) => (
                      <div
                        key={i}
                        className="flex items-center justify-between rounded-lg border border-line-subtle p-2.5"
                      >
                        <span>
                          {w.message_type} (Attempt #{w.attempt_number})
                        </span>
                        <StatusBadge status={w.delivery_status} />
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="pt-2">
                <button
                  type="button"
                  onClick={() => setDrawerOpen(false)}
                  className={btnSecondaryClass}
                >
                  Close
                </button>
              </div>
            </div>
          )
        )}
      </Drawer>

      <ConfirmationModal
        open={!!confirmTarget}
        title={`Change Order Status to ${confirmTarget?.nextStatus}?`}
        description={`This will update MongoDB, synchronize to Google Sheets, and send the ${confirmTarget?.nextStatus} WhatsApp notification to ${confirmTarget?.order?.customer_name}.`}
        confirmLabel={`Confirm ${confirmTarget?.nextStatus}`}
        loading={updatingStatus}
        onConfirm={handleStatusConfirm}
        onCancel={() => setConfirmTarget(null)}
      />
    </div>
  );
};
