const DEFAULT_API_BASE = import.meta.env.DEV
  ? "http://localhost:8000"
  : "https://transitpulse-6ccx.onrender.com";

export const API_BASE = (
  import.meta.env.VITE_API_URL ||
  import.meta.env.VITE_API_BASE ||
  DEFAULT_API_BASE
).replace(/\/+$/, "");
const WS_BASE = API_BASE.replace(/^http/, "ws");
export const WS_URL = `${WS_BASE}/ws/live`;

async function request(path, options = {}) {
  const { timeoutMs = 3000, ...fetchOptions } = options;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const res = await fetch(`${API_BASE}${path}`, {
      ...fetchOptions,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...(fetchOptions.headers || {}),
      },
    });
    if (!res.ok) {
      let msg = `Request failed (${res.status})`;
      try {
        const err = await res.json();
        if (err?.detail) msg = err.detail;
      } catch {
        // ignore
      }
      throw new Error(msg);
    }
    return res.json();
  } finally {
    clearTimeout(timer);
  }
}

export const adminApi = {
  getOverview: () => request("/api/admin/overview", { timeoutMs: 3000 }),
  getLiveState: () => request("/api/live-state", { timeoutMs: 3000 }),
  decideRecommendation: (recId, decision) =>
    request(`/api/recommendations/${recId}/decide`, {
      method: "POST",
      timeoutMs: 8000,
      body: JSON.stringify({ decision }),
    }),
  resolveAlert: (alertId) =>
    request(`/api/alerts/${alertId}/resolve`, { method: "POST", timeoutMs: 8000 }),
  clearAllAlerts: () =>
    request("/api/admin/alerts/clear-all", { method: "POST", timeoutMs: 8000 }),
  resetState: () =>
    request("/api/demo/reset", { method: "POST", timeoutMs: 8000 }),
};
