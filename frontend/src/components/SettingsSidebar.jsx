import React from "react";
import { Sliders, ChevronLeft, ChevronRight, RotateCcw } from "lucide-react";

export default function SettingsSidebar({
  config,
  onChangeConfig,
  onApplyConfig,
  onReset,
  collapsed,
  onToggleCollapse,
  loading,
}) {
  if (collapsed) {
    return (
      <aside className="sidebar collapsed">
        <button
          className="icon-btn"
          onClick={onToggleCollapse}
          title="Open Settings"
        >
          <ChevronRight size={18} />
        </button>
        <Sliders size={18} color="#94a3b8" style={{ marginTop: 10 }} />
      </aside>
    );
  }

  const update = (patch) => {
    const next = { ...config, ...patch };
    onChangeConfig(next);
    onApplyConfig(next);
  };

  return (
    <aside className="sidebar">
      <div className="sidebar-header">
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <Sliders size={16} color="#38bdf8" />
          <strong style={{ fontSize: "0.9rem" }}>Fairness & Safety</strong>
        </div>
        <button
          className="icon-btn"
          onClick={onToggleCollapse}
          title="Collapse Sidebar"
        >
          <ChevronLeft size={16} />
        </button>
      </div>

      <div className="param-group">
        <div className="param-label">
          <span>Senior / Differently-Abled Weight</span>
          <span className="param-value">{config.senior_weight.toFixed(2)}x</span>
        </div>
        <input
          type="range"
          min="1.0"
          max="4.0"
          step="0.25"
          value={config.senior_weight}
          onChange={(e) => update({ senior_weight: parseFloat(e.target.value) })}
        />
      </div>

      <div className="param-group">
        <div className="param-label">
          <span>Student Pass Weight</span>
          <span className="param-value">{config.student_weight.toFixed(2)}x</span>
        </div>
        <input
          type="range"
          min="1.0"
          max="2.5"
          step="0.05"
          value={config.student_weight}
          onChange={(e) => update({ student_weight: parseFloat(e.target.value) })}
        />
      </div>

      <div className="param-group">
        <div className="param-label">
          <span>Max Helper Occupancy</span>
          <span className="param-value">{Math.round(config.max_donor_occupancy * 100)}%</span>
        </div>
        <input
          type="range"
          min="0.60"
          max="0.95"
          step="0.01"
          value={config.max_donor_occupancy}
          onChange={(e) => update({ max_donor_occupancy: parseFloat(e.target.value) })}
        />
      </div>

      <div className="param-group">
        <div className="param-label">
          <span>Max Helper Wait Impact</span>
          <span className="param-value">+{Math.round(config.max_donor_wait_increase * 100)}%</span>
        </div>
        <input
          type="range"
          min="0.05"
          max="0.25"
          step="0.01"
          value={config.max_donor_wait_increase}
          onChange={(e) => update({ max_donor_wait_increase: parseFloat(e.target.value) })}
        />
      </div>

      <div className="param-group">
        <div className="toggle-row">
          <span>Heavy Rain Urgency (1.5x)</span>
          <input
            type="checkbox"
            checked={config.weather_mode === "heavy_rain"}
            onChange={(e) =>
              update({ weather_mode: e.target.checked ? "heavy_rain" : "normal" })
            }
          />
        </div>
        <div className="toggle-row">
          <span>Late-Night Last Bus (2.5x)</span>
          <input
            type="checkbox"
            checked={config.last_bus_mode}
            onChange={(e) => update({ last_bus_mode: e.target.checked })}
          />
        </div>
      </div>

      <button
        className="btn btn-primary"
        onClick={onReset}
        disabled={loading}
        style={{ justifyContent: "center", width: "100%" }}
      >
        <RotateCcw size={14} />
        Reset Both Worlds
      </button>

      <div style={{ fontSize: "0.73rem", color: "#94a3b8", lineHeight: 1.45 }}>
        100% offline engine · Fixed 20-bus BMTC fleet · HMAC-signed MQTT telemetry.
      </div>
    </aside>
  );
}
