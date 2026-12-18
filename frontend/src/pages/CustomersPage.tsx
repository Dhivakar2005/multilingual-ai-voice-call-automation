import React, { useEffect, useState } from "react";
import { Plus, Users } from "lucide-react";
import { api } from "../services/api";
import {
  Card,
  Drawer,
  Modal,
  btnPrimaryClass,
  btnSecondaryClass,
  formatINR,
  inputClass,
} from "../components/ui";
import { DataTable, TableColumn } from "../components/DataTable";
import { SearchBar } from "../components/SearchBar";
import { useToast } from "../contexts/ToastContext";

export const CustomersPage: React.FC = () => {
  const [items, setItems] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [showModal, setShowModal] = useState(false);
  const [form, setForm] = useState({ customer_name: "", phone: "", address: "" });
  const [profile, setProfile] = useState<any>(null);
  const { showToast } = useToast();

  const fetchCustomers = async () => {
    setLoading(true);
    try {
      const res = await api.get("/api/customers", {
        params: { search: search || undefined },
      });
      setItems(res.data.items || []);
    } catch (err: any) {
      showToast(err?.response?.data?.detail || "Failed to load customers", "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchCustomers();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/api/customers", form);
      showToast("Customer created & queued/synced to Sheets", "success");
      setShowModal(false);
      setForm({ customer_name: "", phone: "", address: "" });
      fetchCustomers();
    } catch (err: any) {
      showToast(err?.response?.data?.detail || "Failed to create customer", "error");
    }
  };

  const openProfile = async (customerId: string) => {
    try {
      const res = await api.get(`/api/customers/${customerId}`);
      setProfile(res.data);
    } catch {
      showToast("Failed to load customer profile", "error");
    }
  };

  const columns: TableColumn<any>[] = [
    {
      key: "id",
      header: "Customer ID",
      render: (c) => <span className="font-medium text-ink-primary">{c.customer_id}</span>,
    },
    {
      key: "name",
      header: "Name",
      render: (c) => <span className="font-semibold text-ink-primary">{c.customer_name}</span>,
    },
    {
      key: "phone",
      header: "Phone",
      render: (c) => c.phone,
    },
    {
      key: "address",
      header: "Address",
      className: "max-w-xs truncate text-ink-secondary",
      render: (c) => c.address || "—",
    },
    {
      key: "orders",
      header: "Orders",
      render: (c) => c.derived_order_count || c.total_orders || 0,
    },
    {
      key: "spending",
      header: "Total Spending",
      render: (c) => (
        <span className="font-semibold">{formatINR(c.derived_total_spending)}</span>
      ),
    },
    {
      key: "profile",
      header: "Profile",
      align: "right",
      render: (c) => (
        <button
          type="button"
          onClick={() => openProfile(c.customer_id)}
          className="rounded-lg border border-line-subtle bg-surface-main px-2.5 py-1 text-xs font-medium text-ink-primary hover:bg-surface-hover"
        >
          View
        </button>
      ),
    },
  ];

  return (
    <div className="space-y-4">
      <Card className="p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex min-w-[240px] flex-1 gap-2">
            <SearchBar
              value={search}
              onChange={setSearch}
              onSubmit={fetchCustomers}
              placeholder="Search customer name, phone, ID..."
              className="flex-1"
            />
            <button type="button" onClick={fetchCustomers} className={btnSecondaryClass}>
              Search
            </button>
          </div>
          <button
            type="button"
            onClick={() => setShowModal(true)}
            className={btnPrimaryClass}
          >
            <Plus className="h-4 w-4" /> Add Customer
          </button>
        </div>
      </Card>

      <DataTable
        columns={columns}
        data={items}
        rowKey={(c) => c.customer_id}
        loading={loading}
        emptyTitle="No customers found"
        emptyDescription="Customer records will populate from Google Sheets or new orders."
        emptyIcon={<Users className="h-5 w-5" />}
      />

      <Modal open={showModal} title="Add Customer" onClose={() => setShowModal(false)}>
        <form onSubmit={handleCreate} className="space-y-3">
          <input
            required
            placeholder="Customer Name"
            value={form.customer_name}
            onChange={(e) => setForm({ ...form, customer_name: e.target.value })}
            className={inputClass}
          />
          <input
            required
            placeholder="Phone Number (10 digits)"
            value={form.phone}
            onChange={(e) => setForm({ ...form, phone: e.target.value })}
            className={inputClass}
          />
          <textarea
            placeholder="Address"
            rows={3}
            value={form.address}
            onChange={(e) => setForm({ ...form, address: e.target.value })}
            className={inputClass}
          />
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setShowModal(false)}
              className={btnSecondaryClass}
            >
              Cancel
            </button>
            <button type="submit" className={btnPrimaryClass}>
              Save Customer
            </button>
          </div>
        </form>
      </Modal>

      <Drawer
        open={!!profile}
        onClose={() => setProfile(null)}
        title={profile?.customer?.customer_name || "Customer Profile"}
        subtitle={profile?.customer?.customer_id}
      >
        {profile && (
          <div className="space-y-5 text-xs">
            <div className="space-y-1.5 rounded-xl border border-line-subtle bg-surface-main p-4">
              <p>
                <span className="text-ink-secondary">Phone:</span>{" "}
                <strong className="text-ink-primary">{profile.customer.phone}</strong>
              </p>
              <p>
                <span className="text-ink-secondary">Address:</span>{" "}
                <span className="text-ink-primary">{profile.customer.address || "—"}</span>
              </p>
              <p>
                <span className="text-ink-secondary">Total Spending:</span>{" "}
                <strong className="text-status-success">
                  {formatINR(profile.total_spending)}
                </strong>
              </p>
            </div>

            <div>
              <h4 className="mb-2 text-[13px] font-semibold text-ink-primary">
                Favourite Items
              </h4>
              {(profile.favourite_items || []).length === 0 ? (
                <p className="text-ink-secondary">No item history yet.</p>
              ) : (
                <div className="flex flex-wrap gap-2">
                  {profile.favourite_items.map((f: any) => (
                    <span
                      key={f.item_name}
                      className="rounded-full border border-brand/25 bg-brand-soft px-3 py-1 font-medium text-brand"
                    >
                      {f.item_name} ({f.quantity})
                    </span>
                  ))}
                </div>
              )}
            </div>

            <div>
              <h4 className="mb-2 text-[13px] font-semibold text-ink-primary">
                Order History ({profile.orders.length})
              </h4>
              <div className="space-y-2">
                {profile.orders.map((o: any) => (
                  <div
                    key={o.order_id}
                    className="flex items-center justify-between rounded-lg border border-line-subtle p-3"
                  >
                    <div>
                      <p className="font-semibold text-ink-primary">{o.order_id}</p>
                      <p className="text-ink-secondary">{o.items_summary}</p>
                    </div>
                    <span className="font-semibold text-ink-primary">
                      {formatINR(o.total_amount)}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </Drawer>
    </div>
  );
};
