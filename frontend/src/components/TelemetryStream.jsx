import React from "react";
import { Radio, ShieldCheck, ShieldAlert, WifiOff } from "lucide-react";

export default function TelemetryStream({ packets, buses, onTriggerSpoof }) {
  const staleBuses = buses.filter((b) => b.telemetry_status === "TELEMETRY_STALE");

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <div className="panel">
        <div className="panel-header">
          <div>
            <h3 className="panel-title">Edge Signal & Dead-Zone Fleet Status</h3>
            <div style={{ fontSize: "0.76rem", color: "#94a3b8" }}>
              Buses silent &gt; 90s switch to Dead-Reckoned Safe Mode (TELEMETRY_STALE) and are blocked as donors
            </div>
          </div>
          <button className="btn btn-rose" onClick={onTriggerSpoof}>
            <ShieldAlert size={14} />
            Test Spoofed HMAC Packet
          </button>
        </div>

        <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
          {buses.map((b) => {
            const isStale = b.telemetry_status === "TELEMETRY_STALE";
            return (
              <span
                key={b.bus_id}
                className={`pill ${isStale ? "warn" : "ok"}`}
                style={{ fontSize: "0.73rem" }}
              >
                {isStale ? <WifiOff size={12} /> : <Radio size={12} />}
                {b.bus_id.slice(-4)} ({b.route_id}) ·{" "}
                {isStale ? `STALE (${b.last_heartbeat_age_sec.toFixed(0)}s)` : "ONLINE"}
              </span>
            );
          })}
        </div>

        {staleBuses.length > 0 && (
          <div style={{ marginTop: 10, fontSize: "0.8rem", color: "#fcd34d" }}>
            Dead-Reckoning active for {staleBuses.map((b) => b.bus_id).join(", ")} — position estimated from last GPS heading & speed.
          </div>
        )}
      </div>

      <div className="panel">
        <div className="panel-header">
          <div>
            <h3 className="panel-title">Live Edge-Filtered MQTT + HMAC Packet Feed</h3>
            <div style={{ fontSize: "0.76rem", color: "#94a3b8" }}>
              Emits only on state changes (BUS_FULL, DWELL_ANOMALY_40S, HEADWAY_ALERT, ETM_MISMATCH) or 30s heartbeats
            </div>
          </div>
          <span className="pill">{packets.length} recent packets</span>
        </div>

        <div className="telemetry-feed">
          {packets.length === 0 ? (
            <div style={{ color: "#94a3b8", fontSize: "0.84rem" }}>
              Press Play or Step +1 Min to stream live edge-filtered MQTT packets.
            </div>
          ) : (
            packets.map((p) => (
              <div key={p.packet_id} className={`pkt-row ${!p.hmac_verified ? "spoof" : ""}`}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                  <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                    <span className={`pill ${p.hmac_verified ? "ok" : "danger"}`}>
                      {p.hmac_verified ? <ShieldCheck size={11} /> : <ShieldAlert size={11} />}
                      {p.event_type}
                    </span>
                    <strong style={{ color: "#e2e8f0" }}>{p.topic}</strong>
                  </div>
                  <span style={{ color: "#94a3b8", fontSize: "0.73rem" }}>
                    {p.sim_time_label} · HMAC: <code>{p.hmac_signature}</code>{" "}
                    {p.hmac_verified ? "✓" : "REJECTED ✗"}
                  </span>
                </div>
                <div style={{ color: "#94a3b8", fontFamily: "monospace", fontSize: "0.74rem" }}>
                  {JSON.stringify(p.payload)}
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
