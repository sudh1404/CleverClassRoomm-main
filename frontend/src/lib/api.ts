import axios from "axios";
import { clearAuthUser, getAuthUser } from "./auth";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8001";

export const api = axios.create({
  baseURL: `${API_BASE_URL}/api/v1`,
});

// Send the session token, so the backend knows who is signed in and what they may do.
api.interceptors.request.use((config) => {
  const user = getAuthUser();
  if (user?.token) config.headers.set("Authorization", `Bearer ${user.token}`);
  return config;
});

// An expired or invalid session: sign out and go to the sign-in page.
api.interceptors.response.use(
  (res) => res,
  (err) => {
    const status = err?.response?.status;
    const url: string = err?.config?.url || "";
    if (status === 401 && !/^\/auth\/(login|register|google|config)/.test(url) && typeof window !== "undefined" && getAuthUser()) {
      clearAuthUser();
      window.location.replace("/login?expired=1");
    }
    return Promise.reject(err);
  },
);

/** The backend's error message, or a fallback. */
export function apiError(err: unknown, fallback: string): string {
  const detail = (err as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
  if (typeof detail === "string" && detail) return detail;
  if (Array.isArray(detail) && detail[0]?.msg) return String(detail[0].msg);
  return fallback;
}

/** Links to uploaded files saved with a local address (before PUBLIC_API_BASE_URL was set)
 *  are pointed at the real backend. */
export function fileUrl(url: string): string {
  if (!url) return url;
  const local = url.match(/^https?:\/\/(127\.0\.0\.1|localhost)(:\d+)?(\/uploads\/.*)$/);
  if (local && !/127\.0\.0\.1|localhost/.test(API_BASE_URL)) return `${API_BASE_URL}${local[3]}`;
  return url.replace(":8000/uploads/", ":8001/uploads/");
}
