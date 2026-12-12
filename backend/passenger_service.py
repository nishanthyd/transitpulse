from __future__ import annotations

import json
import math
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional

from database import DEFAULT_DB_PATH, ensure_bus_columns, get_connection, init_db
from metro_fallback import get_metro_alternative, get_metro_alternative_from_db
from seed_data import seed_database, sync_seed_catalog


PRIORITY_WEIGHTS: Dict[str, float] = {
    "SENIOR": 2.5,
    "STUDENT": 1.5,
    "GENERAL": 1.0,
}

FALLBACK_STOP_ID = "STP_BSG"


def ensure_db_initialized(db_path: str = DEFAULT_DB_PATH) -> None:
    """Create and seed transit_core.db only if the database file or stops table is missing."""
    if not os.path.exists(db_path):
        init_db(db_path, reset=True)
        seed_database(db_path)
        return
    conn = get_connection(db_path)
    try:
        row = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='stops';"
        ).fetchone()
        if not row:
            conn.close()
            init_db(db_path, reset=True)
            seed_database(db_path)
            return
    finally:
        try:
            conn.close()
        except Exception:
            pass
    sync_seed_catalog(db_path)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2.0 * r * math.asin(math.sqrt(a))


def tick_waiting_queues(db_path: str = DEFAULT_DB_PATH) -> None:
    """
    1-second background ticker:
    - Increments wait_seconds += 1 for all WAITING passenger_requests.
    - Recomputes priority_score = priority_weight * (wait_seconds / 60.0).
    - Syncs stops.waiting_count with active WAITING riders per stop.
    """
    conn = get_connection(db_path)
    try:
        conn.execute(
            """
            UPDATE passenger_requests
            SET wait_seconds = wait_seconds + 1,
                priority_score = ROUND(priority_weight * ((wait_seconds + 1) / 60.0), 4)
            WHERE status IN ('WAITING', 'DISPATCHED', 'ARRIVED');
            """
        )
        conn.execute(
            """
            UPDATE stops
            SET waiting_count = (
                SELECT COUNT(*)
                FROM passenger_requests pr
                WHERE pr.origin_stop_id = stops.stop_id AND pr.status IN ('WAITING', 'DISPATCHED', 'ARRIVED')
            );
            """
        )
        conn.commit()
    finally:
        conn.close()


def list_stops_with_urgency(db_path: str = DEFAULT_DB_PATH) -> List[Dict[str, Any]]:
    """
    Return all stops with live waiting_count and Stop Priority Urgency
    (sum of priority_score of waiting riders at that stop).
    If two stops have identical headcount, the stop with senior citizens
    or longer waits ranks higher.
    """
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            """
            SELECT
                s.stop_id,
                s.name,
                s.area,
                s.lat,
                s.lon,
                s.graph_x,
                s.graph_y,
                s.waiting_count,
                s.surge_rate,
                s.comm_status,
                COALESCE(SUM(pr.priority_score), 0.0) AS stop_urgency_score,
                COALESCE(SUM(pr.priority_weight), 0.0) AS weight_sum,
                COALESCE(SUM(CASE WHEN pr.priority_type = 'SENIOR' THEN 1 ELSE 0 END), 0) AS senior_waiting,
                COALESCE(SUM(CASE WHEN pr.priority_type = 'STUDENT' THEN 1 ELSE 0 END), 0) AS student_waiting
            FROM stops s
            LEFT JOIN passenger_requests pr
                ON pr.origin_stop_id = s.stop_id AND pr.status IN ('WAITING', 'DISPATCHED', 'ARRIVED')
            GROUP BY s.stop_id
            ORDER BY stop_urgency_score DESC, weight_sum DESC, s.waiting_count DESC, s.name ASC;
            """
        ).fetchall()

        result: List[Dict[str, Any]] = []
        for idx, r in enumerate(rows, start=1):
            d = dict(r)
            d["stop_urgency_score"] = round(float(d["stop_urgency_score"]), 2)
            d["urgency_rank"] = idx
            result.append(d)
        return result
    finally:
        conn.close()


