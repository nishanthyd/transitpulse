import React from "react";
import { Bus, Signal, WifiOff } from "lucide-react";

const STATUS_BADGE = {
  REROUTED: { cls: "pill-green", label: "Rerouted" },
  SHORT_TURN: { cls: "pill-green", label: "Short Turn" },
  AT_STOP: { cls: "pill-blue", label: "At Stop" },
  IN_TRANSIT: { cls: "pill-amber", label: "In Transit" },
};

const DECISION_BADGE = {
  PENDING: { cls: "pill-amber", label: "Pending" },
  ACCEPTED: { cls: "pill-green", label: "Active" },
};

function formatWaitSummary(rec) {
  const sr = Number(rec.senior_count || 0);
  const st = Number(rec.student_count || 0);
  const gen = Number(rec.general_count || 0);
  const total = Number(rec.waiting_count || sr + st + gen || 0);
  if (total === 0) return "No riders waiting";
  if (total === 1) {
    if (sr === 1) return "1 Senior waiting";
    if (st === 1) return "1 Student waiting";
    return "1 Rider waiting";
  }
  const parts = [];
  if (sr > 0) parts.push(`${sr} Senior`);
  if (st > 0) parts.push(`${st} Student`);
  if (gen > 0) parts.push(`${gen} General`);
  return parts.length > 0 ? `${total} waiting (${parts.join(", ")})` : `${total} waiting`;
}

function formatPlainReason(rec, freeSeats) {
  if (rec.ml_reason) {
    return rec.ml_reason.replace(/^ML Match \d+%\s*•\s*/i, "").trim();
  }
  return `${freeSeats} seats free`;
}

