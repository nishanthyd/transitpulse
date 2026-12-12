import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  ArrowLeft,
  ArrowUpDown,
  Bus,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  LocateFixed,
  Navigation,
  TicketCheck,
  TrainFront,
  User,
} from "lucide-react";
import { API_BASE, passengerApi, WS_URL } from "./api.js";
import {
  formatLineLabel,
  formatLineSummary,
  formatStopName,
  LANG_STORAGE_KEY,
  TRANSLATIONS,
} from "./i18n.js";
import StopAutocomplete from "./StopAutocomplete.jsx";
import MetroRouteLineMap from "./MetroRouteLineMap.jsx";
import {
  computeLocalMetroFallback,
  enrichBusStop,
  FALLBACK_ROUTES,
  FALLBACK_STOPS,
  getScopedDestBusStops,
  getScopedMetroOptions,
  getUniqueMetroItems,
  GREEN_LINE_STATIONS,
  PINK_LINE_STATIONS,
  PURPLE_LINE_STATIONS,
  YELLOW_LINE_STATIONS,
} from "./transitFallbackData.js";

const STORAGE_KEY = "tp_passenger_request_id";
const USER_STORAGE_KEY = "transitpulse_user";
const THEME_STORAGE_KEY = "transitpulse_theme";

const OCCUPATION_OPTIONS = [
  { id: "student", labelKey: "occStudent" },
  { id: "working", labelKey: "occWorking" },
  { id: "retired", labelKey: "occRetired" },
];

function loadSavedUser() {
  try {
    const raw = window.localStorage.getItem(USER_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (!parsed || !String(parsed.name || "").trim()) return null;
    return parsed;
  } catch {
    return null;
  }
}

function computeRiderTier({ age, occupation, needsPriority }) {
  const numAge = Number(age);
  if ((Number.isFinite(numAge) && numAge >= 60) || needsPriority) {
    return "Senior";
  }
  if (occupation === "student") {
    return "Student";
  }
  return "General";
}

const PRIORITY_TEXT_KEYS = {
  SENIOR: "prioHigh",
  STUDENT: "prioStudent",
  GENERAL: "prioStandard",
};

function formatStopwatch(totalSeconds) {
  const mins = Math.floor((totalSeconds || 0) / 60);
  const secs = Math.floor((totalSeconds || 0) % 60);
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

function lineClassFor(lineName) {
  const low = String(lineName || "").toLowerCase();
  if (low.includes("purple")) return "purple";
  if (low.includes("yellow")) return "yellow";
  if (low.includes("pink")) return "pink";
  return "green";
}

function lineHexFor(lineName) {
  const cls = lineClassFor(lineName);
  if (cls === "purple") return "#7c3aed";
  if (cls === "yellow") return "#eab308";
  if (cls === "pink") return "#ec4899";
  return "#16a34a";
}

function MetroStationTrail({ metro, lang, t }) {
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
        const activeLine =
          interchangeIdx >= 0 && idx > interchangeIdx ? metro.exit_line : metro.board_line;
        const dotColor = lineHexFor(activeLine);

        return (
          <div key={`${st}-${idx}`} className="metro-trail-step">
            <span
              className={`metro-trail-dot ${
                isBoard || isExit || isInterchange ? "major" : ""
              }`}
              style={{
                borderColor: dotColor,
                backgroundColor: isBoard || isExit || isInterchange ? dotColor : "var(--surface)",
              }}
            />
            <span className="metro-trail-name">
              {formatStopName(st, lang)}
              {isBoard && <span className="metro-step-tag">{t("tagBoard")}</span>}
              {isInterchange && (
                <span className="metro-step-tag interchange">
                  {t("tagSwitchTo")} {formatLineLabel(metro.exit_line, lang)}
                </span>
              )}
              {isExit && <span className="metro-step-tag exit">{t("tagGetOff")}</span>}
            </span>
          </div>
        );
      })}
    </div>
  );
}