def list_routes_for_origin(
    origin_stop_id: Optional[str] = None,
    db_path: str = DEFAULT_DB_PATH,
) -> List[Dict[str, Any]]:
    """Return BMTC routes, optionally filtered to only corridors passing through origin_stop_id."""
    conn = get_connection(db_path)
    try:
        rows = conn.execute("SELECT * FROM routes ORDER BY route_id ASC;").fetchall()
    finally:
        conn.close()

    out: List[Dict[str, Any]] = []
    for r in rows:
        d = dict(r)
        sids = json.loads(d["ordered_stop_ids"])
        d["ordered_stop_ids"] = sids
        if origin_stop_id and origin_stop_id not in sids:
            continue
        out.append(d)
    return out


def list_reachable_stops(
    origin_stop_id: str,
    db_path: str = DEFAULT_DB_PATH,
) -> List[Dict[str, Any]]:
    """Return stops directly connected to origin_stop_id along active BMTC routes."""
    all_stops = list_stops_with_urgency(db_path)
    matching_routes = list_routes_for_origin(origin_stop_id, db_path=db_path)
    if not matching_routes:
        return [s for s in all_stops if s["stop_id"] != origin_stop_id]

    reachable: set = set()
    for rt in matching_routes:
        for sid in rt["ordered_stop_ids"]:
            if sid != origin_stop_id:
                reachable.add(sid)
    return [s for s in all_stops if s["stop_id"] in reachable]


def locate_nearest_stop(
    lat: Optional[float],
    lon: Optional[float],
    db_path: str = DEFAULT_DB_PATH,
) -> Dict[str, Any]:
    stops = list_stops_with_urgency(db_path)
    fallback_stop = next((s for s in stops if s["stop_id"] == FALLBACK_STOP_ID), stops[0])

    if lat is None or lon is None or math.isnan(lat) or math.isnan(lon):
        return {"stop": fallback_stop, "distance_km": 0.0, "fallback_used": True}

    best_stop = fallback_stop
    best_dist = float("inf")
    for s in stops:
        d = haversine_km(lat, lon, float(s["lat"]), float(s["lon"]))
        if d < best_dist:
            best_dist = d
            best_stop = s

    # If coordinates are far outside Bengaluru (> 60 km), gracefully fall back to Basavanagudi
    if best_dist > 60.0:
        return {"stop": fallback_stop, "distance_km": round(best_dist, 2), "fallback_used": True}

    return {"stop": best_stop, "distance_km": round(best_dist, 2), "fallback_used": False}


def find_best_incoming_bus(
    origin_stop_id: str,
    dest_stop_id: Optional[str] = None,
    preferred_bus_id: Optional[str] = None,
    db_path: str = DEFAULT_DB_PATH,
) -> Dict[str, Any]:
    conn = get_connection(db_path)
    try:
        ensure_bus_columns(conn)
        stops_map = {
            r["stop_id"]: dict(r)
            for r in conn.execute("SELECT * FROM stops;").fetchall()
        }
        routes_map = {
            r["route_id"]: {**dict(r), "stops_list": json.loads(r["ordered_stop_ids"])}
            for r in conn.execute("SELECT * FROM routes;").fetchall()
        }
        buses = [dict(r) for r in conn.execute("SELECT * FROM buses;").fetchall()]

        origin = stops_map[origin_stop_id]
        candidates: List[Dict[str, Any]] = []

        for b in buses:
            route = routes_map.get(b["assigned_route_id"])
            if not route:
                continue
            r_stops: List[str] = list(route["stops_list"])
            exp_stops: List[str] = json.loads(b["expected_route_stops"] or "[]")
            active_stops = list(dict.fromkeys([b["current_stop_id"], *exp_stops, *r_stops]))
            serves_origin = origin_stop_id in active_stops
            serves_dest = bool(dest_stop_id and dest_stop_id in active_stops)
            avail_seats = max(0, int(b["capacity"]) - int(b["sensor_occupancy"]))

            # Calculate distance from bus's current position to origin stop
            curr_s = stops_map.get(b["current_stop_id"]) or origin
            dist_km = haversine_km(
                float(curr_s["lat"]),
                float(curr_s["lon"]),
                float(origin["lat"]),
                float(origin["lon"]),
            )
            progress_offset = float(b["segment_progress"] or 0.0) * 1.2
            effective_dist_km = max(0.3, dist_km - progress_offset * 0.4)
            eta_min = max(1, int(round((effective_dist_km / 22.0) * 60.0)))

            # Priority score for selecting best incoming bus:
            # 0) explicitly dispatched to this request, 1) serves origin & dest, 2) serves origin, 3) seats, 4) ETA
            pref_tier = 0 if (preferred_bus_id and b["bus_id"] == preferred_bus_id) else 1
            match_tier = 0 if (serves_origin and serves_dest) else (1 if serves_origin else 2)
            full_penalty = 0 if avail_seats > 0 else 1
            candidates.append(
                {
                    "sort_key": (pref_tier, match_tier, full_penalty, eta_min, -avail_seats),
                    "bus_id": b["bus_id"],
                    "reg_no": b["reg_no"],
                    "route_id": "DYNAMIC" if (b.get("dispatch_assignment_json") or b.get("stops_json")) else route["route_id"],
                    "route_code": "DYNAMIC" if (b.get("dispatch_assignment_json") or b.get("stops_json")) else route["route_code"],
                    "route_name": b.get("active_route_name") or route["route_name"],
                    "eta_minutes": eta_min,
                    "available_seats": avail_seats,
                    "capacity": int(b["capacity"]),
                    "sensor_occupancy": int(b["sensor_occupancy"]),
                    "status": b["status"],
                }
            )

        candidates.sort(key=lambda c: c["sort_key"])
        best = dict(candidates[0])
        best.pop("sort_key", None)
        return best
    finally:
        conn.close()


