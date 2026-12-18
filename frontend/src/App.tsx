import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./contexts/AuthContext";
import { ThemeProvider } from "./contexts/ThemeContext";
import { ToastProvider } from "./contexts/ToastContext";
import { DashboardLayout } from "./layouts/DashboardLayout";
import { LoginPage } from "./pages/LoginPage";
import { OverviewPage } from "./pages/OverviewPage";
import { OrdersPage } from "./pages/OrdersPage";
import { CallsPage } from "./pages/CallsPage";
import { CustomersPage } from "./pages/CustomersPage";
import { MenuPage } from "./pages/MenuPage";
import { DeliveryPage } from "./pages/DeliveryPage";
import { WhatsAppPage } from "./pages/WhatsAppPage";
import { AnalyticsPage } from "./pages/AnalyticsPage";
import { ExplorerPage } from "./pages/ExplorerPage";
import { SyncPage } from "./pages/SyncPage";
import { SchemaHistoryPage } from "./pages/SchemaHistoryPage";
import { LogsPage } from "./pages/LogsPage";
import { SettingsPage } from "./pages/SettingsPage";

const ProtectedRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="flex h-screen items-center justify-center bg-surface-main text-sm text-ink-secondary">
        Loading Dum Biryani House Operations...
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  return <>{children}</>;
};

export function App() {
  return (
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <BrowserRouter>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route
                path="/"
                element={
                  <ProtectedRoute>
                    <DashboardLayout />
                  </ProtectedRoute>
                }
              >
                <Route index element={<OverviewPage />} />
                <Route path="orders" element={<OrdersPage />} />
                <Route path="calls" element={<CallsPage />} />
                <Route path="customers" element={<CustomersPage />} />
                <Route path="menu" element={<MenuPage />} />
                <Route path="delivery" element={<DeliveryPage />} />
                <Route path="whatsapp" element={<WhatsAppPage />} />
                <Route path="analytics" element={<AnalyticsPage />} />
                <Route path="explorer" element={<ExplorerPage />} />
                <Route path="sync" element={<SyncPage />} />
                <Route path="schema-history" element={<SchemaHistoryPage />} />
                <Route path="logs" element={<LogsPage />} />
                <Route path="settings" element={<SettingsPage />} />
              </Route>
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </BrowserRouter>
        </AuthProvider>
      </ToastProvider>
    </ThemeProvider>
  );
}

export default App;
