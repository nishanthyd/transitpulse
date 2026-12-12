import React, { useCallback, useEffect, useRef, useState } from "react";
import { ArrowRight, BellRing, Bus, Check, Flag, Users } from "lucide-react";

const API_BASE = (
  import.meta.env.VITE_API_URL ||
  (typeof window !== "undefined" &&
  (window.location.hostname === "localhost" || window.location.hostname === "127.0.0.1")
    ? "http://localhost:8000"
    : "https://transitpulse-6ccx.onrender.com")
).replace(/\/+$/, "");
const WS_BASE = API_BASE.replace(/^http/, "ws");
const WS_URL = `${WS_BASE}/ws/live`;

const MAP_W = 880;
const MAP_H = 500;

function buildPoints(ids, stopMap) {
  return ids
    .map((id) => stopMap[id])
    .filter(Boolean)
    .map((s) => `${s.graph_x},${s.graph_y}`)
    .join(" ");
}

export default function App() {
  const [buses, setBuses] = useState([]);
  const [routes, setRoutes] = useState([]);
  const [stops, setStops] = useState([]);
  const [selectedRegNo, setSelectedRegNo] = useState(null);
  const [autoSwitch, setAutoSwitch] = useState(true);
  const [wsLive, setWsLive] = useState(false);
  const [dismissedSig, setDismissedSig] = useState(null);

  const lastHandledRecIdRef = useRef(null);
  const lastApprovedAtRef = useRef(null);
  const prevStatusByBusRef = useRef({});
  const initializedRef = useRef(false);
  const autoSwitchRef = useRef(true);

  useEffect(() => {
    autoSwitchRef.current = autoSwitch;
  }, [autoSwitch]);

  const applySnapshot = useCallback((data) => {
    if (!data) return;
    const rawBuses = data.buses || data.admin_overview?.buses || [];
    const rawRoutes = data.routes || data.admin_overview?.routes || [];
    const rawStops = data.stops || data.admin_overview?.stops || [];
    const rawRecs = data.recommendations || data.admin_overview?.recommendations || [];

    const nextBuses = [...rawBuses];
    const nextRoutes = [...rawRoutes];
    const nextStops = [...rawStops];
    const nextRecs = [...rawRecs];

    const latestAccepted = nextRecs.find((r) => r.admin_decision === "ACCEPTED");
    const dispatchedWithTime = nextBuses
      .filter((b) => b.dispatch_assignment?.approved_at)
      .sort((a, b) =>
        String(b.dispatch_assignment.approved_at).localeCompare(
          String(a.dispatch_assignment.approved_at)
        )
      );
    const latestDispatchedBus = dispatchedWithTime[0] || null;
    const latestApprovedAt = latestDispatchedBus?.dispatch_assignment?.approved_at || null;

    // On first snapshot, seed refs without overriding manual selection later
    if (!initializedRef.current) {
      initializedRef.current = true;
      if (latestAccepted?.rec_id) {
        lastHandledRecIdRef.current = latestAccepted.rec_id;
      }
      if (latestApprovedAt) {
        lastApprovedAtRef.current = latestApprovedAt;
      }
      const initStatuses = {};
      for (const b of nextBuses) {
        initStatuses[b.bus_id] = b.status;
      }
      prevStatusByBusRef.current = initStatuses;

      setBuses(nextBuses);
      setRoutes(nextRoutes);
      setStops(nextStops);
      setSelectedRegNo((curr) => {
        if (curr && nextBuses.some((b) => b.reg_no === curr)) return curr;
        if (latestDispatchedBus) return latestDispatchedBus.reg_no;
        if (latestAccepted) {
          const recBus = nextBuses.find((b) => b.bus_id === latestAccepted.bus_id);
          if (recBus) return recBus.reg_no;
        }
        const rerouted = nextBuses.find(
          (b) => b.status === "REROUTED" || b.status === "SHORT_TURN" || b.dispatch_assignment
        );
        if (rerouted) return rerouted.reg_no;
        return nextBuses[0]?.reg_no || null;
      });
      return;
    }

    // Auto-switch to the bus with the latest dispatch_assignment.approved_at (or brand-new ACCEPTED rec)
    let targetRegToSwitch = null;
    if (latestApprovedAt && latestApprovedAt !== lastApprovedAtRef.current) {
      lastApprovedAtRef.current = latestApprovedAt;
      if (latestAccepted?.rec_id) {
        lastHandledRecIdRef.current = latestAccepted.rec_id;
      }
      targetRegToSwitch = latestDispatchedBus.reg_no;
    } else if (latestAccepted?.rec_id && latestAccepted.rec_id !== lastHandledRecIdRef.current) {
      lastHandledRecIdRef.current = latestAccepted.rec_id;
      const recBus = nextBuses.find((b) => b.bus_id === latestAccepted.bus_id);
      if (recBus) {
        targetRegToSwitch = recBus.reg_no;
      }
    } else {
      for (const b of nextBuses) {
        const daRecId = b.dispatch_assignment?.rec_id;
        if (daRecId && daRecId !== lastHandledRecIdRef.current) {
          lastHandledRecIdRef.current = daRecId;
          targetRegToSwitch = b.reg_no;
          break;
        }
        const prevSt = prevStatusByBusRef.current[b.bus_id];
        if (
          prevSt &&
          prevSt !== "REROUTED" &&
          prevSt !== "SHORT_TURN" &&
          (b.status === "REROUTED" || b.status === "SHORT_TURN")
        ) {
          targetRegToSwitch = b.reg_no;
          break;
        }
      }
    }

    const nextStatuses = {};
    for (const b of nextBuses) {
      nextStatuses[b.bus_id] = b.status;
    }
    prevStatusByBusRef.current = nextStatuses;

    setBuses(nextBuses);
    setRoutes(nextRoutes);
    setStops(nextStops);

    if (autoSwitchRef.current && targetRegToSwitch) {
      setDismissedSig(null);
      setSelectedRegNo(targetRegToSwitch);
    }
  }, []);

  const fetchLiveState = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/api/live-state`);
      if (!res.ok) return;
      const data = await res.json();
      applySnapshot(data);
    } catch {
      // ignore transient network errors
    }
  }, [applySnapshot]);

  useEffect(() => {
    fetchLiveState();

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
          applySnapshot(payload);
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

    return () => {
      disposed = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (pollTimer) clearInterval(pollTimer);
      if (ws) ws.close();
    };
  }, [applySnapshot, fetchLiveState]);

  const activeBus = buses.find((b) => b.reg_no === selectedRegNo) || buses[0];
  const stopMap = Object.fromEntries(stops.map((s) => [s.stop_id, s]));
  const routeMap = Object.fromEntries(routes.map((r) => [r.route_id, r]));

  if (!activeBus) {
    return (
      <div className="driver-shell">
        <div className="driver-topbar">Connecting...</div>
      </div>
    );
  }

  const activeRoute = activeBus.route_id === "DYNAMIC" ? null : routeMap[activeBus.assigned_route_id];
  const dispatch = activeBus.dispatch_assignment || null;
  const newlyAddedSet = new Set(dispatch?.newly_added_stops || []);
  const busStops =
    Array.isArray(activeBus.stops) && activeBus.stops.length > 0
      ? activeBus.stops
      : activeBus.expected_route_stops || [];
  const nextStopId = activeBus.next_stop_id || busStops[0];
  const nextIdxInBusStops = busStops.indexOf(nextStopId);
  const visitedIds =
    activeBus.route_id === "DYNAMIC" || dispatch
      ? (nextIdxInBusStops > 0 ? busStops.slice(0, nextIdxInBusStops) : [])
      : (activeBus.past_route_stops || []);
  const upcomingIds =
    nextIdxInBusStops >= 0
      ? busStops.slice(nextIdxInBusStops + 1)
      : busStops.filter((sid) => sid !== nextStopId);

  const activeSig = `${activeBus.reg_no}|${activeBus.route_id}|${dispatch?.approved_at || ""}|${JSON.stringify(busStops)}`;
  const isRerouted =
    activeBus.route_id === "DYNAMIC" ||
    Boolean(dispatch) ||
    activeBus.status === "REROUTED" ||
    activeBus.status === "SHORT_TURN";
  const showDispatchBanner = isRerouted && dismissedSig !== activeSig;

  const displayRouteName =
    activeBus.route_name ||
    dispatch?.new_route_name ||
    `Route ${activeBus.route_code || activeRoute?.route_code || "BMTC"}`;

  const firstStopName =
    dispatch?.pickup_stop_name ||
    stopMap[busStops[0]]?.name ||
    stopMap[activeBus.current_stop_id]?.name ||
    "Pickup";
  const lastStopName =
    dispatch?.dropoff_stop_name ||
    stopMap[busStops[busStops.length - 1]]?.name ||
    firstStopName;
  const paxBreakdown = dispatch?.passenger_breakdown || {
    total: 0,
    senior: 0,
    student: 0,
    general: 0,
  };

  const approachIds =
    activeBus.current_stop_id && nextStopId && activeBus.current_stop_id !== nextStopId
      ? [activeBus.current_stop_id, nextStopId]
      : [];
  const visitedPts =
    visitedIds.length > 1
      ? buildPoints(visitedIds, stopMap)
      : approachIds.length === 2
      ? buildPoints(approachIds, stopMap)
      : "";
  const activePathIds = busStops.length > 0 ? busStops : [activeBus.current_stop_id, nextStopId].filter(Boolean);
  const activePts = activePathIds.length > 1 ? buildPoints(activePathIds, stopMap) : "";

  const s1 = stopMap[activeBus.current_stop_id];
  const s2 = stopMap[activeBus.next_stop_id] || s1;
  const prog = Math.max(0, Math.min(1, activeBus.segment_progress || 0));
  const busX = s1 && s2 ? s1.graph_x + (s2.graph_x - s1.graph_x) * prog : 440;
  const busY = s1 && s2 ? s1.graph_y + (s2.graph_y - s1.graph_y) * prog : 250;

  return (
    <div className="driver-shell">
      <header className="driver-topbar">
        <div className="topbar-row">
          <select
            className="bus-picker"
            value={activeBus.reg_no}
            onChange={(e) => {
              setDismissedSig(null);
              setSelectedRegNo(e.target.value);
            }}
            aria-label="Select Bus"
          >
            {buses.map((b) => (
              <option key={b.reg_no} value={b.reg_no}>
                {b.reg_no}
              </option>
            ))}
          </select>

          <span className="route-badge" title={displayRouteName}>
            <Bus size={16} />
            {activeBus.route_code || activeRoute?.route_code || "BMTC"}
          </span>

          <span className="live-badge">
            <span className={`live-dot ${wsLive ? "" : "offline"}`} />
            {wsLive ? "Live" : "Sync"}
          </span>
        </div>

        <div className="route-subtitle-row">
          <span>{displayRouteName}</span>
          {isRerouted && <span className="rerouted-pill">REROUTED</span>}
        </div>

        <div className="autoswitch-row">
          <label>
            <input
              type="checkbox"
              checked={autoSwitch}
              onChange={(e) => setAutoSwitch(e.target.checked)}
            />
            Auto-Switch to Newly Dispatched Bus
          </label>
          <span>{isRerouted ? "Control Dispatch Active" : "On Schedule"}</span>
        </div>
      </header>

      {showDispatchBanner && (
        <div className="update-banner" role="alert">
          <div className="update-banner-title">
            <BellRing size={20} style={{ flexShrink: 0 }} />
            <span>Route Updated by Control</span>
          </div>
          <div className="update-banner-meta">
            <div>
              <strong>Route:</strong>{" "}
              {dispatch?.old_route_code ? `Route ${dispatch.old_route_code} → ` : ""}
              {displayRouteName}
            </div>
            <div>
              <strong>Dispatch:</strong> {firstStopName} → {lastStopName}
            </div>
            {paxBreakdown.total > 0 && (
              <div style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
                <Users size={14} />
                <span>
                  {paxBreakdown.total} waiting ({paxBreakdown.senior} Senior, {paxBreakdown.student} Student, {paxBreakdown.general} General)
                </span>
              </div>
            )}
          </div>
          <button
            type="button"
            className="got-it-btn"
            onClick={() => setDismissedSig(activeSig)}
          >
            Acknowledge / Start Route
          </button>
        </div>
      )}

      <div className="minimap-card">
        <svg viewBox={`0 0 ${MAP_W} ${MAP_H}`} className="minimap-svg">
          {[160, 320, 480, 640, 800].map((gx) => (
            <line key={`gx-${gx}`} x1={gx} y1={0} x2={gx} y2={MAP_H} stroke="#e2e8f0" strokeWidth={1} />
          ))}
          {[100, 200, 300, 400].map((gy) => (
            <line key={`gy-${gy}`} x1={0} y1={gy} x2={MAP_W} y2={gy} stroke="#e2e8f0" strokeWidth={1} />
          ))}

          {visitedPts && (
            <polyline
              points={visitedPts}
              fill="none"
              stroke="#2563eb"
              strokeWidth={5}
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          )}

          {activePts && (
            <polyline
              points={activePts}
              fill="none"
              stroke="#059669"
              strokeWidth={6}
              className="active-dash"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          )}

          {stops.map((stop) => {
            const onRoute = activePathIds.includes(stop.stop_id) || visitedIds.includes(stop.stop_id);
            const isNext = stop.stop_id === nextStopId;
            const isNewStop = newlyAddedSet.has(stop.stop_id);
            return (
              <g key={stop.stop_id}>
                {isNewStop && (
                  <circle
                    cx={stop.graph_x}
                    cy={stop.graph_y}
                    r={(isNext ? 11 : 8) + 6}
                    fill="none"
                    stroke="#f59e0b"
                    strokeWidth={2.5}
                    strokeDasharray="4 2"
                  />
                )}
                <circle
                  cx={stop.graph_x}
                  cy={stop.graph_y}
                  r={isNext ? 11 : onRoute ? 8 : 5}
                  fill={isNext ? "#059669" : isNewStop ? "#f59e0b" : onRoute ? "#2563eb" : "#cbd5e1"}
                  stroke="#ffffff"
                  strokeWidth={2}
                />
                <text
                  x={stop.graph_x}
                  y={stop.graph_y - (isNext ? 16 : 12)}
                  textAnchor="middle"
                  fill={onRoute ? "#0f172a" : "#94a3b8"}
                  fontSize={onRoute ? 12 : 10}
                  fontWeight={onRoute ? 700 : 500}
                >
                  {stop.name}
                  {isNewStop ? " (NEW)" : ""}
                </text>
              </g>
            );
          })}

          <g className="bus-marker" transform={`translate(${busX}, ${busY})`}>
            <rect x={-26} y={-13} width={52} height={24} rx={8} fill="#0f172a" stroke="#10b981" strokeWidth={2.5} />
            <text x={0} y={3} textAnchor="middle" fill="#ffffff" fontSize={10} fontWeight={800}>
              {activeBus.reg_no.slice(-3)}
            </text>
          </g>
        </svg>
      </div>

      <section className="stop-list">
        {visitedIds.map((sid) => (
          <div key={`visited-${sid}`} className="stop-item visited">
            <span className="step-circle">
              <Check size={15} />
            </span>
            <span className="stop-title">{stopMap[sid]?.name || "Stop"}</span>
          </div>
        ))}

        {nextStopId && (
          <div className="stop-item next">
            <span className="step-circle">
              <ArrowRight size={19} />
            </span>
            <div style={{ flex: 1 }}>
              <div className="next-heading">
                NEXT STOP → {stopMap[nextStopId]?.name || ""}
              </div>
              <div className="next-stop-name">
                {stopMap[nextStopId]?.name || ""}
              </div>
            </div>
            {newlyAddedSet.has(nextStopId) && (
              <span className="new-stop-badge">NEW STOP</span>
            )}
          </div>
        )}

        {upcomingIds.map((sid, idx) => {
          const isLast = idx === upcomingIds.length - 1;
          const isNewStop = newlyAddedSet.has(sid);
          return (
            <div key={`up-${sid}-${idx}`} className="stop-item upcoming">
              <span className="step-circle">
                {isLast ? <Flag size={14} /> : idx + 2}
              </span>
              <span className="stop-title" style={{ flex: 1 }}>
                {stopMap[sid]?.name || "Stop"}
              </span>
              {isNewStop && <span className="new-stop-badge light">REROUTED</span>}
            </div>
          );
        })}
      </section>
    </div>
  );
}