def create_passenger_request(
    passenger_label: str,
    priority_type: Literal["SENIOR", "STUDENT", "GENERAL"],
    origin_stop_id: str,
    dest_stop_id: str,
    request_mode: Literal["LIVE_GPS", "MANUAL_SELECT"] = "MANUAL_SELECT",
    db_path: str = DEFAULT_DB_PATH,
) -> Dict[str, Any]:
    if origin_stop_id == dest_stop_id:
        raise ValueError("Origin and destination bus stands must be different.")
    if priority_type not in PRIORITY_WEIGHTS:
        raise ValueError(f"Unsupported priority_type: {priority_type}")

    weight = PRIORITY_WEIGHTS[priority_type]
    req_id = f"REQ_{uuid.uuid4().hex[:8].upper()}"
    label = passenger_label.strip() if passenger_label and passenger_label.strip() else f"Commuter #{req_id[-4:]}"

    conn = get_connection(db_path)
    try:
        orig_row = conn.execute("SELECT stop_id FROM stops WHERE stop_id = ?", (origin_stop_id,)).fetchone()
        dest_row = conn.execute("SELECT stop_id FROM stops WHERE stop_id = ?", (dest_stop_id,)).fetchone()
        if not orig_row or not dest_row:
            raise ValueError("Invalid origin_stop_id or dest_stop_id.")

        conn.execute(
            """
            INSERT INTO passenger_requests (
                request_id, passenger_label, priority_type, priority_weight,
                origin_stop_id, dest_stop_id, request_mode,
                wait_seconds, priority_score, status, assigned_bus_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, 0.0, 'WAITING', NULL)
            """,
            (req_id, label, priority_type, weight, origin_stop_id, dest_stop_id, request_mode),
        )
        conn.execute(
            "UPDATE stops SET waiting_count = waiting_count + 1 WHERE stop_id = ?",
            (origin_stop_id,),
        )
        conn.commit()
    finally:
        conn.close()

    return get_passenger_status(req_id, db_path=db_path)


