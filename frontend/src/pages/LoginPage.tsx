import React, { useState } from "react";
import { Navigate } from "react-router-dom";
import { Loader2, Lock, User } from "lucide-react";
import { useAuth } from "../contexts/AuthContext";
import { ThemeToggle } from "../components/ThemeToggle";
import { btnPrimaryClass, inputClass } from "../components/ui";

export const LoginPage: React.FC = () => {
  const { user, login } = useAuth();
  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  if (user) {
    return <Navigate to="/" replace />;
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await login(username, password);
    } catch (err: any) {
      setError(err?.response?.data?.detail || "Invalid credentials");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="relative flex min-h-screen items-center justify-center bg-surface-main p-4">
      <div className="absolute right-5 top-5">
        <ThemeToggle />
      </div>

      <div className="w-full max-w-md rounded-2xl border border-line-subtle bg-surface-card p-8 shadow-sm">
        <div className="mb-6 flex items-center gap-3">
          <img
            src="/dbh-logo.jpg"
            alt="Dum Biryani House"
            className="h-11 w-11 shrink-0 rounded-xl border border-line-subtle object-cover"
          />
          <div>
            <h1 className="text-xl font-bold tracking-tight text-ink-primary">
              Dum Biryani House
            </h1>
            <p className="text-xs text-ink-secondary">
              Restaurant Operations & Voice Agent Platform
            </p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          {error && (
            <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-status-error">
              {error}
            </div>
          )}

          <div>
            <label className="mb-1.5 block text-xs font-medium text-ink-secondary">
              Username
            </label>
            <div className="relative">
              <User className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-secondary" />
              <input
                type="text"
                required
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                className={`${inputClass} pl-9`}
                placeholder="admin"
              />
            </div>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-medium text-ink-secondary">
              Password
            </label>
            <div className="relative">
              <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-secondary" />
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className={`${inputClass} pl-9`}
                placeholder="Enter password"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={loading}
            className={`${btnPrimaryClass} w-full py-2.5`}
          >
            {loading && <Loader2 className="h-4 w-4 animate-spin" />}
            Sign In
          </button>
        </form>
      </div>
    </div>
  );
};
