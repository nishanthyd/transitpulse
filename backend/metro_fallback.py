from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from database import DEFAULT_DB_PATH, get_connection

# Real Bengaluru Namma Metro Purple & Green Line ordered station lists
PURPLE_LINE_STATIONS: List[str] = [
    "Whitefield (Kadugodi)",
    "Hopefarm Channasandra",
    "Kadugodi Tree Park",
    "Pattandur Agrahara",
    "Sri Sathya Sai Hospital",
    "Nallurhalli",
    "Kundalahalli",
    "Seetharampalya",
    "Hoodi",
    "Garudacharapalya",
    "Singayyanapalya",
    "KR Pura",
    "Benniganahalli",
    "Baiyappanahalli",
    "Swami Vivekananda Road",
    "Indiranagar",
    "Halasuru",
    "Trinity",
    "MG Road",
    "Cubbon Park",
    "Vidhana Soudha",
    "Sir M Visvesvaraya",
    "Majestic",
    "Krantivira Sangolli Rayanna",
    "Magadi Road",
    "Hosahalli",
    "Vijayanagar",
    "Attiguppe",
    "Deepanjali Nagar",
    "Mysuru Road",
    "Nayandahalli",
    "Rajarajeshwari Nagar",
    "Jnanabharathi",
    "Pattanagere",
    "Kengeri Bus Terminal",
    "Kengeri",
    "Challaghatta",
]

GREEN_LINE_STATIONS: List[str] = [
    "Madavara",
    "Chikkabidarakallu",
    "Manjunath Nagar",
    "Nagasandra",
    "Dasarahalli",
    "Jalahalli",
    "Peenya Industry",
    "Peenya",
    "Goraguntepalya",
    "Yeshwanthpur",
    "Sandal Soap Factory",
    "Mahalakshmi",
    "Rajajinagar",
    "Kuvempu Road",
    "Srirampura",
    "Mantri Square Sampige Road",
    "Majestic",
    "Chickpete",
    "KR Market",
    "National College",
    "Lalbagh",
    "South End Circle",
    "Jayanagar",
    "Rashtreeya Vidyalaya Road",
    "Banashankari",
    "Jaya Prakash Nagar",
    "Yelachenahalli",
    "Konanakunte Cross",
    "Doddakallasandra",
    "Vajarahalli",
    "Talaghattapura",
    "Silk Institute",
]

INTERCHANGE_STATION = "Majestic"

# Map existing BMTC stops in TransitPulse to nearest Green/Purple Line Metro station
STOP_TO_METRO: Dict[str, Optional[Dict[str, Any]]] = {
    "STP_MAJ": {
        "station": "Majestic",
        "lines": ["Purple Line", "Green Line"],
        "primary_line": "Purple & Green Interchange",
    },
    "STP_BSG": {
        "station": "National College",
        "lines": ["Green Line"],
        "primary_line": "Green Line",
    },
    "STP_JYN": {
        "station": "Jayanagar",
        "lines": ["Green Line"],
        "primary_line": "Green Line",
    },
    "STP_BSK": {
        "station": "Banashankari",
        "lines": ["Green Line"],
        "primary_line": "Green Line",
    },
    "STP_IND": {
        "station": "Indiranagar",
        "lines": ["Purple Line"],
        "primary_line": "Purple Line",
    },
    "STP_SLK": None,
    "STP_KRM": None,
    "STP_MRT": None,
}

_LINE_STATIONS: Dict[str, List[str]] = {
    "Purple Line": PURPLE_LINE_STATIONS,
    "Green Line": GREEN_LINE_STATIONS,
}


def calculate_bmrcl_fare(station_count: int) -> int:
    """Compute realistic BMRCL metro fare from station hop count."""
    if station_count <= 2:
        return 10
    if station_count <= 5:
        return 20
    if station_count <= 9:
        return 30
    if station_count <= 14:
        return 40
    if station_count <= 19:
        return 50
    return 60


