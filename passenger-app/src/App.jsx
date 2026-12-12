import React, { useCallback, useEffect, useRef, useState } from "react";
import { Bus, LocateFixed, Navigation, TicketCheck } from "lucide-react";
import { passengerApi, WS_URL } from "./api.js";

const STORAGE_KEY = "tp_passenger_request_id";

const PRIORITY_TIERS = [
  { id: "SENIOR", label: "Senior / Differently-Abled", tag: "High Priority" },
  { id: "STUDENT", label: "Student Pass", tag: "Priority" },
  { id: "GENERAL", label: "General Rider", tag: null },
];

const PRIORITY_TEXT = {
  SENIOR: "High Priority",
  STUDENT: "Student Priority",
  GENERAL: "Standard Queue",
};

function formatStopwatch(totalSeconds) {
  const mins = Math.floor((totalSeconds || 0) / 60);
  const secs = Math.floor((totalSeconds || 0) % 60);
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export default function App() {
  const [stops, setStops] = useState([]);
  const [originStopId, setOriginStopId] = useState("STP_BSG");
  const [destStopId, setDestStopId] = useState("STP_IND");
  const [priorityType, setPriorityType] = useState("SENIOR");
  const [requestMode, setRequestMode] = useState("MANUAL_SELECT");

  const [activeStatus, setActiveStatus] = useState(null);
  const [boardedMsg, setBoardedMsg] = useState(null);
  const [wsLive, setWsLive] = useState(false);
  const [loading, setLoading] = useState(false);
  const [locating, setLocating] = useState(false);
  const [notice, setNotice] = useState(null);
  const [error, setError] = useState(null);

  const activeReqIdRef = useRef(null);

  const clearSavedRequest = useCallback(() => {
    activeReqIdRef.current = null;
    setActiveStatus(null);
    setError(null);
    try {
      window.localStorage.removeItem(STORAGE_KEY);
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    activeReqIdRef.current = activeStatus?.request_id || null;
  }, [activeStatus]);

  const handleSnapshot = useCallback(
    (snap) => {
      if (!snap) return;
      if (Array.isArray(snap.stops)) {
        setStops([...snap.stops]);
      }

      const reqId = activeReqIdRef.current;
      if (!reqId) return;

      if (Array.isArray(snap.passenger_requests)) {
        const stillWaiting = snap.passenger_requests.some((r) => r.request_id === reqId);
        if (!stillWaiting) {
          clearSavedRequest();
          return;
        }
      }

      passengerApi
        .getStatus(reqId)
        .then((st) => {
          if (st.status === "WAITING" || st.status === "DISPATCHED") {
            setActiveStatus({ ...st });
          } else {
            clearSavedRequest();
          }
        })
        .catch(() => {
          clearSavedRequest();
        });
    },
    [clearSavedRequest]
  );

  const fetchLiveState = useCallback(async () => {
    try {
      const snap = await passengerApi.getLiveState();
      handleSnapshot(snap);
    } catch {
      // ignore transient network errors
    }
  }, [handleSnapshot]);

  useEffect(() => {
    passengerApi
      .getStops()
      .then((list) => {
        setStops([...list]);
        if (list.length >= 2) {
          const defOrig = list.find((s) => s.stop_id === "STP_BSG")?.stop_id || list[0].stop_id;
          const defDest = list.find((s) => s.stop_id !== defOrig)?.stop_id || list[1].stop_id;
          setOriginStopId(defOrig);
          setDestStopId(defDest);
        }
      })
      .catch(() => {});

    // Silently restore saved active request only if it still exists in DB
    try {
      const savedId = window.localStorage.getItem(STORAGE_KEY);
      if (savedId) {
        passengerApi
          .getStatus(savedId)
          .then((st) => {
            if (st.status === "WAITING" || st.status === "DISPATCHED") {
              activeReqIdRef.current = st.request_id;
              setActiveStatus({ ...st });
            } else {
              clearSavedRequest();
            }
          })
          .catch(() => {
            clearSavedRequest();
          });
      }
    } catch {
      // ignore
    }

    let disposed = false;
    let reconnectTimer = null;
    let pollTimer = null;
    let ws = null;

    const scheduleReconnect = () => {
      if (disposed || reconnectTimer) return;
      reconnectTimer = setTimeout(() => {
        reconnectTimer = null;
        if (!disposed) connectWs();
      }, 2000);
    };

    const connectWs = () => {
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
          handleSnapshot(JSON.parse(evt.data));
        } catch {
          // ignore malformed frame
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

    connectWs();

    // Continuous 1.5s background poll in addition to /ws/live
    pollTimer = setInterval(fetchLiveState, 1500);

    return () => {
      disposed = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (pollTimer) clearInterval(pollTimer);
      if (ws) ws.close();
    };
  }, [clearSavedRequest, handleSnapshot, fetchLiveState]);

  const handleOriginChange = (newOrigin) => {
    setOriginStopId(newOrigin);
    setRequestMode("MANUAL_SELECT");
    if (newOrigin === destStopId) {
      const alt = stops.find((s) => s.stop_id !== newOrigin);
      if (alt) setDestStopId(alt.stop_id);
    }
  };

  const handleUseLocation = () => {
    setError(null);
    setNotice(null);
    setLocating(true);

    const runLocate = async (lat, lon) => {
      try {
        const res = await passengerApi.locateStop(lat, lon);
        const matched = res.stop;
        setOriginStopId(matched.stop_id);
        setRequestMode("LIVE_GPS");
        if (matched.stop_id === destStopId) {
          const alt = stops.find((s) => s.stop_id !== matched.stop_id);
          if (alt) setDestStopId(alt.stop_id);
        }
        setNotice(
          res.fallback_used
            ? `Location set to ${matched.name}`
            : `Nearest stop: ${matched.name} (${res.distance_km} km away)`
        );
      } catch (err) {
        setError(err.message);
      } finally {
        setLocating(false);
      }
    };

    if (!navigator.geolocation) {
      runLocate(null, null);
      return;
    }

    navigator.geolocation.getCurrentPosition(
      (pos) => runLocate(pos.coords.latitude, pos.coords.longitude),
      () => runLocate(null, null),
      { timeout: 4000 }
    );
  };

  const handleRequestBus = async (e) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    setLoading(true);
    try {
      const res = await passengerApi.createRequest({
        passenger_label: "",
        priority_type: priorityType,
        origin_stop_id: originStopId,
        dest_stop_id: destStopId,
        request_mode: requestMode,
      });
      setBoardedMsg(null);
      activeReqIdRef.current = res.request_id;
      setActiveStatus({ ...res });
      try {
        window.localStorage.setItem(STORAGE_KEY, res.request_id);
      } catch {
        // ignore
      }
      await fetchLiveState();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleBoardBus = async () => {
    if (!activeStatus) return;
    setLoading(true);
    setError(null);
    try {
      const res = await passengerApi.boardBus(activeStatus.request_id);
      clearSavedRequest();
      setBoardedMsg(`Boarded Bus ${res.reg_no}. Have a safe trip!`);
      await fetchLiveState();
    } catch {
      clearSavedRequest();
    } finally {
      setLoading(false);
    }
  };

  const handleCancelRequest = async () => {
    if (!activeStatus) return;
    setLoading(true);
    setError(null);
    try {
      await passengerApi.cancelRequest(activeStatus.request_id);
    } catch {
      // ignore if already reset
    } finally {
      clearSavedRequest();
      setNotice("Request cancelled.");
      await fetchLiveState();
      setLoading(false);
    }
  };

  const destOptions = stops.filter((s) => s.stop_id !== originStopId);

  return (
    <div className="mobile-frame">
      <header className="header-bar">
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <Bus size={21} color="#2563eb" />
          <h1 className="brand-title">BMTC Bus Request</h1>
        </div>
        <span className="live-badge">
          <span className={`live-dot ${wsLive ? "" : "offline"}`} />
          {wsLive ? "Live" : "Syncing"}
        </span>
      </header>

      {error && <div className="error-pill">{error}</div>}
      {notice && <div className="notice-pill">{notice}</div>}

      {boardedMsg ? (
        <div className="card" style={{ textAlign: "center", padding: "28px 20px" }}>
          <TicketCheck size={44} color="#059669" style={{ margin: "0 auto" }} />
          <div style={{ fontSize: "1.18rem", fontWeight: 700 }}>You're On Board</div>
          <div style={{ fontSize: "0.92rem", color: "#475569" }}>{boardedMsg}</div>
          <button
            type="button"
            className="cta-btn"
            onClick={() => {
              setBoardedMsg(null);
              setNotice(null);
            }}
          >
            Request Another Bus
          </button>
        </div>
      ) : activeStatus ? (
        <>
          <div className="timer-card">
            <div className="timer-stop-label">
              Waiting at {activeStatus.origin_name} → {activeStatus.dest_name}
            </div>
            <div className="timer-digits">{formatStopwatch(activeStatus.wait_seconds)}</div>
            <div className="status-line">
              #{activeStatus.queue_position} in Line •{" "}
              {PRIORITY_TEXT[activeStatus.priority_type] || "Standard Queue"}
              {activeStatus.status === "DISPATCHED" ? " • Bus Dispatched" : ""}
            </div>
          </div>

          <div className="bus-eta-card">
            <div style={{ fontSize: "0.78rem", fontWeight: 700, color: "#64748b" }}>
              INCOMING BUS
            </div>
            <div style={{ fontSize: "1rem", fontWeight: 700, color: "#0f172a" }}>
              Next Bus: {activeStatus.incoming_bus.reg_no} arriving in ~
              {activeStatus.incoming_bus.eta_minutes} min (
              {activeStatus.incoming_bus.available_seats} seats free)
            </div>
            <div style={{ fontSize: "0.82rem", color: "#64748b" }}>
              Route {activeStatus.incoming_bus.route_code}
            </div>
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            <button
              type="button"
              className="btn-board"
              onClick={handleBoardBus}
              disabled={loading}
            >
              <TicketCheck size={18} />
              Board Bus
            </button>
            <button
              type="button"
              className="btn-cancel"
              onClick={handleCancelRequest}
              disabled={loading}
            >
              Cancel Request
            </button>
          </div>
        </>
      ) : (
        <form className="card" onSubmit={handleRequestBus}>
          <div>
            <label className="field-label">From</label>
            <select
              className="select-input"
              value={originStopId}
              onChange={(e) => handleOriginChange(e.target.value)}
            >
              {stops.map((s) => (
                <option key={s.stop_id} value={s.stop_id}>
                  {s.name} ({s.waiting_count} waiting)
                </option>
              ))}
            </select>
            <button
              type="button"
              className="gps-btn"
              onClick={handleUseLocation}
              disabled={locating}
            >
              <LocateFixed size={15} />
              {locating ? "Finding nearest stop..." : "Use My Current Location"}
            </button>
          </div>

          <div>
            <label className="field-label">To</label>
            <select
              className="select-input"
              value={destStopId}
              onChange={(e) => setDestStopId(e.target.value)}
            >
              {destOptions.map((s) => (
                <option key={s.stop_id} value={s.stop_id}>
                  {s.name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="field-label">Who is Travelling?</label>
            <div className="tier-list">
              {PRIORITY_TIERS.map((tier) => (
                <button
                  type="button"
                  key={tier.id}
                  className={`tier-card ${priorityType === tier.id ? "selected" : ""}`}
                  onClick={() => setPriorityType(tier.id)}
                >
                  <span className="tier-name">{tier.label}</span>
                  {tier.tag && <span className="tier-tag">{tier.tag}</span>}
                </button>
              ))}
            </div>
          </div>

          <button type="submit" className="cta-btn" disabled={loading || stops.length < 2}>
            <Navigation size={17} />
            {loading ? "Requesting..." : "Request Bus"}
          </button>
        </form>
      )}
    </div>
  );
}
