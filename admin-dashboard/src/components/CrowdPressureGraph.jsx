import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Check, Crosshair, Minus, Plus, RotateCcw, X } from "lucide-react";

const WIDTH = 880;
const HEIGHT = 520;
const MIN_SCALE = 0.6;
const MAX_SCALE = 4.0;
const LOD_DETAIL_ZOOM = 1.3;

// Major Bengaluru transit hubs/interchanges visible at default overview zoom (< 1.3x)
const MAJOR_HUB_IDS = new Set([
  "STP_MAJ",
  "STP_YPR",
  "STP_HBL",
  "STP_KRP",
  "STP_WFD",
  "STP_IND",
  "STP_MGR",
  "STP_SHV",
  "STP_BSK",
  "STP_JYN",
  "STP_SLK",
  "STP_ECY",
  "STP_KNG",
  "STP_VJN",
]);

function clamp(val, min, max) {
  return Math.min(max, Math.max(min, val));
}

function buildPolylinePoints(stopIds, stopMap) {
  return stopIds
    .map((sid) => stopMap[sid])
    .filter(Boolean)
    .map((s) => `${s.graph_x},${s.graph_y}`)
    .join(" ");
}

function formatMoveHeadline(rec, stopMap) {
  const stopNames = (rec.proposed_stops || []).map((id) => stopMap[id]?.name).filter(Boolean);
  const pickupStop =
    stopMap[rec.corridor_origin_id]?.name || stopNames[1] || stopNames[0] || `Route ${rec.to_route_code}`;
  return `Send Bus ${rec.reg_no} to ${pickupStop}`;
}

function formatMoveSubtitle(rec, stopMap, busById) {
  const stopNames = (rec.proposed_stops || []).map((id) => stopMap[id]?.name).filter(Boolean);
  const originName =
    stopMap[rec.corridor_origin_id]?.name || stopNames[1] || stopNames[0] || "";
  const destName =
    stopMap[rec.corridor_dest_id]?.name ||
    (stopNames.length > 1 ? stopNames[stopNames.length - 1] : "");

  const corridorPart =
    originName && destName && originName !== destName
      ? `${originName} → ${destName}`
      : originName || `Route ${rec.to_route_code}`;

  let distPart = "";
  const featDist = rec.ml_features?.distance_to_origin;
  if (Number.isFinite(Number(featDist))) {
    distPart = `${Number(featDist).toFixed(1)} km away`;
  } else if (rec.ml_reason) {
    const m = String(rec.ml_reason).match(/([\d.]+)\s*km\b/i);
    if (m) distPart = `${m[1]} km away`;
  }

  let seatsPart = "";
  const bus = busById[rec.bus_id];
  if (bus && Number.isFinite(Number(bus.capacity))) {
    const freeSeats = Math.max(0, Number(bus.capacity) - Number(bus.sensor_occupancy || 0));
    seatsPart = `${freeSeats} seats free`;
  } else if (rec.ml_reason) {
    const m = String(rec.ml_reason).match(/(\d+)\s*seats free/i);
    if (m) seatsPart = `${m[1]} seats free`;
  }

  const seniorCnt = Number(rec.senior_count ?? 0);
  const studentCnt = Number(rec.student_count ?? 0);
  const generalCnt = Number(rec.general_count ?? 0);
  const totalWaiting = Number(rec.waiting_count ?? seniorCnt + studentCnt + generalCnt);

  const tierParts = [];
  if (seniorCnt > 0) tierParts.push(`${seniorCnt} Senior`);
  if (studentCnt > 0) tierParts.push(`${studentCnt} Student`);
  if (generalCnt > 0) tierParts.push(`${generalCnt} General`);

  const waitingPart =
    totalWaiting > 0
      ? tierParts.length > 0
        ? `${totalWaiting} waiting (${tierParts.join(", ")})`
        : `${totalWaiting} waiting`
      : "";

  return [corridorPart, distPart, seatsPart, waitingPart].filter(Boolean).join(" • ");
}

