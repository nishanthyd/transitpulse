import React from "react";
import {
  CloudRain,
  GitCommitHorizontal,
  WifiOff,
  ShieldAlert,
  TicketX,
} from "lucide-react";

export default function ChaosControls({ onChaos, loading }) {
  return (
    <div className="chaos-bar">
      <span style={{ fontSize: "0.78rem", color: "#94a3b8", fontWeight: 600, marginRight: 4 }}>
        Judge Stress Tests:
      </span>
      <button
        className="btn btn-amber"
        onClick={() => onChaos("rain_surge")}
        disabled={loading}
      >
        <CloudRain size={15} />
        Rainstorm Surge
      </button>
      <button
        className="btn btn-amber"
        onClick={() => onChaos("bus_bunching")}
        disabled={loading}
      >
        <GitCommitHorizontal size={15} />
        Trigger Bus Bunching
      </button>
      <button
        className="btn btn-amber"
        onClick={() => onChaos("dead_zone")}
        disabled={loading}
      >
        <WifiOff size={15} />
        Mobile Signal Dead Zone
      </button>
      <button
        className="btn btn-rose"
        onClick={() => onChaos("force_bad_transfer")}
        disabled={loading}
      >
        <ShieldAlert size={15} />
        Force Bad Bus Swap
      </button>
      <button
        className="btn"
        onClick={() => onChaos("etm_anomaly")}
        disabled={loading}
      >
        <TicketX size={15} />
        Ticket Mismatch
      </button>
    </div>
  );
}
