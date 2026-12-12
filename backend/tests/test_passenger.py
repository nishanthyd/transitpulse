from __future__ import annotations

import os
import sys
import tempfile

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from database import get_connection, init_db  # noqa: E402
from main import app  # noqa: E402
import passenger_service as ps  # noqa: E402
from seed_data import seed_database  # noqa: E402


def test_identical_headcount_prioritizes_senior_stop():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "test_core.db")
        init_db(db_path, reset=True)
        seed_database(db_path)

        # Clear waiting requests so two stops can have exact identical headcount = 1
        conn = get_connection(db_path)
        try:
            conn.execute("DELETE FROM passenger_requests;")
            conn.execute("UPDATE stops SET waiting_count = 0;")
            conn.commit()
        finally:
            conn.close()

        # Stop A (STP_BSG): 1 SENIOR (2.5x); Stop B (STP_JYN): 1 GENERAL (1.0x)
        r_senior = ps.create_passenger_request(
            "Senior Rider", "SENIOR", "STP_BSG", "STP_IND", "MANUAL_SELECT", db_path=db_path
        )
        r_general = ps.create_passenger_request(
            "Regular Rider", "GENERAL", "STP_JYN", "STP_IND", "MANUAL_SELECT", db_path=db_path
        )

        # Advance 60 seconds so priority_score diverges strictly (2.5 vs 1.0)
        for _ in range(60):
            ps.tick_waiting_queues(db_path=db_path)

        stops = ps.list_stops_with_urgency(db_path=db_path)
        bsg = next(s for s in stops if s["stop_id"] == "STP_BSG")
        jyn = next(s for s in stops if s["stop_id"] == "STP_JYN")

        assert bsg["waiting_count"] == 1
        assert jyn["waiting_count"] == 1
        assert bsg["stop_urgency_score"] == pytest.approx(2.5, abs=0.01)
        assert jyn["stop_urgency_score"] == pytest.approx(1.0, abs=0.01)
        assert bsg["urgency_rank"] < jyn["urgency_rank"]

        st_s = ps.get_passenger_status(r_senior["request_id"], db_path=db_path)
        st_g = ps.get_passenger_status(r_general["request_id"], db_path=db_path)
        assert st_s["stop_urgency_rank"] == 1
        assert st_g["stop_urgency_rank"] == 2


def test_locate_fallback_and_passenger_api_lifecycle():
    client = TestClient(app)
    assert client.post("/api/demo/reset").status_code == 200

    # Health & stops
    assert client.get("/api/health").status_code == 200
    stops = client.get("/api/stops").json()
    assert len(stops) == 57
    # Corridor-scoped stops for STP_EC1 returns only connected corridor stops (including Electronic City Phase 2)
    ec1_dests = client.get("/api/stops", params={"origin_stop_id": "STP_EC1"}).json()
    ec1_ids = {s["stop_id"] for s in ec1_dests}
    assert "STP_EC2" in ec1_ids and "STP_SLK_JNC" in ec1_ids and "STP_HBG" in ec1_ids
    assert "STP_VJN" not in ec1_ids
    # Pink corridor check on 342F (Tavarekere -> Bilekahalli connected, not Whitefield ITPL)
    tvr_ids = {s["stop_id"] for s in client.get("/api/stops", params={"origin_stop_id": "STP_TVR"}).json()}
    assert "STP_BLK" in tvr_ids and "STP_GTG" in tvr_ids
    assert "STP_WFD" not in tvr_ids

    # GPS near Silk Board
    loc_slk = client.post("/api/passenger/locate", json={"lat": 12.9177, "lon": 77.6238}).json()
    assert loc_slk["stop"]["stop_id"] == "STP_SLK"
    assert loc_slk["fallback_used"] is False

    # Missing GPS -> graceful fallback to STP_BSG
    loc_fb = client.post("/api/passenger/locate", json={}).json()
    assert loc_fb["stop"]["stop_id"] == "STP_BSG"
    assert loc_fb["fallback_used"] is True

    # Create passenger request -> check status -> board -> verify ticket & occupancy
    r_req = client.post(
        "/api/passenger/request",
        json={
            "passenger_label": "Amma Test",
            "priority_type": "SENIOR",
            "origin_stop_id": "STP_BSG",
            "dest_stop_id": "STP_IND",
            "request_mode": "LIVE_GPS",
        },
    )
    assert r_req.status_code == 200
    req_data = r_req.json()
    req_id = req_data["request_id"]
    assert req_data["priority_weight"] == 2.5
    assert req_data["incoming_bus"]["available_seats"] >= 0

    r_status = client.get(f"/api/passenger/status/{req_id}")
    assert r_status.status_code == 200
    assert 1 <= r_status.json()["queue_position"] <= r_status.json()["queue_total"]

    r_board = client.post(f"/api/passenger/board/{req_id}")
    assert r_board.status_code == 200
    assert r_board.json()["status"] == "BOARDED"
    assert r_board.json()["fare_type"] == "PASS_TAP"

    # Second request -> cancel
    r_req2 = client.post(
        "/api/passenger/request",
        json={
            "passenger_label": "",
            "priority_type": "STUDENT",
            "origin_stop_id": "STP_KRM",
            "dest_stop_id": "STP_MRT",
            "request_mode": "MANUAL_SELECT",
        },
    )
    assert r_req2.status_code == 200
    req_id2 = r_req2.json()["request_id"]
    r_cancel = client.post(f"/api/passenger/cancel/{req_id2}")
    assert r_cancel.status_code == 200
    assert r_cancel.json()["status"] == "CANCELLED"

    # Cancelling the only waiting rider on STP_KRM -> STP_MRT removes its PENDING recommendation
    live = client.get("/api/live-state").json()
    assert not any(
        r["admin_decision"] == "PENDING"
        and r.get("corridor_origin_id") == "STP_KRM"
        and r.get("corridor_dest_id") == "STP_MRT"
        for r in live["recommendations"]
    )

    # WebSocket /ws/live initial snapshot
    with client.websocket_connect("/ws/live") as ws:
        snap = ws.receive_json()
        assert len(snap["stops"]) == 57
        assert len(snap["buses"]) == 34