def get_passenger_status(request_id: str, db_path: str = DEFAULT_DB_PATH) -> Dict[str, Any]:
    conn = get_connection(db_path)
    try:
        req = conn.execute(
            """
            SELECT pr.*,
                   os.name AS origin_name, os.area AS origin_area,
                   ds.name AS dest_name, ds.area AS dest_area
            FROM passenger_requests pr
            JOIN stops os ON os.stop_id = pr.origin_stop_id
            JOIN stops ds ON ds.stop_id = pr.dest_stop_id
            WHERE pr.request_id = ?;
            """,
            (request_id,),
        ).fetchone()
        if not req:
            raise KeyError(f"Passenger request {request_id} not found.")

        req_dict = dict(req)
        origin_id = req_dict["origin_stop_id"]

        # Queue position at origin stop: Senior (2.5) > Student (1.5) > General (1.0), tie-broken by earliest request
        queue_rows = conn.execute(
            """
            SELECT request_id
            FROM passenger_requests
            WHERE origin_stop_id = ? AND status IN ('WAITING', 'DISPATCHED', 'ARRIVED')
            ORDER BY priority_weight DESC, requested_at ASC, request_id ASC;
            """,
            (origin_id,),
        ).fetchall()
        queue_ids = [r["request_id"] for r in queue_rows]
        queue_pos = queue_ids.index(request_id) + 1 if request_id in queue_ids else 0
        queue_total = len(queue_ids)

        assigned_bus_row = None
        if req_dict.get("assigned_bus_id"):
            assigned_bus_row = conn.execute(
                "SELECT * FROM buses WHERE bus_id = ?;",
                (req_dict["assigned_bus_id"],),
            ).fetchone()
    finally:
        conn.close()

    stops = list_stops_with_urgency(db_path)
    stop_info = next((s for s in stops if s["stop_id"] == origin_id), stops[0])
    incoming_bus = find_best_incoming_bus(
        origin_id,
        req_dict["dest_stop_id"],
        preferred_bus_id=req_dict.get("assigned_bus_id"),
        db_path=db_path,
    )

    bus_at_pickup = bool(
        req_dict["status"] == "ARRIVED"
        or (
            assigned_bus_row
            and assigned_bus_row["current_stop_id"] == origin_id
            and float(assigned_bus_row["segment_progress"] or 0.0) <= 0.05
        )
    )
    assigned_bus_number = (
        assigned_bus_row["reg_no"]
        if assigned_bus_row
        else (incoming_bus["reg_no"] if req_dict.get("assigned_bus_id") else None)
    )
    eta_minutes = 0 if bus_at_pickup else int(incoming_bus["eta_minutes"])

    rank = int(stop_info["urgency_rank"])
    if rank <= 2:
        urgency_level = "High"
    elif rank <= 5:
        urgency_level = "Medium"
    else:
        urgency_level = "Low"

    dispatch_note = (
        f"{stop_info['name']} Priority Urgency: {urgency_level} (Rank #{rank}/{len(stops)}) — "
        f"Bus {incoming_bus['reg_no']} ({incoming_bus['route_code']}) prioritized here"
    )

    metro_alternative = (
        get_metro_alternative_from_db(origin_id, req_dict["dest_stop_id"], db_path=db_path)
        if req_dict["status"] in ("WAITING", "DISPATCHED", "ARRIVED")
        else None
    )

    return {
        "request_id": req_dict["request_id"],
        "passenger_label": req_dict["passenger_label"],
        "priority_type": req_dict["priority_type"],
        "priority_weight": float(req_dict["priority_weight"]),
        "origin_stop_id": origin_id,
        "origin_name": req_dict["origin_name"],
        "dest_stop_id": req_dict["dest_stop_id"],
        "dest_name": req_dict["dest_name"],
        "request_mode": req_dict["request_mode"],
        "wait_seconds": int(req_dict["wait_seconds"]),
        "priority_score": round(float(req_dict["priority_score"]), 2),
        "status": req_dict["status"],
        "assigned_bus_id": req_dict["assigned_bus_id"],
        "assigned_bus_number": assigned_bus_number,
        "eta_minutes": eta_minutes,
        "bus_at_pickup": bus_at_pickup,
        "queue_position": queue_pos,
        "queue_total": queue_total,
        "stop_urgency_score": stop_info["stop_urgency_score"],
        "stop_urgency_rank": rank,
        "total_stops": len(stops),
        "urgency_level": urgency_level,
        "dispatch_note": dispatch_note,
        "incoming_bus": incoming_bus,
        "metro_alternative": metro_alternative,
    }


