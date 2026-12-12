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

    # (c) Unmapped stop (Marathahalli) -> None even when crowded
    assert (
        get_metro_alternative("STP_MRT", "STP_IND", crowded_buses, routes, waiting_count_on_corridor=5)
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

    # Verify /api/metro/stations catalog & Green/Purple/Yellow/Pink stations
    cat = client.get("/api/metro/stations").json()
    green_names = [s["name"] for s in cat["green_line"]]
    purple_names = [s["name"] for s in cat["purple_line"]]
    yellow_names = [s["name"] for s in cat["yellow_line"]]
    pink_names = [s["name"] for s in cat["pink_line"]]
    assert "Nagasandra" in green_names and "Yeshwantpur" in green_names and "Malleswaram" in green_names and "Silk Institute" in green_names
    assert "Challaghatta" in purple_names and "Kengeri" in purple_names and "Whitefield (Kadugodi)" in purple_names
    assert "RV Road" in yellow_names and "Jayadeva Hospital" in yellow_names and "Bommasandra" in yellow_names
    assert "Kalena Agrahara" in pink_names and "MG Road" in pink_names and "Nagawara" in pink_names

    # Line-scoped filtering: single-line Pink station shows only Pink stations; interchange Jayadeva shows Yellow + Pink
    pink_scoped = client.get("/api/metro/stations", params={"from_station": "Tavarekere"}).json()["scoped_stations"]
    assert all(s["lines"] == ["Pink Line"] or "Pink Line" in s["lines"] for s in pink_scoped)
    assert all("Pink Line" in s["lines"] for s in pink_scoped)
    jay_scoped = client.get("/api/metro/stations", params={"from_station": "Jayadeva Hospital"}).json()["scoped_stations"]
    assert any("Yellow Line" in s["lines"] for s in jay_scoped)
    assert any("Pink Line" in s["lines"] for s in jay_scoped)
    assert not any(s["lines"] == ["Green Line"] for s in jay_scoped)

    # Yellow -> Pink interchange via Jayadeva Hospital (Bommanahalli -> Dairy Circle)
    res_yp = client.get(
        "/api/metro/check",
        params={"origin": "STP_BMH", "dest": "STP_DRY", "include_even_if_uncrowded": "true"},
    )
    assert res_yp.status_code == 200
    alt_yp = res_yp.json()["metro_alternative"]
    assert alt_yp["board_station"] == "Bommanahalli"
    assert alt_yp["exit_station"] == "Dairy Circle"
    assert alt_yp["interchange"] == "Jayadeva Hospital"
    assert alt_yp["board_line"] == "Yellow Line"
    assert alt_yp["exit_line"] == "Pink Line"

    # Kengeri TTMC -> Whitefield ITPL on Purple Line (no interchange)
    res_pw = client.get(
        "/api/metro/check",
        params={"origin": "STP_KNG", "dest": "STP_WFD", "include_even_if_uncrowded": "true"},
    )
    assert res_pw.status_code == 200
    alt_pw = res_pw.json()["metro_alternative"]
    assert alt_pw["board_station"] == "Kengeri"
    assert alt_pw["exit_station"] == "Whitefield (Kadugodi)"
    assert alt_pw["needs_interchange"] is False
    assert 10 <= alt_pw["fare"] <= 60

    # Yeshwantpur TTMC -> Banashankari on Green Line (no interchange)
    res_gr = client.get(
        "/api/metro/check",
        params={"origin": "STP_YPR", "dest": "STP_BSK", "include_even_if_uncrowded": "true"},
    )
    assert res_gr.status_code == 200
    alt_gr = res_gr.json()["metro_alternative"]
    assert alt_gr["board_station"] == "Yeshwantpur"
    assert alt_gr["exit_station"] == "Banashankari"
    assert alt_gr["board_line"] == "Green Line"
    assert 10 <= alt_gr["fare"] <= 60

    client.post("/api/demo/reset").raise_for_status()
