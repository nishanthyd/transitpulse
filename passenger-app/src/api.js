const isLocalDev =
  typeof window !== "undefined" &&
  (["localhost", "127.0.0.1"].includes(window.location.hostname) ||
    ["5173", "5174", "5175"].includes(window.location.port));
const defaultApiBase = isLocalDev
  ? `http://${window.location.hostname}:8000`
  : "https://transitpulse-6ccx.onrender.com";

export const API_BASE = (import.meta.env.VITE_API_URL || defaultApiBase).replace(/\/+$/, "");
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

export const passengerApi = {
  getStops: () => request("/api/stops"),
  locateStop: (lat, lon) =>
    request("/api/passenger/locate", {
      method: "POST",
      body: JSON.stringify({ lat, lon }),
    }),
  createRequest: (payload) =>
    request("/api/passenger/request", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getStatus: (requestId) => request(`/api/passenger/status/${requestId}`),
  boardBus: (requestId) =>
    request(`/api/passenger/board/${requestId}`, { method: "POST" }),
  cancelRequest: (requestId) =>
    request(`/api/passenger/cancel/${requestId}`, { method: "POST" }),
};
