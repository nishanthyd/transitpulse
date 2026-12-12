import React, { useState } from "react";
import { Check, Play, Sparkles } from "lucide-react";

const OPTION_NAMES = {
  REDIRECT_SPARE_BUS: "Move Spare Bus",
  SHORT_ROUTE_SERVICE: "Express Loop Shuttle",
  DISPATCH_EXTRA_BUS: "Deploy Reserve Bus",
  NORMAL_SCHEDULE: "Keep Current Schedule",
};

export default function ParallelRealitySim({
  stops,
  simulations,
  onRunWhatIf,
  onApplyWhatIf,
  loading,
}) {
  const [targetStopId, setTargetStopId] = useState("STP_BSG");

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
      <div className="card" style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: 12 }}>
        <div>
          <h2 style={{ margin: 0, fontSize: "1.08rem", fontWeight: 700 }}>
            Test "What-If" Options
          </h2>
          <div style={{ fontSize: "0.84rem", color: "var(--muted)", marginTop: 3 }}>
            Pick a crowded stop and compare 4 ways to clear the queue over the next 30 minutes.
          </div>
        </div>

        <div style={{ display: "flex", flexWrap: "wrap", gap: 10, alignItems: "center" }}>
          <select
            className="themed-select"
            value={targetStopId}
            onChange={(e) => setTargetStopId(e.target.value)}
          >
            {stops.map((s) => (
              <option key={s.stop_id} value={s.stop_id}>
                {s.name} ({s.waiting_count} waiting)
              </option>
            ))}
          </select>

          <button
            type="button"
            className="btn-blue"
            onClick={() => onRunWhatIf(targetStopId)}
            disabled={loading}
          >
            <Play size={14} />
            Compare 4 Options
          </button>
        </div>
      </div>

      <div className="scenario-grid">
        {simulations.map((s) => {
          const isBest = s.is_ai_recommended === 1;
          return (
            <div key={s.sim_id} className={`option-card ${isBest ? "best" : ""}`}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                <strong style={{ fontSize: "0.96rem" }}>
                  {OPTION_NAMES[s.scenario_name] || s.scenario_name}
                </strong>
                {isBest && (
                  <span className="pill pill-green">
                    <Sparkles size={11} />
                    Best Option
                  </span>
                )}
              </div>

              <div style={{ display: "flex", flexDirection: "column", gap: 7, fontSize: "0.85rem", color: "var(--muted)" }}>
                <div style={{ display: "flex", justifyContent: "space-between" }}>
                  <span>Average wait</span>
                  <strong style={{ color: "var(--text)" }}>{s.predicted_avg_wait_min} min</strong>
                </div>
                <div style={{ display: "flex", justifyContent: "space-between" }}>
                  <span>Longest senior wait</span>
                  <strong style={{ color: "var(--text)" }}>{s.predicted_max_priority_wait_min} min</strong>
                </div>
                <div style={{ display: "flex", justifyContent: "space-between" }}>
                  <span>Other route impact</span>
                  <strong style={{ color: s.secondary_overcrowding_risk >= 15 ? "var(--rose)" : "var(--emerald)" }}>
                    +{s.secondary_overcrowding_risk}%
                  </strong>
                </div>
              </div>

              {isBest && (
                <button
                  type="button"
                  className="btn-primary"
                  style={{ marginTop: "auto" }}
                  onClick={() => onApplyWhatIf(s.sim_id)}
                  disabled={loading}
                >
                  <Check size={15} />
                  Apply This Plan
                </button>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
