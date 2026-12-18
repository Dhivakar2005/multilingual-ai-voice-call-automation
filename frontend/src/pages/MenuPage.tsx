import React, { useEffect, useState } from "react";
import { Plus, UtensilsCrossed } from "lucide-react";
import { api } from "../services/api";
import {
  Card,
  Modal,
  StatusBadge,
  btnPrimaryClass,
  btnSecondaryClass,
  formatINR,
  inputClass,
} from "../components/ui";
import { DataTable, TableColumn } from "../components/DataTable";
import { SearchBar } from "../components/SearchBar";
import { FilterDropdown } from "../components/FilterDropdown";
import { useToast } from "../contexts/ToastContext";

export const MenuPage: React.FC = () => {
  const [items, setItems] = useState<any[]>([]);
  const [categories, setCategories] = useState<string[]>([]);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form, setForm] = useState({
    item_name: "",
    category: "Biryani",
    price: "",
    available: true,
  });
  const { showToast } = useToast();

  const fetchMenu = async () => {
    setLoading(true);
    try {
      const res = await api.get("/api/menu", {
        params: { search: search || undefined, category: category || undefined },
      });
      setItems(res.data.items || []);
      setCategories(res.data.categories || []);
    } catch {
      showToast("Failed to load menu", "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchMenu();
  }, [category]);

  const toggleAvailability = async (item: any) => {
    try {
      await api.patch(`/api/menu/${item.item_id}`, { available: !item.available });
      showToast(
        `${item.item_name} marked ${!item.available ? "Available" : "Sold Out"}`,
        "success"
      );
      fetchMenu();
    } catch {
      showToast("Failed to update availability", "error");
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const payload = {
        item_name: form.item_name,
        category: form.category,
        price: Number(form.price),
        available: form.available,
      };
      if (editing) {
        await api.patch(`/api/menu/${editing.item_id}`, payload);
        showToast("Menu item updated", "success");
      } else {
        await api.post("/api/menu", payload);
        showToast("Menu item added", "success");
      }
      setShowModal(false);
      setEditing(null);
      setForm({ item_name: "", category: "Biryani", price: "", available: true });
      fetchMenu();
    } catch (err: any) {
      showToast(err?.response?.data?.detail || "Save failed", "error");
    }
  };

  const columns: TableColumn<any>[] = [
    {
      key: "item_id",
      header: "Item ID",
      render: (item) => <span className="font-medium text-ink-primary">{item.item_id}</span>,
    },
    {
      key: "item_name",
      header: "Name",
      render: (item) => <span className="font-semibold text-ink-primary">{item.item_name}</span>,
    },
    {
      key: "category",
      header: "Category",
      render: (item) => item.category,
    },
    {
      key: "price",
      header: "Price",
      render: (item) => <span className="font-semibold">{formatINR(item.price)}</span>,
    },
    {
      key: "status",
      header: "Status",
      render: (item) => (
        <StatusBadge status={item.available ? "Available" : "Unavailable"} />
      ),
    },
    {
      key: "actions",
      header: "Actions",
      align: "right",
      render: (item) => (
        <div className="inline-flex items-center gap-2">
          <button
            type="button"
            onClick={() => toggleAvailability(item)}
            className="rounded-lg border border-line-subtle bg-surface-card px-2.5 py-1 text-xs font-medium text-ink-primary hover:bg-surface-hover"
          >
            {item.available ? "Mark Sold Out" : "Mark Available"}
          </button>
          <button
            type="button"
            onClick={() => {
              setEditing(item);
              setForm({
                item_name: item.item_name,
                category: item.category,
                price: String(item.price),
                available: item.available,
              });
              setShowModal(true);
            }}
            className="rounded-lg border border-line-subtle bg-surface-main px-2.5 py-1 text-xs font-medium text-ink-primary hover:bg-surface-hover"
          >
            Edit
          </button>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-4">
      <Card className="p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-1 flex-wrap items-center gap-2">
            <SearchBar
              value={search}
              onChange={setSearch}
              onSubmit={fetchMenu}
              placeholder="Search menu items..."
              className="min-w-[200px] flex-1"
            />
            <FilterDropdown
              value={category}
              onChange={setCategory}
              placeholder="All Categories"
              options={categories.map((c) => ({ value: c, label: c }))}
            />
            <button type="button" onClick={fetchMenu} className={btnSecondaryClass}>
              Filter
            </button>
          </div>
          <button
            type="button"
            onClick={() => {
              setEditing(null);
              setForm({ item_name: "", category: "Biryani", price: "", available: true });
              setShowModal(true);
            }}
            className={btnPrimaryClass}
          >
            <Plus className="h-4 w-4" /> Add Item
          </button>
        </div>
      </Card>

      <DataTable
        columns={columns}
        data={items}
        rowKey={(item) => item.item_id}
        loading={loading}
        emptyTitle="No menu items"
        emptyDescription="Menu items will appear after syncing."
        emptyIcon={<UtensilsCrossed className="h-5 w-5" />}
      />

      <Modal
        open={showModal}
        title={editing ? "Edit Menu Item" : "Add Menu Item"}
        onClose={() => setShowModal(false)}
      >
        <form onSubmit={handleSave} className="space-y-3">
          <input
            required
            placeholder="Item Name"
            value={form.item_name}
            onChange={(e) => setForm({ ...form, item_name: e.target.value })}
            className={inputClass}
          />
          <input
            required
            placeholder="Category"
            value={form.category}
            onChange={(e) => setForm({ ...form, category: e.target.value })}
            className={inputClass}
          />
          <input
            required
            type="number"
            step="0.01"
            placeholder="Price (INR)"
            value={form.price}
            onChange={(e) => setForm({ ...form, price: e.target.value })}
            className={inputClass}
          />
          <label className="flex items-center gap-2 text-xs text-ink-primary">
            <input
              type="checkbox"
              checked={form.available}
              onChange={(e) => setForm({ ...form, available: e.target.checked })}
              className="rounded border-line-subtle text-brand focus:ring-brand"
            />
            Available for ordering
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setShowModal(false)}
              className={btnSecondaryClass}
            >
              Cancel
            </button>
            <button type="submit" className={btnPrimaryClass}>
              Save Item
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
