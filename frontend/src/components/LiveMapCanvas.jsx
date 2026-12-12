import React, { useState } from "react";
import { Bus, MapPin, WifiOff, CheckCircle2, AlertTriangle } from "lucide-react";

const WIDTH = 860;
const HEIGHT = 520;
const PAD = 52;

const MIN_LAT = 12.902;
const MAX_LAT = 13.001;
const MIN_LON = 77.542;
const MAX_LON = 77.742;

function project(lat, lon) {
  const x = PAD + ((lon - MIN_LON) / (MAX_LON - MIN_LON)) * (WIDTH - PAD * 2);
  const y = HEIGHT - PAD - ((lat - MIN_LAT) / (MAX_LAT - MIN_LAT)) * (HEIGHT - PAD * 2);
  return [x, y];
}

export default function LiveMapCanvas({ routes, stops, buses, deadZoneActive }) {
  const [selectedBusId, setSelectedBusId] = useState(null);
  const [selectedStopId, setSelectedStopId] = useState("BLD");

  const selectedBus = buses.find((b) => b.bus_id === selectedBusId) || buses[0];
  const selectedStop = stops.find((s) => s.stop_id === selectedStopId) || stops[0];

  return (
    <div className="map-layout">
      <div className="svg-map-wrap">
        <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} style={{ width: "100%", height: "auto", display: "block" }}>
          {/* Subtle grid */}
          {[120, 240, 360, 480, 600, 720].map((gx) => (
            <line key={`gx-${gx}`} x1={gx} y1={0} x2={gx} y2={HEIGHT} stroke="#17233a" strokeWidth={1} />
          ))}
          {[100, 200, 300, 400].map((gy) => (
            <line key={`gy-${gy}`} x1={0} y1={gy} x2={WIDTH} y2={gy} stroke="#17233a" strokeWidth={1} />
          ))}

          {/* Dead-Zone region highlight around Bellandur / Ecospace */}
          {deadZoneActive && (
            <g>
              {(() => {
                const [dx, dy] = project(12.9279, 77.6762);
                return (
                  <g>
                    <circle
                      cx={dx}
                      cy={dy}
                      r={68}
                      fill="rgba(245, 158, 11, 0.08)"
                      stroke="#f59e0b"
                      strokeWidth={1.5}
                      strokeDasharray="5 4"
                    />
                    <text x={dx} y={dy - 74} textAnchor="middle" fill="#fcd34d" fontSize={10} fontWeight={700}>
                      CELLULAR DEAD ZONE (BELLANDUR)
                    </text>
                  </g>
                );
              })()}
            </g>
          )}

          {/* 5 BMTC Route Corridors */}
          {routes.map((route) => {
            const pts = route.polyline_coords.map(([la, lo]) => project(la, lo).join(",")).join(" ");
            return (
              <polyline
                key={route.route_id}
                points={pts}
                fill="none"
                stroke={route.color}
                strokeWidth={3.5}
                strokeOpacity={0.62}
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            );
          })}

          {/* Animated Dashed Detour Paths */}
          {buses
            .filter((b) => b.detour_active && b.detour_path_coords && b.detour_path_coords.length > 1)
            .map((b) => {
              const pts = b.detour_path_coords.map(([la, lo]) => project(la, lo).join(",")).join(" ");
              return (
                <polyline
                  key={`detour-${b.bus_id}`}
                  points={pts}
                  fill="none"
                  stroke="#38bdf8"
                  strokeWidth={3.5}
                  className="detour-dash"
                />
              );
            })}

          {/* 25 Bengaluru Stops + Pulsing Queue Rings */}
          {stops.map((stop) => {
            const [sx, sy] = project(stop.lat, stop.lon);
            const ringColor =
              stop.service_debt > 150
                ? "#ef4444"
                : stop.service_debt > 45
                ? "#f59e0b"
                : "#38bdf8";
            const queueRadius = Math.min(18, 6 + stop.queue_total * 0.4);
            const isSel = selectedStop?.stop_id === stop.stop_id;

            return (
              <g
                key={stop.stop_id}
                style={{ cursor: "pointer" }}
                onClick={() => setSelectedStopId(stop.stop_id)}
              >
                {stop.queue_total >= 4 && (
                  <circle
                    cx={sx}
                    cy={sy}
                    r={queueRadius}
                    fill="none"
                    stroke={ringColor}
                    strokeWidth={1.6}
                    className="pulse-ring"
                  />
                )}
                <circle
                  cx={sx}
                  cy={sy}
                  r={stop.is_hub ? 6.5 : 4.5}
                  fill={stop.queue_total > 0 ? ringColor : "#334155"}
                  stroke={isSel ? "#ffffff" : "#0b1120"}
                  strokeWidth={isSel ? 2.2 : 1.5}
                />
                <text
                  x={sx}
                  y={sy - 10}
                  textAnchor="middle"
                  fill="#cbd5e1"
                  fontSize={stop.is_hub ? 10 : 8.5}
                  fontWeight={stop.is_hub ? 700 : 500}
                >
                  {stop.name}
                </text>
                {stop.queue_total > 0 && (
                  <g transform={`translate(${sx + 8}, ${sy + 4})`}>
                    <rect
                      x={0}
                      y={-7}
                      width={stop.queue_senior > 0 ? 34 : 20}
                      height={14}
                      rx={4}
                      fill="#0f172a"
                      stroke={ringColor}
                      strokeWidth={1}
                    />
                    <text x={4} y={3} fill="#f8fafc" fontSize={8.5} fontWeight={700}>
                      {stop.queue_total}
                      {stop.queue_senior > 0 ? `·S${stop.queue_senior}` : ""}
                    </text>
                  </g>
                )}
              </g>
            );
          })}

          {/* 20 Smoothly Moving Buses */}
          {buses.map((bus) => {
            const lat = bus.telemetry_status === "TELEMETRY_STALE" && bus.dead_reckoned_lat
              ? bus.dead_reckoned_lat
              : bus.lat;
            const lon = bus.telemetry_status === "TELEMETRY_STALE" && bus.dead_reckoned_lon
              ? bus.dead_reckoned_lon
              : bus.lon;
            const [bx, by] = project(lat, lon);
            const isStale = bus.telemetry_status === "TELEMETRY_STALE";
            const fill =
              bus.occupancy_pct >= 85
                ? "#ef4444"
                : bus.occupancy_pct >= 55
                ? "#f59e0b"
                : "#10b981";
            const isSel = selectedBus?.bus_id === bus.bus_id;

            return (
              <g
                key={bus.bus_id}
                className="bus-marker-g"
                transform={`translate(${bx}, ${by})`}
                onClick={() => setSelectedBusId(bus.bus_id)}
              >
                {isStale && (
                  <circle
                    cx={0}
                    cy={0}
                    r={13}
                    fill="rgba(245, 158, 11, 0.16)"
                    stroke="#f59e0b"
                    strokeWidth={2}
                    strokeDasharray="3 2"
                  />
                )}
                <rect
                  x={-11}
                  y={-8}
                  width={22}
                  height={16}
                  rx={4}
                  fill={fill}
                  stroke={isSel ? "#ffffff" : "#0b1120"}
                  strokeWidth={isSel ? 2.2 : 1.4}
                />
                <text x={0} y={3} textAnchor="middle" fill="#0b1120" fontSize={8} fontWeight={800}>
                  {bus.total_etm_load}
                </text>
                {bus.hold_remaining_sec > 0 && (
                  <text x={0} y={-11} textAnchor="middle" fill="#38bdf8" fontSize={8} fontWeight={700}>
                    HOLD
                  </text>
                )}
              </g>
            );
          })}
        </svg>

        {/* Legend */}
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            gap: 12,
            padding: "9px 14px",
            borderTop: "1px solid #263248",
            fontSize: "0.75rem",
            color: "#94a3b8",
            background: "#0f172a",
          }}
        >
          <span><strong style={{ color: "#10b981" }}>■</strong> Bus &lt;55% load</span>
          <span><strong style={{ color: "#f59e0b" }}>■</strong> Bus 55–84% load</span>
          <span><strong style={{ color: "#ef4444" }}>■</strong> Bus ≥85% full</span>
          <span><strong style={{ color: "#fcd34d" }}>◌</strong> Yellow Ring = TELEMETRY_STALE (Dead-Reckoned)</span>
          <span><strong style={{ color: "#38bdf8" }}>---</strong> Live Corridor Detour</span>
        </div>
      </div>

      {/* Live Bus & Stop Inspector */}
      <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
        {selectedStop && (
          <div className="panel">
            <div className="panel-header" style={{ marginBottom: 8 }}>
              <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                <MapPin size={15} color="#38bdf8" />
                <strong>{selectedStop.name}</strong>
              </div>
              <span className="pill">{selectedStop.stop_id}</span>
            </div>
            <div style={{ fontSize: "0.8rem", color: "#cbd5e1", display: "flex", flexDirection: "column", gap: 5 }}>
              <div>Routes: <strong>{selectedStop.routes.join(", ")}</strong></div>
              <div>
                Waiting Queue: <strong>{selectedStop.queue_total}</strong>{" "}
                (Senior {selectedStop.queue_senior} · Student {selectedStop.queue_student} · Regular {selectedStop.queue_regular})
              </div>
              <div>Weighted Service Debt: <strong>{selectedStop.service_debt.toFixed(0)}</strong></div>
              <div>Max Wait: <strong>{selectedStop.max_wait_min.toFixed(1)} min</strong></div>
              <div style={{ color: "#94a3b8", fontSize: "0.75rem" }}>
                ML Expected Arrivals: {selectedStop.expected_arrivals_per_min.toFixed(1)}/min · Inferred Left-Behind: {selectedStop.inferred_left_behind}
              </div>
            </div>
          </div>
        )}

        {selectedBus && (
          <div className="panel">
            <div className="panel-header" style={{ marginBottom: 8 }}>
              <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                <Bus size={15} color="#10b981" />
                <strong>{selectedBus.bus_id}</strong>
              </div>
              <span className={`pill ${selectedBus.telemetry_status === "ONLINE" ? "ok" : "warn"}`}>
                {selectedBus.telemetry_status === "ONLINE" ? <CheckCircle2 size={12} /> : <WifiOff size={12} />}
                {selectedBus.telemetry_status}
              </span>
            </div>
            <div style={{ fontSize: "0.8rem", color: "#cbd5e1", display: "flex", flexDirection: "column", gap: 5 }}>
              <div>Route: <strong>{selectedBus.route_id}</strong> · Speed: <strong>{selectedBus.speed_kmh} km/h</strong></div>
              <div>Segment: {selectedBus.current_stop_name} → {selectedBus.next_stop_name}</div>
              <div>
                ETM Load: <strong>{selectedBus.total_etm_load}/{selectedBus.capacity}</strong> ({selectedBus.occupancy_pct}%)
              </div>
              <div style={{ fontSize: "0.74rem", color: "#94a3b8" }}>
                Paid {selectedBus.paid_tickets} · Shakti (₹0) {selectedBus.zero_value_shakti_tickets} · Pass {selectedBus.pass_taps}
              </div>
              <div>Dwell: <strong>{selectedBus.dwell_sec}s</strong> · Headway: <strong>{selectedBus.headway_prev_min}m</strong></div>
              {selectedBus.status_badge && (
                <div className="pill warn" style={{ alignSelf: "flex-start", marginTop: 4 }}>
                  <AlertTriangle size={12} />
                  {selectedBus.status_badge}
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
