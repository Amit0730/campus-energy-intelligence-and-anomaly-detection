"use client";

export interface AuthSession {
  access_token: string;
  username: string;
  role: string;
  full_name: string;
}

const STORAGE_KEY = "campus_nexus_session";

export function getStoredSession(): AuthSession | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? (JSON.parse(raw) as AuthSession) : null;
  } catch {
    return null;
  }
}

export function setStoredSession(session: AuthSession | null): void {
  if (typeof window === "undefined") return;
  if (!session) {
    localStorage.removeItem(STORAGE_KEY);
  } else {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(session));
  }
}

export async function apiFetch<T = any>(path: string, options: RequestInit = {}): Promise<T> {
  const session = getStoredSession();
  const headers = new Headers(options.headers || {});
  if (!headers.has("Content-Type") && options.body && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  if (session?.access_token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${session.access_token}`);
  }
  const url = path.startsWith("/api/") ? path : `/api/v1${path.startsWith("/") ? path : `/${path}`}`;
  const res = await fetch(url, { ...options, headers });
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      if (typeof errBody.detail === "string") message = errBody.detail;
      else if (errBody.detail?.message) message = errBody.detail.message;
    } catch {
      // ignore non-json error body
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

export async function downloadReport(reportType: string, format: "pdf" | "csv" | "html", buildingId?: string): Promise<void> {
  const session = getStoredSession();
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (session?.access_token) headers["Authorization"] = `Bearer ${session.access_token}`;
  const res = await fetch("/api/v1/reports/generate", {
    method: "POST",
    headers,
    body: JSON.stringify({ report_type: reportType, format, building_id: buildingId || null }),
  });
  if (!res.ok) {
    const txt = await res.text();
    throw new Error(txt || `Report generation failed (${res.status})`);
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `nexus_${reportType}.${format}`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function getWebSocketUrl(channel: "telemetry" | "incidents" | "agent" | "optimization"): string {
  if (typeof window === "undefined") return "";
  const apiUrl = process.env.NEXT_PUBLIC_API_URL;
  if (apiUrl) {
    try {
      const parsed = new URL(apiUrl);
      if (parsed.protocol !== "http:" && parsed.protocol !== "https:") return "";
      const proto = parsed.protocol === "https:" ? "wss:" : "ws:";
      return `${proto}//${parsed.host}/ws/${channel}`;
    } catch {
      return "";
    }
  }
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  const host = window.location.hostname;
  if (!(["localhost", "127.0.0.1", "[::1]"].includes(host))) return "";
  const port = process.env.NEXT_PUBLIC_NEXUS_API_PORT || "8000";
  return `${proto}//${host}:${port}/ws/${channel}`;
}
