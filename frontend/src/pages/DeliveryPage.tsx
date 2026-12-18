import React, { useEffect, useState } from "react";
import { MapPin, Plus } from "lucide-react";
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
import { useToast } from "../contexts/ToastContext";

export const DeliveryPage: React.FC = () => {
  const [items, setItems] = useState<any[]>([]);
  const [pincode, setPincode] = useState("");
  const [city, setCity] = useState("");
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [form, setForm] = useState({
    city: "",
    locality: "",
    area: "",
    pincode: "",
    delivery_charge: "40",
    delivery_available: true,
  });
  const { showToast } = useToast();

  const fetchAreas = async () => {
    setLoading(true);
    try {
      const res = await api.get("/api/delivery-areas", {
        params: { pincode: pincode || undefined, city: city || undefined },
      });
      setItems(res.data.items || []);
    } catch {
      showToast("Failed to load delivery areas", "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAreas();
  }, []);

  const toggleDelivery = async (area: any) => {
    try {
      await api.patch(`/api/delivery-areas/${area.area_id}`, {
        delivery_available: !area.delivery_available,
      });
      showToast("Delivery status updated", "success");
      fetchAreas();
    } catch {
      showToast("Update failed", "error");
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/api/delivery-areas", {
        ...form,
        delivery_charge: Number(form.delivery_charge),
      });
      showToast("Delivery area added", "success");
      setShowModal(false);
      setForm({
        city: "",
        locality: "",
        area: "",
        pincode: "",
        delivery_charge: "40",
        delivery_available: true,
      });
      fetchAreas();
    } catch (err: any) {
      showToast(err?.response?.data?.detail || "Failed to add area", "error");
    }
  };

  const columns: TableColumn<any>[] = [
    {
      key: "city",
      header: "City",
      render: (a) => <span className="font-semibold text-ink-primary">{a.city}</span>,
    },
    { key: "locality", header: "Locality", render: (a) => a.locality },
    { key: "area", header: "Area", render: (a) => a.area },
    {
      key: "pincode",
      header: "Pincode",
      render: (a) => <span className="font-mono">{a.pincode}</span>,
    },
    {
      key: "charge",
      header: "Delivery Charge",
      render: (a) => <span className="font-semibold">{formatINR(a.delivery_charge)}</span>,
    },
    {
      key: "status",
      header: "Status",
      render: (a) => (
        <StatusBadge status={a.delivery_available ? "Available" : "Disabled"} />
      ),
    },
    {
      key: "action",
      header: "Action",
      align: "right",
      render: (a) => (
        <button
          type="button"
          onClick={() => toggleDelivery(a)}
          className="rounded-lg border border-line-subtle bg-surface-card px-2.5 py-1 text-xs font-medium text-ink-primary hover:bg-surface-hover"
        >
          {a.delivery_available ? "Disable" : "Enable"}
        </button>
      ),
    },
  ];

  return (
    <div className="space-y-4">
      <Card className="p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-1 flex-wrap items-center gap-2">
            <SearchBar
              value={pincode}
              onChange={setPincode}
              onSubmit={fetchAreas}
              placeholder="Search pincode..."
              className="min-w-[180px] flex-1"
            />
            <input
              value={city}
              onChange={(e) => setCity(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && fetchAreas()}
              placeholder="Filter by city..."
              className="w-44 rounded-lg border border-line-subtle bg-surface-card px-3 py-2 text-sm text-ink-primary placeholder:text-ink-secondary/70 focus:border-brand focus:outline-none"
            />
            <button type="button" onClick={fetchAreas} className={btnSecondaryClass}>
              Filter
            </button>
          </div>
          <button
            type="button"
            onClick={() => setShowModal(true)}
            className={btnPrimaryClass}
          >
            <Plus className="h-4 w-4" /> Add Area
          </button>
        </div>
      </Card>

      <DataTable
        columns={columns}
        data={items}
        rowKey={(a) => a.area_id}
        loading={loading}
        emptyTitle="No delivery areas"
        emptyDescription="Delivery zones from Delivery_Areas sheet will appear here."
        emptyIcon={<MapPin className="h-5 w-5" />}
      />

      <Modal open={showModal} title="Add Delivery Area" onClose={() => setShowModal(false)}>
        <form onSubmit={handleCreate} className="space-y-3">
          <input
            required
            placeholder="City"
            value={form.city}
            onChange={(e) => setForm({ ...form, city: e.target.value })}
            className={inputClass}
          />
          <input
            required
            placeholder="Locality"
            value={form.locality}
            onChange={(e) => setForm({ ...form, locality: e.target.value })}
            className={inputClass}
          />
          <input
            required
            placeholder="Area"
            value={form.area}
            onChange={(e) => setForm({ ...form, area: e.target.value })}
            className={inputClass}
          />
          <input
            required
            placeholder="Pincode"
            value={form.pincode}
            onChange={(e) => setForm({ ...form, pincode: e.target.value })}
            className={inputClass}
          />
          <input
            required
            type="number"
            placeholder="Delivery Charge (INR)"
            value={form.delivery_charge}
            onChange={(e) => setForm({ ...form, delivery_charge: e.target.value })}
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
              Save Area
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