def board_passenger(
    request_id: str,
    boarded: bool = True,
    db_path: str = DEFAULT_DB_PATH,
) -> Dict[str, Any]:
    conn = get_connection(db_path)
    try:
        req = conn.execute(
            """
            SELECT pr.*, os.name AS origin_name, ds.name AS dest_name
            FROM passenger_requests pr
            JOIN stops os ON os.stop_id = pr.origin_stop_id
            JOIN stops ds ON ds.stop_id = pr.dest_stop_id
            WHERE pr.request_id = ?;
            """,
            (request_id,),
        ).fetchone()
        if not req:
            raise KeyError(f"Passenger request {request_id} not found.")
        req_dict = dict(req)

        if not boarded:
            conn.execute(
                """
                UPDATE passenger_requests
                SET status = 'WAITING', assigned_bus_id = NULL
                WHERE request_id = ?;
                """,
                (request_id,),
            )
            conn.execute(
                """
                UPDATE stops
                SET waiting_count = (
                    SELECT COUNT(*) FROM passenger_requests
                    WHERE origin_stop_id = ? AND status IN ('WAITING', 'DISPATCHED', 'ARRIVED')
                )
                WHERE stop_id = ?;
                """,
                (req_dict["origin_stop_id"], req_dict["origin_stop_id"]),
            )
            conn.commit()
            return {
                "request_id": request_id,
                "status": "WAITING",
                "boarded": False,
                "origin_stop_id": req_dict["origin_stop_id"],
                "dest_stop_id": req_dict["dest_stop_id"],
                "priority_type": req_dict["priority_type"],
                "message": "Re-queued for the next available bus.",
            }

        if req_dict["status"] == "BOARDED":
            bus_row = (
                conn.execute(
                    "SELECT bus_id, reg_no FROM buses WHERE bus_id = ?",
                    (req_dict["assigned_bus_id"],),
                ).fetchone()
                if req_dict.get("assigned_bus_id")
                else None
            )
            reg_no = bus_row["reg_no"] if bus_row else "BMTC"
            return {
                "message": f"Already onboard {reg_no}.",
                "status": "BOARDED",
                "boarded": True,
                "ticket_id": None,
                "bus_id": req_dict["assigned_bus_id"],
                "reg_no": reg_no,
                "assigned_bus_number": reg_no,
                "origin_name": req_dict["origin_name"],
                "dest_name": req_dict["dest_name"],
            }
    finally:
        conn.close()

    bus_id = req_dict.get("assigned_bus_id")
    if not bus_id:
        incoming = find_best_incoming_bus(
            req_dict["origin_stop_id"], req_dict["dest_stop_id"], db_path=db_path
        )
        bus_id = incoming["bus_id"]
    fare_type = "PASS_TAP" if req_dict["priority_type"] in ("SENIOR", "STUDENT") else "TICKET"
    ticket_id = f"TKT_{uuid.uuid4().hex[:8].upper()}"

    conn = get_connection(db_path)
    try:
        conn.execute(
            """
            UPDATE passenger_requests
            SET status = 'BOARDED', assigned_bus_id = ?
            WHERE request_id = ?;
            """,
            (bus_id, request_id),
        )
        conn.execute(
            """
            UPDATE stops
            SET waiting_count = (
                SELECT COUNT(*) FROM passenger_requests
                WHERE origin_stop_id = ? AND status IN ('WAITING', 'DISPATCHED', 'ARRIVED')
            )
            WHERE stop_id = ?;
            """,
            (req_dict["origin_stop_id"], req_dict["origin_stop_id"]),
        )
        conn.execute(
            """
            INSERT INTO tickets (
                ticket_id, bus_id, fare_type, origin_stop_id, dest_stop_id, is_active, is_over_travel
            ) VALUES (?, ?, ?, ?, ?, 1, 0);
            """,
            (ticket_id, bus_id, fare_type, req_dict["origin_stop_id"], req_dict["dest_stop_id"]),
        )
        conn.execute(
            """
            UPDATE buses
            SET ticket_occupancy = ticket_occupancy + 1,
                sensor_occupancy = MIN(capacity, sensor_occupancy + 1),
                last_heartbeat = CURRENT_TIMESTAMP
            WHERE bus_id = ?;
            """,
            (bus_id,),
        )
        bus_row = conn.execute(
            "SELECT sensor_occupancy, reg_no FROM buses WHERE bus_id = ?",
            (bus_id,),
        ).fetchone()
        new_sensor_occ = int(bus_row["sensor_occupancy"])
        reg_no = bus_row["reg_no"]
        conn.execute(
            """
            INSERT INTO sensor_events (location_type, entity_id, entries_count, exits_count, net_count)
            VALUES ('BUS_DOOR', ?, 1, 0, ?);
            """,
            (bus_id, new_sensor_occ),
        )
        conn.commit()
    finally:
        conn.close()

    return {
        "message": f"Boarded {reg_no} with {fare_type} ({ticket_id}).",
        "request_id": request_id,
        "status": "BOARDED",
        "boarded": True,
        "ticket_id": ticket_id,
        "fare_type": fare_type,
        "bus_id": bus_id,
        "reg_no": reg_no,
        "assigned_bus_number": reg_no,
        "origin_name": req_dict["origin_name"],
        "dest_name": req_dict["dest_name"],
    }


