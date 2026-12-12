from __future__ import annotations

import json
from typing import Dict, List, Tuple

from database import DEFAULT_DB_PATH, get_connection


STOPS_SEED: List[Tuple[str, str, str, float, float, float, float, int, float, str]] = [
    ("STP_BSG", "Basavanagudi", "South Bengaluru", 12.9406, 77.5738, 220.0, 310.0, 3, 0.35, "ONLINE"),
    ("STP_JYN", "Jayanagar 4th Block", "South Bengaluru", 12.9295, 77.5838, 300.0, 390.0, 2, 0.25, "ONLINE"),
    ("STP_BSK", "Banashankari", "South-West Bengaluru", 12.9255, 77.5468, 120.0, 440.0, 2, 0.22, "ONLINE"),
    ("STP_SLK", "Silk Board", "South-East ORR", 12.9177, 77.6238, 490.0, 460.0, 6, 0.88, "ONLINE"),
    ("STP_KRM", "Koramangala", "South-East Bengaluru", 12.9352, 77.6245, 480.0, 330.0, 3, 0.45, "ONLINE"),
    ("STP_MAJ", "Majestic", "Central Bengaluru", 12.9767, 77.5713, 180.0, 120.0, 3, 0.50, "ONLINE"),
    ("STP_IND", "Indiranagar", "East Bengaluru", 12.9784, 77.6408, 560.0, 140.0, 2, 0.30, "ONLINE"),
    ("STP_MRT", "Marathahalli", "East ORR", 12.9592, 77.6974, 760.0, 250.0, 5, 0.82, "ONLINE"),
]

ROUTES_SEED: List[Tuple[str, str, str, List[str], int, int, float]] = [
    (
        "RT_201R",
        "201-R",
        "Banashankari – Jayanagar – Koramangala – Indiranagar",
        ["STP_BSK", "STP_JYN", "STP_KRM", "STP_IND"],
        5,
        5,
        24.0,
    ),
    (
        "RT_500D",
        "500-D",
        "Silk Board – Koramangala – Indiranagar – Marathahalli",
        ["STP_SLK", "STP_KRM", "STP_IND", "STP_MRT"],
        3,
        3,
        68.5,
    ),
    (
        "RT_335E",
        "335-E",
        "Majestic – Basavanagudi – Indiranagar – Marathahalli",
        ["STP_MAJ", "STP_BSG", "STP_IND", "STP_MRT"],
        2,
        2,
        52.0,
    ),
    (
        "RT_V500C",
        "V-500C",
        "Banashankari – Basavanagudi – Silk Board – Marathahalli",
        ["STP_BSK", "STP_BSG", "STP_SLK", "STP_MRT"],
        2,
        2,
        57.0,
    ),
]

# 12 buses: RT_201R has 5 buses carrying ~18-22 riders each (under-loaded donor pool);
# RT_500D has 3 heavily loaded buses (54-58/60); RT_335E & RT_V500C have 2 buses each.
BUSES_SEED = [
    # RT_201R (5 under-loaded buses)
    ("BUS_101", "KA-01-F-101", "RT_201R", 60, "STP_BSK", "STP_JYN", 0.35, "FORWARD", 18, 18, ["STP_BSK"], ["STP_JYN", "STP_KRM", "STP_IND"], None, "IN_TRANSIT"),
    ("BUS_102", "KA-01-F-102", "RT_201R", 60, "STP_JYN", "STP_KRM", 0.60, "FORWARD", 20, 20, ["STP_BSK", "STP_JYN"], ["STP_KRM", "STP_IND"], None, "IN_TRANSIT"),
    ("BUS_103", "KA-01-F-103", "RT_201R", 60, "STP_KRM", "STP_IND", 0.00, "FORWARD", 21, 21, ["STP_BSK", "STP_JYN", "STP_KRM"], ["STP_IND"], None, "AT_STOP"),
    ("BUS_104", "KA-01-F-104", "RT_201R", 60, "STP_IND", "STP_KRM", 0.45, "REVERSE", 19, 19, ["STP_IND"], ["STP_KRM", "STP_JYN", "STP_BSK"], None, "IN_TRANSIT"),
    ("BUS_105", "KA-01-F-105", "RT_201R", 60, "STP_KRM", "STP_JYN", 0.25, "REVERSE", 22, 22, ["STP_IND", "STP_KRM"], ["STP_JYN", "STP_BSK"], None, "IN_TRANSIT"),
    # RT_500D (3 heavily loaded buses; BUS_106 has ticket mismatch: sensor=58 vs ticket=52)
    ("BUS_106", "KA-01-F-106", "RT_500D", 60, "STP_SLK", "STP_KRM", 0.00, "FORWARD", 58, 52, ["STP_SLK"], ["STP_KRM", "STP_IND", "STP_MRT"], None, "AT_STOP"),
    ("BUS_107", "KA-01-F-107", "RT_500D", 60, "STP_KRM", "STP_IND", 0.55, "FORWARD", 55, 55, ["STP_SLK", "STP_KRM"], ["STP_IND", "STP_MRT"], None, "IN_TRANSIT"),
    ("BUS_108", "KA-01-F-108", "RT_500D", 60, "STP_IND", "STP_MRT", 0.70, "REVERSE", 54, 54, ["STP_MRT", "STP_IND"], ["STP_KRM", "STP_SLK"], None, "IN_TRANSIT"),
    # RT_335E (2 busy buses)
    ("BUS_109", "KA-01-F-109", "RT_335E", 60, "STP_MAJ", "STP_BSG", 0.40, "FORWARD", 46, 46, ["STP_MAJ"], ["STP_BSG", "STP_IND", "STP_MRT"], None, "IN_TRANSIT"),
    ("BUS_110", "KA-01-F-110", "RT_335E", 60, "STP_IND", "STP_MRT", 0.30, "FORWARD", 44, 44, ["STP_MAJ", "STP_BSG", "STP_IND"], ["STP_MRT"], None, "IN_TRANSIT"),
    # RT_V500C (2 busy buses)
    ("BUS_111", "KA-01-F-111", "RT_V500C", 60, "STP_BSK", "STP_BSG", 0.50, "FORWARD", 47, 47, ["STP_BSK"], ["STP_BSG", "STP_SLK", "STP_MRT"], None, "IN_TRANSIT"),
    ("BUS_112", "KA-01-F-112", "RT_V500C", 60, "STP_SLK", "STP_MRT", 0.20, "FORWARD", 50, 50, ["STP_BSK", "STP_BSG", "STP_SLK"], ["STP_MRT"], None, "IN_TRANSIT"),
]


