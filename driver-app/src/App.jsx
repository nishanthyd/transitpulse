import React, { useCallback, useEffect, useRef, useState } from "react";
import { ArrowRight, BellRing, Bus, Check, Flag, Users } from "lucide-react";

const API_BASE = (
  import.meta.env.VITE_API_URL || "https://transitpulse-6ccx.onrender.com"
).replace(/\/+$/, "");
const WS_BASE = API_BASE.replace(/^http/, "ws");
const WS_URL = `${WS_BASE}/ws/live`;

const MAP_W = 880;
const MAP_H = 500;

function resolveStopObj(idOrName, stopById, stopByName) {
  if (!idOrName) return null;
  return stopById[idOrName] || stopByName[String(idOrName).trim().toLowerCase()] || null;
}

function buildPoints(ids, stopById, stopByName) {
  return ids
    .map((id) => resolveStopObj(id, stopById, stopByName))
    .filter(Boolean)
    .map((s) => `${s.graph_x},${s.graph_y}`)
    .join(" ");
}

export default function App() {
  const [buses, setBuses] = useState([]);
  const [stops, setStops] = useState([]);
  const [selectedRegNo, setSelectedRegNo] = useState(null);
  const [autoSwitch, setAutoSwitch] = useState(true);
  const [wsLive, setWsLive] = useState(false);
  const [dismissedSig, setDismissedSig] = useState(null);
  const [dismissedCompletedAt, setDismissedCompletedAt] = useState(null);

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
    const rawStops = data.stops || data.admin_overview?.stops || [];
    const rawRecs = data.recommendations || data.admin_overview?.recommendations || [];

    const nextBuses = [...rawBuses];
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
  const stopById = Object.fromEntries(stops.map((s) => [s.stop_id, s]));
  const stopByName = Object.fromEntries(
    stops.map((s) => [String(s.name || "").trim().toLowerCase(), s])
  );

  if (!activeBus) {
    return (
      <div className="driver-shell">
        <div className="driver-topbar">Connecting...</div>
      </div>
    );
  }

  const dispatch = activeBus.dispatch_assignment || null;
  const newlyAddedSet = new Set(dispatch?.newly_added_stops || []);
  const busStops =
    Array.isArray(activeBus.stops) && activeBus.stops.length > 0
      ? activeBus.stops
      : activeBus.expected_route_stops || [];
  const nextStopId = activeBus.next_stop_id || busStops[0];
  const nextStopObj = resolveStopObj(nextStopId, stopById, stopByName);
  const nextStopCanonicalId = nextStopObj?.stop_id || nextStopId;
  const nextStopLabel = activeBus.next_stop_name || nextStopObj?.name || nextStopId || "";
  const nextIdxInBusStops = busStops.findIndex((sid) => {
    const resolved = resolveStopObj(sid, stopById, stopByName);
    return sid === nextStopId || resolved?.stop_id === nextStopCanonicalId;
  });
  const isRerouted =
    activeBus.route_id === "DYNAMIC" ||
    Boolean(dispatch) ||
    activeBus.status === "REROUTED" ||
    activeBus.status === "SHORT_TURN";
  const visitedIds = isRerouted
    ? (nextIdxInBusStops > 0 ? busStops.slice(0, nextIdxInBusStops) : [])
    : (activeBus.past_route_stops || []);
  const upcomingIds =
    nextIdxInBusStops >= 0
      ? busStops.slice(nextIdxInBusStops + 1)
      : busStops.filter((sid) => {
          const resolved = resolveStopObj(sid, stopById, stopByName);
          return sid !== nextStopId && resolved?.stop_id !== nextStopCanonicalId;
        });

  const activeSig = `${activeBus.reg_no}|${activeBus.route_id}|${dispatch?.approved_at || ""}|${JSON.stringify(busStops)}`;
  const showDispatchBanner = isRerouted && dismissedSig !== activeSig;
  const completedTrip = activeBus.completed_trip || null;
  const showCompletedCard =
    !isRerouted &&
    Boolean(completedTrip?.completed_at) &&
    dismissedCompletedAt !== completedTrip.completed_at;

  const displayRouteName =
    activeBus.route_name ||
    dispatch?.new_route_name ||
    `Route ${activeBus.route_code || activeBus.route_id || "BMTC"}`;

  const firstStopName =
    dispatch?.pickup_stop_name ||
    resolveStopObj(busStops[0], stopById, stopByName)?.name ||
    resolveStopObj(activeBus.current_stop_id, stopById, stopByName)?.name ||
    "Pickup";
  const lastStopName =
    dispatch?.dropoff_stop_name ||
    resolveStopObj(busStops[busStops.length - 1], stopById, stopByName)?.name ||
    firstStopName;
  const paxBreakdown = dispatch?.passenger_breakdown || {
    total: 0,
    senior: 0,
    student: 0,
    general: 0,
  };

  const approachIds =
    activeBus.current_stop_id && nextStopCanonicalId && activeBus.current_stop_id !== nextStopCanonicalId
      ? [activeBus.current_stop_id, nextStopCanonicalId]
      : [];
  const visitedPts =
    visitedIds.length > 1
      ? buildPoints(visitedIds, stopById, stopByName)
      : approachIds.length === 2
      ? buildPoints(approachIds, stopById, stopByName)
      : "";
  const activePathIds = busStops.length > 0 ? busStops : [activeBus.current_stop_id, nextStopCanonicalId].filter(Boolean);
  const activePts = activePathIds.length > 1 ? buildPoints(activePathIds, stopById, stopByName) : "";
  const activeCanonicalSet = new Set(
    activePathIds.map((sid) => resolveStopObj(sid, stopById, stopByName)?.stop_id || sid)
  );
  const visitedCanonicalSet = new Set(
    visitedIds.map((sid) => resolveStopObj(sid, stopById, stopByName)?.stop_id || sid)
  );

  const s1 = resolveStopObj(activeBus.current_stop_id, stopById, stopByName);
  const s2 = resolveStopObj(nextStopId, stopById, stopByName) || s1;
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
            {activeBus.route_code || activeBus.route_id || "BMTC"}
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
            <span>APPROVED ROUTE DISPATCH</span>
          </div>
          <div className="update-banner-meta">
            <div>
              <strong>Control Approved:</strong> {displayRouteName}
            </div>
            <div>
              <strong>Pickup → Dropoff:</strong> {firstStopName} → {lastStopName}
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
              <Users size={14} />
              <span>
                {paxBreakdown.total} waiting ({paxBreakdown.senior} Senior, {paxBreakdown.student} Student, {paxBreakdown.general} General)
              </span>
            </div>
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

      {showCompletedCard && (
        <div className="completed-banner" role="status">
          <div style={{ display: "flex", alignItems: "center", gap: 10, fontWeight: 700, fontSize: "0.95rem" }}>
            <Flag size={18} style={{ flexShrink: 0 }} />
            <span>Trip Completed — Arrived at {completedTrip.final_stop_name}</span>
          </div>
          <div style={{ fontSize: "0.82rem", opacity: 0.9 }}>
            Special dispatch finished. Resumed regular route {activeBus.route_code}.
          </div>
          <button
            type="button"
            className="completed-ok-btn"
            onClick={() => setDismissedCompletedAt(completedTrip.completed_at)}
          >
            OK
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
            const onRoute = activeCanonicalSet.has(stop.stop_id) || visitedCanonicalSet.has(stop.stop_id);
            const isNext = stop.stop_id === nextStopCanonicalId;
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
        {visitedIds.map((sid) => {
          const stObj = resolveStopObj(sid, stopById, stopByName);
          return (
            <div key={`visited-${sid}`} className="stop-item visited">
              <span className="step-circle">
                <Check size={15} />
              </span>
              <span className="stop-title">{stObj?.name || sid || "Stop"}</span>
            </div>
          );
        })}

        {nextStopId && (
          <div className="stop-item next">
            <span className="step-circle">
              <ArrowRight size={19} />
            </span>
            <div style={{ flex: 1 }}>
              <div className="next-heading">
                NEXT STOP → {nextStopLabel}
              </div>
              <div className="next-stop-name">
                {nextStopLabel}
              </div>
            </div>
            {(newlyAddedSet.has(nextStopId) || newlyAddedSet.has(nextStopCanonicalId)) && (
              <span className="new-stop-badge">NEW STOP</span>
            )}
          </div>
        )}

        {upcomingIds.map((sid, idx) => {
          const isLast = idx === upcomingIds.length - 1;
          const stObj = resolveStopObj(sid, stopById, stopByName);
          const canon = stObj?.stop_id || sid;
          const isNewStop = newlyAddedSet.has(sid) || newlyAddedSet.has(canon);
          return (
            <div key={`up-${sid}-${idx}`} className="stop-item upcoming">
              <span className="step-circle">
                {isLast ? <Flag size={14} /> : idx + 2}
              </span>
              <span className="stop-title" style={{ flex: 1 }}>
                {stObj?.name || sid || "Stop"}
              </span>
              {isNewStop && <span className="new-stop-badge light">REROUTED</span>}
            </div>
          );
        })}
      </section>
    </div>
  );
}