def cancel_passenger(request_id: str, db_path: str = DEFAULT_DB_PATH) -> Dict[str, Any]:
    conn = get_connection(db_path)
    try:
        req = conn.execute(
            "SELECT * FROM passenger_requests WHERE request_id = ?",
            (request_id,),
        ).fetchone()
        if not req:
            raise KeyError(f"Passenger request {request_id} not found.")
        req_dict = dict(req)
        if req_dict["status"] in ("WAITING", "DISPATCHED", "ARRIVED"):
            # Schema CHECK constraint allows ('WAITING', 'DISPATCHED', 'ARRIVED', 'BOARDED', 'COMPLETED')
            conn.execute(
                "UPDATE passenger_requests SET status = 'COMPLETED' WHERE request_id = ?",
                (request_id,),
            )
            conn.execute(
                """
                UPDATE stops
                SET waiting_count = (
                    SELECT COUNT(*) FROM passenger_requests
                    WHERE origin_stop_id = ? AND status IN ('WAITING', 'DISPATCHED', 'ARRIVED')
                )
                WHERE stop_id = ?;
                """,
                (req_dict["origin_stop_id"], req_dict["origin_stop_id"]),
            )
            conn.commit()
    finally:
        conn.close()

    return {
        "request_id": request_id,
        "status": "CANCELLED",
        "message": "Left the waiting queue.",
    }


