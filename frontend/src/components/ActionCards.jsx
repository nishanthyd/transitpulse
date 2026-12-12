import React from "react";
import { CheckCircle2, XCircle, ArrowRight, ShieldCheck, Ban } from "lucide-react";

function RecommendationCard({ rec, onDecision, loading }) {
  const isRejected = rec.status === "REJECTED";
  const tierNames = {
    1: "Tier 1 · Space Out Bunched Buses",
    2: "Tier 2 · Parallel Corridor Detour",
    3: "Tier 3 · Helper Bus Reallocation",
  };

  return (
    <div className={`action-card ${isRejected ? "rejected" : ""}`}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
        <span className={`pill ${isRejected ? "danger" : "ok"}`}>
          {isRejected ? <Ban size={13} /> : <ShieldCheck size={13} />}
          {rec.action_type.replaceAll("_", " ")}
        </span>
        <span style={{ fontSize: "0.75rem", color: "#94a3b8", fontWeight: 600 }}>
          {tierNames[rec.tier] || `Tier ${rec.tier}`}
        </span>
      </div>

      <div style={{ fontSize: "0.89rem", fontWeight: 600, display: "flex", alignItems: "center", gap: 6 }}>
        <span>Bus {rec.bus_id}</span>
        {rec.donor_route_id && (
          <>
            <span style={{ color: "#94a3b8" }}>({rec.donor_route_id})</span>
            <ArrowRight size={14} color="#38bdf8" />
          </>
        )}
        <span style={{ color: "#38bdf8" }}>Route {rec.target_route_id}</span>
        {rec.detour_stop_name && (
          <span style={{ color: "#94a3b8", fontSize: "0.78rem" }}>via {rec.detour_stop_name}</span>
        )}
      </div>

      <p style={{ margin: 0, fontSize: "0.83rem", color: "#cbd5e1", lineHeight: 1.5 }}>
        {rec.explanation}
      </p>

      <div className="check-pills">
        {rec.constraint_checks.map((chk) => (
          <span key={chk.rule} className={`check-pill ${chk.passed ? "pass" : "fail"}`}>
            {chk.label}: {chk.actual_value} ({chk.threshold_value}) {chk.passed ? "✓" : "✗"}
          </span>
        ))}
      </div>

      {isRejected && rec.rejection_reason && (
        <div
          style={{
            fontSize: "0.79rem",
            color: "#fca5a5",
            background: "rgba(239, 68, 68, 0.12)",
            padding: "8px 10px",
            borderRadius: 8,
          }}
        >
          <strong>No-Harm Rejection:</strong> {rec.rejection_reason}
        </div>
      )}

      {!isRejected && (
        <div style={{ display: "flex", gap: 8, marginTop: 2 }}>
          <button
            className="btn btn-emerald"
            onClick={() => onDecision(rec.rec_id, "APPROVE", "Approved by operator")}
            disabled={loading}
          >
            <CheckCircle2 size={14} />
            Approve & Dispatch
          </button>
          <button
            className="btn btn-rose"
            onClick={() => onDecision(rec.rec_id, "REJECT", "Operator chose fallback")}
            disabled={loading}
          >
            <XCircle size={14} />
            Reject (Show Next Best)
          </button>
        </div>
      )}
    </div>
  );
}

export default function ActionCards({
  recommendations,
  rejectedRecommendations,
  auditLog,
  onDecision,
  loading,
}) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <div>
        <div className="panel-header">
          <h3 className="panel-title">Approved Recovery Moves ({recommendations.length})</h3>
          <span style={{ fontSize: "0.76rem", color: "#94a3b8" }}>
            Plain-English explanations generated directly from solver metrics
          </span>
        </div>

        {recommendations.length === 0 ? (
          <div className="panel" style={{ color: "#94a3b8", fontSize: "0.86rem" }}>
            No pending interventions required or all helper routes are protected by No-Harm limits.
          </div>
        ) : (
          <div className="action-grid">
            {recommendations.map((rec) => (
              <RecommendationCard
                key={rec.rec_id}
                rec={rec}
                onDecision={onDecision}
                loading={loading}
              />
            ))}
          </div>
        )}
      </div>

      {rejectedRecommendations.length > 0 && (
        <div>
          <div className="panel-header">
            <h3 className="panel-title" style={{ color: "#fca5a5" }}>
              Blocked by No-Harm Safety Gate ({rejectedRecommendations.length})
            </h3>
          </div>
          <div className="action-grid">
            {rejectedRecommendations.map((rec) => (
              <RecommendationCard
                key={rec.rec_id}
                rec={rec}
                onDecision={onDecision}
                loading={loading}
              />
            ))}
          </div>
        </div>
      )}

      <div className="panel">
        <div className="panel-header">
          <h3 className="panel-title">SQLite Operator Decision Audit Log</h3>
          <span style={{ fontSize: "0.76rem", color: "#94a3b8" }}>Stored in transitpulse.db</span>
        </div>
        {auditLog.length === 0 ? (
          <div style={{ color: "#94a3b8", fontSize: "0.83rem" }}>
            No operator decisions recorded yet. Click Approve or Reject on any card above.
          </div>
        ) : (
          <div style={{ overflowX: "auto" }}>
            <table className="audit-table">
              <thead>
                <tr>
                  <th>Time</th>
                  <th>Action</th>
                  <th>Bus</th>
                  <th>Corridor</th>
                  <th>Decision</th>
                  <th>Reason</th>
                </tr>
              </thead>
              <tbody>
                {auditLog.map((entry) => (
                  <tr key={entry.id}>
                    <td>{entry.sim_time_label}</td>
                    <td>{entry.action_type}</td>
                    <td>{entry.bus_id}</td>
                    <td>
                      {entry.donor_route_id ? `${entry.donor_route_id} → ` : ""}
                      {entry.target_route_id}
                    </td>
                    <td>
                      <span className={`pill ${entry.operator_decision === "APPROVED" ? "ok" : "danger"}`}>
                        {entry.operator_decision}
                      </span>
                    </td>
                    <td style={{ color: "#cbd5e1" }}>{entry.operator_reason || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
