import React from "react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from "recharts";
import { AlertCircle, Check } from "lucide-react";

const ISSUE_LABELS = {
  TICKET_MISMATCH: "Missing Tickets",
  CONDUCTOR_DELAY: "Conductor Delay",
  OVER_TRAVEL: "Over-Travel Rider",
};

export default function TicketsAndTrends({
  alerts,
  analytics,
  onResolveAlert,
  loading,
  theme = "light",
}) {
  const openAlerts = alerts.filter((a) => a.resolved === 0);
  const isDark = theme === "dark";
  const gridStroke = isDark ? "#334155" : "#e2e8f0";
  const axisColor = isDark ? "#94a3b8" : "#64748b";
  const tooltipStyle = {
    background: isDark ? "#0f172a" : "#ffffff",
    border: `1px solid ${gridStroke}`,
    borderRadius: 10,
    color: isDark ? "#f8fafc" : "#0f172a",
    fontSize: 12,
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
      {/* Top Half: Simple List of Issues Only */}
      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
          <div>
            <h2 style={{ margin: 0, fontSize: "1.05rem", fontWeight: 700 }}>
              Ticket Mismatches & Over-Travel Alerts
            </h2>
            <div style={{ fontSize: "0.83rem", color: "var(--muted)", marginTop: 2 }}>
              Showing only buses that need a quick check
            </div>
          </div>
          <span className={`pill ${openAlerts.length > 0 ? "pill-red" : "pill-green"}`}>
            {openAlerts.length === 0 ? "All Clear" : `${openAlerts.length} Open`}
          </span>
        </div>

        {openAlerts.length === 0 ? (
          <div style={{ fontSize: "0.86rem", color: "var(--muted)", padding: "6px 0" }}>
            No ticket mismatches or over-travel issues right now.
          </div>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            {openAlerts.map((a) => (
              <div key={a.alert_id} className="alert-row">
                <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                  <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                    <span className="pill pill-red">
                      <AlertCircle size={12} />
                      {ISSUE_LABELS[a.alert_type] || "Ticket Issue"}
                    </span>
                    <strong style={{ fontSize: "0.9rem" }}>Bus {a.reg_no}</strong>
                    <span style={{ fontSize: "0.8rem", color: "var(--muted)" }}>
                      Door {a.sensor_count} vs. Tickets {a.ticket_count}
                    </span>
                  </div>
                  <div style={{ fontSize: "0.83rem", color: "var(--text)" }}>{a.message}</div>
                </div>

                <button
                  type="button"
                  className="btn-primary"
                  onClick={() => onResolveAlert(a.alert_id)}
                  disabled={loading}
                >
                  <Check size={14} />
                  Mark Checked
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Bottom Half: Two Clean Charts */}
      <div className="charts-2">
        <div className="card">
          <h3 style={{ margin: "0 0 14px", fontSize: "0.98rem", fontWeight: 700 }}>
            Crowd by Area
          </h3>
          <div style={{ width: "100%", height: 250 }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={analytics.area_demand}>
                <CartesianGrid strokeDasharray="3 3" stroke={gridStroke} />
                <XAxis dataKey="area" stroke={axisColor} fontSize={11} />
                <YAxis stroke={axisColor} fontSize={11} />
                <Tooltip contentStyle={tooltipStyle} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="waiting" name="Waiting Now" fill="#f59e0b" radius={[5, 5, 0, 0]} />
                <Bar dataKey="ml_demand" name="Expected Peak" fill="#3b82f6" radius={[5, 5, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <h3 style={{ margin: "0 0 14px", fontSize: "0.98rem", fontWeight: 700 }}>
            Wait Time Before vs. After
          </h3>
          <div style={{ width: "100%", height: 250 }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={analytics.route_load_comparison}>
                <CartesianGrid strokeDasharray="3 3" stroke={gridStroke} />
                <XAxis dataKey="route" stroke={axisColor} fontSize={11} />
                <YAxis stroke={axisColor} fontSize={11} unit="%" />
                <Tooltip contentStyle={tooltipStyle} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="current_load_pct" name="Before (%)" fill="#f43f5e" radius={[5, 5, 0, 0]} />
                <Bar dataKey="projected_load_pct" name="After (%)" fill="#10b981" radius={[5, 5, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
