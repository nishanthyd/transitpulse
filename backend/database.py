from __future__ import annotations

import os
import sqlite3
from typing import Dict, List


DEFAULT_DB_PATH = (
    "/tmp/transit_core.db"
    if os.environ.get("VERCEL")
    else os.path.join(os.path.dirname(__file__), "transit_core.db")
)

ALL_TABLES: List[str] = [
    "stops",
    "routes",
    "buses",
    "passenger_requests",
    "tickets",
    "sensor_events",
    "reconciliation_alerts",
    "recommendations",
    "whatif_simulations",
]


def get_connection(db_path: str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Open a SQLite connection with foreign keys and WAL journal mode enabled."""
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


def init_db(db_path: str = DEFAULT_DB_PATH, reset: bool = True) -> None:
    """Initialize all 9 TransitPulse core tables in SQLite."""
    conn = get_connection(db_path)
    try:
        if reset:
            # Drop in reverse FK dependency order
            conn.executescript(
                """
                DROP TABLE IF EXISTS whatif_simulations;
                DROP TABLE IF EXISTS recommendations;
                DROP TABLE IF EXISTS reconciliation_alerts;
                DROP TABLE IF EXISTS sensor_events;
                DROP TABLE IF EXISTS tickets;
                DROP TABLE IF EXISTS passenger_requests;
                DROP TABLE IF EXISTS buses;
                DROP TABLE IF EXISTS routes;
                DROP TABLE IF EXISTS stops;
                """
            )

        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS stops (
                stop_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                area TEXT NOT NULL,
                lat REAL NOT NULL,
                lon REAL NOT NULL,
                graph_x REAL NOT NULL,
                graph_y REAL NOT NULL,
                waiting_count INTEGER DEFAULT 0,
                surge_rate REAL DEFAULT 0.0,
                comm_status TEXT DEFAULT 'ONLINE' CHECK (comm_status IN ('ONLINE', 'FAILED'))
            );

            CREATE TABLE IF NOT EXISTS routes (
                route_id TEXT PRIMARY KEY,
                route_code TEXT NOT NULL,
                route_name TEXT NOT NULL,
                ordered_stop_ids TEXT NOT NULL,
                base_bus_count INTEGER NOT NULL,
                active_bus_count INTEGER NOT NULL,
                ml_predicted_demand REAL DEFAULT 0.0
            );

            CREATE TABLE IF NOT EXISTS buses (
                bus_id TEXT PRIMARY KEY,
                reg_no TEXT NOT NULL,
                assigned_route_id TEXT NOT NULL REFERENCES routes(route_id),
                capacity INTEGER NOT NULL DEFAULT 60,
                current_stop_id TEXT REFERENCES stops(stop_id),
                next_stop_id TEXT REFERENCES stops(stop_id),
                segment_progress REAL DEFAULT 0.0,
                direction TEXT DEFAULT 'FORWARD' CHECK (direction IN ('FORWARD', 'REVERSE')),
                sensor_occupancy INTEGER DEFAULT 0,
                ticket_occupancy INTEGER DEFAULT 0,
                past_route_stops TEXT NOT NULL,
                expected_route_stops TEXT NOT NULL,
                proposed_route_stops TEXT,
                stops_json TEXT,
                current_stop_index INTEGER DEFAULT 0,
                active_route_name TEXT,
                dispatch_assignment_json TEXT,
                completed_trip_json TEXT,
                status TEXT DEFAULT 'IN_TRANSIT' CHECK (status IN ('IN_TRANSIT', 'AT_STOP', 'REROUTED', 'SHORT_TURN')),
                last_heartbeat TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS passenger_requests (
                request_id TEXT PRIMARY KEY,
                passenger_label TEXT NOT NULL,
                priority_type TEXT NOT NULL CHECK (priority_type IN ('SENIOR', 'STUDENT', 'GENERAL')),
                priority_weight REAL NOT NULL,
                origin_stop_id TEXT NOT NULL REFERENCES stops(stop_id),
                dest_stop_id TEXT NOT NULL REFERENCES stops(stop_id),
                request_mode TEXT DEFAULT 'MANUAL_SELECT' CHECK (request_mode IN ('LIVE_GPS', 'MANUAL_SELECT')),
                requested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                wait_seconds INTEGER DEFAULT 0,
                priority_score REAL DEFAULT 0.0,
                status TEXT DEFAULT 'WAITING' CHECK (status IN ('WAITING', 'DISPATCHED', 'BOARDED', 'COMPLETED')),
                assigned_bus_id TEXT REFERENCES buses(bus_id)
            );

            CREATE TABLE IF NOT EXISTS tickets (
                ticket_id TEXT PRIMARY KEY,
                bus_id TEXT NOT NULL REFERENCES buses(bus_id),
                fare_type TEXT NOT NULL CHECK (fare_type IN ('TICKET', 'PASS_TAP')),
                origin_stop_id TEXT NOT NULL REFERENCES stops(stop_id),
                dest_stop_id TEXT NOT NULL REFERENCES stops(stop_id),
                issued_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_active INTEGER DEFAULT 1 CHECK (is_active IN (0, 1)),
                is_over_travel INTEGER DEFAULT 0 CHECK (is_over_travel IN (0, 1))
            );

            CREATE TABLE IF NOT EXISTS sensor_events (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                location_type TEXT NOT NULL CHECK (location_type IN ('BUS_DOOR', 'BUS_STAND', 'ON_BOARD')),
                entity_id TEXT NOT NULL,
                entries_count INTEGER DEFAULT 0,
                exits_count INTEGER DEFAULT 0,
                net_count INTEGER NOT NULL,
                recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS reconciliation_alerts (
                alert_id TEXT PRIMARY KEY,
                bus_id TEXT NOT NULL REFERENCES buses(bus_id),
                alert_type TEXT NOT NULL CHECK (alert_type IN ('TICKET_MISMATCH', 'CONDUCTOR_DELAY', 'OVER_TRAVEL')),
                sensor_count INTEGER NOT NULL,
                ticket_count INTEGER NOT NULL,
                discrepancy INTEGER NOT NULL,
                message TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                resolved INTEGER DEFAULT 0 CHECK (resolved IN (0, 1))
            );

            CREATE TABLE IF NOT EXISTS recommendations (
                rec_id TEXT PRIMARY KEY,
                bus_id TEXT NOT NULL REFERENCES buses(bus_id),
                from_route_id TEXT NOT NULL REFERENCES routes(route_id),
                to_route_id TEXT NOT NULL REFERENCES routes(route_id),
                action_type TEXT NOT NULL CHECK (action_type IN ('LOAD_REDISTRIBUTION', 'EVENT_SURGE_DISPATCH', 'SHORT_TURN')),
                reason TEXT NOT NULL,
                proposed_stops_json TEXT NOT NULL,
                projected_wait_reduction_pct REAL NOT NULL,
                donor_route_impact_pct REAL NOT NULL,
                admin_decision TEXT DEFAULT 'PENDING' CHECK (admin_decision IN ('PENDING', 'ACCEPTED', 'DECLINED')),
                decided_at TIMESTAMP,
                confidence_score REAL DEFAULT 38.0,
                waiting_count INTEGER DEFAULT 0,
                senior_count INTEGER DEFAULT 0,
                student_count INTEGER DEFAULT 0,
                general_count INTEGER DEFAULT 0,
                corridor_origin_id TEXT,
                corridor_dest_id TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS whatif_simulations (
                sim_id TEXT PRIMARY KEY,
                trigger_stop_id TEXT REFERENCES stops(stop_id),
                scenario_name TEXT NOT NULL CHECK (scenario_name IN ('DISPATCH_EXTRA_BUS', 'REDIRECT_SPARE_BUS', 'SHORT_ROUTE_SERVICE', 'NORMAL_SCHEDULE')),
                predicted_avg_wait_min REAL NOT NULL,
                predicted_max_priority_wait_min REAL NOT NULL,
                secondary_overcrowding_risk REAL NOT NULL,
                is_ai_recommended INTEGER DEFAULT 0 CHECK (is_ai_recommended IN (0, 1)),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        conn.commit()
    finally:
        conn.close()


def ensure_bus_columns(conn: sqlite3.Connection) -> None:
    """Safely add dynamic route/dispatch columns and DISPATCHED constraint to existing DBs."""
    existing = {
        row["name"] for row in conn.execute("PRAGMA table_info(buses);").fetchall()
    }
    additions = [
        ("stops_json", "TEXT"),
        ("current_stop_index", "INTEGER DEFAULT 0"),
        ("active_route_name", "TEXT"),
        ("dispatch_assignment_json", "TEXT"),
        ("completed_trip_json", "TEXT"),
    ]
    for col, col_def in additions:
        if col not in existing:
            conn.execute(f"ALTER TABLE buses ADD COLUMN {col} {col_def};")

    pr_meta = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='passenger_requests';"
    ).fetchone()
    if pr_meta and "'DISPATCHED'" not in (pr_meta["sql"] or ""):
        conn.executescript(
            """
            PRAGMA foreign_keys = OFF;
            CREATE TABLE passenger_requests_new (
                request_id TEXT PRIMARY KEY,
                passenger_label TEXT NOT NULL,
                priority_type TEXT NOT NULL CHECK (priority_type IN ('SENIOR', 'STUDENT', 'GENERAL')),
                priority_weight REAL NOT NULL,
                origin_stop_id TEXT NOT NULL REFERENCES stops(stop_id),
                dest_stop_id TEXT NOT NULL REFERENCES stops(stop_id),
                request_mode TEXT DEFAULT 'MANUAL_SELECT' CHECK (request_mode IN ('LIVE_GPS', 'MANUAL_SELECT')),
                requested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                wait_seconds INTEGER DEFAULT 0,
                priority_score REAL DEFAULT 0.0,
                status TEXT DEFAULT 'WAITING' CHECK (status IN ('WAITING', 'DISPATCHED', 'BOARDED', 'COMPLETED')),
                assigned_bus_id TEXT REFERENCES buses(bus_id)
            );
            INSERT INTO passenger_requests_new
                SELECT request_id, passenger_label, priority_type, priority_weight,
                       origin_stop_id, dest_stop_id, request_mode, requested_at,
                       wait_seconds, priority_score, status, assigned_bus_id
                FROM passenger_requests;
            DROP TABLE passenger_requests;
            ALTER TABLE passenger_requests_new RENAME TO passenger_requests;
            PRAGMA foreign_keys = ON;
            """
        )


def ensure_recommendation_columns(conn: sqlite3.Connection) -> None:
    """Safely add dynamic priority aggregation columns to existing recommendations tables."""
    existing = {
        row["name"] for row in conn.execute("PRAGMA table_info(recommendations);").fetchall()
    }
    additions = [
        ("confidence_score", "REAL DEFAULT 38.0"),
        ("waiting_count", "INTEGER DEFAULT 0"),
        ("senior_count", "INTEGER DEFAULT 0"),
        ("student_count", "INTEGER DEFAULT 0"),
        ("general_count", "INTEGER DEFAULT 0"),
        ("corridor_origin_id", "TEXT"),
        ("corridor_dest_id", "TEXT"),
        ("updated_at", "TIMESTAMP"),
    ]
    for col, col_def in additions:
        if col not in existing:
            conn.execute(f"ALTER TABLE recommendations ADD COLUMN {col} {col_def};")


def get_table_counts(db_path: str = DEFAULT_DB_PATH) -> Dict[str, int]:
    """Return row counts for all 9 core tables."""
    conn = get_connection(db_path)
    try:
        counts: Dict[str, int] = {}
        for table in ALL_TABLES:
            row = conn.execute(f"SELECT COUNT(*) AS cnt FROM {table}").fetchone()
            counts[table] = int(row["cnt"])
        return counts
    finally:
        conn.close()


if __name__ == "__main__":
    from seed_data import seed_database

    init_db(DEFAULT_DB_PATH, reset=True)
    seed_database(DEFAULT_DB_PATH)

    conn = get_connection(DEFAULT_DB_PATH)
    try:
        fk = conn.execute("PRAGMA foreign_keys;").fetchone()[0]
        jm = conn.execute("PRAGMA journal_mode;").fetchone()[0]
    finally:
        conn.close()

    print(f"Initialized SQLite DB: {DEFAULT_DB_PATH}")
    print(f"PRAGMA foreign_keys={fk}, journal_mode={jm}")
    counts = get_table_counts(DEFAULT_DB_PATH)
    for tbl, cnt in counts.items():
        print(f"  {tbl:<24} {cnt} rows")