def get_live_snapshot(db_path: str = DEFAULT_DB_PATH) -> Dict[str, Any]:
    stops = list_stops_with_urgency(db_path)
    conn = get_connection(db_path)
    try:
        ensure_bus_columns(conn)
        routes = [dict(r) for r in conn.execute("SELECT * FROM routes;").fetchall()]
        routes_map: Dict[str, Dict[str, Any]] = {}
        for r in routes:
            r["ordered_stop_ids"] = json.loads(r["ordered_stop_ids"])
            routes_map[r["route_id"]] = r

        stop_coords = {s["stop_id"]: s for s in stops}
        buses = [dict(b) for b in conn.execute("SELECT * FROM buses ORDER BY bus_id ASC;").fetchall()]
        for b in buses:
            b["past_route_stops"] = json.loads(b["past_route_stops"])
            b["expected_route_stops"] = json.loads(b["expected_route_stops"])
            b["proposed_route_stops"] = (
                json.loads(b["proposed_route_stops"]) if b["proposed_route_stops"] else None
            )
            dispatch_raw = b.get("dispatch_assignment_json")
            dispatch_obj = json.loads(dispatch_raw) if dispatch_raw else None
            comp_raw = b.get("completed_trip_json")
            comp_obj = json.loads(comp_raw) if comp_raw else None
            stops_raw = b.get("stops_json")
            explicit_stops = json.loads(stops_raw) if stops_raw else None
            rt = routes_map.get(b["assigned_route_id"], {})
            is_dynamic = bool(
                (dispatch_obj or explicit_stops)
                and b.get("status") in ("REROUTED", "SHORT_TURN")
            )
            if not is_dynamic:
                dispatch_obj = None
                explicit_stops = None
            bus_stops = (
                explicit_stops
                or (dispatch_obj.get("updated_stops") if dispatch_obj else None)
                or list(rt.get("ordered_stop_ids") or b["expected_route_stops"])
            )
            b["route_id"] = "DYNAMIC" if is_dynamic else b["assigned_route_id"]
            b["route_code"] = "DYNAMIC" if is_dynamic else rt.get("route_code", b["assigned_route_id"])
            b["route_name"] = b.get("active_route_name") or rt.get("route_name", b["assigned_route_id"])
            b["stops"] = bus_stops
            b["current_stop_index"] = int(b.get("current_stop_index") or 0)
            b["dispatch_assignment"] = dispatch_obj
            b["completed_trip"] = comp_obj
            curr_path = [s for s in [b["current_stop_id"], *b["expected_route_stops"]] if s]
            b["current_path"] = list(dict.fromkeys(curr_path))
            b["stop_sequence"] = bus_stops
            b["destination_stop_id"] = (
                bus_stops[-1]
                if is_dynamic and bus_stops
                else (b["expected_route_stops"][-1] if b["expected_route_stops"] else b["next_stop_id"])
            )
            b["free_seats"] = max(0, int(b["capacity"]) - int(b["sensor_occupancy"]))
            s1 = stop_coords.get(b["current_stop_id"])
            s2 = stop_coords.get(b["next_stop_id"]) or s1
            prog_val = max(0.0, min(1.0, float(b.get("segment_progress") or 0.0)))
            if s1 and s2:
                b["x"] = round(float(s1["graph_x"]) + (float(s2["graph_x"]) - float(s1["graph_x"])) * prog_val, 2)
                b["y"] = round(float(s1["graph_y"]) + (float(s2["graph_y"]) - float(s1["graph_y"])) * prog_val, 2)
                b["lat"] = round(float(s1["lat"]) + (float(s2["lat"]) - float(s1["lat"])) * prog_val, 6)
                b["lon"] = round(float(s1["lon"]) + (float(s2["lon"]) - float(s1["lon"])) * prog_val, 6)
                b["lng"] = b["lon"]
            b["progress"] = round(prog_val, 3)
        buses_by_id = {b["bus_id"]: b for b in buses}
        raw_reqs = [
            dict(p)
            for p in conn.execute(
                """
                SELECT pr.*,
                       os.name AS origin_name,
                       ds.name AS dest_name,
                       ab.reg_no AS assigned_bus_reg
                FROM passenger_requests pr
                JOIN stops os ON os.stop_id = pr.origin_stop_id
                JOIN stops ds ON ds.stop_id = pr.dest_stop_id
                LEFT JOIN buses ab ON ab.bus_id = pr.assigned_bus_id
                WHERE pr.status IN ('WAITING', 'DISPATCHED', 'ARRIVED', 'BOARDED')
                ORDER BY pr.priority_weight DESC, pr.requested_at ASC, pr.request_id ASC;
                """
            ).fetchall()
        ]
    finally:
        conn.close()

    queue_by_stop: Dict[str, List[str]] = {}
    corridor_counts: Dict[tuple, int] = {}
    for p in raw_reqs:
        if p["status"] in ("WAITING", "DISPATCHED", "ARRIVED"):
            queue_by_stop.setdefault(p["origin_stop_id"], []).append(p["request_id"])
            ck = (p["origin_stop_id"], p["dest_stop_id"])
            corridor_counts[ck] = corridor_counts.get(ck, 0) + 1

    metro_cache: Dict[tuple, Optional[Dict[str, Any]]] = {}

    reqs: List[Dict[str, Any]] = []
    for p in raw_reqs:
        oid = p["origin_stop_id"]
        did = p["dest_stop_id"]
        o_stop = stop_coords.get(oid)
        q_list = queue_by_stop.get(oid, [])
        p["queue_position"] = q_list.index(p["request_id"]) + 1 if p["request_id"] in q_list else 0
        p["queue_total"] = len(q_list)

        assigned_b = buses_by_id.get(p.get("assigned_bus_id"))
        at_pickup = bool(
            p["status"] == "ARRIVED"
            or (
                assigned_b
                and assigned_b.get("current_stop_id") == oid
                and float(assigned_b.get("segment_progress") or 0.0) <= 0.05
            )
        )
        p["bus_at_pickup"] = at_pickup
        p["assigned_bus_number"] = p.pop("assigned_bus_reg", None) or (
            assigned_b["reg_no"] if assigned_b else None
        )

        if at_pickup:
            p["eta_minutes"] = 0
        elif assigned_b and o_stop:
            bx = float(assigned_b.get("x") or o_stop["graph_x"])
            by = float(assigned_b.get("y") or o_stop["graph_y"])
            dist_km = math.hypot(bx - float(o_stop["graph_x"]), by - float(o_stop["graph_y"])) / 45.0
            p["eta_minutes"] = max(1, int(round((dist_km / 22.0) * 60.0)))
        else:
            p["eta_minutes"] = 2

        if p["status"] in ("WAITING", "DISPATCHED", "ARRIVED"):
            ck = (oid, did)
            if ck not in metro_cache:
                metro_cache[ck] = get_metro_alternative(
                    origin_stop_id=oid,
                    dest_stop_id=did,
                    buses=buses,
                    routes=routes,
                    waiting_count_on_corridor=corridor_counts.get(ck, 0),
                )
            p["metro_alternative"] = metro_cache[ck]
        else:
            p["metro_alternative"] = None
        reqs.append(p)

    return {
        "server_time": datetime.now(timezone.utc).isoformat(),
        "stops": stops,
        "routes": routes,
        "buses": buses,
        "passenger_requests": reqs,
    }
