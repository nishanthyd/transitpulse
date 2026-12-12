from __future__ import annotations

import hashlib
import hmac
import json
import math
from typing import Dict, List, Optional, Tuple

from models import TelemetryPacket


class TelemetryNetwork:
    """
    Edge Event Filtering + Lightweight MQTT+HMAC Packet Emitter + Dead-Zone Dead-Reckoning.
    - Buses emit compact MQTT packets only on meaningful state transitions or 30s heartbeats.
    - Every packet carries an HMAC-SHA256 signature; spoofed packets fail verification.
    - If a bus goes silent > 90s simulated time (Dead-Zone), its position is estimated
      via dead-reckoning and its status switches to TELEMETRY_STALE (donor-blocked).
    """

    SECRET_KEY = b"transitpulse-bmtc-local-edge-hmac-2026"
    DEAD_ZONE_THRESHOLD_SEC = 90.0
    HEARTBEAT_INTERVAL_SEC = 30.0

    def __init__(self) -> None:
        self._seq = 0
        self.feed: List[TelemetryPacket] = []
        self._last_heartbeat_emit: Dict[str, float] = {}
        self._last_event_state: Dict[str, str] = {}

    def reset(self) -> None:
        self._seq = 0
        self.feed.clear()
        self._last_heartbeat_emit.clear()
        self._last_event_state.clear()

    @classmethod
    def sign_payload(cls, topic: str, payload: Dict[str, object]) -> str:
        canonical = json.dumps({"topic": topic, "payload": payload}, sort_keys=True, separators=(",", ":"))
        return hmac.new(cls.SECRET_KEY, canonical.encode("utf-8"), hashlib.sha256).hexdigest()[:16]

    @classmethod
    def verify_packet(cls, packet: TelemetryPacket) -> bool:
        expected = cls.sign_payload(packet.topic, packet.payload)
        return hmac.compare_digest(expected, packet.hmac_signature)

    def emit_packet(
        self,
        sim_time_sec: float,
        sim_time_label: str,
        route_id: str,
        bus_id: str,
        event_type: str,
        payload: Dict[str, object],
        override_signature: Optional[str] = None,
    ) -> TelemetryPacket:
        self._seq += 1
        topic = f"bmtc/route/{route_id}/bus/{bus_id}/telemetry"
        sig = override_signature or self.sign_payload(topic, payload)
        verified = hmac.compare_digest(self.sign_payload(topic, payload), sig)

        if not verified:
            event_type = "SPOOF_REJECTED"

        pkt = TelemetryPacket(
            packet_id=f"pkt-{self._seq:05d}",
            sim_time_sec=round(sim_time_sec, 1),
            sim_time_label=sim_time_label,
            topic=topic,
            bus_id=bus_id,
            route_id=route_id,
            event_type=event_type,  # type: ignore[arg-type]
            hmac_signature=sig,
            hmac_verified=verified,
            payload=payload,
        )
        if verified:
            self.feed.insert(0, pkt)
        else:
            # Log rejected spoof attempt to feed as SPOOF_REJECTED, never apply its state
            self.feed.insert(0, pkt)
        if len(self.feed) > 80:
            self.feed = self.feed[:80]
        return pkt

    def evaluate_bus_edge_telemetry(
        self,
        sim_time_sec: float,
        sim_time_label: str,
        bus_id: str,
        route_id: str,
        lat: float,
        lon: float,
        occupancy: float,
        dwell_sec: float,
        headway_min: float,
        verified_spare: bool,
        etm_sync_warning: bool,
        in_dead_zone: bool,
        last_heartbeat_age_sec: float,
        was_stale: bool,
    ) -> Optional[TelemetryPacket]:
        if in_dead_zone:
            # Bus cannot transmit inside dead-zone; silence timer ticks up
            return None

        payload_base = {
            "lat": round(lat, 5),
            "lon": round(lon, 5),
            "occ_pct": round(occupancy * 100.0, 1),
            "dwell_s": round(dwell_sec, 1),
            "hw_m": round(headway_min, 1),
        }

        if was_stale and last_heartbeat_age_sec == 0.0:
            return self.emit_packet(
                sim_time_sec,
                sim_time_label,
                route_id,
                bus_id,
                "DEAD_ZONE_RECOVERY",
                payload_base,
            )

        # Edge Event Filtering: emit immediately on critical state transitions
        event_type: Optional[str] = None
        if etm_sync_warning or verified_spare:
            event_type = "ETM_MISMATCH"
        elif occupancy >= 0.98:
            event_type = "BUS_FULL"
        elif dwell_sec >= 40.0:
            event_type = "DWELL_ANOMALY_40S"
        elif headway_min < 2.0:
            event_type = "HEADWAY_ALERT"

        prev_event = self._last_event_state.get(bus_id)
        if event_type and event_type != prev_event:
            self._last_event_state[bus_id] = event_type
            self._last_heartbeat_emit[bus_id] = sim_time_sec
            return self.emit_packet(sim_time_sec, sim_time_label, route_id, bus_id, event_type, payload_base)

        if not event_type:
            self._last_event_state.pop(bus_id, None)

        last_hb = self._last_heartbeat_emit.get(bus_id, -999.0)
        if sim_time_sec - last_hb >= self.HEARTBEAT_INTERVAL_SEC:
            self._last_heartbeat_emit[bus_id] = sim_time_sec
            return self.emit_packet(sim_time_sec, sim_time_label, route_id, bus_id, "HEARTBEAT_PING", payload_base)

        return None

    @staticmethod
    def dead_reckon_position(
        last_lat: float,
        last_lon: float,
        heading_deg: float,
        avg_speed_kmh: float,
        elapsed_sec: float,
    ) -> Tuple[float, float]:
        """Estimate bus position when mobile signal drops: last_pos + avg_speed * elapsed_time."""
        dist_km = (avg_speed_kmh / 3600.0) * max(0.0, elapsed_sec)
        # Convert km along heading to approximate lat/lon delta around Bengaluru (~12.95 N)
        rad = math.radians(heading_deg)
        d_lat = (dist_km * math.cos(rad)) / 111.0
        d_lon = (dist_km * math.sin(rad)) / (111.0 * math.cos(math.radians(last_lat)))
        return round(last_lat + d_lat, 6), round(last_lon + d_lon, 6)
