import React from "react";
import { Bus, Cpu, Signal, WifiOff } from "lucide-react";

const STATUS_BADGE = {
  REROUTED: { cls: "pill-green", label: "Rerouted" },
  SHORT_TURN: { cls: "pill-green", label: "Short Turn" },
  AT_STOP: { cls: "pill-blue", label: "At Stop" },
  IN_TRANSIT: { cls: "pill-amber", label: "In Transit" },
};

const DECISION_BADGE = {
  PENDING: { cls: "pill-amber", label: "Pending" },
  ACCEPTED: { cls: "pill-green", label: "Approved" },
  DECLINED: { cls: "pill-red", label: "Declined" },
};

export default function FleetStatusView({ buses, stops, routes, recommendations }) {
  const stopMap = Object.fromEntries((stops || []).map((s) => [s.stop_id, s]));
  const routeCodeById = Object.fromEntries((routes || []).map((r) => [r.route_id, r.route_code]));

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

      {/* Recent ML Dispatch Log & Scores */}
      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14, flexWrap: "wrap", gap: 10 }}>
          <div>
            <h3 style={{ margin: 0, fontSize: "1.02rem", fontWeight: 700, display: "flex", alignItems: "center", gap: 8 }}>
              <Cpu size={17} />
              Recent ML Dispatch Decisions
            </h3>
            <div style={{ fontSize: "0.83rem", color: "var(--muted)", marginTop: 2 }}>
              Live RandomForest dispatch scores, rider-tier breakdown, and operator outcomes
            </div>
          </div>
          <span className="pill pill-ml">{recommendations.length} Logged</span>
        </div>

        {recommendations.length === 0 ? (
          <div style={{ fontSize: "0.86rem", color: "var(--muted)", padding: "6px 0" }}>
            No ML dispatch decisions yet. Decisions appear automatically when passengers request buses.
          </div>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            {recommendations.map((rec) => {
              const dec = DECISION_BADGE[rec.admin_decision] || {
                cls: "pill-blue",
                label: rec.admin_decision,
              };
              const mlScore = Number(rec.ml_score || 0);
              const priorityPct = Number(rec.confidence_score || rec.projected_wait_reduction_pct || 0);
              const stopSeq = (rec.proposed_stops || [])
                .map((sid) => stopMap[sid]?.name || sid)
                .join(" → ");

              return (
                <div key={rec.rec_id} className="ml-log-row">
                  <div style={{ display: "flex", flexDirection: "column", gap: 5, flex: 1 }}>
                    <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                      <strong style={{ fontSize: "0.92rem" }}>Bus {rec.reg_no}</strong>
                      <span className={`pill ${dec.cls}`}>{dec.label}</span>
                      {mlScore > 0 && (
                        <span className="pill pill-ml">ML Match {Math.round(mlScore)}%</span>
                      )}
                      {priorityPct > 0 && (
                        <span className="pill pill-amber">Urgency {Math.round(priorityPct)}%</span>
                      )}
                    </div>
                    {rec.ml_reason && (
                      <div style={{ fontSize: "0.82rem", fontWeight: 600, color: "var(--text)" }}>
                        {rec.ml_reason}
                      </div>
                    )}
                    <div style={{ fontSize: "0.79rem", color: "var(--muted)" }}>
                      {rec.reason} {stopSeq ? `• Path: ${stopSeq}` : ""}
                    </div>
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
