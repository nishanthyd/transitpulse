const host = typeof window !== "undefined" ? window.location.hostname : "127.0.0.1";
export const API_BASE = (import.meta.env.VITE_API_URL || `http://${host}:8000`).replace(/\/+$/, "");
const WS_BASE = API_BASE.replace(/^http/, "ws");
export const WS_URL = `${WS_BASE}/ws/live`;

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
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
}

export const adminApi = {
  getOverview: () => request("/api/admin/overview"),
  decideRecommendation: (recId, decision) =>
    request(`/api/recommendations/${recId}/decide`, {
      method: "POST",
      body: JSON.stringify({ decision }),
    }),
  simulateWhatIf: (targetStopId) =>
    request("/api/simulate-whatif", {
      method: "POST",
      body: JSON.stringify({ target_stop_id: targetStopId }),
    }),
  applyWhatIf: (simId) =>
    request(`/api/simulate-whatif/apply/${simId}`, { method: "POST" }),
  resolveAlert: (alertId) =>
    request(`/api/alerts/${alertId}/resolve`, { method: "POST" }),
  triggerDemo: (trigger) =>
    request(`/api/demo/${trigger}`, { method: "POST" }),
};
