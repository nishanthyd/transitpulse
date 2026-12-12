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
    # include_even_if_uncrowded=True still returns full route & station list
    compare = get_metro_alternative(
        "STP_BSK",
        "STP_IND",
        low_load_buses,
        routes,
        waiting_count_on_corridor=1,
        include_even_if_uncrowded=True,
    )
    assert compare is not None
    assert compare["crowded"] is False
    assert compare["board_station"] == "Banashankari"
    assert compare["exit_station"] == "Indiranagar"
    assert "Majestic" in compare["stations"]

    # (b) >= 70% full buses -> Green -> Purple via Majestic
    crowded_buses = [
        {
            "bus_id": "BUS_101",
            "assigned_route_id": "RT_201R",
            "capacity": 60,
            "sensor_occupancy": 44,
            "expected_route_stops": ["STP_JYN", "STP_KRM", "STP_IND"],
            "current_stop_id": "STP_BSK",
        },
        {
            "bus_id": "BUS_102",
            "assigned_route_id": "RT_201R",
            "capacity": 60,
            "sensor_occupancy": 43,
            "expected_route_stops": ["STP_KRM", "STP_IND"],
            "current_stop_id": "STP_JYN",
        },
    ]
    alt = get_metro_alternative("STP_BSK", "STP_IND", crowded_buses, routes, waiting_count_on_corridor=1)
    assert alt is not None
    assert alt["crowded"] is True
    assert alt["board_station"] == "Banashankari"
    assert alt["board_line"] == "Green Line"
    assert alt["board_line_color"] == "#16a34a"
    assert alt["interchange"] == "Majestic"
    assert alt["needs_interchange"] is True
    assert alt["exit_station"] == "Indiranagar"
    assert alt["exit_line"] == "Purple Line"
    assert alt["exit_line_color"] == "#9333ea"
    assert alt["stations"][0] == "Banashankari"
    assert alt["stations"][-1] == "Indiranagar"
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

    # Initially RT_201R buses carry ~20/60 (~33%) -> check returns available=False, metro_eligible=True
    res0 = client.get("/api/metro/check", params={"origin": "STP_BSK", "dest": "STP_IND"})
    assert res0.status_code == 200
    assert res0.json()["available"] is False
    assert res0.json()["metro_eligible"] is True
    assert res0.json()["metro_alternative"] is None

    # include_even_if_uncrowded=true returns full station list and fare
    res_cmp = client.get(
        "/api/metro/check",
        params={"origin": "STP_BSK", "dest": "STP_IND", "include_even_if_uncrowded": "true"},
    )
    assert res_cmp.status_code == 200
    assert res_cmp.json()["metro_alternative"]["board_station"] == "Banashankari"
    assert len(res_cmp.json()["metro_alternative"]["stations"]) >= 10

    # Create 2 passenger requests on STP_BSK -> STP_IND to trigger >= 2 waiting corridor gate
    req_ids = []
    for i in range(2):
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
        if i == 0:
            assert data["metro_alternative"] is None
        else:
            alt = data["metro_alternative"]
            assert alt is not None
            assert alt["board_station"] == "Banashankari"
            assert alt["interchange"] == "Majestic"
            assert alt["exit_station"] == "Indiranagar"
            assert alt["fare"] >= 40

    # Cancelling via /api/passenger/request/{id}/cancel alias removes from waiting count
    cancel_res = client.post(f"/api/passenger/request/{req_ids[-1]}/cancel")
    assert cancel_res.status_code == 200

    res1 = client.get("/api/metro/check", params={"origin": "STP_BSK", "dest": "STP_IND"})
    assert res1.json()["available"] is False

    client.post("/api/demo/reset").raise_for_status()
