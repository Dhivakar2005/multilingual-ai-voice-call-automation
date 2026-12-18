import React, { createContext, useContext, useEffect, useState } from "react";
import { api } from "../services/api";

export interface AuthUser {
  username: string;
  full_name: string;
  role: string;
  logo_url?: string;
}

interface AuthContextType {
  user: AuthUser | null;
  token: string | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  updateUserLogo: (logoUrl: string) => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<AuthUser | null>(() => {
    const raw = localStorage.getItem("dbh_user");
    return raw ? JSON.parse(raw) : null;
  });
  const [token, setToken] = useState<string | null>(() => localStorage.getItem("dbh_token"));
  const [loading, setLoading] = useState<boolean>(!!token);

  useEffect(() => {
    if (!token) {
      setLoading(false);
      return;
    }
    api
      .get("/api/auth/me")
      .then((res) => {
        setUser(res.data);
        localStorage.setItem("dbh_user", JSON.stringify(res.data));
      })
      .catch(() => {
        localStorage.removeItem("dbh_token");
        localStorage.removeItem("dbh_user");
        setToken(null);
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, [token]);

  const login = async (username: string, password: string) => {
    const res = await api.post("/api/auth/login", { username, password });
    const { access_token, user: userData } = res.data;
    localStorage.setItem("dbh_token", access_token);
    localStorage.setItem("dbh_user", JSON.stringify(userData));
    setToken(access_token);
    setUser(userData);
  };

  const logout = async () => {
    try {
      await api.post("/api/auth/logout");
    } catch {
      // Ignore network errors during logout
    }
    localStorage.removeItem("dbh_token");
    localStorage.removeItem("dbh_user");
    setToken(null);
    setUser(null);
  };

  const updateUserLogo = (logoUrl: string) => {
    setUser((prev) => {
      if (!prev) return prev;
      const updated = { ...prev, logo_url: logoUrl };
      localStorage.setItem("dbh_user", JSON.stringify(updated));
      return updated;
    });
  };

  return (
    <AuthContext.Provider value={{ user, token, loading, login, logout, updateUserLogo }}>
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