export default function App() {
  const [lang, setLang] = useState(() => {
    try {
      return window.localStorage.getItem(LANG_STORAGE_KEY) === "kn" ? "kn" : "en";
    } catch {
      return "en";
    }
  });
  const t = useCallback(
    (key) => (TRANSLATIONS[lang] && TRANSLATIONS[lang][key]) || TRANSLATIONS.en[key] || key,
    [lang]
  );

  useEffect(() => {
    try {
      window.localStorage.setItem(LANG_STORAGE_KEY, lang);
    } catch {
      // ignore
    }
    if (typeof document !== "undefined") {
      document.documentElement.lang = lang;
    }
  }, [lang]);

  const toggleLang = () => setLang((prev) => (prev === "en" ? "kn" : "en"));

  const [theme, setTheme] = useState(() => {
    try {
      return window.localStorage.getItem(THEME_STORAGE_KEY) === "dark" ? "dark" : "light";
    } catch {
      return "light";
    }
  });

  useEffect(() => {
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, theme);
    } catch {
      // ignore
    }
    if (typeof document !== "undefined") {
      document.documentElement.setAttribute("data-theme", theme);
    }
  }, [theme]);

  const [user, setUser] = useState(() => loadSavedUser());
  const [editingProfile, setEditingProfile] = useState(false);
  const [profileName, setProfileName] = useState(() => loadSavedUser()?.name || "");
  const [profileOccupation, setProfileOccupation] = useState(
    () => loadSavedUser()?.occupation || "working"
  );
  const [profileAge, setProfileAge] = useState(() =>
    loadSavedUser()?.age ? String(loadSavedUser().age) : ""
  );
  const [profileNeedsPriority, setProfileNeedsPriority] = useState(() =>
    Boolean(loadSavedUser()?.needsPriority)
  );
  const [profileError, setProfileError] = useState(null);
  const [profileModalOpen, setProfileModalOpen] = useState(false);

  const [stops, setStops] = useState(FALLBACK_STOPS);
  const [routes, setRoutes] = useState(FALLBACK_ROUTES);
  const [metroCatalog, setMetroCatalog] = useState({
    green_line: GREEN_LINE_STATIONS,
    purple_line: PURPLE_LINE_STATIONS,
    yellow_line: YELLOW_LINE_STATIONS,
    pink_line: PINK_LINE_STATIONS,
  });
  const [originStopId, setOriginStopId] = useState("STP_BSG");
  const [destStopId, setDestStopId] = useState("STP_IND");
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
  const [stationsOpen, setStationsOpen] = useState(false);
  const [lineMapOpen, setLineMapOpen] = useState(false);
  const [activeMetroLine, setActiveMetroLine] = useState("Green");
  const [metroLineScopePinned, setMetroLineScopePinned] = useState(false);
  const [metroTapStep, setMetroTapStep] = useState("from");
  const [pendingMetroFrom, setPendingMetroFrom] = useState(null);
  const [metroToast, setMetroToast] = useState(null);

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
      if (Array.isArray(snap.stops) && snap.stops.length > 0) {
        setStops([...snap.stops]);
      }
      const liveRoutes = snap.routes || snap.admin_overview?.routes;
      if (Array.isArray(liveRoutes) && liveRoutes.length > 0) {
        setRoutes([...liveRoutes]);
      }
      if (snap.metro_stations?.green_line && snap.metro_stations?.purple_line) {
        setMetroCatalog({
          green_line: snap.metro_stations.green_line,
          purple_line: snap.metro_stations.purple_line,
          yellow_line: snap.metro_stations.yellow_line || YELLOW_LINE_STATIONS,
          pink_line: snap.metro_stations.pink_line || PINK_LINE_STATIONS,
        });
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
        if (!Array.isArray(list) || list.length === 0) return;
        setStops([...list]);
        if (list.length >= 2) {
          const defOrig = list.find((s) => s.stop_id === "STP_BSG")?.stop_id || list[0].stop_id;
          const defDest = list.find((s) => s.stop_id !== defOrig)?.stop_id || list[1].stop_id;
          setOriginStopId((prev) => (list.some((s) => s.stop_id === prev) ? prev : defOrig));
          setDestStopId((prev) => (list.some((s) => s.stop_id === prev) ? prev : defDest));
        }
      })
      .catch(() => {});

    passengerApi
      .getMetroStations()
      .then((cat) => {
        if (cat?.green_line && cat?.purple_line) {
          setMetroCatalog({
            green_line: cat.green_line,
            purple_line: cat.purple_line,
            yellow_line: cat.yellow_line || YELLOW_LINE_STATIONS,
            pink_line: cat.pink_line || PINK_LINE_STATIONS,
          });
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
      }, 3000);
    };

    const connectWs = () => {
      try {
        ws = new WebSocket(WS_URL);
      } catch {
        setWsLive(false);
        scheduleReconnect();
        return;
      }
      ws.onopen = () => {
        setWsLive(true);
        setError(null);
      };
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
    const bLow = String(metroObj.board_line || "").toLowerCase();
    setActiveMetroLine(
      bLow.includes("purple")
        ? "Purple"
        : bLow.includes("yellow")
        ? "Yellow"
        : bLow.includes("pink")
        ? "Pink"
        : "Green"
    );
    setMetroLineScopePinned(false);
    setMetroTapStep("from");
    setPendingMetroFrom(metroObj.board_station || null);
    setStationsOpen(false);
    setLineMapOpen(false);
    setMetroToast(null);
    setError(null);
    setNotice(null);
    setActiveView("metro");
  };

  const handleOpenOfficialMetroApp = () => {
    if (!metroPageData) return;

    if (activeStatus?.request_id) {
      const reqId = activeStatus.request_id;
      fetch(`${API_BASE}/api/passenger/request/${reqId}/cancel`, {
        method: "POST",
        keepalive: true,
      }).catch(() => {});
      clearSavedRequest();
      fetchLiveState();
    }

    const routeCopy = `${metroPageData.board_station} to ${metroPageData.exit_station}`;
    if (typeof navigator !== "undefined" && navigator.clipboard?.writeText) {
      navigator.clipboard.writeText(routeCopy).catch(() => {});
    }
    const bName = formatStopName(metroPageData.board_station, lang);
    const eName = formatStopName(metroPageData.exit_station, lang);
    setMetroToast(`${t("copiedPrefix")} '${bName} → ${eName}' • ${t("openingMetroSuffix")}`);

    const playStoreUrl = "https://play.google.com/store/apps/details?id=com.aum.nammametro";
    const androidIntentUrl =
      "intent:#Intent;action=android.intent.action.MAIN;category=android.intent.category.LAUNCHER;package=com.aum.nammametro;S.browser_fallback_url=" +
      encodeURIComponent(playStoreUrl) +
      ";end";

    const isAndroid = typeof navigator !== "undefined" && /Android/i.test(navigator.userAgent);
    if (isAndroid) {
      window.location.href = androidIntentUrl;
    } else {
      window.open(playStoreUrl, "_blank", "noopener,noreferrer");
    }
  };

  const handleMetroStationChange = (nextBoard, nextExit) => {
    const resolved = computeLocalMetroFallback(nextBoard, nextExit);
    if (!resolved) return;
    setMetroPageData(resolved);
    setMetroTapStep("from");
    setPendingMetroFrom(resolved.board_station);
    setMetroToast(null);
    passengerApi
      .checkMetro(nextBoard, nextExit, true)
      .then((res) => {
        if (res?.metro_alternative) {
          setMetroPageData((prev) =>
            prev &&
            prev.board_station === res.metro_alternative.board_station &&
            prev.exit_station === res.metro_alternative.exit_station
              ? res.metro_alternative
              : prev
          );
        }
      })
      .catch(() => {});
  };

  const handleMetroMapTap = (stationName) => {
    if (!metroPageData) return;
    if (metroTapStep === "from") {
      setPendingMetroFrom(stationName);
      setMetroTapStep("to");
      if (stationName !== metroPageData.exit_station) {
        const preview = computeLocalMetroFallback(stationName, metroPageData.exit_station);
        if (preview) setMetroPageData(preview);
      }
      return;
    }

    if (!pendingMetroFrom || stationName === pendingMetroFrom) {
      return;
    }
    handleMetroStationChange(pendingMetroFrom, stationName);
  };

  const handleOriginChange = (newOrigin) => {
    setOriginStopId(newOrigin);
    setRequestMode("MANUAL_SELECT");
    const matchingRoutes = routes.filter(
      (rt) => Array.isArray(rt.ordered_stop_ids) && rt.ordered_stop_ids.includes(newOrigin)
    );
    const reachableIds = new Set();
    for (const rt of matchingRoutes) {
      for (const sid of rt.ordered_stop_ids || []) {
        if (sid !== newOrigin) reachableIds.add(sid);
      }
    }
    if (newOrigin === destStopId || (reachableIds.size > 0 && !reachableIds.has(destStopId))) {
      const nextDest =
        Array.from(reachableIds)[0] || stops.find((s) => s.stop_id !== newOrigin)?.stop_id;
      if (nextDest) setDestStopId(nextDest);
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
        handleOriginChange(matched.stop_id);
        setRequestMode("LIVE_GPS");
        const stopDisplay = formatStopName(matched.name, lang);
        setNotice(
          res.fallback_used
            ? `${t("locationSetTo")} ${stopDisplay}`
            : `${t("nearestStopPrefix")} ${stopDisplay} (${res.distance_km} ${t("kmAway")})`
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

  const handleSaveProfile = (e) => {
    e.preventDefault();
    const trimmedName = profileName.trim();
    if (!trimmedName) {
      setProfileError(t("nameRequired"));
      return;
    }
    const numericAge = parseInt(profileAge, 10);
    if (!Number.isFinite(numericAge) || numericAge < 5 || numericAge > 120) {
      setProfileError(t("ageRequired"));
      return;
    }
    const tier = computeRiderTier({
      age: numericAge,
      occupation: profileOccupation,
      needsPriority: profileNeedsPriority,
    });
    const nextUser = {
      name: trimmedName,
      occupation: profileOccupation,
      age: numericAge,
      needsPriority: Boolean(profileNeedsPriority),
      tier,
    };
    try {
      window.localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(nextUser));
    } catch {
      // ignore
    }
    setUser(nextUser);
    setEditingProfile(false);
    setProfileError(null);
  };

  const handleOpenProfileEditor = () => {
    setProfileName(user?.name || "");
    setProfileOccupation(user?.occupation || "working");
    setProfileAge(user?.age ? String(user.age) : "");
    setProfileNeedsPriority(Boolean(user?.needsPriority));
    setProfileError(null);
    setProfileModalOpen(false);
    setEditingProfile(true);
  };

  const handleSwapStops = () => {
    if (!originStopId || !destStopId || originStopId === destStopId) return;
    const prevOrig = originStopId;
    setOriginStopId(destStopId);
    setDestStopId(prevOrig);
    setRequestMode("MANUAL_SELECT");
  };

  const handleRequestBus = async (e) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    setLoading(true);
    try {
      const apiPriority = String(user?.tier || "General").toUpperCase();
      const res = await passengerApi.createRequest({
        passenger_label: user?.name || "",
        priority_type:
          apiPriority === "SENIOR" || apiPriority === "STUDENT" ? apiPriority : "GENERAL",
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
        setNotice(t("stillInQueue"));
      }
      await fetchLiveState();
    } catch (err) {
      setError(err.message || t("updateBoardingFailed"));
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
      setNotice(t("requestCancelled"));
      await fetchLiveState();
      setLoading(false);
    }
  };

  const showLoginScreen = !user || editingProfile;
  const liveStopRoutesMap = useMemo(() => {
    const map = {};
    for (const rt of routes || []) {
      for (const sid of rt.ordered_stop_ids || []) {
        if (!map[sid]) map[sid] = [];
        if (rt.route_code && !map[sid].includes(rt.route_code)) {
          map[sid].push(rt.route_code);
        }
      }
    }
    return map;
  }, [routes]);
  const busStopItems = useMemo(
    () => stops.map((s) => enrichBusStop(s, liveStopRoutesMap)),
    [stops, liveStopRoutesMap]
  );
  const destBusStopItems = useMemo(
    () => getScopedDestBusStops(busStopItems, routes, originStopId),
    [busStopItems, routes, originStopId]
  );
  const metroStationItems = useMemo(() => getUniqueMetroItems(metroCatalog), [metroCatalog]);
  const scopedFromMetroItems = useMemo(
    () =>
      metroLineScopePinned
        ? getScopedMetroOptions(metroStationItems, {
            activeLine: activeMetroLine,
            linePinned: true,
          })
        : metroStationItems,
    [metroStationItems, metroLineScopePinned, activeMetroLine]
  );
  const scopedToMetroItems = useMemo(
    () =>
      getScopedMetroOptions(metroStationItems, {
        fromStation: metroPageData?.board_station,
        activeLine: activeMetroLine,
        linePinned: metroLineScopePinned,
      }),
    [metroStationItems, metroPageData?.board_station, activeMetroLine, metroLineScopePinned]
  );
  const targetOrigin = activeStatus?.origin_stop_id || originStopId;
  const targetDest = activeStatus?.dest_stop_id || destStopId;
  const localMetroFallback = computeLocalMetroFallback(targetOrigin, targetDest);
  const bottomMetroOption = activeStatus
    ? activeStatus.metro_alternative || eligibleMetro || localMetroFallback
    : previewMetro || eligibleMetro || localMetroFallback;
  const showBottomMetroPill =
    !showLoginScreen &&
    activeView === "bus" &&
    !boardedMsg &&
    Boolean(bottomMetroOption) &&
    (!activeStatus ||
      activeStatus.status === "WAITING" ||
      activeStatus.status === "DISPATCHED");
  const showBottomDock = !showLoginScreen && activeView === "bus" && Boolean(user);

  const profileOccKey =
    OCCUPATION_OPTIONS.find((o) => o.id === user?.occupation)?.labelKey || "occWorking";
  const profileTierKey =
    user?.tier === "Senior"
      ? "prioritySenior"
      : user?.tier === "Student"
      ? "priorityStudent"
      : "priorityGeneral";

  const langToggleBtn = (
    <button
      type="button"
      className="lang-toggle-btn"
      onClick={toggleLang}
      aria-label="Switch language"
    >
      <span aria-hidden="true">🌐</span>
      <span>{lang === "en" ? "ಕನ್ನಡ" : "EN"}</span>
    </button>
  );

  return (
    <div
      className={`mobile-frame ${showBottomDock ? "has-bottom-metro" : ""}`}
      data-theme={theme}
    >
      {showLoginScreen ? (
        <div className="login-shell">
          <header className="header-bar">
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <Bus size={21} color="#2563eb" />
              <h1 className="brand-title">TransitPulse</h1>
            </div>
            <div className="header-actions">
              {user && (
                <button
                  type="button"
                  className="switch-user-pill"
                  onClick={() => setEditingProfile(false)}
                >
                  {t("back")}
                </button>
              )}
              {langToggleBtn}
            </div>
          </header>

          <form className="card login-card" onSubmit={handleSaveProfile}>
            <div className="login-welcome-head">
              <h2 className="login-title">{t("welcomeTitle")}</h2>
              <p className="login-subtitle">{t("welcomeSubtitle")}</p>
            </div>

            {profileError && <div className="error-pill">{profileError}</div>}

            <div>
              <label className="field-label" htmlFor="tp-rider-name">
                {t("yourName")}
              </label>
              <input
                id="tp-rider-name"
                type="text"
                className="text-input"
                placeholder={t("namePlaceholder")}
                value={profileName}
                onChange={(e) => setProfileName(e.target.value)}
                autoComplete="name"
              />
            </div>

            <div>
              <label className="field-label">{t("occupation")}</label>
              <div className="occ-pill-grid">
                {OCCUPATION_OPTIONS.map((occ) => (
                  <button
                    type="button"
                    key={occ.id}
                    className={`occ-pill ${profileOccupation === occ.id ? "selected" : ""}`}
                    onClick={() => setProfileOccupation(occ.id)}
                  >
                    {t(occ.labelKey)}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label className="field-label" htmlFor="tp-rider-age">
                {t("ageLabel")}
              </label>
              <input
                id="tp-rider-age"
                type="number"
                min={5}
                max={120}
                inputMode="numeric"
                className="text-input"
                placeholder={t("agePlaceholder")}
                value={profileAge}
                onChange={(e) => setProfileAge(e.target.value)}
              />
            </div>

            <label className="priority-check-row">
              <input
                type="checkbox"
                checked={profileNeedsPriority}
                onChange={(e) => setProfileNeedsPriority(e.target.checked)}
              />
              <span>{t("needPrioritySeating")}</span>
            </label>

            <button type="submit" className="cta-btn">
              {t("continueBtn")}
            </button>
          </form>
        </div>
      ) : activeView === "metro" && metroPageData ? (
        <div className="metro-page">
          <div className="metro-page-topbar">
            <button
              type="button"
              className="metro-back-btn"
              onClick={() => setActiveView("bus")}
            >
              <ArrowLeft size={16} />
              {t("back")}
            </button>
            <div className="header-actions">
              <span className="metro-brand-pill">
                <TrainFront size={14} />
                {t("nammaMetro")}
              </span>
              {langToggleBtn}
            </div>
          </div>

          <div className="metro-summary-card">
            <div className="metro-picker-grid">
              <div>
                <label className="field-label">{t("fromLabel")}</label>
                <StopAutocomplete
                  items={scopedFromMetroItems}
                  allItems={metroStationItems}
                  valueId={metroPageData.board_station}
                  excludeId={metroPageData.exit_station}
                  onSelect={(stationName) =>
                    handleMetroStationChange(stationName, metroPageData.exit_station)
                  }
                  lang={lang}
                  placeholder={t("searchStationPlaceholder")}
                  ariaLabel={t("searchStationPlaceholder")}
                  emptyHint={t("popularStationsHint")}
                  noResultsText={t("noMatchingStops")}
                  clearLabel={t("clearInput")}
                  mode="metro"
                  t={t}
                />
              </div>

              <div>
                <label className="field-label">{t("toLabel")}</label>
                <StopAutocomplete
                  items={scopedToMetroItems}
                  allItems={metroStationItems}
                  valueId={metroPageData.exit_station}
                  excludeId={metroPageData.board_station}
                  onSelect={(stationName) =>
                    handleMetroStationChange(metroPageData.board_station, stationName)
                  }
                  lang={lang}
                  placeholder={t("searchStationPlaceholder")}
                  ariaLabel={t("searchStationPlaceholder")}
                  emptyHint={t("popularStationsHint")}
                  noResultsText={t("noMatchingStops")}
                  clearLabel={t("clearInput")}
                  mode="metro"
                  t={t}
                />
              </div>
            </div>

            <div className="metro-map-accordion">
              <button
                type="button"
                className="metro-map-toggle-btn"
                onClick={() => setLineMapOpen((open) => !open)}
                aria-expanded={lineMapOpen}
              >
                <span className="metro-map-toggle-label">
                  <span className="metro-toggle-dots" aria-hidden="true">
                    <span className="metro-dot green" />
                    <span className="metro-dot purple" />
                    <span className="metro-dot yellow" />
                    <span className="metro-dot pink" />
                  </span>
                  <span>{t("viewMetroLineMap")}</span>
                </span>
                {lineMapOpen ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
              </button>

              {lineMapOpen && (
                <MetroRouteLineMap
                  activeLine={activeMetroLine}
                  onChangeLine={(ln) => {
                    setActiveMetroLine(ln);
                    setMetroLineScopePinned(true);
                  }}
                  greenStations={metroCatalog.green_line}
                  purpleStations={metroCatalog.purple_line}
                  yellowStations={metroCatalog.yellow_line}
                  pinkStations={metroCatalog.pink_line}
                  boardStation={metroPageData.board_station}
                  exitStation={metroPageData.exit_station}
                  activeRouteStations={metroPageData.stations || []}
                  tapStep={metroTapStep}
                  pendingFrom={pendingMetroFrom}
                  onStationTap={handleMetroMapTap}
                  embedded
                  lang={lang}
                  t={t}
                />
              )}
            </div>

            <div className="metro-summary-route">
              {formatStopName(metroPageData.board_station, lang)} →{" "}
              {formatStopName(metroPageData.exit_station, lang)}
            </div>
            <div className="metro-summary-meta">
              <span className="metro-line-pill">
                <span className={`metro-dot ${lineClassFor(metroPageData.board_line)}`} />
                {metroPageData.needs_interchange && (
                  <span className={`metro-dot ${lineClassFor(metroPageData.exit_line)}`} />
                )}
                <span>{formatLineSummary(metroPageData, lang)}</span>
              </span>
              <span className="metro-summary-fare">
                ~{metroPageData.eta_mins} {t("minsWord")} • ₹{metroPageData.fare}
              </span>
            </div>
          </div>

          <div className="metro-section-card">
            <button
              type="button"
              className="metro-dropdown-btn"
              onClick={() => setStationsOpen((open) => !open)}
              aria-expanded={stationsOpen}
            >
              <span>
                {t("stationByStationRoute")} ({(metroPageData.stations || []).length}{" "}
                {t("stopsWord")})
              </span>
              {stationsOpen ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
            </button>
            {stationsOpen && <MetroStationTrail metro={metroPageData} lang={lang} t={t} />}
          </div>

          {metroToast && <div className="metro-toast-pill">{metroToast}</div>}

          <button
            type="button"
            className="btn-metro-primary"
            onClick={handleOpenOfficialMetroApp}
            disabled={loading}
          >
            <ExternalLink size={16} />
            {t("openMetroApp")}
          </button>
        </div>
      ) : (
        <>
          <header className="header-bar">
            <div className="header-left-brand">
              <Bus size={20} color="#2563eb" />
              <h1 className="brand-title">TransitPulse</h1>
              <span
                className={`live-dot ${wsLive ? "" : "offline"}`}
                title={wsLive ? "Live" : "Syncing"}
                aria-label={wsLive ? "Live" : "Syncing"}
              />
            </div>
            <div className="header-actions">{langToggleBtn}</div>
          </header>

          {error && <div className="error-pill">{error}</div>}
          {notice && <div className="notice-pill">{notice}</div>}

          {boardedMsg ? (
        <div className="card" style={{ textAlign: "center", padding: "28px 20px" }}>
          <TicketCheck size={44} color="#059669" style={{ margin: "0 auto" }} />
          <div style={{ fontSize: "1.18rem", fontWeight: 700, color: "var(--text)" }}>{t("youAreOnBoard")}</div>
          <div style={{ fontSize: "0.92rem", color: "var(--muted)" }}>{boardedMsg}</div>
          <button
            type="button"
            className="cta-btn"
            onClick={() => {
              setBoardedMsg(null);
              setNotice(null);
            }}
          >
            {t("requestAnotherBus")}
          </button>
        </div>
      ) : activeStatus ? (
        (() => {
          const busLabel =
            activeStatus.assigned_bus_number ||
            activeStatus.incoming_bus?.reg_no ||
            "BMTC";
          const liveEta =
            activeStatus.eta_minutes ??
            activeStatus.incoming_bus?.eta_minutes ??
            3;
          const origDisplay = formatStopName(
            activeStatus.origin_name || activeStatus.origin_stop_id,
            lang
          );
          const destDisplay = formatStopName(
            activeStatus.dest_name || activeStatus.dest_stop_id,
            lang
          );
          const prioLabel = t(PRIORITY_TEXT_KEYS[activeStatus.priority_type] || "prioStandard");
          const isArrived =
            activeStatus.status === "ARRIVED" ||
            (activeStatus.status === "DISPATCHED" && Boolean(activeStatus.bus_at_pickup));

          if (activeStatus.status === "BOARDED") {
            return (
              <div className="onboard-card">
                <TicketCheck size={44} color="#059669" style={{ margin: "0 auto" }} />
                <span className="status-badge-green">{t("onBoardBadge")}</span>
                <div style={{ fontSize: "1.18rem", fontWeight: 700, color: "var(--text)" }}>
                  {t("onboardBus")} ({busLabel}) → {destDisplay}
                </div>
                <div style={{ fontSize: "0.9rem", color: "var(--muted)" }}>
                  {t("pickedUpFrom")} {origDisplay}. {t("haveSafeTrip")}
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
                  {t("finishRide")}
                </button>
              </div>
            );
          }

          if (isArrived) {
            return (
              <>
                <div className="arrived-card">
                  <span className="status-badge-green">{t("busArrivedBadge")}</span>
                  <div style={{ fontSize: "1.18rem", fontWeight: 700, color: "var(--text)" }}>
                    {t("busWord")} {busLabel} — {origDisplay} {t("hasArrivedAt")}!
                  </div>
                  <div style={{ fontSize: "0.95rem", fontWeight: 600, color: "var(--muted)" }}>
                    {t("didYouBoard")}
                  </div>
                  <div className="timer-stop-label">
                    {t("destinationLabel")}: {destDisplay}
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
                    {t("yesBoarded")}
                  </button>
                  <button
                    type="button"
                    className="btn-cancel"
                    onClick={() => handleConfirmBoarding(false)}
                    disabled={loading}
                  >
                    {t("noStillWaiting")}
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
                    <span className="status-badge-green">{t("busDispatchedBadge")}</span>
                    <span className="dispatched-timer">
                      {formatStopwatch(activeStatus.wait_seconds)}
                    </span>
                  </div>
                  <div style={{ fontSize: "1.22rem", fontWeight: 800, color: "var(--text)" }}>
                    {t("busWord")} {busLabel} {t("busDispatchedTitle")}
                  </div>
                  <div style={{ fontSize: "0.95rem", fontWeight: 600, color: "var(--emerald)" }}>
                    {t("headingTo")} {origDisplay} • {t("liveEta")}: ~{liveEta} {t("minShort")}
                  </div>
                  <div className="timer-stop-label" style={{ marginTop: 4 }}>
                    {origDisplay} → {destDisplay}
                  </div>
                  <div className="status-line" style={{ marginTop: 4 }}>
                    #{activeStatus.queue_position || 1} {t("inLine")} • {prioLabel}
                  </div>
                </div>

                <button
                  type="button"
                  className="btn-cancel"
                  onClick={handleCancelRequest}
                  disabled={loading}
                >
                  {t("cancelRequest")}
                </button>
              </>
            );
          }

          return (
            <>
              <div className="timer-card">
                <div className="timer-stop-label">
                  {t("waitingAt")} {origDisplay} → {destDisplay}
                </div>
                <div className="timer-digits">{formatStopwatch(activeStatus.wait_seconds)}</div>
                <div style={{ fontSize: "0.88rem", fontWeight: 600, color: "var(--muted)" }}>
                  {t("searchingBus")}
                </div>
                <div className="status-line">
                  #{activeStatus.queue_position || 1} {t("inLine")} • {prioLabel}
                </div>
              </div>

              {activeStatus.incoming_bus && (
                <div className="bus-eta-card">
                  <div style={{ fontSize: "0.78rem", fontWeight: 700, color: "var(--muted)" }}>
                    {t("nearestScheduledBus")}
                  </div>
                  <div style={{ fontSize: "1rem", fontWeight: 700, color: "var(--text)" }}>
                    {t("busWord")} {activeStatus.incoming_bus.reg_no} {t("arrivingIn")} ~
                    {activeStatus.incoming_bus.eta_minutes} {t("minShort")} (
                    {activeStatus.incoming_bus.available_seats} {t("seatsFree")})
                  </div>
                  <div style={{ fontSize: "0.82rem", color: "var(--muted)" }}>
                    {t("routeWord")} {activeStatus.incoming_bus.route_code}
                  </div>
                </div>
              )}

              <button
                type="button"
                className="btn-cancel"
                onClick={handleCancelRequest}
                disabled={loading}
              >
                {t("cancelRequest")}
              </button>
            </>
          );
        })()
      ) : (
        <form className="card" onSubmit={handleRequestBus}>
          <div>
            <label className="field-label">{t("fromLabel")}</label>
            <StopAutocomplete
              items={busStopItems}
              valueId={originStopId}
              excludeId={destStopId}
              onSelect={(sid) => handleOriginChange(sid)}
              lang={lang}
              placeholder={t("searchStopPlaceholder")}
              ariaLabel={t("selectPickupStop")}
              emptyHint={t("popularStopsHint")}
              noResultsText={t("noMatchingStops")}
              clearLabel={t("clearInput")}
              waitingWord={t("waitingCountWord")}
              mode="bus"
              t={t}
            />
            <button
              type="button"
              className="gps-btn"
              onClick={handleUseLocation}
              disabled={locating}
            >
              <LocateFixed size={15} />
              {locating ? t("findingStop") : t("useLocation")}
            </button>
          </div>

          <div className="stop-swap-divider">
            <span className="stop-swap-line" />
            <button
              type="button"
              className="stop-swap-btn"
              onClick={handleSwapStops}
              title={t("swapStopsTitle")}
              aria-label={t("swapStopsTitle")}
            >
              <ArrowUpDown size={14} />
            </button>
            <span className="stop-swap-line" />
          </div>

          <div>
            <label className="field-label">{t("toLabel")}</label>
            <StopAutocomplete
              items={destBusStopItems}
              allItems={busStopItems}
              valueId={destStopId}
              excludeId={originStopId}
              onSelect={(sid) => setDestStopId(sid)}
              lang={lang}
              placeholder={t("searchStopPlaceholder")}
              ariaLabel={t("selectDestination")}
              emptyHint={t("popularStopsHint")}
              noResultsText={t("noMatchingStops")}
              clearLabel={t("clearInput")}
              waitingWord={t("waitingCountWord")}
              mode="bus"
              t={t}
            />
          </div>

          <button type="submit" className="cta-btn" disabled={loading || stops.length < 2}>
            <Navigation size={17} />
            {loading ? t("requesting") : t("requestBus")}
          </button>
        </form>
      )}
        </>
      )}

      {showBottomDock && (
        <div
          className={`bottom-metro-dock ${
            showBottomMetroPill ? "with-metro" : "profile-only"
          }`}
        >
          {showBottomMetroPill && (
            <button
              type="button"
              className="bottom-metro-btn"
              onClick={() => openMetroPage(bottomMetroOption)}
            >
              <span className="bottom-metro-left">
                <TrainFront size={16} />
                <span>
                  {t("metroAlternative")} • ~{bottomMetroOption.eta_mins}
                  {t("minShort")} • ₹{bottomMetroOption.fare}
                </span>
              </span>
            </button>
          )}
          <button
            type="button"
            className="profile-fab-btn"
            onClick={() => setProfileModalOpen(true)}
            title={t("profileTitle")}
            aria-label={t("profileTitle")}
          >
            <User size={17} />
          </button>
        </div>
      )}

      {profileModalOpen && user && (
        <div
          className="profile-modal-backdrop"
          onClick={() => setProfileModalOpen(false)}
          role="presentation"
        >
          <div
            className="profile-modal-card"
            onClick={(e) => e.stopPropagation()}
            role="dialog"
            aria-modal="true"
            aria-label={t("profileTitle")}
          >
            <div className="profile-modal-header">
              <div className="profile-modal-title-wrap">
                <span className="profile-modal-avatar">
                  <User size={16} />
                </span>
                <h2 className="profile-modal-title">{t("profileTitle")}</h2>
              </div>
            </div>

            <div className="profile-detail-list">
              <div className="profile-detail-row">
                <span className="profile-detail-label">{t("nameLabel")}</span>
                <span className="profile-detail-value">{user.name}</span>
              </div>
              <div className="profile-detail-row">
                <span className="profile-detail-label">{t("occupation")}</span>
                <span className="profile-detail-value">{t(profileOccKey)}</span>
              </div>
              <div className="profile-detail-row">
                <span className="profile-detail-label">{t("ageLabel")}</span>
                <span className="profile-detail-value">{user.age}</span>
              </div>
              <div className="profile-detail-row">
                <span className="profile-detail-label">{t("priorityStatusLabel")}</span>
                <span className="profile-tier-pill">{t(profileTierKey)}</span>
              </div>
              <div className="profile-detail-row">
                <span className="profile-detail-label">{t("themeLabel")}</span>
                <div className="theme-segmented" role="group" aria-label={t("themeLabel")}>
                  <button
                    type="button"
                    className={`theme-seg-btn ${theme === "light" ? "active" : ""}`}
                    onClick={() => setTheme("light")}
                  >
                    {t("themeLight")}
                  </button>
                  <button
                    type="button"
                    className={`theme-seg-btn ${theme === "dark" ? "active" : ""}`}
                    onClick={() => setTheme("dark")}
                  >
                    {t("themeDark")}
                  </button>
                </div>
              </div>
            </div>

            <div className="profile-modal-actions">
              <button
                type="button"
                className="btn-profile-edit"
                onClick={handleOpenProfileEditor}
              >
                {t("editProfile")}
              </button>
              <button
                type="button"
                className="btn-profile-close"
                onClick={() => setProfileModalOpen(false)}
              >
                {t("closeBtn")}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
