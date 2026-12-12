export const API_BASE = (
  import.meta.env.VITE_API_URL ||
  (typeof window !== "undefined" &&
  (window.location.hostname === "localhost" || window.location.hostname === "127.0.0.1")
    ? "http://localhost:8000"
    : "https://transitpulse-6ccx.onrender.com")
).replace(/\/+$/, "");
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
  getLiveState: () => request("/api/live-state"),
  getMetroStations: () => request("/api/metro/stations"),
  checkMetro: (origin, dest, includeEvenIfUncrowded = false) =>
    request(
      `/api/metro/check?origin=${encodeURIComponent(origin)}&dest=${encodeURIComponent(dest)}${
        includeEvenIfUncrowded ? "&include_even_if_uncrowded=true" : ""
      }`
    ),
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
  confirmBoarding: (requestId, boarded) =>
    request(`/api/passenger/request/${requestId}/board`, {
      method: "POST",
      body: JSON.stringify({ boarded: Boolean(boarded) }),
    }),
  cancelRequest: (requestId) =>
    request(`/api/passenger/request/${requestId}/cancel`, { method: "POST" }),
};