export default function CrowdPressureGraph({
  stops,
  edges,
  buses,
  routes,
  recommendations,
  onDecide,
  submittingId,
  theme = "light",
}) {
  const pendingRecs = useMemo(
    () => (recommendations || []).filter((r) => r.admin_decision === "PENDING"),
    [recommendations]
  );
  const topPickId = pendingRecs[0]?.rec_id || pendingRecs[0]?.id || null;

  const [selectedBusId, setSelectedBusId] = useState(
    pendingRecs[0]?.bus_id || buses[0]?.bus_id || null
  );
  const [selectedStopId, setSelectedStopId] = useState(null);
  const [hoveredStopId, setHoveredStopId] = useState(null);
  const [inspectMode, setInspectMode] = useState(null); // "stop" | "bus" | null

  // Interactive Pan & Zoom state
  const [view, setView] = useState({ scale: 1, tx: 0, ty: 0 });
  const [isDragging, setIsDragging] = useState(false);
  const [smoothAnim, setSmoothAnim] = useState(false);

  const viewportRef = useRef(null);
  const svgRef = useRef(null);
  const viewRef = useRef(view);
  const dragRef = useRef(null);
  const suppressBgClickRef = useRef(false);
  const lastTopRecRef = useRef(null);

  useEffect(() => {
    viewRef.current = view;
  }, [view]);

  // Automatically highlight newly arrived PENDING recommendation on the map
  useEffect(() => {
    if (topPickId && topPickId !== lastTopRecRef.current) {
      lastTopRecRef.current = topPickId;
      if (pendingRecs[0]?.bus_id) {
        setSelectedBusId(pendingRecs[0].bus_id);
        setSelectedStopId(null);
        setInspectMode("bus");
      }
    }
  }, [topPickId, pendingRecs]);

  // Native non-passive wheel listener for smooth cursor-centered zoom / pinch-to-zoom
  useEffect(() => {
    const el = viewportRef.current;
    if (!el) return;

    const handleWheel = (e) => {
      e.preventDefault();
      const svgEl = svgRef.current;
      if (!svgEl) return;

      const rect = svgEl.getBoundingClientRect();
      if (!rect.width || !rect.height) return;

      const svgX = ((e.clientX - rect.left) / rect.width) * WIDTH;
      const svgY = ((e.clientY - rect.top) / rect.height) * HEIGHT;
      const zoomIntensity = e.ctrlKey ? 0.012 : 0.0022;
      const factor = Math.exp(-e.deltaY * zoomIntensity);

      setSmoothAnim(false);
      setView((curr) => {
        const nextScale = clamp(curr.scale * factor, MIN_SCALE, MAX_SCALE);
        if (Math.abs(nextScale - curr.scale) < 0.0005) return curr;
        const worldX = (svgX - curr.tx) / curr.scale;
        const worldY = (svgY - curr.ty) / curr.scale;
        return {
          scale: nextScale,
          tx: svgX - worldX * nextScale,
          ty: svgY - worldY * nextScale,
        };
      });
    };

    el.addEventListener("wheel", handleWheel, { passive: false });
    return () => el.removeEventListener("wheel", handleWheel);
  }, []);

  const zoomAtPoint = useCallback((targetScale, worldX, worldY, animate = true) => {
    const nextScale = clamp(targetScale, MIN_SCALE, MAX_SCALE);
    setSmoothAnim(animate);
    setView({
      scale: nextScale,
      tx: WIDTH / 2 - worldX * nextScale,
      ty: HEIGHT / 2 - worldY * nextScale,
    });
  }, []);

  const zoomByFactor = useCallback((factor) => {
    const curr = viewRef.current;
    const centerWorldX = (WIDTH / 2 - curr.tx) / curr.scale;
    const centerWorldY = (HEIGHT / 2 - curr.ty) / curr.scale;
    zoomAtPoint(curr.scale * factor, centerWorldX, centerWorldY, true);
  }, [zoomAtPoint]);

  const resetView = useCallback(() => {
    setSmoothAnim(true);
    setView({ scale: 1, tx: 0, ty: 0 });
  }, []);

  const stopMap = useMemo(
    () => Object.fromEntries((stops || []).map((s) => [s.stop_id, s])),
    [stops]
  );
  const busById = useMemo(
    () => Object.fromEntries((buses || []).map((b) => [b.bus_id, b])),
    [buses]
  );
  const routeCodeById = useMemo(
    () => Object.fromEntries((routes || []).map((r) => [r.route_id, r.route_code])),
    [routes]
  );

  const selectedBus = busById[selectedBusId] || buses[0] || null;
  const selectedStop = selectedStopId ? stopMap[selectedStopId] || null : null;

  const focusSelected = useCallback(() => {
    if (inspectMode === "stop" && selectedStop) {
      zoomAtPoint(Math.max(2.1, viewRef.current.scale), selectedStop.graph_x, selectedStop.graph_y, true);
      return;
    }
    if (selectedBus) {
      const s1 = stopMap[selectedBus.current_stop_id];
      const s2 = stopMap[selectedBus.next_stop_id] || s1;
      if (s1 && s2) {
        const p = clamp(selectedBus.segment_progress || 0, 0, 1);
        const bx = s1.graph_x + (s2.graph_x - s1.graph_x) * p;
        const by = s1.graph_y + (s2.graph_y - s1.graph_y) * p;
        zoomAtPoint(Math.max(2.1, viewRef.current.scale), bx, by, true);
      }
    }
  }, [inspectMode, selectedStop, selectedBus, stopMap, zoomAtPoint]);

  const handlePointerDown = (e) => {
    if (e.button !== 0) return;
    if (e.target.closest(".map-controls-overlay") || e.target.closest(".map-inspect-card")) {
      return;
    }
    dragRef.current = {
      pointerId: e.pointerId,
      startX: e.clientX,
      startY: e.clientY,
      startTx: viewRef.current.tx,
      startTy: viewRef.current.ty,
      moved: false,
    };
  };

  const handlePointerMove = (e) => {
    const drag = dragRef.current;
    if (!drag || drag.pointerId !== e.pointerId) return;

    const dxPx = e.clientX - drag.startX;
    const dyPx = e.clientY - drag.startY;
    if (!drag.moved && Math.hypot(dxPx, dyPx) > 4) {
      drag.moved = true;
      suppressBgClickRef.current = true;
      setSmoothAnim(false);
      setIsDragging(true);
      try {
        e.currentTarget.setPointerCapture(e.pointerId);
      } catch {
        // ignore if unavailable
      }
    }

    if (drag.moved && svgRef.current) {
      const rect = svgRef.current.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      const dxSvg = dxPx * (WIDTH / rect.width);
      const dySvg = dyPx * (HEIGHT / rect.height);
      setView((curr) => ({
        ...curr,
        tx: drag.startTx + dxSvg,
        ty: drag.startTy + dySvg,
      }));
    }
  };

  const endPointerDrag = (e) => {
    const drag = dragRef.current;
    if (!drag || drag.pointerId !== e.pointerId) return;
    dragRef.current = null;
    setIsDragging(false);
    if (drag.moved) {
      setTimeout(() => {
        suppressBgClickRef.current = false;
      }, 60);
    }
  };

  // Compute connected stops, routes, edges, and buses for inspection highlighting
  const connectionHighlight = useMemo(() => {
    if (inspectMode === "stop" && selectedStop) {
      const connectedRoutes = (routes || []).filter(
        (rt) => Array.isArray(rt.ordered_stop_ids) && rt.ordered_stop_ids.includes(selectedStop.stop_id)
      );
      const routeIds = new Set(connectedRoutes.map((r) => r.route_id));
      const routeCodes = new Set(connectedRoutes.map((r) => r.route_code));
      const stopIds = new Set([selectedStop.stop_id]);
      for (const rt of connectedRoutes) {
        for (const sid of rt.ordered_stop_ids || []) stopIds.add(sid);
      }
      const busIds = new Set();
      for (const b of buses || []) {
        const bStops = b.stops || b.expected_route_stops || [];
        if (
          routeIds.has(b.assigned_route_id) ||
          b.current_stop_id === selectedStop.stop_id ||
          b.next_stop_id === selectedStop.stop_id ||
          bStops.includes(selectedStop.stop_id)
        ) {
          busIds.add(b.bus_id);
        }
      }
      return { active: true, stopIds, routeCodes, busIds, connectedRoutes };
    }

    if (inspectMode === "bus" && selectedBus) {
      const stopIds = new Set([
        selectedBus.current_stop_id,
        selectedBus.next_stop_id,
        ...(selectedBus.past_route_stops || []),
        ...(selectedBus.expected_route_stops || []),
        ...(selectedBus.proposed_route_stops || []),
        ...(selectedBus.stops || []),
      ].filter(Boolean));
      const code = selectedBus.route_code || routeCodeById[selectedBus.assigned_route_id];
      const routeCodes = new Set(code ? [code] : []);
      return {
        active: true,
        stopIds,
        routeCodes,
        busIds: new Set([selectedBus.bus_id]),
        connectedRoutes: [],
      };
    }

    return {
      active: false,
      stopIds: new Set(),
      routeCodes: new Set(),
      busIds: new Set(),
      connectedRoutes: [],
    };
  }, [inspectMode, selectedStop, selectedBus, routes, buses, routeCodeById]);

  const pastIds = selectedBus?.past_route_stops || [];
  const expectedIds = selectedBus
    ? [selectedBus.current_stop_id, ...(selectedBus.expected_route_stops || [])].filter(Boolean)
    : [];
  const proposedIds = selectedBus?.proposed_route_stops || [];

  const pastPts = pastIds.length > 1 ? buildPolylinePoints(pastIds, stopMap) : "";
  const expectedPts = expectedIds.length > 1 ? buildPolylinePoints(expectedIds, stopMap) : "";
  const proposedPts = proposedIds.length > 1 ? buildPolylinePoints(proposedIds, stopMap) : "";

  const isDark = theme === "dark";
  const mapBg = isDark ? "#0f172a" : "#f8fafc";
  const gridColor = isDark ? "#1e293b" : "#e2e8f0";
  const roadColor = isDark ? "#475569" : "#cbd5e1";
  const roadHiColor = isDark ? "#38bdf8" : "#2563eb";
  const labelColor = isDark ? "#f1f5f9" : "#0f172a";
  const nodeRing = isDark ? "#0f172a" : "#ffffff";

  // Smooth inverse scaling so labels/badges remain readable from 0.6x to 4.0x
  const invScale = 1 / view.scale;
  const labelInvScale = clamp(Math.pow(invScale, 0.88), 0.28, 1.35);
  const nodeRadiusScale = clamp(Math.pow(invScale, 0.65), 0.42, 1.25);

  // De-overlap nearby bus pills with tiny radial offsets in screen-consistent units
  const positionedBuses = useMemo(() => {
    const raw = [];
    for (const bus of buses || []) {
      const s1 = stopMap[bus.current_stop_id];
      const s2 = stopMap[bus.next_stop_id] || s1;
      if (!s1 || !s2) continue;
      const p = clamp(bus.segment_progress || 0, 0, 1);
      const bx = s1.graph_x + (s2.graph_x - s1.graph_x) * p;
      const by = s1.graph_y + (s2.graph_y - s1.graph_y) * p;
      raw.push({ bus, bx, by });
    }

    const placed = [];
    const sepDist = 26 * labelInvScale;
    const stepRadius = 15 * labelInvScale;
    for (const item of raw) {
      let px = item.bx;
      let py = item.by;
      const nearbyCount = placed.filter(
        (other) => Math.hypot(other.px - px, other.py - py) < sepDist
      ).length;
      if (nearbyCount > 0) {
        const angle = ((nearbyCount - 1) * 1.15) - 0.6;
        const ring = Math.ceil(nearbyCount / 4);
        px += Math.cos(angle) * stepRadius * ring;
        py += Math.sin(angle) * stepRadius * ring;
      }
      placed.push({ ...item, px, py });
    }
    return placed;
  }, [buses, stopMap, labelInvScale]);

  const stopConnectedBuses = useMemo(() => {
    if (!selectedStop) return [];
    return (buses || []).filter((b) => connectionHighlight.busIds.has(b.bus_id));
  }, [selectedStop, buses, connectionHighlight.busIds]);

  return (
    <div className="map-stage">
      {/* 70% Interactive Pan & Zoom Map Canvas */}
      <div className="map-frame">
        <div
          ref={viewportRef}
          className={`map-viewport ${isDragging ? "dragging" : ""}`}
          onPointerDown={handlePointerDown}
          onPointerMove={handlePointerMove}
          onPointerUp={endPointerDrag}
          onPointerCancel={endPointerDrag}
          onClick={() => {
            if (suppressBgClickRef.current) return;
            if (inspectMode) {
              setInspectMode(null);
              setSelectedStopId(null);
            }
          }}
        >
          {/* Floating Overlay Controls */}
          <div className="map-controls-overlay" onClick={(e) => e.stopPropagation()}>
            <span className="map-zoom-badge">{view.scale.toFixed(1)}x</span>
            <button
              type="button"
              className="map-ctrl-btn"
              onClick={() => zoomByFactor(1.35)}
              title="Zoom In"
              aria-label="Zoom In"
            >
              <Plus size={15} />
            </button>
            <button
              type="button"
              className="map-ctrl-btn"
              onClick={() => zoomByFactor(1 / 1.35)}
              title="Zoom Out"
              aria-label="Zoom Out"
            >
              <Minus size={15} />
            </button>
            <button
              type="button"
              className="map-ctrl-btn map-ctrl-text"
              onClick={resetView}
              title="Fit all stops to screen"
            >
              <RotateCcw size={13} />
              <span>Reset</span>
            </button>
            {(selectedStop || selectedBus) && (
              <button
                type="button"
                className="map-ctrl-btn map-ctrl-text primary"
                onClick={focusSelected}
                title="Focus Selected"
              >
                <Crosshair size={13} />
                <span>Focus Selected</span>
              </button>
            )}
          </div>

          <svg
            ref={svgRef}
            viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
            className={`map-svg-bg ${smoothAnim ? "smooth-zoom" : ""}`}
            style={{ width: "100%", height: "100%", display: "block" }}
          >
            <g
              className={smoothAnim ? "map-transform-smooth" : ""}
              transform={`translate(${view.tx}, ${view.ty}) scale(${view.scale})`}
            >
              {[160, 320, 480, 640, 800].map((gx) => (
                <line
                  key={`gx-${gx}`}
                  x1={gx}
                  y1={0}
                  x2={gx}
                  y2={HEIGHT}
                  stroke={gridColor}
                  strokeWidth={invScale}
                />
              ))}
              {[110, 220, 330, 440].map((gy) => (
                <line
                  key={`gy-${gy}`}
                  x1={0}
                  y1={gy}
                  x2={WIDTH}
                  y2={gy}
                  stroke={gridColor}
                  strokeWidth={invScale}
                />
              ))}

              {/* Corridor Roads */}
              {edges.map((edge) => {
                const s1 = stopMap[edge.from_stop_id];
                const s2 = stopMap[edge.to_stop_id];
                if (!s1 || !s2) return null;
                const edgeRoutes = edge.routes || [];
                const isConnected =
                  !connectionHighlight.active ||
                  edgeRoutes.some((rc) => connectionHighlight.routeCodes.has(rc)) ||
                  (connectionHighlight.stopIds.has(edge.from_stop_id) &&
                    connectionHighlight.stopIds.has(edge.to_stop_id));
                const baseW = Math.min(6.5, Math.max(2.2, edge.flow_weight / 13));
                const strokeW = (edge.comm_failed ? 3.2 : baseW) * nodeRadiusScale;

                return (
                  <line
                    key={`${edge.from_stop_id}-${edge.to_stop_id}`}
                    x1={s1.graph_x}
                    y1={s1.graph_y}
                    x2={s2.graph_x}
                    y2={s2.graph_y}
                    stroke={
                      edge.comm_failed
                        ? "#e11d48"
                        : connectionHighlight.active && isConnected
                        ? roadHiColor
                        : roadColor
                    }
                    strokeOpacity={connectionHighlight.active ? (isConnected ? 0.92 : 0.14) : 0.85}
                    strokeWidth={strokeW}
                    className={edge.comm_failed ? "dash-anim" : ""}
                  />
                );
              })}

              {/* Selected Bus Route Path Overlays */}
              {(!connectionHighlight.active || inspectMode === "bus") && pastPts && (
                <polyline
                  points={pastPts}
                  fill="none"
                  stroke="#3b82f6"
                  strokeWidth={4.5 * nodeRadiusScale}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              )}
              {(!connectionHighlight.active || inspectMode === "bus") && expectedPts && (
                <polyline
                  points={expectedPts}
                  fill="none"
                  stroke={isDark ? "#94a3b8" : "#64748b"}
                  strokeWidth={3.6 * nodeRadiusScale}
                  strokeOpacity={0.78}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              )}
              {(!connectionHighlight.active || inspectMode === "bus") && proposedPts && (
                <polyline
                  points={proposedPts}
                  fill="none"
                  stroke="#10b981"
                  strokeWidth={4.8 * nodeRadiusScale}
                  className="dash-anim"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              )}

              {/* Stop Nodes */}
              {stops.map((stop) => {
                const isMajorHub = MAJOR_HUB_IDS.has(stop.stop_id);
                const isSelectedStop = inspectMode === "stop" && selectedStopId === stop.stop_id;
                const isHoveredStop = hoveredStopId === stop.stop_id;
                const isSurge = stop.surge_rate >= 0.65;
                const isFailed = stop.comm_status === "FAILED";
                const isConnectedStop =
                  !connectionHighlight.active || connectionHighlight.stopIds.has(stop.stop_id);

                const baseR = isMajorHub ? 12 : 8.5;
                const radius = Math.min(24, baseR + stop.waiting_count * 1.8) * nodeRadiusScale;

                const showLabel =
                  view.scale >= LOD_DETAIL_ZOOM ||
                  isMajorHub ||
                  isSelectedStop ||
                  isHoveredStop ||
                  stop.waiting_count > 0 ||
                  isSurge ||
                  isFailed ||
                  (connectionHighlight.active && isConnectedStop && inspectMode === "bus");

                const nodeColor = isFailed
                  ? "#e11d48"
                  : stop.waiting_count >= 5 || isSurge
                  ? "#e11d48"
                  : stop.waiting_count >= 3
                  ? "#f59e0b"
                  : "#10b981";

                return (
                  <g
                    key={stop.stop_id}
                    style={{
                      cursor: "pointer",
                      opacity: connectionHighlight.active && !isConnectedStop ? 0.22 : 1,
                      transition: "opacity 0.16s ease",
                    }}
                    onMouseEnter={() => setHoveredStopId(stop.stop_id)}
                    onMouseLeave={() => setHoveredStopId((curr) => (curr === stop.stop_id ? null : curr))}
                    onClick={(e) => {
                      e.stopPropagation();
                      if (suppressBgClickRef.current) return;
                      setSelectedStopId(stop.stop_id);
                      setInspectMode("stop");
                    }}
                    onDoubleClick={(e) => {
                      e.stopPropagation();
                      setSelectedStopId(stop.stop_id);
                      setInspectMode("stop");
                      zoomAtPoint(2.4, stop.graph_x, stop.graph_y, true);
                    }}
                  >
                    {isSurge && (
                      <circle
                        cx={stop.graph_x}
                        cy={stop.graph_y}
                        r={radius + 5 * nodeRadiusScale}
                        fill="none"
                        stroke="#e11d48"
                        strokeWidth={2.2 * nodeRadiusScale}
                        className="surge-pulse"
                      />
                    )}
                    {isSelectedStop && (
                      <circle
                        cx={stop.graph_x}
                        cy={stop.graph_y}
                        r={radius + 4.5 * nodeRadiusScale}
                        fill="none"
                        stroke="#38bdf8"
                        strokeWidth={2.5 * nodeRadiusScale}
                      />
                    )}
                    <circle
                      cx={stop.graph_x}
                      cy={stop.graph_y}
                      r={radius}
                      fill={nodeColor}
                      stroke={nodeRing}
                      strokeDasharray={isFailed ? "4 3" : undefined}
                      strokeWidth={2 * nodeRadiusScale}
                    />
                    {(isMajorHub || stop.waiting_count > 0 || view.scale >= LOD_DETAIL_ZOOM) && (
                      <g transform={`translate(${stop.graph_x}, ${stop.graph_y}) scale(${labelInvScale})`}>
                        <text
                          x={0}
                          y={3.5}
                          textAnchor="middle"
                          fill="#ffffff"
                          fontSize={10}
                          fontWeight={700}
                        >
                          {stop.waiting_count}
                        </text>
                      </g>
                    )}
                    {showLabel && (
                      <g
                        transform={`translate(${stop.graph_x}, ${
                          stop.graph_y - radius - 6 * labelInvScale
                        }) scale(${labelInvScale})`}
                      >
                        <text
                          x={0}
                          y={0}
                          textAnchor="middle"
                          fill={labelColor}
                          stroke={mapBg}
                          strokeWidth={3.5}
                          paintOrder="stroke"
                          strokeLinejoin="round"
                          fontSize={isMajorHub || isSelectedStop ? 11.5 : 10}
                          fontWeight={isMajorHub || isSelectedStop ? 700 : 600}
                        >
                          {stop.name}
                          {isFailed ? " (No Signal)" : ""}
                        </text>
                      </g>
                    )}
                  </g>
                );
              })}

              {/* Moving Buses */}
              {positionedBuses.map(({ bus, px, py }) => {
                const freeSeats = Math.max(0, bus.capacity - bus.sensor_occupancy);
                const isSel = inspectMode !== "stop" && selectedBus?.bus_id === bus.bus_id;
                const hasProposal = Boolean(bus.proposed_route_stops);
                const isConnectedBus =
                  !connectionHighlight.active || connectionHighlight.busIds.has(bus.bus_id);

                return (
                  <g
                    key={bus.bus_id}
                    className="bus-marker"
                    transform={`translate(${px}, ${py}) scale(${labelInvScale})`}
                    style={{
                      opacity: connectionHighlight.active && !isConnectedBus ? 0.2 : 1,
                      transition: "opacity 0.16s ease",
                    }}
                    onClick={(e) => {
                      e.stopPropagation();
                      if (suppressBgClickRef.current) return;
                      setSelectedBusId(bus.bus_id);
                      setSelectedStopId(null);
                      setInspectMode("bus");
                    }}
                  >
                    <rect
                      x={-25}
                      y={-12}
                      width={50}
                      height={22}
                      rx={7}
                      fill={hasProposal ? "#059669" : isDark ? "#334155" : "#0f172a"}
                      stroke={isSel ? "#38bdf8" : "#ffffff"}
                      strokeWidth={isSel ? 2.4 : 1.5}
                    />
                    <text x={0} y={2} textAnchor="middle" fill="#ffffff" fontSize={9.5} fontWeight={700}>
                      {bus.reg_no.slice(-3)} · {freeSeats}f
                    </text>
                  </g>
                );
              })}
            </g>
          </svg>

          {/* Clean Floating Inspection Card (Stop or Bus Details) */}
          {inspectMode === "stop" && selectedStop && (
            <div className="map-inspect-card" onClick={(e) => e.stopPropagation()}>
              <div className="map-inspect-head">
                <div>
                  <div className="map-inspect-title">{selectedStop.name}</div>
                  <div className="map-inspect-sub">
                    {selectedStop.area} • {selectedStop.waiting_count} waiting
                    {selectedStop.comm_status === "FAILED" ? " • Signal Lost" : ""}
                  </div>
                </div>
                <button
                  type="button"
                  className="map-inspect-close"
                  onClick={() => {
                    setInspectMode(null);
                    setSelectedStopId(null);
                  }}
                  aria-label="Close stop details"
                >
                  <X size={14} />
                </button>
              </div>
              <div className="map-inspect-chips">
                {connectionHighlight.connectedRoutes.map((rt) => (
                  <span key={rt.route_id} className="pill pill-blue">
                    {rt.route_code}
                  </span>
                ))}
                {stopConnectedBuses.slice(0, 4).map((b) => (
                  <button
                    type="button"
                    key={b.bus_id}
                    className="pill pill-green"
                    style={{ border: "none", cursor: "pointer" }}
                    onClick={() => {
                      setSelectedBusId(b.bus_id);
                      setSelectedStopId(null);
                      setInspectMode("bus");
                    }}
                  >
                    {b.reg_no.slice(-3)} ({Math.max(0, b.capacity - b.sensor_occupancy)}f)
                  </button>
                ))}
              </div>
            </div>
          )}

          {inspectMode === "bus" && selectedBus && (
            <div className="map-inspect-card" onClick={(e) => e.stopPropagation()}>
              <div className="map-inspect-head">
                <div>
                  <div className="map-inspect-title">
                    Bus {selectedBus.reg_no} •{" "}
                    {selectedBus.route_code ||
                      routeCodeById[selectedBus.assigned_route_id] ||
                      selectedBus.assigned_route_id}
                  </div>
                  <div className="map-inspect-sub">
                    {stopMap[selectedBus.current_stop_id]?.name || selectedBus.current_stop_id} →{" "}
                    {stopMap[selectedBus.next_stop_id]?.name || selectedBus.next_stop_id} •{" "}
                    {selectedBus.sensor_occupancy}/{selectedBus.capacity} onboard (
                    {Math.max(0, selectedBus.capacity - selectedBus.sensor_occupancy)} seats free)
                  </div>
                </div>
                <button
                  type="button"
                  className="map-inspect-close"
                  onClick={() => setInspectMode(null)}
                  aria-label="Close bus details"
                >
                  <X size={14} />
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Simple 3-Line Route Strip for Selected Bus */}
        {selectedBus && (
          <div className="route-strip">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 2, gap: 8, flexWrap: "wrap" }}>
              <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                <strong>
                  Bus {selectedBus.reg_no} •{" "}
                  {selectedBus.route_name ||
                    `Route ${routeCodeById[selectedBus.assigned_route_id] || selectedBus.assigned_route_id}`}
                </strong>
                {(selectedBus.dispatch_assignment ||
                  selectedBus.status === "REROUTED" ||
                  selectedBus.status === "SHORT_TURN") && (
                  <span className="pill pill-green">Rerouted</span>
                )}
              </div>
              <span style={{ color: "var(--muted)", fontSize: "0.78rem" }}>
                {selectedBus.free_seats} seats open
              </span>
            </div>
            <div>
              <span style={{ color: "var(--muted)", fontWeight: 600 }}>Visited: </span>
              {selectedBus.past_route_stops.map((id) => stopMap[id]?.name || id).join(" → ")}
            </div>
            <div>
              <span style={{ color: "var(--muted)", fontWeight: 600 }}>Current Path: </span>
              {(selectedBus.dispatch_assignment && selectedBus.stops
                ? selectedBus.stops
                : selectedBus.current_path || selectedBus.expected_route_stops
              )
                .map((id) => stopMap[id]?.name || id)
                .join(" → ")}
            </div>
            {selectedBus.proposed_route_stops && (
              <div>
                <span style={{ color: "var(--emerald)", fontWeight: 600 }}>New Path if Approved: </span>
                {selectedBus.proposed_route_stops.map((id) => stopMap[id]?.name || id).join(" → ")}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Floating Right-Hand Drawer */}
      <div className="drawer-card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <h3 style={{ margin: 0, fontSize: "1rem", fontWeight: 700 }}>Suggested Bus Moves</h3>
          {pendingRecs.length > 0 && (
            <span className="pill pill-blue">{pendingRecs.length} ready</span>
          )}
        </div>

        {pendingRecs.length === 0 ? (
          <p style={{ margin: 0, fontSize: "0.86rem", color: "var(--muted)", lineHeight: 1.55 }}>
            All routes look balanced. New passenger requests will appear here automatically.
          </p>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 12, maxHeight: 540, overflowY: "auto" }}>
            {pendingRecs.map((rec) => {
              const id = rec.rec_id || rec.id;
              const isTop = id === topPickId;
              const isBusy = submittingId === id;

              return (
                <div
                  key={id}
                  className={`move-card ${isTop ? "top" : ""}`}
                  onClick={() => {
                    setSelectedBusId(rec.bus_id);
                    setSelectedStopId(null);
                    setInspectMode("bus");
                  }}
                  style={{ cursor: "pointer" }}
                >
                  <div style={{ fontSize: "0.94rem", fontWeight: 700, lineHeight: 1.4 }}>
                    {formatMoveHeadline(rec, stopMap)}
                  </div>

                  <div style={{ fontSize: "0.8rem", color: "var(--muted)", lineHeight: 1.45 }}>
                    {formatMoveSubtitle(rec, stopMap, busById)}
                  </div>

                  <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                    <button
                      type="button"
                      className="btn-primary"
                      style={{ flex: 1 }}
                      disabled={isBusy}
                      onClick={(e) => {
                        e.preventDefault();
                        e.stopPropagation();
                        onDecide(id, "ACCEPTED", rec.reg_no);
                      }}
                    >
                      <Check size={15} />
                      {isBusy ? "Sending..." : "Approve"}
                    </button>
                    <button
                      type="button"
                      className="skip-link"
                      disabled={isBusy}
                      onClick={(e) => {
                        e.preventDefault();
                        e.stopPropagation();
                        onDecide(id, "DECLINED", rec.reg_no);
                      }}
                    >
                      Decline
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
