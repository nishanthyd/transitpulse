import React, { useEffect, useRef, useState } from "react";
import {
  Activity,
  Bus,
  Clock,
  Map as MapIcon,
  Pause,
  Play,
  Radio,
  RotateCcw,
  ShieldCheck,
  StepForward,
  Users,
} from "lucide-react";
import SettingsSidebar from "./components/SettingsSidebar.jsx";
import ChaosControls from "./components/ChaosControls.jsx";
import LiveMapCanvas from "./components/LiveMapCanvas.jsx";
import DigitalTwinRace from "./components/DigitalTwinRace.jsx";
import ActionCards from "./components/ActionCards.jsx";
import TelemetryStream from "./components/TelemetryStream.jsx";

async function postJson(url, body = undefined) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body !== undefined ? JSON.stringify(body) : undefined,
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

export default function App() {
  const [state, setState] = useState(null);
  const [configDraft, setConfigDraft] = useState(null);
  const [activeTab, setActiveTab] = useState("map");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [loading, setLoading] = useState(false);
  const [wsConnected, setWsConnected] = useState(false);
  const [banner, setBanner] = useState(null);
  const wsRef = useRef(null);

  useEffect(() => {
    fetch("/api/state")
      .then((r) => r.json())
      .then((data) => {
        setState(data);
        setConfigDraft(data.config);
      })
      .catch((err) => setBanner({ type: "error", text: err.message }));

    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const wsUrl = `${proto}//${window.location.host}/ws/sim`;
    let reconnectTimer = null;

    function connect() {
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;
      ws.onopen = () => setWsConnected(true);
      ws.onmessage = (evt) => {
        try {
          const next = JSON.parse(evt.data);
          setState(next);
          setConfigDraft(next.config);
        } catch {
          // ignore malformed frame
        }
      };
      ws.onclose = () => {
        setWsConnected(false);
        reconnectTimer = setTimeout(connect, 1500);
      };
    }

    connect();
    return () => {
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (wsRef.current) wsRef.current.close();
    };
  }, []);

  const sendControl = async (payload) => {
    setLoading(true);
    try {
      const next = await postJson("/api/control", payload);
      setState(next);
      setConfigDraft(next.config);
    } catch (err) {
      setBanner({ type: "error", text: err.message });
    } finally {
      setLoading(false);
    }
  };

  const applyConfig = async (nextCfg) => {
    try {
      const next = await postJson("/api/config", nextCfg);
      setState(next);
    } catch (err) {
      setBanner({ type: "error", text: err.message });
    }
  };

  const handleChaos = async (scenario) => {
    setLoading(true);
    try {
      const next = await postJson(`/api/chaos/${scenario}`);
      setState(next);
      const latest = next.alerts?.[next.alerts.length - 1];
      if (latest) setBanner({ type: "info", text: latest });
      if (scenario === "force_bad_transfer") setActiveTab("actions");
      if (scenario === "dead_zone") setActiveTab("map");
    } catch (err) {
      setBanner({ type: "error", text: err.message });
    } finally {
      setLoading(false);
    }
  };

  const handleDecision = async (recId, decision, reason) => {
    setLoading(true);
    try {
      const res = await postJson(`/api/recommendations/${recId}/decision`, {
        decision,
        reason,
      });
      setState(res.state);
      setBanner({ type: "info", text: res.message });
    } catch (err) {
      setBanner({ type: "error", text: err.message });
    } finally {
      setLoading(false);
    }
  };

  if (!state || !configDraft) {
    return (
      <div style={{ padding: 40, color: "#94a3b8" }}>
        Connecting to TransitPulse 5Hz simulation stream...
      </div>
    );
  }

  const { baseline_world: baseW, transitpulse_world: tpW } = state;
  const debtDeltaPct =
    baseW.total_service_debt > 0
      ? (
          ((baseW.total_service_debt - tpW.total_service_debt) /
            baseW.total_service_debt) *
          100
        ).toFixed(1)
      : "0.0";

  return (
    <div className="app-shell">
      <SettingsSidebar
        config={configDraft}
        onChangeConfig={setConfigDraft}
        onApplyConfig={applyConfig}
        onReset={() => sendControl({ action: "reset", config: configDraft })}
        collapsed={sidebarCollapsed}
        onToggleCollapse={() => setSidebarCollapsed((c) => !c)}
        loading={loading}
      />

      <main className="main-content">
        <header className="sim-topbar">
          <div className="brand-title">
            <Bus size={25} color="#38bdf8" />
            <div>
              <h1>TransitPulse — Live Bengaluru Bus & Telemetry Simulation</h1>
              <div className="brand-sub">
                Dual-World BMTC Digital Twin · {wsConnected ? "WebSocket 5Hz Live" : "Reconnecting..."} · Urgency {state.urgency_multiplier.toFixed(1)}x
              </div>
            </div>
          </div>

          <div className="playback-controls">
            <span className="clock-pill">
              <Clock size={14} />
              {state.sim_time_label}
            </span>

            <button
              className={`btn ${state.is_playing ? "btn-amber" : "btn-emerald"}`}
              onClick={() => sendControl({ action: "toggle_play" })}
              disabled={loading}
            >
              {state.is_playing ? <Pause size={14} /> : <Play size={14} />}
              {state.is_playing ? "Pause" : "Play"}
            </button>

            <div className="speed-group">
              {[1, 5, 15].map((spd) => (
                <button
                  key={spd}
                  className={`speed-btn ${state.speed_multiplier === spd ? "active" : ""}`}
                  onClick={() => sendControl({ action: "set_speed", speed_multiplier: spd })}
                >
                  {spd}x
                </button>
              ))}
            </div>

            <button
              className="btn"
              onClick={() => sendControl({ action: "step", step_minutes: 1.0 })}
              disabled={loading}
            >
              <StepForward size={14} />
              Step +1 Min
            </button>

            <button
              className="btn"
              onClick={() => sendControl({ action: "reset", config: configDraft })}
              disabled={loading}
            >
              <RotateCcw size={14} />
              Reset
            </button>

            <div className="speed-group">
              <button
                className={`speed-btn ${state.operation_mode === "auto" ? "active" : ""}`}
                onClick={() => sendControl({ action: "set_mode", operation_mode: "auto" })}
              >
                Auto-Pilot
              </button>
              <button
                className={`speed-btn ${state.operation_mode === "manual" ? "active" : ""}`}
                onClick={() => sendControl({ action: "set_mode", operation_mode: "manual" })}
              >
                Human Approve
              </button>
            </div>
          </div>
        </header>

        {banner && (
          <div
            className="panel"
            style={{
              padding: "9px 14px",
              borderColor: banner.type === "error" ? "rgba(239, 68, 68, 0.55)" : "rgba(56, 189, 248, 0.45)",
              fontSize: "0.82rem",
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
            }}
          >
            <span>{banner.text}</span>
            <button className="icon-btn" onClick={() => setBanner(null)} style={{ padding: "2px 8px", fontSize: "0.74rem" }}>
              Dismiss
            </button>
          </div>
        )}

        <section className="kpi-strip">
          <div className="kpi-card">
            <div className="kpi-label">City Waiting Pain (Debt)</div>
            <div className="kpi-value">
              <span style={{ color: "#10b981" }}>{tpW.total_service_debt.toFixed(0)}</span>
              <span style={{ fontSize: "0.8rem", color: "#94a3b8" }}>vs {baseW.total_service_debt.toFixed(0)}</span>
            </div>
            <div className="kpi-sub">
              {Number(debtDeltaPct) >= 0 ? `${debtDeltaPct}% less pain than current system` : `${Math.abs(Number(debtDeltaPct))}% higher`}
            </div>
          </div>

          <div className="kpi-card">
            <div className="kpi-label">Avg Wait Time</div>
            <div className="kpi-value">
              <span>{tpW.avg_wait_min.toFixed(1)}m</span>
              <span style={{ fontSize: "0.8rem", color: "#94a3b8" }}>vs {baseW.avg_wait_min.toFixed(1)}m</span>
            </div>
            <div className="kpi-sub">Across {tpW.total_waiting} waiting riders</div>
          </div>

          <div className="kpi-card">
            <div className="kpi-label">Max Stranded Wait</div>
            <div className="kpi-value">
              <span>{tpW.max_passenger_wait_min.toFixed(1)}m</span>
              <span style={{ fontSize: "0.8rem", color: "#94a3b8" }}>vs {baseW.max_passenger_wait_min.toFixed(1)}m</span>
            </div>
            <div className="kpi-sub">Longest waiting rider</div>
          </div>

          <div className="kpi-card">
            <div className="kpi-label">Priority Rescue Rate</div>
            <div className="kpi-value">
              <span style={{ color: "#38bdf8" }}>{tpW.priority_rescue_rate_pct.toFixed(1)}%</span>
              <span style={{ fontSize: "0.8rem", color: "#94a3b8" }}>vs {baseW.priority_rescue_rate_pct.toFixed(1)}%</span>
            </div>
            <div className="kpi-sub">
              <Users size={11} style={{ verticalAlign: "middle" }} /> Seniors & students boarded
            </div>
          </div>

          <div className="kpi-card">
            <div className="kpi-label">Active BMTC Fleet</div>
            <div className="kpi-value">
              <span>{tpW.active_fleet_count} / {state.fleet_total}</span>
            </div>
            <div className="kpi-sub">Zero-new-bus conservation</div>
          </div>
        </section>

        <ChaosControls onChaos={handleChaos} loading={loading} />

        <nav className="tabs">
          <button className={`tab-btn ${activeTab === "map" ? "active" : ""}`} onClick={() => setActiveTab("map")}>
            <MapIcon size={15} />
            Live Bengaluru Map
          </button>
          <button className={`tab-btn ${activeTab === "race" ? "active" : ""}`} onClick={() => setActiveTab("race")}>
            <Activity size={15} />
            Baseline vs. TransitPulse Race
          </button>
          <button className={`tab-btn ${activeTab === "actions" ? "active" : ""}`} onClick={() => setActiveTab("actions")}>
            <ShieldCheck size={15} />
            Action Cards & Audit ({state.recommendations.length} valid / {state.rejected_recommendations.length} blocked)
          </button>
          <button className={`tab-btn ${activeTab === "telemetry" ? "active" : ""}`} onClick={() => setActiveTab("telemetry")}>
            <Radio size={15} />
            MQTT + HMAC Telemetry ({state.telemetry_feed.length})
          </button>
        </nav>

        {activeTab === "map" && (
          <LiveMapCanvas
            routes={tpW.routes}
            stops={state.stops}
            buses={state.buses}
            deadZoneActive={state.dead_zone_active}
          />
        )}

        {activeTab === "race" && (
          <DigitalTwinRace
            baselineWorld={baseW}
            transitpulseWorld={tpW}
            history={state.history}
          />
        )}

        {activeTab === "actions" && (
          <ActionCards
            recommendations={state.recommendations}
            rejectedRecommendations={state.rejected_recommendations}
            auditLog={state.audit_log}
            onDecision={handleDecision}
            loading={loading}
          />
        )}

        {activeTab === "telemetry" && (
          <TelemetryStream
            packets={state.telemetry_feed}
            buses={state.buses}
            onTriggerSpoof={() => handleChaos("spoof_packet")}
          />
        )}
      </main>
    </div>
  );
}
