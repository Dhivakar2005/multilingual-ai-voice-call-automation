import React, { useEffect, useState } from "react";
import { RotateCcw, Upload } from "lucide-react";
import { api } from "../services/api";
import {
  Card,
  CardHeader,
  LoadingSkeleton,
  StatusBadge,
  btnPrimaryClass,
  btnSecondaryClass,
  inputClass,
} from "../components/ui";
import { useAuth } from "../contexts/AuthContext";
import { useToast } from "../contexts/ToastContext";

export const SettingsPage: React.FC = () => {
  const [general, setGeneral] = useState<any>({});
  const [integrations, setIntegrations] = useState<any>({});
  const [pwForm, setPwForm] = useState({ current_password: "", new_password: "" });
  const [loading, setLoading] = useState(true);
  const [uploadingLogo, setUploadingLogo] = useState(false);
  const { user, updateUserLogo } = useAuth();
  const { showToast } = useToast();

  useEffect(() => {
    api
      .get("/api/settings")
      .then((res) => {
        setGeneral(res.data.general || {});
        setIntegrations(res.data.integrations_config || {});
      })
      .finally(() => setLoading(false));
  }, []);

  const handleSaveGeneral = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.patch("/api/settings", {
        restaurant_name: general.restaurant_name,
        contact_phone: general.contact_phone,
        contact_email: general.contact_email,
        address: general.address,
        sync_interval_minutes: Number(general.sync_interval_minutes || 30),
        auto_sync_enabled: Boolean(general.auto_sync_enabled),
      });
      showToast("Settings saved", "success");
    } catch {
      showToast("Failed to save settings", "error");
    }
  };

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/api/auth/change-password", pwForm);
      showToast("Password updated successfully", "success");
      setPwForm({ current_password: "", new_password: "" });
    } catch (err: any) {
      showToast(err?.response?.data?.detail || "Password change failed", "error");
    }
  };

  const handleLogoUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (file.size > 1024 * 1024) {
      showToast("Logo image must be under 1 MB", "error");
      return;
    }
    setUploadingLogo(true);
    try {
      const formData = new FormData();
      formData.append("file", file);
      const res = await api.post("/api/auth/logo", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      updateUserLogo(res.data.logo_url);
      showToast(`Logo updated for account @${user?.username}`, "success");
    } catch (err: any) {
      showToast(err?.response?.data?.detail || "Failed to upload logo", "error");
    } finally {
      setUploadingLogo(false);
      e.target.value = "";
    }
  };

  const handleResetLogo = async () => {
    setUploadingLogo(true);
    try {
      await api.delete("/api/auth/logo");
      updateUserLogo("");
      showToast("Account logo reset to default", "info");
    } catch {
      showToast("Failed to reset logo", "error");
    } finally {
      setUploadingLogo(false);
    }
  };

  if (loading) return <LoadingSkeleton rows={6} />;

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      <Card>
        <CardHeader
          title="General & Synchronization Settings"
          subtitle="Restaurant profile and background sync interval"
        />
        <form onSubmit={handleSaveGeneral} className="space-y-4 p-5">
          <div>
            <label className="mb-1.5 block text-xs font-medium text-ink-secondary">
              Restaurant Name
            </label>
            <input
              value={general.restaurant_name || ""}
              onChange={(e) => setGeneral({ ...general, restaurant_name: e.target.value })}
              className={inputClass}
            />
          </div>
          <div>
            <label className="mb-1.5 block text-xs font-medium text-ink-secondary">
              Contact Phone
            </label>
            <input
              value={general.contact_phone || ""}
              onChange={(e) => setGeneral({ ...general, contact_phone: e.target.value })}
              className={inputClass}
            />
          </div>
          <div>
            <label className="mb-1.5 block text-xs font-medium text-ink-secondary">
              Sync Interval (minutes)
            </label>
            <input
              type="number"
              min={5}
              max={1440}
              value={general.sync_interval_minutes || 30}
              onChange={(e) =>
                setGeneral({ ...general, sync_interval_minutes: e.target.value })
              }
              className={inputClass}
            />
          </div>
          <label className="flex items-center gap-2 text-xs text-ink-primary">
            <input
              type="checkbox"
              checked={Boolean(general.auto_sync_enabled)}
              onChange={(e) =>
                setGeneral({ ...general, auto_sync_enabled: e.target.checked })
              }
              className="rounded border-line-subtle text-brand focus:ring-brand"
            />
            Enable automatic background synchronization
          </label>
          <button type="submit" className={btnPrimaryClass}>
            Save Settings
          </button>
        </form>
      </Card>

      <div className="space-y-6">
        <Card>
          <CardHeader
            title="Account Sidebar Logo"
            subtitle={`Applies only to your signed-in account (@${user?.username || "admin"})`}
          />
          <div className="flex flex-wrap items-center justify-between gap-4 p-5">
            <div className="flex items-center gap-3.5">
              <img
                src={user?.logo_url || "/dbh-logo.jpg"}
                alt="Account Logo Preview"
                className="h-14 w-14 rounded-xl border border-line-subtle object-cover"
              />
              <div className="text-xs">
                <p className="font-semibold text-ink-primary">
                  {user?.logo_url ? "Custom Account Logo" : "Default Brand Logo"}
                </p>
                <p className="mt-0.5 text-ink-secondary">
                  PNG, JPG, or WEBP up to 1 MB
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <label className={`${btnPrimaryClass} cursor-pointer`}>
                <Upload className="h-3.5 w-3.5" />
                <span>{uploadingLogo ? "Uploading..." : "Upload Logo"}</span>
                <input
                  type="file"
                  accept="image/png,image/jpeg,image/webp"
                  onChange={handleLogoUpload}
                  disabled={uploadingLogo}
                  className="hidden"
                />
              </label>
              {user?.logo_url && (
                <button
                  type="button"
                  onClick={handleResetLogo}
                  disabled={uploadingLogo}
                  className={btnSecondaryClass}
                >
                  <RotateCcw className="h-3.5 w-3.5" /> Reset
                </button>
              )}
            </div>
          </div>
        </Card>

        <Card>
          <CardHeader
            title="Integration Configuration"
            subtitle="Credentials are stored securely in backend .env"
          />
          <div className="divide-y divide-line-subtle px-5 py-1 text-xs">
            <div className="flex items-center justify-between gap-3 py-3">
              <span className="text-ink-secondary">Google Sheet ID</span>
              <span className="truncate font-mono text-ink-primary">
                {integrations.google_sheet_id}
              </span>
            </div>
            <div className="flex items-center justify-between py-3">
              <span className="text-ink-secondary">Google Sheets Auth Mode</span>
              <StatusBadge status={integrations.sheets_auth_mode || "unknown"} />
            </div>
            <div className="flex items-center justify-between py-3">
              <span className="text-ink-secondary">WhatsApp Cloud API</span>
              <StatusBadge
                status={integrations.whatsapp_configured ? "Connected" : "Not Configured"}
              />
            </div>
            <div className="flex items-center justify-between py-3">
              <span className="text-ink-secondary">Sarvam AI Analytics</span>
              <StatusBadge
                status={integrations.sarvam_configured ? "Connected" : "Not Configured"}
              />
            </div>
            <div className="flex items-center justify-between py-3">
              <span className="text-ink-secondary">n8n Webhook Secret</span>
              <StatusBadge
                status={integrations.n8n_webhook_configured ? "Connected" : "Not Configured"}
              />
            </div>
          </div>
        </Card>

        <Card>
          <CardHeader title="Admin Password" subtitle="Update your dashboard credentials" />
          <form onSubmit={handleChangePassword} className="space-y-3 p-5">
            <input
              type="password"
              required
              placeholder="Current Password"
              value={pwForm.current_password}
              onChange={(e) =>
                setPwForm({ ...pwForm, current_password: e.target.value })
              }
              className={inputClass}
            />
            <input
              type="password"
              required
              minLength={8}
              placeholder="New Password (min 8 chars)"
              value={pwForm.new_password}
              onChange={(e) => setPwForm({ ...pwForm, new_password: e.target.value })}
              className={inputClass}
            />
            <button type="submit" className={btnSecondaryClass}>
              Update Password
            </button>
          </form>
        </Card>
      </div>
    </div>
  );
};
