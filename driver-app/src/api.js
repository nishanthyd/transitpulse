export const API_BASE = (
  import.meta.env.VITE_API_BASE ||
  import.meta.env.VITE_API_URL ||
  "https://transitpulse-6ccx.onrender.com"
).replace(/\/+$/, "");
const WS_BASE = API_BASE.replace(/^http/, "ws");
export const WS_URL = `${WS_BASE}/ws/live`;
