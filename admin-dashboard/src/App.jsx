import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  BarChart2,
  ChevronDown,
  Flame,
  Map,
  Menu,
  Moon,
  RotateCcw,
  Sliders,
  Sun,
  TicketX,
  WifiOff,
} from "lucide-react";
import { adminApi, WS_URL } from "./api.js";
import CrowdPressureGraph from "./components/CrowdPressureGraph.jsx";
import ParallelRealitySim from "./components/ParallelRealitySim.jsx";
import TicketsAndTrends from "./components/TicketsAndTrends.jsx";

const TABS = [
  { id: "map", label: "Live Map & Bus Moves", icon: Map },
  { id: "whatif", label: 'Test "What-If" Options', icon: Sliders },
  { id: "trends", label: "Tickets & Crowd Trends", icon: BarChart2 },
];

export default function App() {
  const [overview, setOverview] = useState(null);
  const [activeTab, setActiveTab] = useState("map");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [wsLive, setWsLive] = useState(false);
  const [loading, setLoading] = useState(false);
  const [submittingId, setSubmittingId] = useState(null);
  const [selectedStopId, setSelectedStopId] = useState("");
  const [surgeDestStopId, setSurgeDestStopId] = useState("");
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
  const menuRef = useRef(null);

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
    setOverview({
      ...ov,
      stops: Array.isArray(ov.stops) ? [...ov.stops] : [],
      routes: Array.isArray(ov.routes) ? [...ov.routes] : [],
      buses: Array.isArray(ov.buses) ? [...ov.buses] : [],
      recommendations: Array.isArray(ov.recommendations) ? [...ov.recommendations] : [],
      reconciliation_alerts: Array.isArray(ov.reconciliation_alerts)
        ? [...ov.reconciliation_alerts]
        : [],
      whatif_simulations: Array.isArray(ov.whatif_simulations) ? [...ov.whatif_simulations] : [],
    });
  }, []);

  const fetchLiveState = useCallback(async () => {
    try {
      const payload = await adminApi.getLiveState();
      if (payload?.admin_overview) {
        applyFreshOverview(payload.admin_overview);
      }
    } catch {
      // ignore transient network error
    }
  }, [applyFreshOverview]);

  useEffect(() => {
    adminApi
      .getOverview()
      .then(applyFreshOverview)
      .catch((err) => showToast(err.message));

    let disposed = false;
    let ws = null;
    let reconnectTimer = null;
    let pollTimer = null;

    const scheduleReconnect = () => {
      if (disposed || reconnectTimer) return;
      reconnectTimer = setTimeout(() => {
        reconnectTimer = null;
        if (!disposed) connect();
      }, 2000);
    };

    const connect = () => {
      try {
        ws = new WebSocket(WS_URL);
      } catch {
        setWsLive(false);
        scheduleReconnect();
        return;
      }
      ws.onopen = () => setWsLive(true);
      ws.onmessage = (evt) => {
        try {
          const payload = JSON.parse(evt.data);
          if (payload.admin_overview) {
            applyFreshOverview(payload.admin_overview);
          }
        } catch {
          // ignore
        }
      };
      ws.onerror = () => {
        setWsLive(false);
        if (ws && ws.readyState !== WebSocket.CLOSED) {
          ws.close();
        }
        scheduleReconnect();
      };
      ws.onclose = () => {
        setWsLive(false);
        scheduleReconnect();
      };
    };
    connect();

    // Continuous 1.5s background poll in addition to /ws/live
    pollTimer = setInterval(fetchLiveState, 1500);

    const handleDocClick = (e) => {
      if (menuRef.current && !menuRef.current.contains(e.target)) {
        setMenuOpen(false);
      }
    };
    document.addEventListener("mousedown", handleDocClick);

    return () => {
      disposed = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (pollTimer) clearInterval(pollTimer);
      if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
      if (ws) ws.close();
      document.removeEventListener("mousedown", handleDocClick);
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

  const handleRunWhatIf = async (stopId) => {
    setLoading(true);
    try {
      const res = await adminApi.simulateWhatIf(stopId);
      applyFreshOverview(res.overview);
      await fetchLiveState();
      const stopName = overview?.stops?.find((s) => s.stop_id === stopId)?.name || "stop";
      showToast(`Compared 4 options for ${stopName}.`);
    } catch (err) {
      showToast(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleApplyWhatIf = async (simId) => {
    setLoading(true);
    try {
      const res = await adminApi.applyWhatIf(simId);
      applyFreshOverview(res.overview);
      await fetchLiveState();
      showToast("Best plan applied to live fleet.");
    } catch (err) {
      showToast(err.message);
    } finally {
      setLoading(false);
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

  const handleDemo = async (trigger) => {
    setMenuOpen(false);
    setLoading(true);
    try {
      const res = await adminApi.triggerDemo(trigger);
      applyFreshOverview(res.overview);
      await fetchLiveState();
      showToast(res.message);
      if (trigger === "ticket_mismatch" || trigger === "over_travel") {
        setActiveTab("trends");
      } else if (trigger === "crowd_surge" || trigger === "network_drop") {
        setActiveTab("map");
      }
    } catch (err) {
      showToast(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleSelectStop = (stopId) => {
    setSelectedStopId(stopId);
    const allStops = overview?.stops || [];
    if (!surgeDestStopId || surgeDestStopId === stopId) {
      const alt = allStops.find((s) => s.stop_id !== stopId);
      if (alt) setSurgeDestStopId(alt.stop_id);
    }
  };

  const handleCrowdSurge = async (stopId, destStopId) => {
    if (!stopId) return;
    setMenuOpen(false);
    setLoading(true);
    try {
      const res = await adminApi.simulateCrowdSurge(stopId, destStopId || null);
      applyFreshOverview(res.overview);
      await fetchLiveState();
      showToast(res.message);
      setActiveTab("map");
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
  const stopList = overview.stops || [];
  const effectiveOriginId =
    stopList.find((s) => s.stop_id === selectedStopId)?.stop_id || stopList[0]?.stop_id || "";
  const destCandidates = stopList.filter((s) => s.stop_id !== effectiveOriginId);
  const effectiveDestId =
    destCandidates.find((s) => s.stop_id === surgeDestStopId)?.stop_id ||
    destCandidates[0]?.stop_id ||
    "";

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
          <span className="live-badge">
            <span className={`live-dot ${wsLive ? "" : "offline"}`} />
            {wsLive ? "Live" : "Syncing"}
          </span>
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

        <div className="topbar-right" ref={menuRef}>
          <button
            type="button"
            className="dropdown-btn"
            onClick={() => setMenuOpen((o) => !o)}
            disabled={loading}
          >
            Test Scenarios
            <ChevronDown size={15} />
          </button>

          {menuOpen && (
            <div className="dropdown-menu">
              <div className="dropdown-surge-box" onClick={(e) => e.stopPropagation()}>
                <span className="dropdown-surge-label">Crowd Surge Stop</span>
                <select
                  className="dropdown-select"
                  value={effectiveOriginId}
                  onChange={(e) => handleSelectStop(e.target.value)}
                  aria-label="Select crowd surge stop"
                >
                  {stopList.map((s) => (
                    <option key={s.stop_id} value={s.stop_id}>
                      From: {s.name}
                    </option>
                  ))}
                </select>
                <select
                  className="dropdown-select"
                  value={effectiveDestId}
                  onChange={(e) => setSurgeDestStopId(e.target.value)}
                  aria-label="Select crowd surge destination"
                >
                  {destCandidates.map((s) => (
                    <option key={s.stop_id} value={s.stop_id}>
                      To: {s.name}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  className="dropdown-item"
                  style={{ fontWeight: 600 }}
                  onClick={() => handleCrowdSurge(effectiveOriginId, effectiveDestId)}
                >
                  <Flame size={15} color="#d97706" />
                  Simulate Crowd Surge
                </button>
              </div>
              <div className="dropdown-divider" />
              <button type="button" className="dropdown-item" onClick={() => handleDemo("network_drop")}>
                <WifiOff size={15} color="#e11d48" />
                Drop Signal
              </button>
              <button type="button" className="dropdown-item" onClick={() => handleDemo("ticket_mismatch")}>
                <TicketX size={15} color="#2563eb" />
                Ticket Mismatch
              </button>
              <button type="button" className="dropdown-item" onClick={() => handleDemo("over_travel")}>
                <AlertTriangle size={15} color="#d97706" />
                Over-Travel
              </button>
              <div className="dropdown-divider" />
              <button type="button" className="dropdown-item" onClick={() => handleDemo("reset")}>
                <RotateCcw size={15} color="#64748b" />
                Reset Demo
              </button>
            </div>
          )}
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
              selectedStopId={effectiveOriginId}
              onSelectStop={handleSelectStop}
            />
          )}

          {activeTab === "whatif" && (
            <ParallelRealitySim
              stops={overview.stops}
              simulations={overview.whatif_simulations}
              onRunWhatIf={handleRunWhatIf}
              onApplyWhatIf={handleApplyWhatIf}
              loading={loading}
            />
          )}

          {activeTab === "trends" && (
            <TicketsAndTrends
              alerts={overview.reconciliation_alerts}
              analytics={overview.analytics}
              onResolveAlert={handleResolveAlert}
              loading={loading}
              theme={theme}
            />
          )}
        </main>
      </div>

      {toast && <div className="floating-toast">{toast}</div>}
    </div>
  );
}
