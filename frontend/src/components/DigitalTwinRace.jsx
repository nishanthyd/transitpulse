import React from "react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from "recharts";

function RouteHealthList({ title, subtitle, routes, accent }) {
  const maxDebt = Math.max(120, ...routes.map((r) => r.service_debt));
  return (
    <div className="panel">
      <div className="panel-header">
        <div>
          <h3 className="panel-title" style={{ color: accent }}>{title}</h3>
          <div style={{ fontSize: "0.76rem", color: "#94a3b8", marginTop: 2 }}>{subtitle}</div>
        </div>
      </div>

      {routes.map((r) => {
        const pct = Math.min(100, Math.round((r.service_debt / maxDebt) * 100));
        const barColor =
          r.health_status === "critical"
            ? "#ef4444"
            : r.health_status === "strained"
            ? "#f59e0b"
            : "#10b981";
        return (
          <div className="route-health-row" key={r.route_id}>
            <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.81rem" }}>
              <div>
                <strong>{r.route_id}</strong>{" "}
                <span style={{ color: "#94a3b8" }}>({r.active_buses} buses · {r.avg_occupancy_pct}% full)</span>
              </div>
              <div style={{ fontWeight: 600 }}>
                {r.service_debt.toFixed(0)} pain · {r.total_waiting} waiting
              </div>
            </div>
            <div className="bar-track">
              <div className="bar-fill" style={{ width: `${pct}%`, backgroundColor: barColor }} />
            </div>
          </div>
        );
      })}
    </div>
  );
}

export default function DigitalTwinRace({ baselineWorld, transitpulseWorld, history }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <div className="split-grid">
        <div className="panel">
          <div className="panel-header">
            <div>
              <h3 className="panel-title">Total Waiting Pain (Weighted Service Debt)</h3>
              <div style={{ fontSize: "0.76rem", color: "#94a3b8" }}>
                Current System (Red) vs. TransitPulse (Green) under identical passenger arrivals
              </div>
            </div>
          </div>
          <div style={{ width: "100%", height: 240 }}>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={history}>
                <CartesianGrid strokeDasharray="3 3" stroke="#263248" />
                <XAxis dataKey="sim_time_label" stroke="#94a3b8" fontSize={11} />
                <YAxis stroke="#94a3b8" fontSize={11} />
                <Tooltip contentStyle={{ background: "#0f172a", border: "1px solid #334155", borderRadius: 8, fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Line type="monotone" dataKey="baseline_debt" name="Current System" stroke="#ef4444" strokeWidth={2.5} dot={false} />
                <Line type="monotone" dataKey="transitpulse_debt" name="TransitPulse" stroke="#10b981" strokeWidth={2.5} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="panel">
          <div className="panel-header">
            <div>
              <h3 className="panel-title">Max Stranded Wait Time (Minutes)</h3>
              <div style={{ fontSize: "0.76rem", color: "#94a3b8" }}>
                Longest unboarded passenger wait across all 25 Bengaluru stops
              </div>
            </div>
          </div>
          <div style={{ width: "100%", height: 240 }}>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={history}>
                <CartesianGrid strokeDasharray="3 3" stroke="#263248" />
                <XAxis dataKey="sim_time_label" stroke="#94a3b8" fontSize={11} />
                <YAxis stroke="#94a3b8" fontSize={11} />
                <Tooltip contentStyle={{ background: "#0f172a", border: "1px solid #334155", borderRadius: 8, fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Line type="monotone" dataKey="baseline_max_wait" name="Current System Max Wait" stroke="#ef4444" strokeWidth={2.5} dot={false} />
                <Line type="monotone" dataKey="transitpulse_max_wait" name="TransitPulse Max Wait" stroke="#38bdf8" strokeWidth={2.5} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="split-grid">
        <RouteHealthList
          title="Baseline World (FIFO Fixed Dispatch)"
          subtitle={`Waiting: ${baselineWorld.total_waiting} · Priority Rescue: ${baselineWorld.priority_rescue_rate_pct}% · Denied: ${baselineWorld.denied_boardings_total}`}
          routes={baselineWorld.routes}
          accent="#fca5a5"
        />
        <RouteHealthList
          title="TransitPulse World (Weighted + No-Harm)"
          subtitle={`Waiting: ${transitpulseWorld.total_waiting} · Priority Rescue: ${transitpulseWorld.priority_rescue_rate_pct}% · Denied: ${transitpulseWorld.denied_boardings_total}`}
          routes={transitpulseWorld.routes}
          accent="#6ee7b7"
        />
      </div>
    </div>
  );
}