export default function FleetStatusView({ buses, stops, routes, recommendations }) {
  const stopMap = Object.fromEntries((stops || []).map((s) => [s.stop_id, s]));
  const busMap = Object.fromEntries((buses || []).map((b) => [b.bus_id, b]));
  const routeCodeById = Object.fromEntries((routes || []).map((r) => [r.route_id, r.route_code]));
  const activeDispatchRecIds = new Set(
    (buses || []).map((b) => b.dispatch_assignment?.rec_id).filter(Boolean)
  );
  const activeDispatches = (recommendations || [])
    .filter((rec) => {
      if (String(rec.reason || "").includes("Parallel Reality")) return false;
      if (rec.admin_decision === "PENDING") return true;
      return rec.admin_decision === "ACCEPTED" && activeDispatchRecIds.has(rec.rec_id);
    })
    .slice(0, 3);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
      {/* Live Fleet Table (12 Buses) */}
      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14, flexWrap: "wrap", gap: 10 }}>
          <div>
            <h2 style={{ margin: 0, fontSize: "1.05rem", fontWeight: 700, display: "flex", alignItems: "center", gap: 8 }}>
              <Bus size={18} />
              Live Fleet Status ({buses.length} Buses)
            </h2>
            <div style={{ fontSize: "0.83rem", color: "var(--muted)", marginTop: 2 }}>
              Real-time corridor, occupancy, GPS signal, and dispatch state from live telemetry
            </div>
          </div>
          <span className="pill pill-blue">{buses.length} Active</span>
        </div>

        <div className="fleet-table-wrap">
          <table className="fleet-table">
            <thead>
              <tr>
                <th>Bus</th>
                <th>Current Route / Corridor</th>
                <th>Next Stop</th>
                <th>Live Occupancy</th>
                <th>GPS Signal</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {buses.map((bus) => {
                const cap = Math.max(1, Number(bus.capacity || 60));
                const occ = Number(bus.sensor_occupancy || 0);
                const occPct = Math.min(100, Math.round((occ / cap) * 100));
                const freeSeats = Math.max(0, cap - occ);
                const currStop = stopMap[bus.current_stop_id];
                const nextStop = stopMap[bus.next_stop_id];
                const signalFailed =
                  bus.gps_status === "DROPPED" || currStop?.comm_status === "FAILED";
                const isDynamic =
                  bus.route_id === "DYNAMIC" || Boolean(bus.dispatch_assignment);
                const routeLabel =
                  bus.route_name ||
                  `Route ${routeCodeById[bus.assigned_route_id] || bus.assigned_route_id}`;
                const stBadge = STATUS_BADGE[bus.status] || {
                  cls: "pill-blue",
                  label: bus.status || "Active",
                };

                return (
                  <tr key={bus.bus_id}>
                    <td>
                      <div style={{ fontWeight: 700 }}>{bus.reg_no}</div>
                      <div style={{ fontSize: "0.74rem", color: "var(--muted)" }}>{bus.bus_id}</div>
                    </td>
                    <td>
                      <div style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
                        <span style={{ fontWeight: 600 }}>{routeLabel}</span>
                        {isDynamic && <span className="pill pill-green">DYNAMIC</span>}
                      </div>
                      <div style={{ fontSize: "0.75rem", color: "var(--muted)", marginTop: 2 }}>
                        {(bus.stops || bus.expected_route_stops || [])
                          .map((sid) => stopMap[sid]?.name || sid)
                          .join(" → ")}
                      </div>
                    </td>
                    <td>
                      <span style={{ fontWeight: 600 }}>
                        {nextStop?.name || bus.next_stop_id || "Standby"}
                      </span>
                    </td>
                    <td>
                      <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                        <div className="occ-track">
                          <div
                            className="occ-fill"
                            style={{
                              width: `${occPct}%`,
                              background:
                                occPct >= 85
                                  ? "var(--rose)"
                                  : occPct >= 60
                                  ? "var(--amber)"
                                  : "var(--emerald)",
                            }}
                          />
                        </div>
                        <span style={{ fontSize: "0.8rem", fontWeight: 600, whiteSpace: "nowrap" }}>
                          {occ}/{cap} ({freeSeats} free)
                        </span>
                      </div>
                    </td>
                    <td>
                      {signalFailed ? (
                        <span className="pill pill-red">
                          <WifiOff size={12} />
                          No Signal
                        </span>
                      ) : (
                        <span className="pill pill-green">
                          <Signal size={12} />
                          Online
                        </span>
                      )}
                    </td>
                    <td>
                      <span className={`pill ${stBadge.cls}`}>{stBadge.label}</span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Active Dispatches (hidden when empty) */}
      {activeDispatches.length > 0 && (
        <div className="card">
          <h3 style={{ margin: "0 0 12px", fontSize: "1rem", fontWeight: 700 }}>
            Active Dispatches
          </h3>
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            {activeDispatches.map((rec) => {
              const dec = DECISION_BADGE[rec.admin_decision] || {
                cls: "pill-amber",
                label: "Pending",
              };
              const origId = rec.corridor_origin_id || rec.proposed_stops?.[0];
              const destId =
                rec.corridor_dest_id ||
                rec.proposed_stops?.[rec.proposed_stops.length - 1];
              const origName = stopMap[origId]?.name || origId || "Origin";
              const destName = stopMap[destId]?.name || destId || "Destination";
              const busObj = busMap[rec.bus_id];
              const freeSeats = busObj
                ? Math.max(0, Number(busObj.capacity || 60) - Number(busObj.sensor_occupancy || 0))
                : 0;

              return (
                <div key={rec.rec_id} className="ml-log-row">
                  <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap", width: "100%" }}>
                    <strong style={{ fontSize: "0.9rem" }}>{rec.reg_no}</strong>
                    <span className={`pill ${dec.cls}`}>{dec.label}</span>
                    <span style={{ fontSize: "0.86rem", fontWeight: 600 }}>
                      {origName} → {destName}
                    </span>
                    <span style={{ fontSize: "0.82rem", color: "var(--muted)" }}>
                      • {formatWaitSummary(rec)}
                    </span>
                    <span style={{ fontSize: "0.82rem", color: "var(--muted)" }}>
                      • {formatPlainReason(rec, freeSeats)}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
