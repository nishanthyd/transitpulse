import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  ArrowLeft,
  Bus,
  ExternalLink,
  LocateFixed,
  Navigation,
  QrCode,
  TicketCheck,
  TrainFront,
} from "lucide-react";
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

function MetroLineBadges({ metro }) {
  const showSecond = metro.needs_interchange && metro.exit_line !== metro.board_line;
  return (
    <div className="metro-line-pills">
      <span
        className="metro-line-pill"
        style={{ backgroundColor: metro.board_line_color || "#16a34a" }}
      >
        {metro.board_line}
      </span>
      {showSecond && (
        <>
          <span className="metro-line-arrow">→</span>
          <span
            className="metro-line-pill"
            style={{ backgroundColor: metro.exit_line_color || "#9333ea" }}
          >
            {metro.exit_line}
          </span>
        </>
      )}
    </div>
  );
}

function MetroStationTrail({ metro }) {
  const stations = metro?.stations || [];
  if (!stations.length) return null;
  const interchangeIdx = metro.needs_interchange
    ? stations.indexOf(metro.interchange)
    : -1;

  return (
    <div className="metro-trail">
      {stations.map((st, idx) => {
        const isBoard = idx === 0;
        const isExit = idx === stations.length - 1;
        const isInterchange = idx === interchangeIdx;
        const dotColor =
          interchangeIdx >= 0 && idx > interchangeIdx
            ? metro.exit_line_color || "#9333ea"
            : metro.board_line_color || "#16a34a";

        return (
          <div key={`${st}-${idx}`} className="metro-trail-step">
            <span
              className={`metro-trail-dot ${
                isBoard || isExit || isInterchange ? "major" : ""
              }`}
              style={{ borderColor: dotColor, backgroundColor: isBoard || isExit || isInterchange ? dotColor : "#ffffff" }}
            />
            <span className="metro-trail-name">
              {st}
              {isBoard && <span className="metro-step-tag">Board</span>}
              {isInterchange && <span className="metro-step-tag interchange">Switch to {metro.exit_line}</span>}
              {isExit && <span className="metro-step-tag exit">Get Off</span>}
            </span>
          </div>
        );
      })}
    </div>
  );
}

