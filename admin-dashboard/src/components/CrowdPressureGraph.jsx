import React, { useEffect, useRef, useState } from "react";
import { Check, Sparkles } from "lucide-react";

const WIDTH = 880;
const HEIGHT = 520;

function buildPolylinePoints(stopIds, stopMap) {
  return stopIds
    .map((sid) => stopMap[sid])
    .filter(Boolean)
    .map((s) => `${s.graph_x},${s.graph_y}`)
    .join(" ");
}

function formatMoveHeadline(rec, stopMap) {
  const stopNames = (rec.proposed_stops || []).map((id) => stopMap[id]?.name).filter(Boolean);
  const destStop = stopNames[1] || stopNames[0] || `Route ${rec.to_route_code}`;
  return `Send Bus ${rec.reg_no} to ${destStop}`;
}

function getPriorityBadgeStyle(pct) {
  if (pct >= 80) return { cls: "pill-urgent", label: `${Math.round(pct)}% Urgent` };
  if (pct >= 60) return { cls: "pill-orange", label: `${Math.round(pct)}% High` };
  return { cls: "pill-amber", label: `${Math.round(pct)}% Priority` };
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
  // Show all PENDING recommendations directly from backend (newest first)
  const pendingRecs = recommendations.filter((r) => r.admin_decision === "PENDING");
  const topPickId = pendingRecs[0]?.rec_id || pendingRecs[0]?.id || null;

  const [selectedBusId, setSelectedBusId] = useState(
    pendingRecs[0]?.bus_id || buses[0]?.bus_id || null
  );
  const [showMetroLines, setShowMetroLines] = useState(false);
  const lastTopRecRef = useRef(null);

  // Automatically highlight newly arrived PENDING recommendation on the map
  useEffect(() => {
    if (topPickId && topPickId !== lastTopRecRef.current) {
      lastTopRecRef.current = topPickId;
      if (pendingRecs[0]?.bus_id) {
        setSelectedBusId(pendingRecs[0].bus_id);
      }
    }
  }, [topPickId, pendingRecs]);

  const stopMap = Object.fromEntries(stops.map((s) => [s.stop_id, s]));
  const routeCodeById = Object.fromEntries((routes || []).map((r) => [r.route_id, r.route_code]));
  const selectedBus = buses.find((b) => b.bus_id === selectedBusId) || buses[0];

  const pastIds = selectedBus?.past_route_stops || [];
  const expectedIds = selectedBus
    ? [selectedBus.current_stop_id, ...(selectedBus.expected_route_stops || [])].filter(Boolean)
    : [];
  const proposedIds = selectedBus?.proposed_route_stops || [];

  const pastPts = pastIds.length > 1 ? buildPolylinePoints(pastIds, stopMap) : "";
  const expectedPts = expectedIds.length > 1 ? buildPolylinePoints(expectedIds, stopMap) : "";
  const proposedPts = proposedIds.length > 1 ? buildPolylinePoints(proposedIds, stopMap) : "";
  const purpleMetroPts = showMetroLines
    ? buildPolylinePoints(["STP_MAJ", "STP_IND"], stopMap)
    : "";
  const greenMetroPts = showMetroLines
    ? buildPolylinePoints(["STP_MAJ", "STP_BSG", "STP_JYN", "STP_BSK"], stopMap)
    : "";

  const isDark = theme === "dark";
  const gridColor = isDark ? "#1e293b" : "#e2e8f0";
  const roadColor = isDark ? "#475569" : "#cbd5e1";
  const labelColor = isDark ? "#f1f5f9" : "#0f172a";
  const nodeRing = isDark ? "#0f172a" : "#ffffff";

  return (
    <div className="map-stage">
      {/* 70% Full-Bleed Map Canvas */}
      <div className="map-frame" style={{ position: "relative" }}>
        <button
          type="button"
          className={`metro-map-toggle ${showMetroLines ? "active" : ""}`}
          aria-pressed={showMetroLines}
          onClick={() => setShowMetroLines((prev) => !prev)}
        >
          Show Metro Lines
        </button>
        <svg
          viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
          className="map-svg-bg"
          style={{ width: "100%", height: "auto", display: "block" }}
        >
          {[160, 320, 480, 640, 800].map((gx) => (
            <line key={`gx-${gx}`} x1={gx} y1={0} x2={gx} y2={HEIGHT} stroke={gridColor} strokeWidth={1} />
          ))}
          {[110, 220, 330, 440].map((gy) => (
            <line key={`gy-${gy}`} x1={0} y1={gy} x2={WIDTH} y2={gy} stroke={gridColor} strokeWidth={1} />
          ))}

          {/* Corridor Roads */}
          {edges.map((edge) => {
            const s1 = stopMap[edge.from_stop_id];
            const s2 = stopMap[edge.to_stop_id];
            if (!s1 || !s2) return null;
            const strokeW = Math.min(8, Math.max(2.5, edge.flow_weight / 11));
            return (
              <line
                key={`${edge.from_stop_id}-${edge.to_stop_id}`}
                x1={s1.graph_x}
                y1={s1.graph_y}
                x2={s2.graph_x}
                y2={s2.graph_y}
                stroke={edge.comm_failed ? "#e11d48" : roadColor}
                strokeWidth={edge.comm_failed ? 3.5 : strokeW}
                className={edge.comm_failed ? "dash-anim" : ""}
              />
            );
          })}

          {/* Optional Namma Metro Reference Lines (Off by Default) */}
          {showMetroLines && purpleMetroPts && (
            <polyline
              points={purpleMetroPts}
              fill="none"
              stroke="#9333ea"
              strokeWidth={3.5}
              strokeOpacity={0.55}
              strokeDasharray="6 5"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          )}
          {showMetroLines && greenMetroPts && (
            <polyline
              points={greenMetroPts}
              fill="none"
              stroke="#16a34a"
              strokeWidth={3.5}
              strokeOpacity={0.55}
              strokeDasharray="6 5"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          )}

          {/* Route Path Overlays */}
          {pastPts && (
            <polyline
              points={pastPts}
              fill="none"
              stroke="#3b82f6"
              strokeWidth={5}
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          )}
          {expectedPts && (
            <polyline
              points={expectedPts}
              fill="none"
              stroke={isDark ? "#94a3b8" : "#64748b"}
              strokeWidth={4}
              strokeOpacity={0.78}
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          )}
          {proposedPts && (
            <polyline
              points={proposedPts}
              fill="none"
              stroke="#10b981"
              strokeWidth={5}
              className="dash-anim"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          )}

          {/* Stop Nodes */}
          {stops.map((stop) => {
            const radius = Math.min(26, 13 + stop.waiting_count * 1.9);
            const isSurge = stop.surge_rate >= 0.65;
            const isFailed = stop.comm_status === "FAILED";
            const nodeColor = isFailed
              ? "#e11d48"
              : stop.waiting_count >= 5 || isSurge
              ? "#e11d48"
              : stop.waiting_count >= 3
              ? "#f59e0b"
              : "#10b981";

            return (
              <g key={stop.stop_id}>
                {isSurge && (
                  <circle
                    cx={stop.graph_x}
                    cy={stop.graph_y}
                    r={radius + 6}
                    fill="none"
                    stroke="#e11d48"
                    strokeWidth={2.5}
                    className="surge-pulse"
                  />
                )}
                <circle
                  cx={stop.graph_x}
                  cy={stop.graph_y}
                  r={radius}
                  fill={nodeColor}
                  stroke={nodeRing}
                  strokeDasharray={isFailed ? "4 3" : undefined}
                  strokeWidth={2.5}
                />
                <text
                  x={stop.graph_x}
                  y={stop.graph_y + 4}
                  textAnchor="middle"
                  fill="#ffffff"
                  fontSize={11}
                  fontWeight={700}
                >
                  {stop.waiting_count}
                </text>
                <text
                  x={stop.graph_x}
                  y={stop.graph_y - radius - 8}
                  textAnchor="middle"
                  fill={labelColor}
                  fontSize={11.5}
                  fontWeight={700}
                >
                  {stop.name}
                  {isFailed ? " (No Signal)" : ""}
                </text>
              </g>
            );
          })}

          {/* Moving Buses */}
          {buses.map((bus) => {
            const s1 = stopMap[bus.current_stop_id];
            const s2 = stopMap[bus.next_stop_id] || s1;
            if (!s1 || !s2) return null;
            const p = Math.max(0, Math.min(1, bus.segment_progress || 0));
            const bx = s1.graph_x + (s2.graph_x - s1.graph_x) * p;
            const by = s1.graph_y + (s2.graph_y - s1.graph_y) * p;
            const freeSeats = Math.max(0, bus.capacity - bus.sensor_occupancy);
            const isSel = selectedBus?.bus_id === bus.bus_id;
            const hasProposal = Boolean(bus.proposed_route_stops);

            return (
              <g
                key={bus.bus_id}
                className="bus-marker"
                transform={`translate(${bx}, ${by})`}
                onClick={() => setSelectedBusId(bus.bus_id)}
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
        </svg>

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
              <span style={{ color: "var(--blue)", fontWeight: 600 }}>Already Visited: </span>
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
              const pct = Number(rec.confidence_score ?? rec.projected_wait_reduction_pct ?? 38);
              const mlScore = Number(rec.ml_score || 0);
              const badge = getPriorityBadgeStyle(pct);
              const seniorCnt = Number(rec.senior_count ?? 0);
              const studentCnt = Number(rec.student_count ?? 0);
              const generalCnt = Number(rec.general_count ?? 0);

              return (
                <div
                  key={id}
                  className={`move-card ${isTop ? "top" : ""}`}
                  onClick={() => setSelectedBusId(rec.bus_id)}
                  style={{ cursor: "pointer" }}
                >
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
                    <div style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
                      <span className={`pill ${badge.cls}`}>{badge.label}</span>
                      {mlScore > 0 && (
                        <span className="pill pill-ml">ML {Math.round(mlScore)}%</span>
                      )}
                    </div>
                    {isTop && (
                      <span className="pill pill-green">
                        <Sparkles size={11} />
                        Top Pick
                      </span>
                    )}
                  </div>

                  <div style={{ fontSize: "0.93rem", fontWeight: 600, lineHeight: 1.45 }}>
                    {formatMoveHeadline(rec, stopMap)}
                  </div>

                  <div className="tier-breakdown">
                    <span className="tier-chip">Senior: {seniorCnt}</span>
                    <span className="tier-chip">Student: {studentCnt}</span>
                    <span className="tier-chip">General: {generalCnt}</span>
                  </div>

                  {rec.ml_reason && (
                    <div className="ml-reason-line">{rec.ml_reason}</div>
                  )}

                  <div style={{ fontSize: "0.78rem", color: "var(--muted)" }}>
                    {rec.reason || `From Route ${rec.from_route_code} → Route ${rec.to_route_code}`}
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
