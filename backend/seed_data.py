from __future__ import annotations

import json
from typing import Dict, List, Tuple

from database import DEFAULT_DB_PATH, get_connection


STOPS_SEED: List[Tuple[str, str, str, float, float, float, float, int, float, str]] = [
    ("STP_BSG", "Basavanagudi", "South Bengaluru", 12.9406, 77.5738, 220.0, 310.0, 0, 0.0, "ONLINE"),
    ("STP_JYN", "Jayanagar 4th Block", "South Bengaluru", 12.9295, 77.5838, 300.0, 390.0, 0, 0.0, "ONLINE"),
    ("STP_BSK", "Banashankari", "South-West Bengaluru", 12.9255, 77.5468, 120.0, 440.0, 0, 0.0, "ONLINE"),
    ("STP_SLK", "Silk Board", "South-East ORR", 12.9177, 77.6238, 490.0, 460.0, 0, 0.0, "ONLINE"),
    ("STP_KRM", "Koramangala", "South-East Bengaluru", 12.9352, 77.6245, 480.0, 330.0, 0, 0.0, "ONLINE"),
    ("STP_MAJ", "Majestic", "Central Bengaluru", 12.9767, 77.5713, 180.0, 120.0, 0, 0.0, "ONLINE"),
    ("STP_IND", "Indiranagar", "East Bengaluru", 12.9784, 77.6408, 560.0, 140.0, 0, 0.0, "ONLINE"),
    ("STP_MRT", "Marathahalli", "East ORR", 12.9592, 77.6974, 760.0, 250.0, 0, 0.0, "ONLINE"),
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

        # 4. Passenger Requests: start completely clean (0 seeded requests)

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

        # 8. Recommendations: start completely clean (0 seeded recommendations)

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