def _station_sequence_on_line(line_name: str, start_station: str, end_station: str) -> List[str]:
    stations = _LINE_STATIONS[line_name]
    i1 = stations.index(start_station)
    i2 = stations.index(end_station)
    if i1 <= i2:
        return stations[i1 : i2 + 1]
    return list(reversed(stations[i2 : i1 + 1]))


def _line_color_meta(line_name: str) -> Dict[str, str]:
    if "Purple" in line_name:
        return {"name": "Purple Line", "short": "Purple", "hex": "#9333ea"}
    return {"name": "Green Line", "short": "Green", "hex": "#16a34a"}


def _compute_metro_trip(origin_stop_id: str, dest_stop_id: str) -> Optional[Dict[str, Any]]:
    orig_meta = STOP_TO_METRO.get(origin_stop_id)
    dest_meta = STOP_TO_METRO.get(dest_stop_id)
    if not orig_meta or not dest_meta:
        return None

    board_station = orig_meta["station"]
    exit_station = dest_meta["station"]
    if board_station == exit_station:
        return None

    shared_lines = [ln for ln in orig_meta["lines"] if ln in dest_meta["lines"]]
    if shared_lines:
        chosen_line = shared_lines[0]
        station_list = _station_sequence_on_line(chosen_line, board_station, exit_station)
        hops = len(station_list) - 1
        needs_interchange = False
        board_line = chosen_line
        exit_line = chosen_line
        interchange_station = None
        line_summary = chosen_line
    else:
        board_line = orig_meta["lines"][0]
        exit_line = dest_meta["lines"][0]
        first_leg = _station_sequence_on_line(board_line, board_station, INTERCHANGE_STATION)
        second_leg = _station_sequence_on_line(exit_line, INTERCHANGE_STATION, exit_station)
        station_list = first_leg + second_leg[1:]
        hops = (len(first_leg) - 1) + (len(second_leg) - 1)
        needs_interchange = True
        interchange_station = INTERCHANGE_STATION
        short_board = board_line.replace(" Line", "")
        short_exit = exit_line.replace(" Line", "")
        line_summary = f"{short_board} → {short_exit} via {INTERCHANGE_STATION}"

    eta_mins = max(3, int(round(hops * 2.5 + (4.0 if needs_interchange else 0.0))))
    fare = calculate_bmrcl_fare(hops)
    b_color = _line_color_meta(board_line)
    e_color = _line_color_meta(exit_line)

    return {
        "board_station": board_station,
        "board_line": board_line,
        "board_line_color": b_color["hex"],
        "exit_station": exit_station,
        "exit_line": exit_line,
        "exit_line_color": e_color["hex"],
        "interchange": interchange_station,
        "needs_interchange": needs_interchange,
        "line_summary": line_summary,
        "stations": station_list,
        "station_count": hops,
        "eta_mins": eta_mins,
        "fare": fare,
    }


def _extract_bus_stops(bus: Dict[str, Any], routes_by_id: Dict[str, Dict[str, Any]]) -> List[str]:
    stops: List[str] = []
    for key in ("stops", "expected_route_stops", "stops_json"):
        raw = bus.get(key)
        if isinstance(raw, str) and raw:
            try:
                raw = json.loads(raw)
            except Exception:
                raw = None
        if isinstance(raw, list):
            for s in raw:
                if s and s not in stops:
                    stops.append(s)

    rt = routes_by_id.get(bus.get("assigned_route_id") or "")
    if rt:
        rt_stops = rt.get("ordered_stop_ids") or []
        if isinstance(rt_stops, str):
            try:
                rt_stops = json.loads(rt_stops)
            except Exception:
                rt_stops = []
        for s in rt_stops:
            if s and s not in stops:
                stops.append(s)

    curr = bus.get("current_stop_id")
    if curr and curr not in stops:
        stops.append(curr)
    return stops


