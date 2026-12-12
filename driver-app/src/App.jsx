import React, { useCallback, useEffect, useRef, useState } from "react";
import { ArrowRight, BellRing, Bus, Check, Flag, Users } from "lucide-react";
import { API_BASE, WS_URL } from "./api.js";
import { FALLBACK_BUSES, FALLBACK_STOPS } from "./fallbackState.js";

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
  const [reconnecting, setReconnecting] = useState(false);
  const [dismissedSig, setDismissedSig] = useState(null);
  const [dismissedCompletedAt, setDismissedCompletedAt] = useState(null);

  const lastHandledDispatchIdRef = useRef(null);
  const lastDispatchSeqRef = useRef(0);
  const lastApprovedAtRef = useRef("");
  const latestDispatchInfoRef = useRef({ id: null, seq: 0, at: "" });
  const initializedRef = useRef(false);
  const autoSwitchRef = useRef(true);

  useEffect(() => {
    autoSwitchRef.current = autoSwitch;
  }, [autoSwitch]);

  const applySnapshot = useCallback((data, isFallback = false) => {
    if (!data) return;
    if (!isFallback) {
      setReconnecting(false);
    }
    const rawBuses = data.buses || data.admin_overview?.buses || [];
    const rawStops = data.stops || data.admin_overview?.stops || [];

    const nextBuses = [...rawBuses];
    const nextStops = [...rawStops];

    // Identify the single newest active dispatch unambiguously by (dispatch_seq DESC, approved_at DESC)
    const activeDispatched = nextBuses
      .filter((b) => b.dispatch_assignment && (b.route_id === "DYNAMIC" || b.status === "REROUTED" || b.status === "SHORT_TURN"))
      .sort((a, b) => {
        const seqDiff =
          Number(b.dispatch_assignment?.dispatch_seq || 0) -
          Number(a.dispatch_assignment?.dispatch_seq || 0);
        if (seqDiff !== 0) return seqDiff;
        return String(b.dispatch_assignment?.approved_at || "").localeCompare(
          String(a.dispatch_assignment?.approved_at || "")
        );
      });

    const newestBus = activeDispatched[0] || null;
    const newestDa = newestBus?.dispatch_assignment || null;
    const newestId = newestDa ? (newestDa.rec_id || newestDa.dispatch_id || newestDa.approved_at) : null;
    const newestSeq = Number(newestDa?.dispatch_seq || 0);
    const newestAt = String(newestDa?.approved_at || "");

    latestDispatchInfoRef.current = { id: newestId, seq: newestSeq, at: newestAt };

    // On first snapshot, seed dispatch lock refs without overriding manual selection later
    if (!initializedRef.current) {
      initializedRef.current = true;
      lastHandledDispatchIdRef.current = newestId;
      lastDispatchSeqRef.current = newestSeq;
      lastApprovedAtRef.current = newestAt;

      setBuses(nextBuses);
      setStops(nextStops);
      setSelectedRegNo((curr) => {
        if (curr && nextBuses.some((b) => b.reg_no === curr)) return curr;
        if (newestBus) return newestBus.reg_no;
        return nextBuses[0]?.reg_no || null;
      });
      return;
    }

    // Single-fire auto-switch: ONLY fire when a strictly newer dispatch appears
    let targetRegToSwitch = null;
    if (autoSwitchRef.current && newestBus) {
      const isNewerBySeq = newestSeq > 0 && newestSeq > lastDispatchSeqRef.current;
      const isNewerByTime =
        newestSeq === 0 &&
        Boolean(newestId) &&
        newestId !== lastHandledDispatchIdRef.current &&
        newestAt > (lastApprovedAtRef.current || "");

      if (isNewerBySeq || isNewerByTime) {
        lastHandledDispatchIdRef.current = newestId;
        lastDispatchSeqRef.current = newestSeq;
        lastApprovedAtRef.current = newestAt;
        targetRegToSwitch = newestBus.reg_no;
      }
    }

    setBuses(nextBuses);
    setStops(nextStops);

    if (targetRegToSwitch) {
      setDismissedSig(null);
      setSelectedRegNo(targetRegToSwitch);
    }
  }, []);

  const fetchLiveState = useCallback(async () => {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 3000);
    try {
      const res = await fetch(`${API_BASE}/api/live-state`, { signal: controller.signal });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      applySnapshot(data, false);
    } catch {
      setReconnecting(true);
      if (!initializedRef.current) {
        applySnapshot({ buses: FALLBACK_BUSES, stops: FALLBACK_STOPS }, true);
      }
    } finally {
      clearTimeout(timer);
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
          applySnapshot(payload);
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
        <div className="driver-topbar">
          <div className="driver-topbar-row">
            <span className="live-dot offline" title="Syncing" aria-label="Syncing" />
          </div>
        </div>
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
              // Lock onto current latest dispatch so polling doesn't override manual selection
              lastHandledDispatchIdRef.current = latestDispatchInfoRef.current.id;
              lastDispatchSeqRef.current = latestDispatchInfoRef.current.seq;
              lastApprovedAtRef.current = latestDispatchInfoRef.current.at;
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

          <span
            className={`live-dot ${wsLive ? "" : "offline"}`}
            title={wsLive ? "Live" : "Syncing"}
            aria-label={wsLive ? "Live" : "Syncing"}
          />
        </div>

        {reconnecting && !wsLive && (
          <div className="reconnecting-pill">Reconnecting to live server...</div>
        )}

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
                {(onRoute || isNext) && (
                  <text
                    x={stop.graph_x}
                    y={stop.graph_y - (isNext ? 16 : 12)}
                    textAnchor="middle"
                    fill="#0f172a"
                    stroke="#f8fafc"
                    strokeWidth={3}
                    paintOrder="stroke"
                    strokeLinejoin="round"
                    fontSize={12}
                    fontWeight={700}
                  >
                    {stop.name}
                    {isNewStop ? " (NEW)" : ""}
                  </text>
                )}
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
