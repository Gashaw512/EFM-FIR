import axios, { AxiosError } from "axios";

const TOKEN_KEY = "efm_fir_token";

// sessionStorage limits the token's lifetime to the browser tab. See README "Security notes" for hardening options.
export function getToken(): string | null {
  try {
    return sessionStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}
export function setToken(token: string | null): void {
  try {
    if (token) sessionStorage.setItem(TOKEN_KEY, token);
    else sessionStorage.removeItem(TOKEN_KEY);
  } catch {
    /* storage unavailable: session will not persist across reloads */
  }
}

let onUnauthorized: (() => void) | null = null;
export function registerUnauthorizedHandler(fn: (() => void) | null): void {
  onUnauthorized = fn;
}

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL ?? "/api",
  timeout: 15000,
});

api.interceptors.request.use((config) => {
  const token = getToken();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (error: AxiosError) => {
    const isLogin = error.config?.url?.includes("/auth/login");
    if (error.response?.status === 401 && !isLogin) onUnauthorized?.();
    return Promise.reject(error);
  },
);

export interface DbHealth {
  status: string;
  database: string;
}

/** Turns an API error into a readable message. */
export function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    if (!error.response) return "Cannot reach the server. Check your connection and try again.";
    const detail = (error.response.data as { detail?: unknown } | undefined)?.detail;
    if (error.response.status === 503 && detail === "Sensitive data protection is unavailable") {
      return "Sensitive data protection is unavailable. The victim record was not saved. Contact the system administrator.";
    }
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      return detail.map((d: { msg?: string; loc?: unknown[] }) => `${d.loc?.slice(-1)[0] ?? "field"}: ${(d.msg ?? "").replace(/^Value error, /, "")}`).join("; ");
    }
    if (error.response.status === 403) return "You do not have permission to perform this action.";
  }
  return "An unexpected error occurred.";
}
