from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient  # noqa: E402
from database import get_connection, init_db  # noqa: E402
from main import app  # noqa: E402
from metro_fallback import get_metro_alternative  # noqa: E402
from seed_data import seed_database  # noqa: E402


def test_metro_fallback_low_vs_high_load_banashankari_to_indiranagar():
    routes = [
        {
            "route_id": "RT_201R",
            "ordered_stop_ids": ["STP_BSK", "STP_JYN", "STP_KRM", "STP_IND"],
        }
    ]
    low_load_buses = [
        {
            "bus_id": "BUS_101",
            "assigned_route_id": "RT_201R",
            "capacity": 60,
            "sensor_occupancy": 18,
            "expected_route_stops": ["STP_JYN", "STP_KRM", "STP_IND"],
            "current_stop_id": "STP_BSK",
        },
        {
            "bus_id": "BUS_102",
            "assigned_route_id": "RT_201R",
            "capacity": 60,
            "sensor_occupancy": 20,
            "expected_route_stops": ["STP_KRM", "STP_IND"],
            "current_stop_id": "STP_JYN",
        },
    ]

    # (a) Low-load buses -> metro_alternative must be None
    assert (
        get_metro_alternative("STP_BSK", "STP_IND", low_load_buses, routes, waiting_count_on_corridor=1)
        is None
    )

    # (b) >= 80% full buses -> Green -> Purple via Majestic
    crowded_buses = [
        {
            "bus_id": "BUS_101",
            "assigned_route_id": "RT_201R",
            "capacity": 60,
            "sensor_occupancy": 51,
            "expected_route_stops": ["STP_JYN", "STP_KRM", "STP_IND"],
            "current_stop_id": "STP_BSK",
        },
        {
            "bus_id": "BUS_102",
            "assigned_route_id": "RT_201R",
            "capacity": 60,
            "sensor_occupancy": 49,
            "expected_route_stops": ["STP_KRM", "STP_IND"],
            "current_stop_id": "STP_JYN",
        },
    ]
    alt = get_metro_alternative("STP_BSK", "STP_IND", crowded_buses, routes, waiting_count_on_corridor=1)
    assert alt is not None
    assert alt["board_station"] == "Banashankari"
    assert alt["board_line"] == "Green Line"
    assert alt["interchange"] == "Majestic"
    assert alt["needs_interchange"] is True
    assert alt["exit_station"] == "Indiranagar"
    assert alt["exit_line"] == "Purple Line"
    assert alt["fare"] >= 40
    assert alt["eta_mins"] > 0

    # (c) Unmapped stop (Silk Board) -> None even when crowded
    assert (
        get_metro_alternative("STP_SLK", "STP_IND", crowded_buses, routes, waiting_count_on_corridor=5)
        is None
    )


def test_metro_check_endpoint_with_waiting_corridor_gate():
    client = TestClient(app)
    client.post("/api/demo/reset").raise_for_status()

    # Initially RT_201R buses carry ~20/60 (~33%) -> check returns None
    res0 = client.get("/api/metro/check", params={"origin": "STP_BSK", "dest": "STP_IND"})
    assert res0.status_code == 200
    assert res0.json()["available"] is False
    assert res0.json()["metro_alternative"] is None

    # Create 3 passenger requests on STP_BSK -> STP_IND to trigger crowding gate
    req_ids = []
    for i in range(3):
        r = client.post(
            "/api/passenger/request",
            json={
                "priority_type": "GENERAL",
                "origin_stop_id": "STP_BSK",
                "dest_stop_id": "STP_IND",
                "request_mode": "MANUAL_SELECT",
            },
        )
        assert r.status_code == 200
        data = r.json()
        req_ids.append(data["request_id"])
        if i < 2:
            assert data["metro_alternative"] is None
        else:
            alt = data["metro_alternative"]
            assert alt is not None
            assert alt["board_station"] == "Banashankari"
            assert alt["interchange"] == "Majestic"
            assert alt["exit_station"] == "Indiranagar"
            assert alt["fare"] >= 40

    # Live state and /api/metro/check both reflect metro_alternative now
    res1 = client.get("/api/metro/check", params={"origin": "STP_BSK", "dest": "STP_IND"})
    assert res1.json()["available"] is True
    assert res1.json()["metro_alternative"]["exit_line"] == "Purple Line"

    live = client.get("/api/live-state").json()
    matched = next(p for p in live["passenger_requests"] if p["request_id"] == req_ids[-1])
    assert matched["metro_alternative"]["board_station"] == "Banashankari"

    client.post("/api/demo/reset").raise_for_status()
