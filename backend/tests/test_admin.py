from __future__ import annotations

import os
import sys

from fastapi.testclient import TestClient

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from main import app  # noqa: E402


def test_admin_overview_whatif_and_recommendation_decision():
    client = TestClient(app)

    # Reset cleanly first -> 0 waiting requests and 0 pending recommendations
    r_reset = client.post("/api/demo/reset")
    assert r_reset.status_code == 200

    # Overview check
    r_ov = client.get("/api/admin/overview")
    assert r_ov.status_code == 200
    ov = r_ov.json()
    assert len(ov["stops"]) == 17
    assert len(ov["routes"]) == 10
    assert len(ov["buses"]) == 20
    assert len(ov["edges"]) >= 12
    assert ov["kpis"]["active_fleet"] == 20
    assert ov["kpis"]["total_waiting"] == 0
    assert [r for r in ov["recommendations"] if r["admin_decision"] == "PENDING"] == []

    # Trigger dynamic Crowd Surge on a chosen stop (e.g. Marathahalli -> Indiranagar)
    r_surge = client.post(
        "/api/demo/crowd_surge",
        json={"stop_id": "STP_MRT", "dest_stop_id": "STP_IND"},
    )
    assert r_surge.status_code == 200
    mrt = next(s for s in r_surge.json()["overview"]["stops"] if s["stop_id"] == "STP_MRT")
    assert mrt["surge_rate"] >= 0.9
    assert mrt["waiting_count"] >= 5

    # Also verify a second stop (Silk Board) works without specifying dest_stop_id
    r_surge_slk = client.post("/api/simulate-crowd-surge", json={"stop_id": "STP_SLK"})
    assert r_surge_slk.status_code == 200
    slk = next(s for s in r_surge_slk.json()["overview"]["stops"] if s["stop_id"] == "STP_SLK")
    assert slk["waiting_count"] >= 5

    # Also verify default crowd_surge (omitted body) and basavanagudi_surge alias work cleanly
    r_surge_default = client.post("/api/demo/crowd_surge")
    assert r_surge_default.status_code == 200
    r_alias = client.post("/api/demo/basavanagudi_surge")
    assert r_alias.status_code == 200
    bsg = next(s for s in r_alias.json()["overview"]["stops"] if s["stop_id"] == "STP_BSG")
    assert bsg["waiting_count"] >= 5

    # Run 4-scenario Parallel Reality simulation for the chosen stop
    r_sim = client.post("/api/simulate-whatif", json={"target_stop_id": "STP_MRT"})
    assert r_sim.status_code == 200
    sims = r_sim.json()["simulations"]
    assert len(sims) == 4
    assert sum(s["is_ai_recommended"] for s in sims) == 1

    # Accept pending recommendation -> updates bus route & active_bus_count cleanly
    pending = [r for r in r_sim.json()["overview"]["recommendations"] if r["admin_decision"] == "PENDING"]
    assert len(pending) >= 1
    rec = pending[0]
    r_dec = client.post(f"/api/recommendations/{rec['rec_id']}/decide", json={"decision": "ACCEPTED"})
    assert r_dec.status_code == 200
    assert r_dec.json()["recommendation"]["admin_decision"] == "ACCEPTED"

    updated_bus = next(b for b in r_dec.json()["overview"]["buses"] if b["bus_id"] == rec["bus_id"])
    assert updated_bus["assigned_route_id"] == rec["to_route_id"]
    assert updated_bus["proposed_route_stops"] is None

    # Network drop & ticket mismatch demo triggers
    r_net = client.post("/api/demo/network_drop")
    assert r_net.status_code == 200
    assert any(s["comm_status"] == "FAILED" for s in r_net.json()["overview"]["stops"])

    r_tm = client.post("/api/demo/ticket_mismatch")
    assert r_tm.status_code == 200
    alerts = r_tm.json()["overview"]["reconciliation_alerts"]
    assert any(a["bus_id"] == "BUS_102" and a["resolved"] == 0 for a in alerts)

    # Restore clean state
    client.post("/api/demo/reset")


def test_bus_101_dynamic_reroute_via_majestic_persists():
    from main import admin_engine

    client = TestClient(app)
    assert client.post("/api/demo/reset").status_code == 200

    # Request Majestic -> Silk Board
    r_req = client.post(
        "/api/passenger/request",
        json={
            "passenger_label": "Majestic Senior",
            "priority_type": "SENIOR",
            "origin_stop_id": "STP_MAJ",
            "dest_stop_id": "STP_SLK",
            "request_mode": "MANUAL_SELECT",
        },
    )
    assert r_req.status_code == 200

    live_before = client.get("/api/live-state").json()
    pending = [r for r in live_before["recommendations"] if r["admin_decision"] == "PENDING"]
    assert len(pending) == 1
    rec = pending[0]
    chosen_bus_id = rec["bus_id"]
    orig_route_id = rec["from_route_id"]
    assert rec["ml_score"] > 0
    assert "ML Match" in (rec.get("ml_reason") or "")

    # Admin approves via /api/admin/recommendations/{rec_id}/decide
    r_dec = client.post(
        f"/api/admin/recommendations/{rec['rec_id']}/decide",
        json={"decision": "APPROVED"},
    )
    assert r_dec.status_code == 200

    live_after = client.get("/api/live-state").json()
    chosen_bus = next(b for b in live_after["buses"] if b["bus_id"] == chosen_bus_id)
    assert chosen_bus["status"] == "REROUTED"
    assert chosen_bus["route_id"] == "DYNAMIC"
    assert chosen_bus["route_name"] == "Special: Majestic → Silk Board"
    assert chosen_bus["stops"] == ["STP_MAJ", "STP_SLK"]
    assert chosen_bus["destination_stop_id"] == "STP_SLK"
    da = chosen_bus["dispatch_assignment"]
    assert da is not None
    assert da["passenger_breakdown"]["senior"] == 1

    # Advance bus movement 1 tick -> stays REROUTED mid-trip with DYNAMIC route
    admin_engine.advance_buses_step(step_progress=0.4)
    bus_mid = next(
        b for b in client.get("/api/live-state").json()["buses"] if b["bus_id"] == chosen_bus_id
    )
    assert bus_mid["status"] == "REROUTED"
    assert bus_mid["route_id"] == "DYNAMIC"
    assert bus_mid["next_stop_id"] in ("STP_MAJ", "STP_SLK")

    # Advance until final stop STP_SLK -> one-time trip completes without looping back to STP_MAJ
    for _ in range(8):
        admin_engine.advance_buses_step(step_progress=0.4)

    live_done = client.get("/api/live-state").json()
    bus_done = next(b for b in live_done["buses"] if b["bus_id"] == chosen_bus_id)
    assert bus_done["dispatch_assignment"] is None
    assert bus_done["route_id"] == orig_route_id
    assert bus_done["route_name"] == "Arrived • Silk Board"
    assert bus_done["current_stop_id"] == "STP_SLK"
    assert bus_done["segment_progress"] == 0.0
    assert bus_done["status"] != "REROUTED"
    assert bus_done["completed_trip"]["final_stop_id"] == "STP_SLK"
    assert live_done["metrics"]["total_waiting"] == 0

    # Advancing further ticks stays on standby at Silk Board without looping back to STP_MAJ
    for _ in range(4):
        admin_engine.advance_buses_step(step_progress=0.4)
    bus_later = next(
        b for b in client.get("/api/live-state").json()["buses"] if b["bus_id"] == chosen_bus_id
    )
    assert bus_later["route_id"] == orig_route_id
    assert bus_later["current_stop_id"] == "STP_SLK"

    client.post("/api/demo/reset")