def get_metro_alternative(
    origin_stop_id: str,
    dest_stop_id: str,
    buses: List[Dict[str, Any]],
    routes: List[Dict[str, Any]],
    waiting_count_on_corridor: int = 0,
    include_even_if_uncrowded: bool = False,
) -> Optional[Dict[str, Any]]:
    """
    Return a Namma Metro Green/Purple Line alternative when:
      1) Both origin and destination map to Green/Purple Line stations, AND
      2) Direct corridor buses are crowded (avg occupancy >= 70% OR avg free seats <= 18)
         OR >= 2 passengers are waiting on that corridor (unless include_even_if_uncrowded=True).
    """
    trip = _compute_metro_trip(origin_stop_id, dest_stop_id)
    if not trip:
        return None

    routes_by_id = {r["route_id"]: r for r in (routes or [])}

    direct_buses: List[Dict[str, Any]] = []
    origin_buses: List[Dict[str, Any]] = []
    for b in buses or []:
        if b.get("comm_status") == "FAILED":
            continue
        b_stops = _extract_bus_stops(b, routes_by_id)
        if origin_stop_id in b_stops and dest_stop_id in b_stops:
            direct_buses.append(b)
        elif origin_stop_id in b_stops:
            origin_buses.append(b)

    corridor_buses = direct_buses if direct_buses else origin_buses

    is_crowded = False
    crowd_reason = ""
    if corridor_buses:
        occ_ratios = []
        free_list = []
        for b in corridor_buses:
            cap = max(1, int(b.get("capacity") or 60))
            occ = max(0, int(b.get("sensor_occupancy") or 0))
            occ_ratios.append(occ / cap)
            free_list.append(max(0, cap - occ))
        avg_occ = sum(occ_ratios) / len(occ_ratios)
        avg_free = sum(free_list) / len(free_list)
        if avg_occ >= 0.70 or avg_free <= 18.0:
            is_crowded = True
            crowd_reason = f"Corridor buses at {int(round(avg_occ * 100))}% occupancy"

    if not is_crowded and int(waiting_count_on_corridor or 0) >= 2:
        is_crowded = True
        crowd_reason = f"{int(waiting_count_on_corridor)} riders waiting on this corridor"

    if not is_crowded and not include_even_if_uncrowded:
        return None

    return {
        **trip,
        "crowded": is_crowded,
        "crowd_reason": crowd_reason or "Metro route comparison",
    }


def get_metro_alternative_from_db(
    origin_stop_id: str,
    dest_stop_id: str,
    db_path: str = DEFAULT_DB_PATH,
    include_even_if_uncrowded: bool = False,
) -> Optional[Dict[str, Any]]:
    """Query live buses, routes, and corridor queue count from SQLite and evaluate Metro fallback."""
    if not STOP_TO_METRO.get(origin_stop_id) or not STOP_TO_METRO.get(dest_stop_id):
        return None

    conn = get_connection(db_path)
    try:
        routes = [dict(r) for r in conn.execute("SELECT * FROM routes;").fetchall()]
        buses = [dict(b) for b in conn.execute("SELECT * FROM buses;").fetchall()]
        cnt_row = conn.execute(
            """
            SELECT COUNT(*) AS cnt
            FROM passenger_requests
            WHERE origin_stop_id = ? AND dest_stop_id = ?
              AND status IN ('WAITING', 'DISPATCHED', 'ARRIVED');
            """,
            (origin_stop_id, dest_stop_id),
        ).fetchone()
        waiting_cnt = int(cnt_row["cnt"]) if cnt_row else 0
    finally:
        conn.close()

    return get_metro_alternative(
        origin_stop_id=origin_stop_id,
        dest_stop_id=dest_stop_id,
        buses=buses,
        routes=routes,
        waiting_count_on_corridor=waiting_cnt,
        include_even_if_uncrowded=include_even_if_uncrowded,
    )
