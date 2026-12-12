import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  BarChart2,
  Bus,
  Map,
  Menu,
  Moon,
  RotateCcw,
  Sun,
} from "lucide-react";
import { adminApi, WS_URL } from "./api.js";
import { createFallbackOverview } from "./fallbackState.js";
import CrowdPressureGraph from "./components/CrowdPressureGraph.jsx";
import FleetStatusView from "./components/FleetStatusView.jsx";
import TicketsAndTrends from "./components/TicketsAndTrends.jsx";

const TABS = [
  { id: "map", label: "Live Map & Bus Moves", icon: Map },
  { id: "fleet", label: "Fleet Status & ML Decisions", icon: Bus },
  { id: "trends", label: "Tickets & Crowd Trends", icon: BarChart2 },
];

export default function App() {
  const [overview, setOverview] = useState(null);
  const [activeTab, setActiveTab] = useState("map");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [wsLive, setWsLive] = useState(false);
  const [reconnecting, setReconnecting] = useState(false);
  const [loading, setLoading] = useState(false);
  const [submittingId, setSubmittingId] = useState(null);
  const [toast, setToast] = useState(null);
  const [theme, setTheme] = useState(() => {
    try {
      const saved = window.localStorage.getItem("theme");
      return saved === "dark" ? "dark" : "light";
    } catch {
      return "light";
    }
  });

  const toastTimerRef = useRef(null);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    try {
      window.localStorage.setItem("theme", theme);
    } catch {
      // ignore
    }
  }, [theme]);

  const showToast = (msg) => {
    setToast(msg);
    if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    toastTimerRef.current = setTimeout(() => setToast(null), 3000);
  };

  const applyFreshOverview = useCallback((ov) => {
    if (!ov) return;
    setReconnecting(false);
    setOverview({
      ...ov,
      stops: Array.isArray(ov.stops) ? [...ov.stops] : [],
      routes: Array.isArray(ov.routes) ? [...ov.routes] : [],
      buses: Array.isArray(ov.buses) ? [...ov.buses] : [],
      recommendations: Array.isArray(ov.recommendations) ? [...ov.recommendations] : [],
      reconciliation_alerts: Array.isArray(ov.reconciliation_alerts)
        ? [...ov.reconciliation_alerts]
        : [],
      passenger_requests: Array.isArray(ov.passenger_requests)
        ? [...ov.passenger_requests]
        : [],
    });
  }, []);

  const fetchLiveState = useCallback(async () => {
    try {
      const payload = await adminApi.getLiveState();
      if (payload?.admin_overview) {
        applyFreshOverview({
          ...payload.admin_overview,
          passenger_requests:
            payload.passenger_requests || payload.admin_overview.passenger_requests || [],
        });
      }
    } catch {
      setReconnecting(true);
    }
  }, [applyFreshOverview]);

  useEffect(() => {
    adminApi
      .getLiveState()
      .then((payload) => {
        setToast(null);
        setReconnecting(false);
        if (payload?.admin_overview) {
          applyFreshOverview({
            ...payload.admin_overview,
            passenger_requests:
              payload.passenger_requests || payload.admin_overview.passenger_requests || [],
          });
        } else {
          return adminApi.getOverview().then(applyFreshOverview);
        }
      })
      .catch(() => {
        setReconnecting(true);
        setOverview((prev) => prev || createFallbackOverview());
      });

    let disposed = false;
    let ws = null;
    let reconnectTimer = null;
    let pollTimer = null;

    const scheduleReconnect = () => {
      if (disposed || reconnectTimer) return;
      reconnectTimer = setTimeout(() => {
        reconnectTimer = null;
        if (!disposed) connect();
      }, 3000);
    };

    const connect = () => {
      try {
        ws = new WebSocket(WS_URL);
      } catch {
        setWsLive(false);
        scheduleReconnect();
        return;
      }
      ws.onopen = () => {
        setWsLive(true);
        setReconnecting(false);
      };
      ws.onmessage = (evt) => {
        try {
          const payload = JSON.parse(evt.data);
          if (payload.admin_overview) {
            applyFreshOverview({
              ...payload.admin_overview,
              passenger_requests:
                payload.passenger_requests || payload.admin_overview.passenger_requests || [],
            });
          }
        } catch {
          // ignore
        }
      };
      ws.onerror = () => {
        setWsLive(false);
        setReconnecting(true);
        if (ws && ws.readyState !== WebSocket.CLOSED) {
          ws.close();
        }
        scheduleReconnect();
      };
      ws.onclose = () => {
        setWsLive(false);
        setReconnecting(true);
        scheduleReconnect();
      };
    };
    connect();

    // Continuous 1.5s background poll in addition to /ws/live
    pollTimer = setInterval(fetchLiveState, 1500);

    return () => {
      disposed = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (pollTimer) clearInterval(pollTimer);
      if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
      if (ws) ws.close();
    };
  }, [applyFreshOverview, fetchLiveState]);

  const handleDecide = async (recId, decision, regNo = "") => {
    const targetRec = overview?.recommendations?.find(
      (r) => (r.rec_id || r.id) === recId
    );
    setSubmittingId(recId);
    try {
      const res = await adminApi.decideRecommendation(recId, decision);
      if (res?.overview) {
        applyFreshOverview(res.overview);
      } else {
        setOverview((prev) => {
          if (!prev) return prev;
          return {
            ...prev,
            recommendations: prev.recommendations.filter(
              (r) => (r.rec_id || r.id) !== recId
            ),
          };
        });
      }
      await fetchLiveState();
      const plate = regNo || targetRec?.reg_no || "Bus";
      showToast(
        decision === "ACCEPTED"
          ? `Approved! Sent new route to Bus ${plate}`
          : `Declined suggestion for Bus ${plate}`
      );
    } catch (err) {
      showToast(err.message || "Failed to update recommendation");
    } finally {
      setSubmittingId(null);
    }
  };

  const handleResolveAlert = async (alertId) => {
    setLoading(true);
    try {
      const res = await adminApi.resolveAlert(alertId);
      applyFreshOverview(res.overview);
      await fetchLiveState();
      showToast("Marked as checked.");
    } catch (err) {
      showToast(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleClearAllAlerts = async () => {
    const openAlerts = (overview?.reconciliation_alerts || []).filter(
      (a) => Number(a.resolved) === 0
    );
    setLoading(true);
    setOverview((prev) =>
      prev
        ? {
            ...prev,
            reconciliation_alerts: (prev.reconciliation_alerts || []).map((a) => ({
              ...a,
              resolved: 1,
            })),
          }
        : prev
    );
    try {
      try {
        const res = await adminApi.clearAllAlerts();
        if (res?.overview) applyFreshOverview(res.overview);
      } catch {
        if (openAlerts.length > 0) {
          await Promise.all(
            openAlerts.map((a) => adminApi.resolveAlert(a.alert_id))
          );
        }
      }
      await fetchLiveState();
      showToast("Cleared all alerts.");
    } catch (err) {
      showToast(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleReset = async () => {
    setLoading(true);
    try {
      const res = await adminApi.resetState();
      applyFreshOverview(res.overview);
      await fetchLiveState();
      showToast("Cleared requests and restored initial fleet state.");
    } catch (err) {
      showToast(err.message);
    } finally {
      setLoading(false);
    }
  };

  if (!overview) {
    return (
      <div style={{ padding: 40, color: "var(--muted)", fontFamily: "Inter, sans-serif" }}>
        Loading BMTC Live Control...
      </div>
    );
  }

  const { kpis } = overview;

  return (
    <div className="app-root" data-theme={theme}>
      {/* Single Compact 56px Top Bar */}
      <header className="slim-topbar">
        <div className="topbar-left">
          <button
            type="button"
            className="icon-btn"
            onClick={() => setSidebarCollapsed((c) => !c)}
            title="Toggle Sidebar"
          >
            <Menu size={17} />
          </button>
          <span className="brand-name">BMTC Live Control</span>
          <span
            className={`live-dot ${wsLive ? "" : "offline"}`}
            title={wsLive ? "Live" : "Syncing"}
            aria-label={wsLive ? "Live" : "Syncing"}
          />
          {reconnecting && !wsLive && (
            <span className="reconnecting-pill">Reconnecting to live server...</span>
          )}
        </div>

        <div className="topbar-metrics">
          <span>
            <strong>{kpis.total_waiting}</strong> Waiting
          </span>
          <span>•</span>
          <span>
            <strong>{kpis.active_fleet}</strong> Buses
          </span>
          <span>•</span>
          <span>
            <strong>{kpis.avg_wait_min}m</strong> Avg Wait
          </span>
        </div>

        <div className="topbar-right">
          <button
            type="button"
            className="dropdown-btn"
            onClick={handleReset}
            disabled={loading}
            title="Clear old requests and restore initial state"
          >
            <RotateCcw size={14} />
            Reset
          </button>
        </div>
      </header>

      <div className="workspace-body">
        <aside className={`sidebar ${sidebarCollapsed ? "collapsed" : ""}`}>
          {TABS.map((t) => {
            const Icon = t.icon;
            return (
              <button
                type="button"
                key={t.id}
                className={`nav-btn ${activeTab === t.id ? "active" : ""}`}
                onClick={() => setActiveTab(t.id)}
                title={t.label}
              >
                <Icon size={18} />
                {!sidebarCollapsed && <span>{t.label}</span>}
              </button>
            );
          })}

          <div className="theme-switch-wrap">
            <button
              type="button"
              className="theme-toggle-btn"
              onClick={() => setTheme((prev) => (prev === "light" ? "dark" : "light"))}
              title="Toggle Light / Dark Mode"
            >
              <span style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
                {theme === "light" ? <Sun size={16} color="#d97706" /> : <Moon size={16} color="#38bdf8" />}
                {!sidebarCollapsed && <span>Appearance</span>}
              </span>
              {!sidebarCollapsed && (
                <span style={{ color: "var(--muted)", fontSize: "0.76rem", textTransform: "capitalize" }}>
                  {theme}
                </span>
              )}
            </button>
          </div>
        </aside>

        <main className="main-canvas">
          {activeTab === "map" && (
            <CrowdPressureGraph
              stops={overview.stops}
              edges={overview.edges}
              buses={overview.buses}
              routes={overview.routes}
              recommendations={overview.recommendations}
              onDecide={handleDecide}
              submittingId={submittingId}
              theme={theme}
            />
          )}

          {activeTab === "fleet" && (
            <FleetStatusView
              buses={overview.buses}
              stops={overview.stops}
              routes={overview.routes}
              recommendations={overview.recommendations}
            />
          )}

          {activeTab === "trends" && (
            <TicketsAndTrends
              alerts={overview.reconciliation_alerts}
              stops={overview.stops}
              passengerRequests={overview.passenger_requests || []}
              kpis={overview.kpis}
              onResolveAlert={handleResolveAlert}
              onClearAllAlerts={handleClearAllAlerts}
              loading={loading}
            />
          )}
        </main>
      </div>

      {toast && <div className="floating-toast">{toast}</div>}
    </div>
  );
}
