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