def _priority_weight(ptype: str) -> float:
    return {"SENIOR": 2.5, "STUDENT": 1.5, "GENERAL": 1.0}[ptype]


def seed_database(db_path: str = DEFAULT_DB_PATH) -> None:
    """Populate realistic Bengaluru BMTC seed data across all 9 tables."""
    conn = get_connection(db_path)
    try:
        # 1. Stops
        conn.executemany(
            """
            INSERT INTO stops (
                stop_id, name, area, lat, lon, graph_x, graph_y,
                waiting_count, surge_rate, comm_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            STOPS_SEED,
        )

        # 2. Routes
        conn.executemany(
            """
            INSERT INTO routes (
                route_id, route_code, route_name, ordered_stop_ids,
                base_bus_count, active_bus_count, ml_predicted_demand
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (rid, code, rname, json.dumps(sids), base_c, act_c, dem)
                for (rid, code, rname, sids, base_c, act_c, dem) in ROUTES_SEED
            ],
        )

        # 3. Buses
        conn.executemany(
            """
            INSERT INTO buses (
                bus_id, reg_no, assigned_route_id, capacity,
                current_stop_id, next_stop_id, segment_progress, direction,
                sensor_occupancy, ticket_occupancy, past_route_stops,
                expected_route_stops, proposed_route_stops, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    b_id, reg, r_id, cap, c_sid, n_sid, prog, dirc,
                    s_occ, t_occ, json.dumps(past), json.dumps(exp),
                    json.dumps(prop) if prop is not None else None, status,
                )
                for (
                    b_id, reg, r_id, cap, c_sid, n_sid, prog, dirc,
                    s_occ, t_occ, past, exp, prop, status,
                ) in BUSES_SEED
            ],
        )

        # 4. Passenger Requests (26 waiting matching sum of stop waiting_counts + 4 already boarded)
        requests_raw = [
            # Silk Board (6 waiting)
            ("REQ_001", "Senior Commuter #1", "SENIOR", "STP_SLK", "STP_MRT", "LIVE_GPS", 720, "WAITING", None),
            ("REQ_002", "Senior Commuter #2", "SENIOR", "STP_SLK", "STP_IND", "MANUAL_SELECT", 540, "WAITING", None),
            ("REQ_003", "Student Pass #1", "STUDENT", "STP_SLK", "STP_MRT", "LIVE_GPS", 600, "WAITING", None),
            ("REQ_004", "Student Pass #2", "STUDENT", "STP_SLK", "STP_KRM", "MANUAL_SELECT", 420, "WAITING", None),
            ("REQ_005", "Tech Commuter #1", "GENERAL", "STP_SLK", "STP_MRT", "LIVE_GPS", 480, "WAITING", None),
            ("REQ_006", "Tech Commuter #2", "GENERAL", "STP_SLK", "STP_MRT", "MANUAL_SELECT", 360, "WAITING", None),
            # Marathahalli (5 waiting)
            ("REQ_007", "Senior Commuter #3", "SENIOR", "STP_MRT", "STP_SLK", "MANUAL_SELECT", 660, "WAITING", None),
            ("REQ_008", "Student Pass #3", "STUDENT", "STP_MRT", "STP_IND", "LIVE_GPS", 450, "WAITING", None),
            ("REQ_009", "Tech Commuter #3", "GENERAL", "STP_MRT", "STP_KRM", "LIVE_GPS", 390, "WAITING", None),
            ("REQ_010", "Tech Commuter #4", "GENERAL", "STP_MRT", "STP_BSG", "MANUAL_SELECT", 300, "WAITING", None),
            ("REQ_011", "Tech Commuter #5", "GENERAL", "STP_MRT", "STP_MAJ", "MANUAL_SELECT", 240, "WAITING", None),
            # Basavanagudi (3 waiting)
            ("REQ_012", "Senior Commuter #4", "SENIOR", "STP_BSG", "STP_IND", "MANUAL_SELECT", 510, "WAITING", None),
            ("REQ_013", "Student Pass #4", "STUDENT", "STP_BSG", "STP_SLK", "LIVE_GPS", 330, "WAITING", None),
            ("REQ_014", "Commuter #6", "GENERAL", "STP_BSG", "STP_MRT", "MANUAL_SELECT", 270, "WAITING", None),
            # Koramangala (3 waiting)
            ("REQ_015", "Student Pass #5", "STUDENT", "STP_KRM", "STP_MRT", "LIVE_GPS", 360, "WAITING", None),
            ("REQ_016", "Commuter #7", "GENERAL", "STP_KRM", "STP_IND", "MANUAL_SELECT", 240, "WAITING", None),
            ("REQ_017", "Commuter #8", "GENERAL", "STP_KRM", "STP_SLK", "MANUAL_SELECT", 180, "WAITING", None),
            # Majestic (3 waiting)
            ("REQ_018", "Senior Commuter #5", "SENIOR", "STP_MAJ", "STP_MRT", "MANUAL_SELECT", 480, "WAITING", None),
            ("REQ_019", "Student Pass #6", "STUDENT", "STP_MAJ", "STP_BSG", "MANUAL_SELECT", 300, "WAITING", None),
            ("REQ_020", "Commuter #9", "GENERAL", "STP_MAJ", "STP_IND", "LIVE_GPS", 210, "WAITING", None),
            # Jayanagar 4th Block (2 waiting)
            ("REQ_021", "Senior Commuter #6", "SENIOR", "STP_JYN", "STP_IND", "MANUAL_SELECT", 300, "WAITING", None),
            ("REQ_022", "Student Pass #7", "STUDENT", "STP_JYN", "STP_KRM", "MANUAL_SELECT", 180, "WAITING", None),
            # Banashankari (2 waiting)
            ("REQ_023", "Senior Commuter #7", "SENIOR", "STP_BSK", "STP_SLK", "MANUAL_SELECT", 420, "WAITING", None),
            ("REQ_024", "Commuter #10", "GENERAL", "STP_BSK", "STP_JYN", "MANUAL_SELECT", 150, "WAITING", None),
            # Indiranagar (2 waiting)
            ("REQ_025", "Student Pass #8", "STUDENT", "STP_IND", "STP_MRT", "LIVE_GPS", 270, "WAITING", None),
            ("REQ_026", "Commuter #11", "GENERAL", "STP_IND", "STP_SLK", "MANUAL_SELECT", 180, "WAITING", None),
            # Boarded riders
            ("REQ_027", "Senior Commuter #8", "SENIOR", "STP_BSK", "STP_KRM", "MANUAL_SELECT", 120, "BOARDED", "BUS_101"),
            ("REQ_028", "Student Pass #9", "STUDENT", "STP_SLK", "STP_MRT", "LIVE_GPS", 240, "BOARDED", "BUS_106"),
        ]
        conn.executemany(
            """
            INSERT INTO passenger_requests (
                request_id, passenger_label, priority_type, priority_weight,
                origin_stop_id, dest_stop_id, request_mode, wait_seconds,
                priority_score, status, assigned_bus_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    req_id,
                    lbl,
                    ptype,
                    _priority_weight(ptype),
                    orig,
                    dst,
                    rmode,
                    wait_s,
                    round(_priority_weight(ptype) * (wait_s / 60.0), 2),
                    st,
                    b_id,
                )
                for (req_id, lbl, ptype, orig, dst, rmode, wait_s, st, b_id) in requests_raw
            ],
        )

        # 5. Tickets: generate active TICKET + PASS_TAP records matching each bus's ticket_occupancy
        route_stops_lookup: Dict[str, List[str]] = {
            rid: sids for (rid, _c, _n, sids, _b, _a, _d) in ROUTES_SEED
        }
        ticket_rows = []
        t_seq = 1
        for (
            b_id, _reg, r_id, _cap, c_sid, n_sid, _prog, _dir,
            _s_occ, t_occ, _past, _exp, _prop, _st,
        ) in BUSES_SEED:
            r_stops = route_stops_lookup[r_id]
            for i in range(t_occ):
                fare_type = "PASS_TAP" if (i % 3 == 0) else "TICKET"
                orig = c_sid or r_stops[0]
                dest = n_sid or r_stops[-1]
                is_over = 1 if (b_id == "BUS_106" and i == 0) else 0
                ticket_rows.append(
                    (f"TKT_{t_seq:04d}", b_id, fare_type, orig, dest, 1, is_over)
                )
                t_seq += 1

        conn.executemany(
            """
            INSERT INTO tickets (
                ticket_id, bus_id, fare_type, origin_stop_id, dest_stop_id,
                is_active, is_over_travel
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            ticket_rows,
        )

        # 6. Sensor Events
        sensor_rows = [
            ("BUS_DOOR", "BUS_106", 14, 3, 58),
            ("BUS_DOOR", "BUS_101", 6, 2, 18),
            ("BUS_STAND", "STP_SLK", 12, 6, 6),
            ("ON_BOARD", "BUS_106", 58, 0, 58),
            ("ON_BOARD", "BUS_107", 55, 0, 55),
        ]
        conn.executemany(
            """
            INSERT INTO sensor_events (
                location_type, entity_id, entries_count, exits_count, net_count
            ) VALUES (?, ?, ?, ?, ?)
            """,
            sensor_rows,
        )

        # 7. Reconciliation Alerts (matches BUS_106 sensor=58 vs ticket=52 + over-travel)
        alerts_rows = [
            (
                "ALT_001",
                "BUS_106",
                "TICKET_MISMATCH",
                58,
                52,
                6,
                "BUS_106 door sensor counts 58 riders vs 52 active ETM tickets/passes at Silk Board (+6 unrecorded).",
                0,
            ),
            (
                "ALT_002",
                "BUS_106",
                "OVER_TRAVEL",
                58,
                52,
                1,
                "1 passenger remained on board BUS_106 past ticketed destination stop.",
                0,
            ),
        ]
        conn.executemany(
            """
            INSERT INTO reconciliation_alerts (
                alert_id, bus_id, alert_type, sensor_count, ticket_count,
                discrepancy, message, resolved
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            alerts_rows,
        )

        # 8. Recommendations (reallocate under-loaded BUS_102 from RT_201R to overloaded RT_500D)
        recs_rows = [
            (
                "REC_001",
                "BUS_102",
                "RT_201R",
                "RT_500D",
                "LOAD_REDISTRIBUTION",
                "RT_201R runs 5 buses at 33% avg load while RT_500D has 56/60 occupancy and 6 waiting riders at Silk Board.",
                json.dumps(["STP_KRM", "STP_SLK", "STP_IND", "STP_MRT"]),
                31.4,
                4.8,
                "PENDING",
                None,
            ),
            (
                "REC_002",
                "BUS_105",
                "RT_201R",
                "RT_V500C",
                "SHORT_TURN",
                "Short-turn spare bus BUS_105 between Silk Board and Marathahalli to clear peak ORR queue.",
                json.dumps(["STP_SLK", "STP_MRT"]),
                24.2,
                5.5,
                "PENDING",
                None,
            ),
        ]
        conn.executemany(
            """
            INSERT INTO recommendations (
                rec_id, bus_id, from_route_id, to_route_id, action_type, reason,
                proposed_stops_json, projected_wait_reduction_pct,
                donor_route_impact_pct, admin_decision, decided_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            recs_rows,
        )

        # 9. What-If Simulations (Admin Parallel Reality Scenarios for Silk Board)
        whatif_rows = [
            ("SIM_001", "STP_SLK", "REDIRECT_SPARE_BUS", 6.8, 10.5, 4.8, 1),
            ("SIM_002", "STP_SLK", "SHORT_ROUTE_SERVICE", 7.4, 11.2, 6.2, 0),
            ("SIM_003", "STP_SLK", "DISPATCH_EXTRA_BUS", 6.1, 9.8, 12.5, 0),
            ("SIM_004", "STP_SLK", "NORMAL_SCHEDULE", 14.9, 26.4, 0.0, 0),
        ]
        conn.executemany(
            """
            INSERT INTO whatif_simulations (
                sim_id, trigger_stop_id, scenario_name, predicted_avg_wait_min,
                predicted_max_priority_wait_min, secondary_overcrowding_risk, is_ai_recommended
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            whatif_rows,
        )

        conn.commit()
    finally:
        conn.close()
