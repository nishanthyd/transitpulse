from __future__ import annotations

import os
import sys
import tempfile

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from database import DatabaseManager  # noqa: E402
from forecaster import DemandForecaster  # noqa: E402
from main import app  # noqa: E402
from models import BusSnapshot, SimulationConfig  # noqa: E402
from network_data import ROUTES_CATALOG, STOPS_CATALOG, create_initial_fleet  # noqa: E402
from no_harm import CandidateAction, NoHarmValidator  # noqa: E402
from service_debt import ServiceDebtEngine  # noqa: E402
from sim_engine import DualWorldSimEngine  # noqa: E402
from telemetry_net import TelemetryNetwork  # noqa: E402


def test_network_fleet_and_continuous_movement():
    assert len(ROUTES_CATALOG) == 5
    assert len(STOPS_CATALOG) == 25
    assert len(create_initial_fleet()) == 20

    with tempfile.TemporaryDirectory() as tmpdir:
        db = DatabaseManager(os.path.join(tmpdir, "test.db"))
        engine = DualWorldSimEngine(db=db, seed=11)
        s0 = engine.get_state()
        initial_coords = {(b.bus_id, b.lat, b.lon) for b in s0.buses}

        # Advance 1 simulated minute
        s1 = engine.advance(60.0)
        assert s1.fleet_total == 20
        assert s1.baseline_world.active_fleet_count == 20
        assert s1.transitpulse_world.active_fleet_count == 20
        moved_coords = {(b.bus_id, b.lat, b.lon) for b in s1.buses}
        assert moved_coords != initial_coords


def test_weighted_service_debt_and_priority_boarding():
    cfg = SimulationConfig(senior_weight=2.0, student_weight=1.25, regular_weight=1.0)
    sd = ServiceDebtEngine(cfg)
    sd.add_arrivals("BLD", "500-D", 0.0, {"senior": 1, "student": 1, "regular": 2})
    sd.advance_wait_times(300.0)  # 5 minutes

    m = sd.compute_stop_metrics("BLD")
    assert m["service_debt"] == pytest.approx(26.25, abs=0.01)

    res = sd.board_bus("BLD", "500-D", available_seats=2, mode="weighted")
    assert res["senior"] == 1
    assert res["student"] == 1
    assert res["regular"] == 0
    assert res["left_behind"] == 2


def test_mqtt_hmac_and_dead_zone_dead_reckoning():
    net = TelemetryNetwork()
    pkt_valid = net.emit_packet(10.0, "08:15:10 AM", "500-D", "KA-01-F-1001", "HEARTBEAT_PING", {"occ_pct": 50.0})
    assert pkt_valid.hmac_verified is True

    pkt_spoof = net.emit_packet(
        12.0, "08:15:12 AM", "500-D", "KA-01-F-1001", "BUS_FULL", {"occ_pct": 100.0},
        override_signature="tampered12345678"
    )
    assert pkt_spoof.hmac_verified is False
    assert pkt_spoof.event_type == "SPOOF_REJECTED"

    # Dead-reckoning calculation
    dr_lat, dr_lon = TelemetryNetwork.dead_reckon_position(12.9279, 77.6762, 45.0, 24.0, 120.0)
    assert dr_lat > 12.9279
    assert dr_lon > 77.6762


def test_etm_lie_detector_and_sync_warning():
    spare = DemandForecaster.infer_etm_and_left_behind(
        expected_arrivals_window=10.0,
        observed_boardings=4,
        available_seats=42,
        dwell_sec=20.0,
        reported_crowded=True,
        paid_tickets=9,
        zero_value_shakti_tickets=5,
        pass_taps=4,
        capacity=60,
    )
    assert spare["verified_spare_capacity"] is True
    assert spare["etm_sync_warning"] is False

    sync_warn = DemandForecaster.infer_etm_and_left_behind(
        expected_arrivals_window=12.0,
        observed_boardings=0,
        available_seats=36,
        dwell_sec=43.0,
        reported_crowded=False,
        paid_tickets=12,
        zero_value_shakti_tickets=6,
        pass_taps=6,
        capacity=60,
    )
    assert sync_warn["etm_sync_warning"] is True


