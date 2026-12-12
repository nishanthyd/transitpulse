import React from "react";
import { AlertCircle, Check, Clock, MapPin, Users } from "lucide-react";

const ISSUE_LABELS = {
  TICKET_MISMATCH: "Missing Tickets",
  CONDUCTOR_DELAY: "Conductor Delay",
  OVER_TRAVEL: "Over-Travel Rider",
};

const TIERS = [
  {
    key: "SENIOR",
    label: "Senior / Differently-Abled",
    weightLabel: "2.5x Priority",
    color: "var(--rose)",
  },
  {
    key: "STUDENT",
    label: "Student Pass",
    weightLabel: "1.5x Priority",
    color: "var(--amber)",
  },
  {
    key: "GENERAL",
    label: "General Rider",
    weightLabel: "1.0x Standard",
    color: "var(--blue)",
  },
];

export default function TicketsAndTrends({
  alerts,
  stops,
  passengerRequests,
  kpis,
  onResolveAlert,
  onClearAllAlerts,
  loading,
}) {
  const openAlerts = (alerts || []).filter((a) => Number(a.resolved) === 0);

  // Card 1: Live Waiting Riders by Stop (sorted highest first)
  const sortedStops = [...(stops || [])].sort(
    (a, b) =>
      Number(b.waiting_count || 0) - Number(a.waiting_count || 0) ||
      String(a.name || "").localeCompare(String(b.name || ""))
  );
  const maxStopWaiting = Math.max(
    1,
    ...sortedStops.map((s) => Number(s.waiting_count || 0))
  );

  // Card 2: Active Queue Breakdown by Rider Tier (WAITING + DISPATCHED + ARRIVED)
  const activeRiders = (passengerRequests || []).filter(
    (r) =>
      r.status === "WAITING" ||
      r.status === "DISPATCHED" ||
      r.status === "ARRIVED"
  );
  const totalActive = activeRiders.length;
  const avgWaitMin =
    totalActive > 0
      ? (
          activeRiders.reduce((sum, r) => sum + Number(r.wait_seconds || 0) / 60.0, 0) /
          totalActive
        ).toFixed(1)
      : Number(kpis?.avg_wait_min || 0).toFixed(1);

  const countByTier = {
    SENIOR: activeRiders.filter((r) => r.priority_type === "SENIOR").length,
    STUDENT: activeRiders.filter((r) => r.priority_type === "STUDENT").length,
    GENERAL: activeRiders.filter((r) => r.priority_type === "GENERAL").length,
  };
  const dispatchedCount = activeRiders.filter((r) => r.status === "DISPATCHED").length;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
      {/* Top Row: 2 Clean Real-Data Cards */}
      <div className="charts-2">
        {/* Card 1: Live Waiting Riders by Stop */}
        <div className="card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
            <h3 style={{ margin: 0, fontSize: "1rem", fontWeight: 700, display: "flex", alignItems: "center", gap: 8 }}>
              <MapPin size={17} />
              Live Waiting Riders by Stop
            </h3>
            <span className="pill pill-blue">{sortedStops.length} Stops</span>
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
            {sortedStops.map((stop) => {
              const cnt = Number(stop.waiting_count || 0);
              const barPct = cnt > 0 ? Math.max(8, Math.round((cnt / maxStopWaiting) * 100)) : 0;
              const barColor =
                cnt >= 5 ? "var(--rose)" : cnt >= 2 ? "var(--amber)" : "var(--emerald)";

              return (
                <div key={stop.stop_id} className="stop-bar-row">
                  <div className="stop-bar-head">
                    <span style={{ fontWeight: 600, fontSize: "0.88rem" }}>{stop.name}</span>
                    <span
                      style={{
                        fontSize: "0.82rem",
                        fontWeight: 700,
                        color: cnt > 0 ? "var(--text)" : "var(--muted)",
                      }}
                    >
                      {cnt} waiting
                    </span>
                  </div>
                  <div className="stop-bar-track">
                    <div
                      className="stop-bar-fill"
                      style={{ width: `${barPct}%`, background: barColor }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Card 2: Active Queue Breakdown by Rider Tier */}
        <div className="card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16, flexWrap: "wrap", gap: 8 }}>
            <h3 style={{ margin: 0, fontSize: "1rem", fontWeight: 700, display: "flex", alignItems: "center", gap: 8 }}>
              <Users size={17} />
              Active Queue Breakdown by Rider Tier
            </h3>
            <span className="avg-wait-pill">
              <Clock size={13} />
              Avg Wait: {avgWaitMin}m
            </span>
          </div>

          <div className="tier-total-box">
            <div>
              <div style={{ fontSize: "0.76rem", color: "var(--muted)", fontWeight: 600 }}>
                Waiting & Dispatched Riders
              </div>
              <div style={{ fontSize: "1.65rem", fontWeight: 800, marginTop: 2 }}>
                {totalActive}
              </div>
            </div>
            {dispatchedCount > 0 && (
              <span className="pill pill-green">{dispatchedCount} Dispatched</span>
            )}
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: 14, marginTop: 16 }}>
            {TIERS.map((tier) => {
              const cnt = countByTier[tier.key] || 0;
              const pct = totalActive > 0 ? Math.round((cnt / totalActive) * 100) : 0;

              return (
                <div key={tier.key} className="stop-bar-row">
                  <div className="stop-bar-head">
                    <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                      <span style={{ fontWeight: 600, fontSize: "0.88rem" }}>{tier.label}</span>
                      <span style={{ fontSize: "0.74rem", color: "var(--muted)" }}>
                        {tier.weightLabel}
                      </span>
                    </div>
                    <span style={{ fontSize: "0.85rem", fontWeight: 700 }}>
                      {cnt} {cnt === 1 ? "rider" : "riders"}
                    </span>
                  </div>
                  <div className="stop-bar-track">
                    <div
                      className="stop-bar-fill"
                      style={{
                        width: `${cnt > 0 ? Math.max(8, pct) : 0}%`,
                        background: tier.color,
                      }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Bottom: Alerts Box — below primary metrics and hidden when 0 Open */}
      {openAlerts.length > 0 && (
        <div className="card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14, flexWrap: "wrap", gap: 10 }}>
            <h2 style={{ margin: 0, fontSize: "1.05rem", fontWeight: 700 }}>
              Ticket Mismatches & Over-Travel Alerts
            </h2>
            <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
              <span className="pill pill-red">{openAlerts.length} Open</span>
              <button
                type="button"
                className="btn-primary"
                onClick={onClearAllAlerts}
                disabled={loading}
              >
                <Check size={14} />
                Clear All
              </button>
            </div>
          </div>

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
        </div>
      )}
    </div>
  );
}