function QrPatternSvg({ value }) {
  const size = 21;
  const cells = [];
  let seed = 2166136261;
  for (let i = 0; i < value.length; i++) {
    seed ^= value.charCodeAt(i);
    seed = Math.imul(seed, 16777619);
  }
  const isFinder = (r, c) =>
    (r < 7 && c < 7) || (r < 7 && c >= size - 7) || (r >= size - 7 && c < 7);

  const finderFilled = (r, c, fr, fc) => {
    const dr = r - fr;
    const dc = c - fc;
    if (dr === 0 || dr === 6 || dc === 0 || dc === 6) return true;
    if (dr >= 2 && dr <= 4 && dc >= 2 && dc <= 4) return true;
    return false;
  };

  for (let r = 0; r < size; r++) {
    for (let c = 0; c < size; c++) {
      let on = false;
      if (r < 7 && c < 7) on = finderFilled(r, c, 0, 0);
      else if (r < 7 && c >= size - 7) on = finderFilled(r, c, 0, size - 7);
      else if (r >= size - 7 && c < 7) on = finderFilled(r, c, size - 7, 0);
      else if (!isFinder(r, c)) {
        seed ^= (r * 31 + c * 17) & 0xff;
        seed = Math.imul(seed, 16777619) >>> 0;
        on = (seed % 11) < 5;
      }
      if (on) {
        cells.push(<rect key={`${r}-${c}`} x={c} y={r} width={1} height={1} fill="#0f172a" />);
      }
    }
  }
  return (
    <svg
      viewBox={`-1 -1 ${size + 2} ${size + 2}`}
      className="qr-svg-box"
      role="img"
      aria-label={`Namma Metro QR Ticket ${value}`}
    >
      <rect x={-1} y={-1} width={size + 2} height={size + 2} fill="#ffffff" />
      {cells}
    </svg>
  );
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
  const [previewMetro, setPreviewMetro] = useState(null);
  const [eligibleMetro, setEligibleMetro] = useState(null);
  const [activeView, setActiveView] = useState("bus");
  const [metroPageData, setMetroPageData] = useState(null);
  const [metroTicket, setMetroTicket] = useState(null);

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

      const liveReq = Array.isArray(snap.passenger_requests)
        ? snap.passenger_requests.find((r) => r.request_id === reqId)
        : null;

      if (liveReq) {
        setActiveStatus((prev) => ({
          ...(prev || {}),
          ...liveReq,
        }));
        return;
      }

      passengerApi
        .getStatus(reqId)
        .then((st) => {
          if (
            st.status === "WAITING" ||
            st.status === "DISPATCHED" ||
            st.status === "ARRIVED" ||
            st.status === "BOARDED"
          ) {
            setActiveStatus((prev) => ({ ...(prev || {}), ...st }));
          } else if (st.status === "COMPLETED") {
            setActiveStatus((prev) =>
              prev?.status === "BOARDED"
                ? { ...prev, status: "BOARDED" }
                : null
            );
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
            if (
              st.status === "WAITING" ||
              st.status === "DISPATCHED" ||
              st.status === "ARRIVED" ||
              st.status === "BOARDED"
            ) {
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

  useEffect(() => {
    if (
      activeView === "metro" ||
      boardedMsg ||
      !originStopId ||
      !destStopId ||
      originStopId === destStopId
    ) {
      return;
    }
    const targetOrigin = activeStatus?.origin_stop_id || originStopId;
    const targetDest = activeStatus?.dest_stop_id || destStopId;
    if (!targetOrigin || !targetDest || targetOrigin === targetDest) {
      setPreviewMetro(null);
      setEligibleMetro(null);
      return;
    }
    let active = true;
    passengerApi
      .checkMetro(targetOrigin, targetDest, true)
      .then((res) => {
        if (!active) return;
        const routeObj = res?.metro_alternative || null;
        setEligibleMetro(routeObj);
        setPreviewMetro(res?.crowded ? routeObj : null);
      })
      .catch(() => {
        if (!active) return;
        setPreviewMetro(null);
        setEligibleMetro(null);
      });
    return () => {
      active = false;
    };
  }, [
    activeView,
    activeStatus?.origin_stop_id,
    activeStatus?.dest_stop_id,
    boardedMsg,
    originStopId,
    destStopId,
    stops,
  ]);

  const openMetroPage = (metroObj) => {
    if (!metroObj) return;
    setMetroPageData(metroObj);
    setMetroTicket(null);
    setError(null);
    setNotice(null);
    setActiveView("metro");
  };

  const handleGenerateMetroTicket = async () => {
    if (!metroPageData) return;
    setLoading(true);
    setError(null);
    try {
      if (activeStatus?.request_id) {
        try {
          await passengerApi.cancelRequest(activeStatus.request_id);
        } catch {
          // ignore if already reset
        }
        clearSavedRequest();
        await fetchLiveState();
      }
      const code = Math.random().toString(36).substring(2, 6).toUpperCase();
      setMetroTicket({
        ticketId: `BMRCL-2026-${code}`,
        boardStation: metroPageData.board_station,
        exitStation: metroPageData.exit_station,
        boardLine: metroPageData.board_line,
        exitLine: metroPageData.exit_line,
        fare: metroPageData.fare,
        validMins: 60,
        issuedAt: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      });
    } finally {
      setLoading(false);
    }
  };

  const handleOpenOfficialMetroApp = () => {
    const isAndroid = typeof navigator !== "undefined" && /Android/i.test(navigator.userAgent);
    if (isAndroid) {
      window.open("intent://#Intent;package=com.bmrcl.nammametro;end", "_blank", "noopener");
      setTimeout(() => {
        window.open("https://english.bmrc.co.in/", "_blank", "noopener,noreferrer");
      }, 600);
    } else {
      window.open("https://english.bmrc.co.in/", "_blank", "noopener,noreferrer");
    }
  };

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

  const handleConfirmBoarding = async (boarded) => {
    if (!activeStatus) return;
    setLoading(true);
    setError(null);
    try {
      const res = await passengerApi.confirmBoarding(activeStatus.request_id, boarded);
      if (boarded) {
        const busNum =
          res.assigned_bus_number ||
          res.reg_no ||
          activeStatus.assigned_bus_number ||
          activeStatus.incoming_bus?.reg_no ||
          "BMTC Bus";
        setActiveStatus((prev) =>
          prev
            ? {
                ...prev,
                status: "BOARDED",
                assigned_bus_number: busNum,
                bus_at_pickup: false,
              }
            : null
        );
      } else {
        setActiveStatus((prev) =>
          prev
            ? {
                ...prev,
                status: "WAITING",
                assigned_bus_id: null,
                assigned_bus_number: null,
                bus_at_pickup: false,
              }
            : null
        );
        setNotice("You're still in the queue for the next bus.");
      }
      await fetchLiveState();
    } catch (err) {
      setError(err.message || "Could not update boarding status.");
      await fetchLiveState();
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
  const bottomMetroOption = activeStatus
    ? activeStatus.metro_alternative || eligibleMetro
    : previewMetro || eligibleMetro;
  const showBottomMetroButton =
    activeView === "bus" &&
    !boardedMsg &&
    Boolean(bottomMetroOption) &&
    (!activeStatus ||
      activeStatus.status === "WAITING" ||
      activeStatus.status === "DISPATCHED");

  return (
    <div className={`mobile-frame ${showBottomMetroButton ? "has-bottom-metro" : ""}`}>
      {activeView === "metro" && metroPageData ? (
        <div className="metro-page">
          <div className="metro-page-topbar">
            <button
              type="button"
              className="metro-back-btn"
              onClick={() => setActiveView("bus")}
            >
              <ArrowLeft size={16} />
              Back to Bus
            </button>
            <span className="metro-brand-pill">
              <TrainFront size={14} />
              Namma Metro
            </span>
          </div>

          <div className="metro-hero-card">
            <div className="metro-hero-eyebrow">PRE-FILLED METRO JOURNEY</div>
            <div className="metro-hero-stations">
              <div className="metro-station-block">
                <span className="metro-station-dir">FROM STATION</span>
                <div className="metro-station-name">{metroPageData.board_station}</div>
                <span
                  className="metro-line-pill"
                  style={{ backgroundColor: metroPageData.board_line_color || "#15803d" }}
                >
                  {metroPageData.board_line}
                </span>
              </div>
              <div className="metro-hero-divider">→</div>
              <div className="metro-station-block" style={{ textAlign: "right", alignItems: "flex-end" }}>
                <span className="metro-station-dir">TO STATION</span>
                <div className="metro-station-name">{metroPageData.exit_station}</div>
                <span
                  className="metro-line-pill"
                  style={{ backgroundColor: metroPageData.exit_line_color || "#7e22ce" }}
                >
                  {metroPageData.exit_line}
                </span>
              </div>
            </div>

            {metroPageData.needs_interchange && (
              <div className="metro-interchange-alert">
                <strong>Interchange Alert:</strong> Change from {metroPageData.board_line} to{" "}
                {metroPageData.exit_line} at{" "}
                <strong>Nadaprabhu Kempegowda Station, Majestic (Platform 1/2)</strong>
              </div>
            )}
          </div>

          <div className="metro-section-card">
            <div className="metro-section-header">
              <span>Station-by-Station Route</span>
              <span>
                {metroPageData.station_count} stops • ~{metroPageData.eta_mins} mins
              </span>
            </div>
            <MetroStationTrail metro={metroPageData} />
          </div>

          <div className="metro-section-card">
            <div className="metro-section-header">
              <span>Pre-Filled Fare Summary</span>
              <span className="metro-discount-pill">5% QR Discount Applied</span>
            </div>
            <div className="metro-fare-row">
              <div>
                <div style={{ fontWeight: 700, color: "#0f172a", fontSize: "0.95rem" }}>
                  1 Adult QR Ticket
                </div>
                <div style={{ fontSize: "0.78rem", color: "#64748b" }}>
                  {metroPageData.board_station} → {metroPageData.exit_station} (
                  {PRIORITY_TEXT[activeStatus?.priority_type || priorityType] || "Standard"})
                </div>
              </div>
              <div className="metro-fare-amount">₹{metroPageData.fare}</div>
            </div>
          </div>

          {metroTicket && (
            <div className="metro-qr-ticket-card">
              <div className="metro-qr-ticket-head">
                <span className="metro-qr-title">
                  <QrCode size={16} />
                  Namma Metro Digital QR Ticket
                </span>
                <span className="metro-qr-valid">Valid for {metroTicket.validMins} mins</span>
              </div>

              <div className="metro-qr-body">
                <QrPatternSvg value={metroTicket.ticketId} />
                <div className="metro-qr-meta">
                  <div className="metro-qr-id">{metroTicket.ticketId}</div>
                  <div style={{ fontWeight: 700, color: "#0f172a", fontSize: "0.92rem" }}>
                    {metroTicket.boardStation} → {metroTicket.exitStation}
                  </div>
                  <div style={{ fontSize: "0.78rem", color: "#475569" }}>
                    {metroTicket.boardLine}
                    {metroTicket.exitLine !== metroTicket.boardLine
                      ? ` → ${metroTicket.exitLine}`
                      : ""}
                  </div>
                  <div className="metro-qr-paid">
                    Paid ₹{metroTicket.fare} • Issued {metroTicket.issuedAt}
                  </div>
                </div>
              </div>
            </div>
          )}

          <div className="metro-page-actions">
            {!metroTicket && (
              <button
                type="button"
                className="btn-metro-primary"
                onClick={handleGenerateMetroTicket}
                disabled={loading}
              >
                <QrCode size={17} />
                {loading
                  ? "Generating QR Ticket..."
                  : "Generate Metro QR Ticket & Switch to Metro"}
              </button>
            )}
            <button
              type="button"
              className="btn-metro-official"
              onClick={handleOpenOfficialMetroApp}
            >
              <ExternalLink size={15} />
              Open Official Namma Metro App ↗
            </button>
          </div>
        </div>
      ) : (
        <>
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
        (() => {
          const busLabel =
            activeStatus.assigned_bus_number ||
            activeStatus.incoming_bus?.reg_no ||
            "BMTC Bus";
          const liveEta =
            activeStatus.eta_minutes ??
            activeStatus.incoming_bus?.eta_minutes ??
            3;
          const isArrived =
            activeStatus.status === "ARRIVED" ||
            (activeStatus.status === "DISPATCHED" && Boolean(activeStatus.bus_at_pickup));

          if (activeStatus.status === "BOARDED") {
            return (
              <div className="onboard-card">
                <TicketCheck size={44} color="#059669" style={{ margin: "0 auto" }} />
                <span className="status-badge-green">ON BOARD</span>
                <div style={{ fontSize: "1.18rem", fontWeight: 700, color: "#0f172a" }}>
                  Onboard Bus {busLabel} → Heading to {activeStatus.dest_name}
                </div>
                <div style={{ fontSize: "0.9rem", color: "#475569" }}>
                  Picked up from {activeStatus.origin_name}. Have a safe trip!
                </div>
                <button
                  type="button"
                  className="cta-btn"
                  onClick={() => {
                    clearSavedRequest();
                    setBoardedMsg(null);
                    setNotice(null);
                  }}
                >
                  Finish Ride / New Request
                </button>
              </div>
            );
          }

          if (isArrived) {
            return (
              <>
                <div className="arrived-card">
                  <span className="status-badge-green">BUS ARRIVED</span>
                  <div style={{ fontSize: "1.18rem", fontWeight: 700, color: "#0f172a" }}>
                    Bus {busLabel} has arrived at {activeStatus.origin_name}!
                  </div>
                  <div style={{ fontSize: "0.95rem", fontWeight: 600, color: "#334155" }}>
                    Did you board this bus?
                  </div>
                  <div className="timer-stop-label">
                    Destination: {activeStatus.dest_name}
                  </div>
                </div>

                <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                  <button
                    type="button"
                    className="btn-board"
                    onClick={() => handleConfirmBoarding(true)}
                    disabled={loading}
                  >
                    <TicketCheck size={18} />
                    Yes, I Boarded
                  </button>
                  <button
                    type="button"
                    className="btn-cancel"
                    onClick={() => handleConfirmBoarding(false)}
                    disabled={loading}
                  >
                    No, Still Waiting
                  </button>
                </div>
              </>
            );
          }

          if (activeStatus.status === "DISPATCHED") {
            return (
              <>
                <div className="dispatched-card">
                  <div className="dispatched-top">
                    <span className="status-badge-green">BUS DISPATCHED</span>
                    <span className="dispatched-timer">
                      {formatStopwatch(activeStatus.wait_seconds)}
                    </span>
                  </div>
                  <div style={{ fontSize: "1.22rem", fontWeight: 800, color: "#0f172a" }}>
                    Bus {busLabel} Dispatched!
                  </div>
                  <div style={{ fontSize: "0.95rem", fontWeight: 600, color: "#047857" }}>
                    Heading to {activeStatus.origin_name} • Live ETA: ~{liveEta} min
                  </div>
                  <div className="timer-stop-label" style={{ marginTop: 4 }}>
                    {activeStatus.origin_name} → {activeStatus.dest_name}
                  </div>
                  <div className="status-line" style={{ marginTop: 4 }}>
                    #{activeStatus.queue_position || 1} in Line •{" "}
                    {PRIORITY_TEXT[activeStatus.priority_type] || "Standard Queue"}
                  </div>
                </div>

                <button
                  type="button"
                  className="btn-cancel"
                  onClick={handleCancelRequest}
                  disabled={loading}
                >
                  Cancel Request
                </button>
              </>
            );
          }

          return (
            <>
              <div className="timer-card">
                <div className="timer-stop-label">
                  Waiting at {activeStatus.origin_name} → {activeStatus.dest_name}
                </div>
                <div className="timer-digits">{formatStopwatch(activeStatus.wait_seconds)}</div>
                <div style={{ fontSize: "0.88rem", fontWeight: 600, color: "#475569" }}>
                  Searching for best bus...
                </div>
                <div className="status-line">
                  #{activeStatus.queue_position || 1} in Line •{" "}
                  {PRIORITY_TEXT[activeStatus.priority_type] || "Standard Queue"}
                </div>
              </div>

              {activeStatus.incoming_bus && (
                <div className="bus-eta-card">
                  <div style={{ fontSize: "0.78rem", fontWeight: 700, color: "#64748b" }}>
                    NEAREST SCHEDULED BUS
                  </div>
                  <div style={{ fontSize: "1rem", fontWeight: 700, color: "#0f172a" }}>
                    Bus {activeStatus.incoming_bus.reg_no} arriving in ~
                    {activeStatus.incoming_bus.eta_minutes} min (
                    {activeStatus.incoming_bus.available_seats} seats free)
                  </div>
                  <div style={{ fontSize: "0.82rem", color: "#64748b" }}>
                    Route {activeStatus.incoming_bus.route_code}
                  </div>
                </div>
              )}

              <button
                type="button"
                className="btn-cancel"
                onClick={handleCancelRequest}
                disabled={loading}
              >
                Cancel Request
              </button>
            </>
          );
        })()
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
        </>
      )}

      {showBottomMetroButton && (
        <div className="bottom-metro-dock">
          <button
            type="button"
            className="bottom-metro-btn"
            onClick={() => openMetroPage(bottomMetroOption)}
          >
            <span className="bottom-metro-left">
              <TrainFront size={17} />
              <span>
                Namma Metro Alternative • ~{bottomMetroOption.eta_mins}m • ₹
                {bottomMetroOption.fare}
              </span>
            </span>
            <span className="bottom-metro-tag">
              {bottomMetroOption.crowded ? "Beat Crowd" : "Route & QR"}
            </span>
          </button>
        </div>
      )}
    </div>
  );
}