def test_no_harm_rejects_overload_decay_and_stale_signal():
    validator = NoHarmValidator()
    cfg = SimulationConfig(max_donor_occupancy=0.85, max_donor_wait_increase=0.10)

    stale_bus = BusSnapshot(
        bus_id="KA-01-F-1006",
        route_id="500-CA",
        original_route_id="500-CA",
        segment_idx=1,
        segment_progress=0.5,
        current_stop_id="KRM",
        current_stop_name="Koramangala Water Tank",
        next_stop_id="DML",
        next_stop_name="Domlur Flyover",
        lat=12.94,
        lon=77.63,
        total_etm_load=18,
        true_onboard=18,
        occupancy_pct=30.0,
        telemetry_status="TELEMETRY_STALE",
        last_heartbeat_age_sec=110.0,
    )
    cand_stale = CandidateAction(
        tier=3,
        action_type="FULL_REALLOCATION",
        target_route_id="500-D",
        donor_route_id="500-CA",
        bus=stale_bus,
        deadhead_transfer_min=5.5,
        remaining_peak_window_min=35.0,
    )
    rec_stale = validator.evaluate(
        "rec-stale", 50.0, cand_stale, cfg, 900.0, 600.0, 35, 3.5, 4, 5.0, 4, 0.30, 1.0, 1.0
    )
    assert rec_stale.status == "REJECTED"
    assert "telemetry_stale" in (rec_stale.rejection_reason or "").lower()

    crowded_bus = stale_bus.model_copy(
        update={"route_id": "335-E", "telemetry_status": "ONLINE", "last_heartbeat_age_sec": 0.0, "occupancy_pct": 83.3}
    )
    cand_overload = CandidateAction(
        tier=3,
        action_type="FULL_REALLOCATION",
        target_route_id="500-D",
        donor_route_id="335-E",
        bus=crowded_bus,
        deadhead_transfer_min=9.0,
        remaining_peak_window_min=30.0,
    )
    rec_overload = validator.evaluate(
        "rec-overload", 50.0, cand_overload, cfg, 900.0, 600.0, 35, 3.5, 14, 8.0, 4, 0.84, 2.5, 1.0, forced_bad_test=True
    )
    assert rec_overload.status == "REJECTED"
    assert "85%" in (rec_overload.rejection_reason or "")


def test_chaos_scenarios_bunching_dead_zone_and_websocket():
    client = TestClient(app)
    r_reset = client.post("/api/control", json={"action": "reset"})
    assert r_reset.status_code == 200
    assert r_reset.json()["fleet_total"] == 20

    # Trigger bunching -> Tier 1 BUNCHING_HOLD
    r_bunch = client.post("/api/chaos/bus_bunching")
    assert r_bunch.status_code == 200
    actions = [r["action_type"] for r in r_bunch.json()["recommendations"]]
    assert "BUNCHING_HOLD" in actions

    # Trigger dead zone -> TELEMETRY_STALE bus present
    r_dz = client.post("/api/chaos/dead_zone")
    assert r_dz.status_code == 200
    assert r_dz.json()["dead_zone_active"] is True
    assert any(b["telemetry_status"] == "TELEMETRY_STALE" for b in r_dz.json()["buses"])

    # Trigger force bad transfer -> REJECTED card present
    r_bad = client.post("/api/chaos/force_bad_transfer")
    assert r_bad.status_code == 200
    assert len(r_bad.json()["rejected_recommendations"]) >= 1

    # Trigger ticket mismatch -> VERIFIED_SPARE_CAPACITY & ETM_SYNC_WARNING
    r_etm = client.post("/api/chaos/etm_anomaly")
    assert r_etm.status_code == 200
    badges = {b["status_badge"] for b in r_etm.json()["buses"] if b["status_badge"]}
    assert "VERIFIED_SPARE_CAPACITY" in badges
    assert "ETM_SYNC_WARNING" in badges

    # WebSocket streams initial SimulationState cleanly
    with client.websocket_connect("/ws/sim") as ws:
        msg = ws.receive_json()
        assert msg["fleet_total"] == 20
        assert len(msg["stops"]) == 25
