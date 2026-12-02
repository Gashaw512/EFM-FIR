import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { api, getToken, registerUnauthorizedHandler, setToken } from "./api";

export interface CurrentUser {
  id: string;
  username: string;
  full_name: string;
  email: string | null;
  roles: string[];
  user_category: "EFM" | "DEPARTMENT" | null;
  permissions: string[];
}

interface AuthState {
  user: CurrentUser | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  loadError: boolean;
  login: (username: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  can: (permission: string) => boolean;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [token, setTokenState] = useState<string | null>(getToken());

  const clearSession = useCallback(() => {
    setToken(null);
    setTokenState(null);
    queryClient.clear();
  }, [queryClient]);

  useEffect(() => {
    registerUnauthorizedHandler(clearSession);
    return () => registerUnauthorizedHandler(null);
  }, [clearSession]);

  const me = useQuery({
    queryKey: ["me", token],
    queryFn: async () => (await api.get<CurrentUser>("/auth/me")).data,
    enabled: !!token,
    retry: false,
    staleTime: 60_000,
  });

  const login = useCallback(
    async (username: string, password: string) => {
      const res = await api.post<{ access_token: string }>("/auth/login", { username, password });
      setToken(res.data.access_token);
      setTokenState(res.data.access_token);
    },
    [],
  );

  const logout = useCallback(async () => {
    try {
      await api.delete("/intelligence/conversation");
    } catch {
      /* Server-side context also expires automatically. */
    }
    try {
      await api.post("/auth/logout");
    } catch {
      /* the token is discarded locally regardless */
    }
    clearSession();
  }, [clearSession]);

  const value = useMemo<AuthState>(() => {
    const user = me.data ?? null;
    return {
      user,
      isAuthenticated: !!token,
      isLoading: !!token && me.isLoading,
      loadError: !!token && me.isError,
      login,
      logout,
      can: (p) => !!user?.permissions.includes(p),
    };
  }, [token, me.data, me.isLoading, me.isError, login, logout]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
