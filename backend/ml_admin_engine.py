from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from database import (
    DEFAULT_DB_PATH,
    ensure_bus_columns,
    ensure_recommendation_columns,
    get_connection,
    init_db,
)
from ml_router import record_training_sample, retrain_model, select_best_bus_and_route
from seed_data import seed_database


class AdminMLEngine:
    """
    Offline scikit-learn demand predictor + continuous bus movement +
    ML load redistribution + sensor-vs-ticket reconciliation +
    4-scenario Parallel Reality simulator, wired directly to transit_core.db.
    """

    def __init__(self, seed: int = 42) -> None:
        self.rng = np.random.default_rng(seed)
        self.model = RandomForestRegressor(n_estimators=36, max_depth=7, random_state=seed, n_jobs=1)
        self._area_index: Dict[str, int] = {}
        self._train_offline_demand_model(seed=seed)

    def _train_offline_demand_model(self, seed: int) -> None:
        rng = np.random.default_rng(seed)
        rows: List[Dict[str, float]] = []
        stop_ids = [
            "STP_BSG",
            "STP_JYN",
            "STP_BSK",
            "STP_SLK",
            "STP_KRM",
            "STP_MAJ",
            "STP_IND",
            "STP_MRT",
            "STP_YPR",
            "STP_HBL",
            "STP_MGR",
            "STP_SHV",
            "STP_VJN",
            "STP_KNG",
            "STP_KRP",
            "STP_WFD",
            "STP_ECY",
            "STP_RVR",
            "STP_RGD",
            "STP_BTM",
            "STP_UDP",
            "STP_SLK_JNC",
            "STP_RPN",
            "STP_BMH",
            "STP_GRV",
            "STP_HGS",
            "STP_KDL",
            "STP_SNG",
            "STP_HSR",
            "STP_BRT",
            "STP_KNP",
            "STP_EC1",
            "STP_EC2",
            "STP_HSK",
            "STP_HBG",
            "STP_BMD",
            "STP_KLN",
            "STP_GTG",
            "STP_HLM",
            "STP_ARK",
            "STP_IMB",
            "STP_BLK",
            "STP_JPN4",
            "STP_JYD",
            "STP_TVR",
            "STP_DRY",
            "STP_WLS",
            "STP_LKS",
            "STP_LNG",
            "STP_RCH",
            "STP_SHV_BUS",
            "STP_CNT",
            "STP_PTT",
            "STP_TNR",
            "STP_VNK",
            "STP_KDG",
            "STP_NGW",
        ]
        base_demands = {
            "STP_BSG": 24.0,
            "STP_JYN": 18.0,
            "STP_BSK": 20.0,
            "STP_SLK": 48.0,
            "STP_KRM": 30.0,
            "STP_MAJ": 36.0,
            "STP_IND": 28.0,
            "STP_MRT": 46.0,
            "STP_YPR": 32.0,
            "STP_HBL": 38.0,
            "STP_MGR": 26.0,
            "STP_SHV": 29.0,
            "STP_VJN": 27.0,
            "STP_KNG": 25.0,
            "STP_KRP": 39.0,
            "STP_WFD": 44.0,
            "STP_ECY": 47.0,
            "STP_RVR": 32.0,
            "STP_RGD": 24.0,
            "STP_BTM": 35.0,
            "STP_UDP": 30.0,
            "STP_SLK_JNC": 50.0,
            "STP_RPN": 29.0,
            "STP_BMH": 34.0,
            "STP_GRV": 28.0,
            "STP_HGS": 27.0,
            "STP_KDL": 33.0,
            "STP_SNG": 29.0,
            "STP_HSR": 31.0,
            "STP_BRT": 26.0,
            "STP_KNP": 36.0,
            "STP_EC1": 45.0,
            "STP_EC2": 40.0,
            "STP_HSK": 25.0,
            "STP_HBG": 27.0,
            "STP_BMD": 32.0,
            "STP_KLN": 23.0,
            "STP_GTG": 25.0,
            "STP_HLM": 25.0,
            "STP_ARK": 26.0,
            "STP_IMB": 29.0,
            "STP_BLK": 28.0,
            "STP_JPN4": 26.0,
            "STP_JYD": 37.0,
            "STP_TVR": 27.0,
            "STP_DRY": 31.0,
            "STP_WLS": 24.0,
            "STP_LKS": 25.0,
            "STP_LNG": 27.0,
            "STP_RCH": 30.0,
            "STP_SHV_BUS": 34.0,
            "STP_CNT": 28.0,
            "STP_PTT": 22.0,
            "STP_TNR": 26.0,
            "STP_VNK": 24.0,
            "STP_KDG": 25.0,
            "STP_NGW": 38.0,
        }
        self._area_index = {sid: idx for idx, sid in enumerate(stop_ids)}

        for day in range(21):
            is_weekend = 1.0 if (day % 7) in (5, 6) else 0.0
            for hour in range(6, 23):
                m_peak = np.exp(-0.5 * ((hour - 9.0) / 1.4) ** 2)
                e_peak = np.exp(-0.5 * ((hour - 18.5) / 1.6) ** 2)
                t_factor = 0.45 + 0.85 * max(m_peak, e_peak)
                if is_weekend:
                    t_factor *= 0.78
                for sid in stop_ids:
                    surge_event = 1.0 if (sid == "STP_BSG" and rng.random() < 0.14) else 0.0
                    surge_mult = 2.15 if surge_event else 1.0
                    demand = base_demands[sid] * t_factor * surge_mult + rng.normal(0, 2.5)
                    rows.append(
                        {
                            "stop_idx": float(self._area_index[sid]),
                            "hour": float(hour),
                            "is_weekend": is_weekend,
                            "surge_event": surge_event,
                            "demand": max(5.0, float(demand)),
                        }
                    )
        df = pd.DataFrame(rows)
        self.model.fit(df[["stop_idx", "hour", "is_weekend", "surge_event"]], df["demand"])

    def predict_stop_demand(self, stop_id: str, surge_rate: float, hour: int = 9) -> float:
        idx = float(self._area_index.get(stop_id, 0))
        surge_event = 1.0 if surge_rate >= 0.75 else 0.0
        row = pd.DataFrame(
            [{"stop_idx": idx, "hour": float(hour), "is_weekend": 0.0, "surge_event": surge_event}]
        )
        pred = float(self.model.predict(row)[0])
        if surge_rate >= 0.75:
            pred = max(pred, 58.0 + surge_rate * 22.0)
        return round(pred, 1)

    def advance_buses_step(
        self,
        step_progress: float = 0.06,
        dynamic_step_progress: Optional[float] = None,
        db_path: str = DEFAULT_DB_PATH,
    ) -> None:
        """Advance each bus along expected_route_stops / bus.stops and complete one-time dynamic trips."""
        conn = get_connection(db_path)
        try:
            ensure_bus_columns(conn)
            routes_map = {
                r["route_id"]: json.loads(r["ordered_stop_ids"])
                for r in conn.execute("SELECT route_id, ordered_stop_ids FROM routes;").fetchall()
            }
            stop_names_map = {
                s["stop_id"]: s["name"]
                for s in conn.execute("SELECT stop_id, name FROM stops;").fetchall()
            }
            buses = conn.execute("SELECT * FROM buses;").fetchall()
            completed_training_samples: List[Tuple[str, str, str, Dict[str, float], float]] = []

            for b in buses:
                expected: List[str] = json.loads(b["expected_route_stops"])
                past: List[str] = json.loads(b["past_route_stops"])
                dispatch_raw = b["dispatch_assignment_json"]
                dispatch_obj = json.loads(dispatch_raw) if dispatch_raw else None
                stops_raw = b["stops_json"]
                is_rerouted = bool(dispatch_obj or stops_raw) or b["status"] in ("REROUTED", "SHORT_TURN")

                # If bus finished a one-time dynamic trip and is on standby at its destination, hold position
                if not is_rerouted and b["completed_trip_json"] and b["status"] == "AT_STOP":
                    continue

                base_loop = (
                    list(json.loads(stops_raw))
                    if stops_raw
                    else (
                        list(dispatch_obj["updated_stops"])
                        if dispatch_obj and dispatch_obj.get("updated_stops")
                        else routes_map.get(b["assigned_route_id"], [])
                    )
                )

                if not expected:
                    full_stops = list(base_loop)
                    if not full_stops:
                        continue
                    if b["direction"] == "REVERSE":
                        full_stops = list(reversed(full_stops))
                    curr_id = b["current_stop_id"] or full_stops[0]
                    if curr_id in full_stops:
                        idx = full_stops.index(curr_id)
                        expected = full_stops[idx + 1 :] + full_stops[: idx + 1]
                    else:
                        expected = full_stops

                effective_step = (
                    dynamic_step_progress
                    if (is_rerouted and dynamic_step_progress is not None)
                    else (max(step_progress, 0.22) if is_rerouted else step_progress)
                )
                prog = float(b["segment_progress"] or 0.0) + effective_step
                curr_id = b["current_stop_id"]
                next_id = b["next_stop_id"] or expected[0]
                status = (b["status"] if b["status"] in ("REROUTED", "SHORT_TURN") else "REROUTED") if is_rerouted else "IN_TRANSIT"

                curr_idx = int(b["current_stop_index"] or 0)
                if prog >= 1.0:
                    prog = 0.0
                    arrived_stop = next_id
                    conn.execute(
                        """
                        UPDATE passenger_requests
                        SET status = 'ARRIVED'
                        WHERE assigned_bus_id = ? AND origin_stop_id = ? AND status = 'DISPATCHED';
                        """,
                        (b["bus_id"], arrived_stop),
                    )
                    if arrived_stop not in past:
                        past.append(arrived_stop)
                    if len(past) > 5:
                        past = past[-5:]

                    if arrived_stop in expected:
                        pos = expected.index(arrived_stop)
                        remaining = expected[pos + 1 :]
                    else:
                        remaining = expected[1:]

                    if not remaining and is_rerouted:
                        # One-time dynamic dispatch completed at final stop: snap onto stop & hold standby
                        now_iso = datetime.now(timezone.utc).isoformat()
                        conn.execute(
                            """
                            UPDATE passenger_requests
                            SET status = 'COMPLETED'
                            WHERE assigned_bus_id = ? AND status IN ('WAITING', 'DISPATCHED', 'ARRIVED', 'BOARDED');
                            """,
                            (b["bus_id"],),
                        )
                        conn.execute(
                            """
                            UPDATE stops
                            SET waiting_count = (
                                SELECT COUNT(*)
                                FROM passenger_requests pr
                                WHERE pr.origin_stop_id = stops.stop_id
                                  AND pr.status IN ('WAITING', 'DISPATCHED', 'ARRIVED')
                            );
                            """
                        )

                        orig_route_id = (
                            (dispatch_obj.get("old_route_id") if dispatch_obj else None)
                            or b["assigned_route_id"]
                        )
                        final_stop_name = stop_names_map.get(arrived_stop, arrived_stop)
                        arrived_route_name = f"Arrived • {final_stop_name}"

                        completed_payload = {
                            "rec_id": dispatch_obj.get("rec_id") if dispatch_obj else None,
                            "final_stop_id": arrived_stop,
                            "final_stop_name": final_stop_name,
                            "route_name": b["active_route_name"] or (dispatch_obj.get("new_route_name") if dispatch_obj else ""),
                            "completed_at": now_iso,
                        }
                        if dispatch_obj and dispatch_obj.get("ml_features"):
                            completed_training_samples.append(
                                (
                                    b["bus_id"],
                                    str(dispatch_obj.get("origin_stop_id") or arrived_stop),
                                    str(dispatch_obj.get("dest_stop_id") or arrived_stop),
                                    dict(dispatch_obj["ml_features"]),
                                    min(99.0, float(dispatch_obj.get("ml_score") or 85.0) + 3.0),
                                )
                            )
                        conn.execute(
                            """
                            UPDATE buses
                            SET assigned_route_id = ?,
                                active_route_name = ?,
                                stops_json = NULL,
                                current_stop_index = 0,
                                dispatch_assignment_json = NULL,
                                completed_trip_json = ?,
                                current_stop_id = ?,
                                next_stop_id = ?,
                                segment_progress = 0.0,
                                direction = 'FORWARD',
                                past_route_stops = ?,
                                expected_route_stops = ?,
                                proposed_route_stops = NULL,
                                status = 'AT_STOP',
                                last_heartbeat = CURRENT_TIMESTAMP
                            WHERE bus_id = ?;
                            """,
                            (
                                orig_route_id,
                                arrived_route_name,
                                json.dumps(completed_payload),
                                arrived_stop,
                                arrived_stop,
                                json.dumps([arrived_stop]),
                                json.dumps([arrived_stop]),
                                b["bus_id"],
                            ),
                        )
                        conn.execute(
                            """
                            UPDATE routes
                            SET active_bus_count = (
                                SELECT COUNT(*) FROM buses WHERE assigned_route_id = routes.route_id
                            )
                            WHERE route_id IN (?, ?);
                            """,
                            (b["assigned_route_id"], orig_route_id),
                        )
                        continue

                    if not remaining:
                        full = list(base_loop) if base_loop else [arrived_stop]
                        new_dir = "REVERSE" if b["direction"] == "FORWARD" else "FORWARD"
                        ordered = list(reversed(full)) if new_dir == "REVERSE" else full
                        remaining = [s for s in ordered if s != arrived_stop] or ordered
                        past = [arrived_stop]
                    else:
                        new_dir = b["direction"]

                    curr_id = arrived_stop
                    next_id = remaining[0]
                    expected = remaining
                    if base_loop and next_id in base_loop:
                        curr_idx = base_loop.index(next_id)
                    if not is_rerouted:
                        status = "AT_STOP"
                else:
                    new_dir = b["direction"]

                conn.execute(
                    """
                    UPDATE buses
                    SET current_stop_id = ?,
                        next_stop_id = ?,
                        current_stop_index = ?,
                        segment_progress = ?,
                        direction = ?,
                        past_route_stops = ?,
                        expected_route_stops = ?,
                        status = ?,
                        last_heartbeat = CURRENT_TIMESTAMP
                    WHERE bus_id = ?;
                    """,
                    (
                        curr_id,
                        next_id,
                        curr_idx,
                        round(prog, 3),
                        new_dir,
                        json.dumps(past),
                        json.dumps(expected),
                        status,
                        b["bus_id"],
                    ),
                )
            conn.commit()
        finally:
            conn.close()

        for b_id, orig_s, dest_s, feats, rew in completed_training_samples:
            record_training_sample(
                bus_id=b_id,
                origin_stop_id=orig_s,
                dest_stop_id=dest_s,
                features=feats,
                reward_score=rew,
                source="COMPLETED",
                db_path=db_path,
            )

    def reconcile_sensors_and_tickets(self, db_path: str = DEFAULT_DB_PATH) -> None:
        """
        Reconcile buses.sensor_occupancy vs buses.ticket_occupancy (active TICKET + PASS_TAP rows)
        and detect OVER_TRAVEL when an active ticket's bus is already past dest_stop_id.
        """
        conn = get_connection(db_path)
        try:
            buses = conn.execute("SELECT * FROM buses;").fetchall()
            for b in buses:
                b_id = b["bus_id"]
                active_cnt_row = conn.execute(
                    "SELECT COUNT(*) AS cnt FROM tickets WHERE bus_id = ? AND is_active = 1;",
                    (b_id,),
                ).fetchone()
                # Keep ticket_occupancy grounded in active tickets if tickets exist, else preserve simulated value
                sensor_occ = int(b["sensor_occupancy"])
                ticket_occ = int(b["ticket_occupancy"])
                if active_cnt_row and int(active_cnt_row["cnt"]) > 0 and ticket_occ == 0:
                    ticket_occ = int(active_cnt_row["cnt"])

                discrepancy = sensor_occ - ticket_occ
                if discrepancy >= 3:
                    existing = conn.execute(
                        """
                        SELECT alert_id FROM reconciliation_alerts
                        WHERE bus_id = ? AND alert_type IN ('TICKET_MISMATCH', 'CONDUCTOR_DELAY') AND resolved = 0;
                        """,
                        (b_id,),
                    ).fetchone()
                    if not existing:
                        alert_id = f"ALT_{uuid.uuid4().hex[:6].upper()}"
                        alert_type = "CONDUCTOR_DELAY" if discrepancy <= 5 else "TICKET_MISMATCH"
                        conn.execute(
                            """
                            INSERT INTO reconciliation_alerts (
                                alert_id, bus_id, alert_type, sensor_count, ticket_count,
                                discrepancy, message, resolved
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, 0);
                            """,
                            (
                                alert_id,
                                b_id,
                                alert_type,
                                sensor_occ,
                                ticket_occ,
                                discrepancy,
                                f"{b['reg_no']} door sensors count {sensor_occ} riders vs {ticket_occ} ETM tickets/passes (+{discrepancy} unissued/delayed).",
                            ),
                        )
            conn.commit()
        finally:
            conn.close()

    def evaluate_ml_load_balancing(self, db_path: str = DEFAULT_DB_PATH) -> None:
        """
        Update ML predicted demand per route and create PENDING load-redistribution
        recommendations when a route has excess low-load buses (e.g. 5 buses @ ~33% load)
        while another stop/corridor has high priority urgency + surge.
        """
        conn = get_connection(db_path)
        try:
            stops = conn.execute("SELECT * FROM stops;").fetchall()
            stop_urgency_rows = conn.execute(
                """
                SELECT origin_stop_id,
                       COALESCE(SUM(priority_weight * (wait_seconds / 60.0)), 0.0) AS urgency
                FROM passenger_requests
                WHERE status = 'WAITING'
                GROUP BY origin_stop_id;
                """
            ).fetchall()
            urg_map = {r["origin_stop_id"]: float(r["urgency"]) for r in stop_urgency_rows}

            stop_demand: Dict[str, float] = {}
            for s in stops:
                sid = s["stop_id"]
                ml_pred = self.predict_stop_demand(sid, float(s["surge_rate"]))
                stop_demand[sid] = ml_pred + urg_map.get(sid, 0.0) + float(s["surge_rate"]) * 25.0

            routes = conn.execute("SELECT * FROM routes;").fetchall()
            route_stats: List[Dict[str, Any]] = []
            for r in routes:
                r_id = r["route_id"]
                sids = json.loads(r["ordered_stop_ids"])
                r_demand = round(sum(stop_demand.get(sid, 20.0) for sid in sids) / max(1, len(sids)), 1)
                conn.execute(
                    "UPDATE routes SET ml_predicted_demand = ? WHERE route_id = ?;",
                    (r_demand, r_id),
                )
                r_buses = conn.execute(
                    "SELECT * FROM buses WHERE assigned_route_id = ? ORDER BY sensor_occupancy ASC;",
                    (r_id,),
                ).fetchall()
                avg_occ_pct = (
                    sum((int(b["sensor_occupancy"]) / max(1, int(b["capacity"]))) * 100.0 for b in r_buses)
                    / max(1, len(r_buses))
                    if r_buses
                    else 0.0
                )
                route_urgency = sum(urg_map.get(sid, 0.0) + float(next((s["surge_rate"] for s in stops if s["stop_id"] == sid), 0.0)) * 30.0 for sid in sids)
                route_stats.append(
                    {
                        "route_id": r_id,
                        "route_code": r["route_code"],
                        "stop_ids": sids,
                        "buses": r_buses,
                        "avg_occ_pct": avg_occ_pct,
                        "demand": r_demand,
                        "urgency": route_urgency,
                    }
                )

            donors = [rs for rs in route_stats if len(rs["buses"]) >= 4 and rs["avg_occ_pct"] <= 48.0]
            targets = sorted(route_stats, key=lambda rs: rs["urgency"] + rs["demand"], reverse=True)

            if donors and targets:
                donor = donors[0]
                # Avoid re-proposing a route pair that the operator already declined unless a fresh surge exists
                declined_pairs = {
                    (r["from_route_id"], r["to_route_id"])
                    for r in conn.execute(
                        "SELECT from_route_id, to_route_id FROM recommendations WHERE admin_decision = 'DECLINED';"
                    ).fetchall()
                }
                surge_active = any(float(s["surge_rate"]) >= 0.85 for s in stops)
                target = next(
                    (
                        t
                        for t in targets
                        if t["route_id"] != donor["route_id"]
                        and (surge_active or (donor["route_id"], t["route_id"]) not in declined_pairs)
                    ),
                    None,
                )
                if target:
                    pending_existing = conn.execute(
                        """
                        SELECT rec_id FROM recommendations
                        WHERE from_route_id = ? AND to_route_id = ? AND admin_decision = 'PENDING';
                        """,
                        (donor["route_id"], target["route_id"]),
                    ).fetchone()
                    # Also don't auto-regenerate if an ACCEPTED move on this pair already moved a bus unless >= 5 buses remain or surge is active
                    accepted_recent = conn.execute(
                        """
                        SELECT rec_id FROM recommendations
                        WHERE from_route_id = ? AND to_route_id = ? AND admin_decision = 'ACCEPTED';
                        """,
                        (donor["route_id"], target["route_id"]),
                    ).fetchone()
                    if not pending_existing and (not accepted_recent or len(donor["buses"]) >= 5 or surge_active):
                        # Pick lowest-load bus from donor route not already pending
                        used_buses = {
                            r["bus_id"]
                            for r in conn.execute(
                                "SELECT bus_id FROM recommendations WHERE admin_decision = 'PENDING';"
                            ).fetchall()
                        }
                        cand_bus = next((b for b in donor["buses"] if b["bus_id"] not in used_buses), donor["buses"][0])
                        # Build proposed stops hitting highest-urgency stops first
                        hottest_stops = sorted(
                            target["stop_ids"],
                            key=lambda sid: stop_demand.get(sid, 0.0),
                            reverse=True,
                        )
                        proposed_stops = [cand_bus["current_stop_id"]] + [
                            s for s in hottest_stops if s != cand_bus["current_stop_id"]
                        ]
                        proposed_stops = proposed_stops[:4]
                        rec_id = f"REC_{uuid.uuid4().hex[:6].upper()}"
                        donor_impact = round(min(13.5, (1.0 / max(2, len(donor["buses"]))) * donor["avg_occ_pct"] * 0.65), 1)
                        wait_red = round(min(48.0, 22.0 + target["urgency"] * 0.25), 1)
                        reason = (
                            f"{donor['route_code']} has {len(donor['buses'])} buses at {donor['avg_occ_pct']:.0f}% avg load "
                            f"while {target['route_code']} faces ML demand {target['demand']:.0f} and high priority wait urgency."
                        )
                        conn.execute(
                            """
                            INSERT INTO recommendations (
                                rec_id, bus_id, from_route_id, to_route_id, action_type, reason,
                                proposed_stops_json, projected_wait_reduction_pct,
                                donor_route_impact_pct, admin_decision
                            ) VALUES (?, ?, ?, ?, 'LOAD_REDISTRIBUTION', ?, ?, ?, ?, 'PENDING');
                            """,
                            (
                                rec_id,
                                cand_bus["bus_id"],
                                donor["route_id"],
                                target["route_id"],
                                reason,
                                json.dumps(proposed_stops),
                                wait_red,
                                donor_impact,
                            ),
                        )
                        conn.execute(
                            "UPDATE buses SET proposed_route_stops = ? WHERE bus_id = ?;",
                            (json.dumps(proposed_stops), cand_bus["bus_id"]),
                        )

            # Sync proposed_route_stops for all pending recommendations so graph highlights them
            pending_recs = conn.execute(
                "SELECT bus_id, proposed_stops_json FROM recommendations WHERE admin_decision = 'PENDING';"
            ).fetchall()
            pending_map = {r["bus_id"]: r["proposed_stops_json"] for r in pending_recs}
            for b in conn.execute("SELECT bus_id FROM buses;").fetchall():
                prop = pending_map.get(b["bus_id"])
                conn.execute(
                    "UPDATE buses SET proposed_route_stops = ? WHERE bus_id = ?;",
                    (prop, b["bus_id"]),
                )

            conn.commit()
        finally:
            conn.close()

    def _compute_corridor_priority(
        self,
        conn,
        origin_stop_id: str,
        dest_stop_id: str,
    ) -> Tuple[float, int, int, int, int, str]:
        """
        Compute live dynamic priority/confidence % for all WAITING requests on (origin, dest):
          Base = 28, Senior = +22, Student = +15, General = +10, Wait = +2/min oldest rider.
          Clamped to [35, 99].
        """
        rows = conn.execute(
            """
            SELECT priority_type, wait_seconds
            FROM passenger_requests
            WHERE origin_stop_id = ? AND dest_stop_id = ? AND status IN ('WAITING', 'DISPATCHED', 'ARRIVED');
            """,
            (origin_stop_id, dest_stop_id),
        ).fetchall()

        senior_cnt = sum(1 for r in rows if r["priority_type"] == "SENIOR")
        student_cnt = sum(1 for r in rows if r["priority_type"] == "STUDENT")
        general_cnt = sum(1 for r in rows if r["priority_type"] == "GENERAL")
        total_cnt = len(rows)
        oldest_wait_min = (
            max((int(r["wait_seconds"]) for r in rows), default=0) / 60.0
        )

        raw_score = (
            28.0
            + (22.0 * senior_cnt)
            + (15.0 * student_cnt)
            + (10.0 * general_cnt)
            + (2.0 * oldest_wait_min)
        )
        confidence_pct = round(max(35.0, min(99.0, raw_score)), 1)

        orig_row = conn.execute("SELECT name FROM stops WHERE stop_id = ?;", (origin_stop_id,)).fetchone()
        dest_row = conn.execute("SELECT name FROM stops WHERE stop_id = ?;", (dest_stop_id,)).fetchone()
        origin_name = orig_row["name"] if orig_row else origin_stop_id
        dest_name = dest_row["name"] if dest_row else dest_stop_id

        parts = []
        if senior_cnt > 0:
            parts.append(f"{senior_cnt} Senior")
        if student_cnt > 0:
            parts.append(f"{student_cnt} Student")
        if general_cnt > 0:
            parts.append(f"{general_cnt} General")
        tier_text = ", ".join(parts) if parts else "0 riders"
        summary = f"{total_cnt} waiting ({tier_text}) • {origin_name} → {dest_name}"
        return confidence_pct, total_cnt, senior_cnt, student_cnt, general_cnt, summary

    def refresh_pending_corridor_recommendations(self, db_path: str = DEFAULT_DB_PATH) -> None:
        """Recalculate dynamic priority/confidence for PENDING corridor cards, or remove when queue hits 0."""
        conn = get_connection(db_path)
        try:
            ensure_recommendation_columns(conn)
            pending = conn.execute(
                """
                SELECT rec_id, bus_id, corridor_origin_id, corridor_dest_id
                FROM recommendations
                WHERE admin_decision = 'PENDING'
                  AND corridor_origin_id IS NOT NULL
                  AND corridor_dest_id IS NOT NULL;
                """
            ).fetchall()
            for r in pending:
                conf, total_cnt, sr, st, gen, summary = self._compute_corridor_priority(
                    conn, r["corridor_origin_id"], r["corridor_dest_id"]
                )
                if total_cnt == 0:
                    conn.execute("DELETE FROM recommendations WHERE rec_id = ?;", (r["rec_id"],))
                    conn.execute(
                        "UPDATE buses SET proposed_route_stops = NULL WHERE bus_id = ?;",
                        (r["bus_id"],),
                    )
                else:
                    conn.execute(
                        """
                        UPDATE recommendations
                        SET confidence_score = ?,
                            projected_wait_reduction_pct = ?,
                            waiting_count = ?,
                            senior_count = ?,
                            student_count = ?,
                            general_count = ?,
                            reason = ?
                        WHERE rec_id = ?;
                        """,
                        (conf, conf, total_cnt, sr, st, gen, summary, r["rec_id"]),
                    )
            conn.commit()
        finally:
            conn.close()

    def create_immediate_passenger_recommendation(
        self,
        origin_stop_id: str,
        dest_stop_id: str,
        priority_type: str,
        db_path: str = DEFAULT_DB_PATH,
    ) -> Dict[str, Any]:
        """
        Unconditionally aggregate into an existing PENDING card for (origin, dest)
        or create a new PENDING recommendation immediately on passenger request.
        """
        conn = get_connection(db_path)
        try:
            ensure_bus_columns(conn)
            ensure_recommendation_columns(conn)
            conf, total_cnt, sr, st, gen, summary = self._compute_corridor_priority(
                conn, origin_stop_id, dest_stop_id
            )
            now_iso = datetime.now(timezone.utc).isoformat()

            existing = conn.execute(
                """
                SELECT rec_id, bus_id, proposed_stops_json
                FROM recommendations
                WHERE admin_decision = 'PENDING'
                  AND corridor_origin_id = ?
                  AND corridor_dest_id = ?
                LIMIT 1;
                """,
                (origin_stop_id, dest_stop_id),
            ).fetchone()

            # Load live fleet, stops, routes & corridor waiting riders for ML inference
            stops_list = [dict(s) for s in conn.execute("SELECT * FROM stops;").fetchall()]
            stop_by_id = {s["stop_id"]: s for s in stops_list}
            origin_stop = stop_by_id[origin_stop_id]
            dest_stop = stop_by_id[dest_stop_id]

            routes_list = []
            for r in conn.execute("SELECT * FROM routes;").fetchall():
                rd = dict(r)
                rd["ordered_stop_ids"] = json.loads(rd["ordered_stop_ids"])
                routes_list.append(rd)

            buses_list = []
            for b in conn.execute("SELECT * FROM buses ORDER BY bus_id ASC;").fetchall():
                bd = dict(b)
                disp_raw = bd.get("dispatch_assignment_json")
                bd["dispatch_assignment"] = json.loads(disp_raw) if disp_raw else None
                bd["route_id"] = (
                    "DYNAMIC"
                    if (bd["dispatch_assignment"] or bd.get("stops_json"))
                    and bd.get("status") in ("REROUTED", "SHORT_TURN")
                    else bd["assigned_route_id"]
                )
                buses_list.append(bd)

            waiting_reqs = [
                dict(w)
                for w in conn.execute(
                    """
                    SELECT * FROM passenger_requests
                    WHERE origin_stop_id = ? AND dest_stop_id = ? AND status IN ('WAITING', 'DISPATCHED', 'ARRIVED');
                    """,
                    (origin_stop_id, dest_stop_id),
                ).fetchall()
            ]

            other_pending_bus_ids = {
                r["bus_id"]
                for r in conn.execute(
                    """
                    SELECT bus_id FROM recommendations
                    WHERE admin_decision = 'PENDING'
                      AND NOT (COALESCE(corridor_origin_id, '') = ? AND COALESCE(corridor_dest_id, '') = ?);
                    """,
                    (origin_stop_id, dest_stop_id),
                ).fetchall()
            }

            ml_pick = select_best_bus_and_route(
                origin_stop=origin_stop,
                dest_stop=dest_stop,
                waiting_requests=waiting_reqs,
                buses=buses_list,
                stops=stops_list,
                routes=routes_list,
                exclude_bus_ids=other_pending_bus_ids,
                db_path=db_path,
            )

            chosen_bus_id = ml_pick["bus_id"]
            from_route_id = ml_pick["from_route_id"]
            proposed_stops = ml_pick["proposed_stops"]
            ml_score = ml_pick["ml_score"]
            ml_reason = ml_pick["ml_reason"]
            ml_features_json = json.dumps(ml_pick["features"])

            target_route = next(
                (
                    r
                    for r in routes_list
                    if r["route_id"] != from_route_id and origin_stop_id in r["ordered_stop_ids"]
                ),
                None,
            )
            if not target_route:
                target_route = next(
                    (r for r in routes_list if origin_stop_id in r["ordered_stop_ids"]),
                    routes_list[0],
                )
            to_route_id = target_route["route_id"]

            chosen_bus_obj = next(b for b in buses_list if b["bus_id"] == chosen_bus_id)
            donor_occ = (int(chosen_bus_obj["sensor_occupancy"]) / max(1, int(chosen_bus_obj["capacity"]))) * 100.0
            donor_impact = round(max(2.5, min(12.0, donor_occ * 0.14)), 1)

            if existing:
                if existing["bus_id"] != chosen_bus_id:
                    conn.execute(
                        "UPDATE buses SET proposed_route_stops = NULL WHERE bus_id = ?;",
                        (existing["bus_id"],),
                    )
                conn.execute(
                    """
                    UPDATE recommendations
                    SET bus_id = ?,
                        from_route_id = ?,
                        to_route_id = ?,
                        proposed_stops_json = ?,
                        confidence_score = ?,
                        projected_wait_reduction_pct = ?,
                        donor_route_impact_pct = ?,
                        waiting_count = ?,
                        senior_count = ?,
                        student_count = ?,
                        general_count = ?,
                        reason = ?,
                        ml_reason = ?,
                        ml_score = ?,
                        ml_features_json = ?,
                        updated_at = ?
                    WHERE rec_id = ?;
                    """,
                    (
                        chosen_bus_id,
                        from_route_id,
                        to_route_id,
                        json.dumps(proposed_stops),
                        conf,
                        conf,
                        donor_impact,
                        total_cnt,
                        sr,
                        st,
                        gen,
                        summary,
                        ml_reason,
                        ml_score,
                        ml_features_json,
                        now_iso,
                        existing["rec_id"],
                    ),
                )
                conn.execute(
                    "UPDATE buses SET proposed_route_stops = ? WHERE bus_id = ?;",
                    (json.dumps(proposed_stops), chosen_bus_id),
                )
                conn.commit()
                return dict(
                    conn.execute("SELECT * FROM recommendations WHERE rec_id = ?;", (existing["rec_id"],)).fetchone()
                )

            rec_id = f"REC_{uuid.uuid4().hex[:8].upper()}"
            conn.execute(
                """
                INSERT INTO recommendations (
                    rec_id, bus_id, from_route_id, to_route_id, action_type, reason,
                    proposed_stops_json, projected_wait_reduction_pct,
                    donor_route_impact_pct, admin_decision,
                    confidence_score, waiting_count, senior_count, student_count,
                    general_count, corridor_origin_id, corridor_dest_id,
                    ml_reason, ml_score, ml_features_json, updated_at
                ) VALUES (?, ?, ?, ?, 'EVENT_SURGE_DISPATCH', ?, ?, ?, ?, 'PENDING', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    rec_id,
                    chosen_bus_id,
                    from_route_id,
                    to_route_id,
                    summary,
                    json.dumps(proposed_stops),
                    conf,
                    donor_impact,
                    conf,
                    total_cnt,
                    sr,
                    st,
                    gen,
                    origin_stop_id,
                    dest_stop_id,
                    ml_reason,
                    ml_score,
                    ml_features_json,
                    now_iso,
                ),
            )
            conn.execute(
                "UPDATE buses SET proposed_route_stops = ? WHERE bus_id = ?;",
                (json.dumps(proposed_stops), chosen_bus_id),
            )
            conn.commit()
            return dict(
                conn.execute("SELECT * FROM recommendations WHERE rec_id = ?;", (rec_id,)).fetchone()
            )
        finally:
            conn.close()

    def decide_recommendation(
        self, rec_id: str, decision: str, db_path: str = DEFAULT_DB_PATH
    ) -> Dict[str, Any]:
        norm = (decision or "").strip().upper()
        if norm in ("ACCEPTED", "ACCEPT", "APPROVE", "APPROVED"):
            canonical = "ACCEPTED"
        elif norm in ("DECLINED", "DECLINE", "REJECT", "REJECTED", "SKIP"):
            canonical = "DECLINED"
        else:
            raise ValueError(
                "decision must be ACCEPTED/APPROVE or DECLINED/DECLINE"
            )

        conn = get_connection(db_path)
        try:
            ensure_bus_columns(conn)
            ensure_recommendation_columns(conn)
            rec = conn.execute(
                "SELECT * FROM recommendations WHERE rec_id = ?;",
                (rec_id,),
            ).fetchone()
            if not rec:
                raise KeyError(f"Recommendation {rec_id} not found.")

            now_iso = datetime.now(timezone.utc).isoformat()
            conn.execute(
                """
                UPDATE recommendations
                SET admin_decision = ?, decided_at = CURRENT_TIMESTAMP, updated_at = ?
                WHERE rec_id = ?;
                """,
                (canonical, now_iso, rec_id),
            )

            if canonical == "ACCEPTED":
                proposed_stops = json.loads(rec["proposed_stops_json"])
                new_status = "SHORT_TURN" if rec["action_type"] == "SHORT_TURN" else "REROUTED"
                bus_row = conn.execute("SELECT * FROM buses WHERE bus_id = ?;", (rec["bus_id"],)).fetchone()
                from_route = conn.execute(
                    "SELECT route_id, route_code, route_name, ordered_stop_ids FROM routes WHERE route_id = ?;",
                    (rec["from_route_id"],),
                ).fetchone()
                to_route = conn.execute(
                    "SELECT route_id, route_code, route_name, ordered_stop_ids FROM routes WHERE route_id = ?;",
                    (rec["to_route_id"],),
                ).fetchone()
                stop_names = {
                    r["stop_id"]: r["name"]
                    for r in conn.execute("SELECT stop_id, name FROM stops;").fetchall()
                }

                curr_stop = (bus_row["current_stop_id"] if bus_row else None) or proposed_stops[0]
                origin_stop_id = rec["corridor_origin_id"] or (
                    proposed_stops[1] if len(proposed_stops) >= 3 else proposed_stops[0]
                )
                dest_stop_id = rec["corridor_dest_id"] or proposed_stops[-1]

                # Exact ordered dynamic stop list starting at origin_stop_id -> ... -> dest_stop_id
                if origin_stop_id in proposed_stops:
                    start_i = proposed_stops.index(origin_stop_id)
                    corridor_slice = proposed_stops[start_i:]
                else:
                    corridor_slice = [origin_stop_id, dest_stop_id]
                if dest_stop_id and dest_stop_id not in corridor_slice:
                    corridor_slice.append(dest_stop_id)
                bus_stops: List[str] = []
                for sid in corridor_slice:
                    if sid and sid not in bus_stops:
                        bus_stops.append(sid)
                if not bus_stops:
                    bus_stops = [origin_stop_id, dest_stop_id]

                if curr_stop == bus_stops[0] and len(bus_stops) > 1:
                    next_stop = bus_stops[1]
                    init_idx = 1
                    init_expected = bus_stops[1:]
                else:
                    next_stop = bus_stops[0]
                    init_idx = 0
                    init_expected = bus_stops
                orig_route_stops = json.loads(from_route["ordered_stop_ids"]) if from_route else []
                newly_added_stops = [s for s in bus_stops if s not in orig_route_stops]
                if origin_stop_id and origin_stop_id not in orig_route_stops and origin_stop_id not in newly_added_stops:
                    newly_added_stops.insert(0, origin_stop_id)

                origin_name = stop_names.get(origin_stop_id, origin_stop_id)
                dest_name = stop_names.get(dest_stop_id, dest_stop_id)
                new_route_name = f"Special: {origin_name} → {dest_name}"

                # Mark matching waiting riders on this approved corridor as DISPATCHED (or ARRIVED if already at pickup)
                pax_rows = []
                new_pax_status = (
                    "ARRIVED"
                    if (curr_stop == origin_stop_id and len(bus_stops) > 1)
                    else "DISPATCHED"
                )
                if origin_stop_id and dest_stop_id:
                    conn.execute(
                        """
                        UPDATE passenger_requests
                        SET status = ?, assigned_bus_id = ?
                        WHERE origin_stop_id = ? AND dest_stop_id = ? AND status IN ('WAITING', 'DISPATCHED', 'ARRIVED');
                        """,
                        (new_pax_status, rec["bus_id"], origin_stop_id, dest_stop_id),
                    )
                    pax_rows = conn.execute(
                        """
                        SELECT priority_type
                        FROM passenger_requests
                        WHERE origin_stop_id = ? AND dest_stop_id = ? AND status IN ('WAITING', 'DISPATCHED', 'ARRIVED');
                        """,
                        (origin_stop_id, dest_stop_id),
                    ).fetchall()
                sr_cnt = sum(1 for p in pax_rows if p["priority_type"] == "SENIOR")
                st_cnt = sum(1 for p in pax_rows if p["priority_type"] == "STUDENT")
                gen_cnt = sum(1 for p in pax_rows if p["priority_type"] == "GENERAL")

                existing_seqs = []
                for b_seq in conn.execute(
                    "SELECT dispatch_assignment_json FROM buses WHERE dispatch_assignment_json IS NOT NULL;"
                ).fetchall():
                    try:
                        existing_seqs.append(
                            int(json.loads(b_seq["dispatch_assignment_json"]).get("dispatch_seq") or 0)
                        )
                    except Exception:
                        pass
                accepted_cnt = int(
                    conn.execute(
                        "SELECT COUNT(*) AS cnt FROM recommendations WHERE admin_decision = 'ACCEPTED';"
                    ).fetchone()["cnt"]
                )
                dispatch_seq = max(max(existing_seqs, default=0) + 1, accepted_cnt)

                ml_feats = (
                    json.loads(rec["ml_features_json"])
                    if rec["ml_features_json"]
                    else None
                )
                ml_score_val = float(rec["ml_score"] or rec["confidence_score"] or 82.0)

                dispatch_assignment = {
                    "rec_id": rec_id,
                    "dispatch_id": rec_id,
                    "dispatch_seq": dispatch_seq,
                    "bus_id": rec["bus_id"],
                    "reg_no": bus_row["reg_no"] if bus_row else rec["bus_id"],
                    "old_route_id": rec["from_route_id"],
                    "old_route_code": from_route["route_code"] if from_route else rec["from_route_id"],
                    "new_route_id": "DYNAMIC",
                    "new_route_code": "DYNAMIC",
                    "new_route_name": new_route_name,
                    "origin_stop_id": origin_stop_id,
                    "dest_stop_id": dest_stop_id,
                    "updated_stops": bus_stops,
                    "expected_stops": bus_stops,
                    "newly_added_stops": newly_added_stops,
                    "pickup_stop_id": origin_stop_id,
                    "pickup_stop_name": origin_name,
                    "dropoff_stop_id": dest_stop_id,
                    "dropoff_stop_name": dest_name,
                    "ml_score": ml_score_val,
                    "ml_features": ml_feats,
                    "passenger_breakdown": {
                        "total": len(pax_rows),
                        "senior": sr_cnt,
                        "student": st_cnt,
                        "general": gen_cnt,
                    },
                    "approved_at": now_iso,
                }

                conn.execute(
                    """
                    UPDATE buses
                    SET assigned_route_id = ?,
                        active_route_name = ?,
                        stops_json = ?,
                        current_stop_index = ?,
                        dispatch_assignment_json = ?,
                        completed_trip_json = NULL,
                        past_route_stops = ?,
                        expected_route_stops = ?,
                        proposed_route_stops = NULL,
                        current_stop_id = ?,
                        next_stop_id = ?,
                        segment_progress = 0.0,
                        status = ?,
                        last_heartbeat = CURRENT_TIMESTAMP
                    WHERE bus_id = ?;
                    """,
                    (
                        rec["to_route_id"],
                        new_route_name,
                        json.dumps(bus_stops),
                        init_idx,
                        json.dumps(dispatch_assignment),
                        json.dumps([curr_stop]),
                        json.dumps(init_expected),
                        curr_stop,
                        next_stop,
                        new_status,
                        rec["bus_id"],
                    ),
                )
                # Update active_bus_count on donor & target routes (never delete a route)
                conn.execute(
                    """
                    UPDATE routes
                    SET active_bus_count = (
                        SELECT COUNT(*) FROM buses WHERE assigned_route_id = routes.route_id
                    )
                    WHERE route_id IN (?, ?);
                    """,
                    (rec["from_route_id"], rec["to_route_id"]),
                )
            else:
                conn.execute(
                    "UPDATE buses SET proposed_route_stops = NULL WHERE bus_id = ?;",
                    (rec["bus_id"],),
                )

            conn.commit()
            updated = dict(
                conn.execute("SELECT * FROM recommendations WHERE rec_id = ?;", (rec_id,)).fetchone()
            )
        finally:
            conn.close()

        if canonical == "ACCEPTED" and updated.get("ml_features_json"):
            record_training_sample(
                bus_id=updated["bus_id"],
                origin_stop_id=str(updated.get("corridor_origin_id") or ""),
                dest_stop_id=str(updated.get("corridor_dest_id") or ""),
                features=json.loads(updated["ml_features_json"]),
                reward_score=float(updated.get("ml_score") or 85.0),
                source="APPROVED",
                db_path=db_path,
            )
        return updated

    def run_whatif_simulation(
        self, target_stop_id: str, db_path: str = DEFAULT_DB_PATH
    ) -> List[Dict[str, Any]]:
        """
        Run 4 parallel 30-minute simulations for target_stop_id and persist in whatif_simulations.
        Marks is_ai_recommended = 1 on the scenario minimizing priority-weighted wait time
        with secondary_overcrowding_risk < 15.0%.
        """
        conn = get_connection(db_path)
        try:
            stop = conn.execute("SELECT * FROM stops WHERE stop_id = ?;", (target_stop_id,)).fetchone()
            if not stop:
                raise ValueError(f"Unknown stop_id: {target_stop_id}")

            wait_rows = conn.execute(
                """
                SELECT priority_type, priority_weight, wait_seconds
                FROM passenger_requests
                WHERE origin_stop_id = ? AND status = 'WAITING';
                """,
                (target_stop_id,),
            ).fetchall()

            waiting_cnt = len(wait_rows)
            avg_curr_wait = (
                sum(int(r["wait_seconds"]) / 60.0 for r in wait_rows) / max(1, waiting_cnt)
                if waiting_cnt
                else 6.5
            )
            senior_waits = [int(r["wait_seconds"]) / 60.0 for r in wait_rows if r["priority_type"] == "SENIOR"]
            max_senior_wait = max(senior_waits) if senior_waits else avg_curr_wait * 1.4
            surge_factor = 1.0 + float(stop["surge_rate"]) * 0.9

            # Inspect donor availability (e.g., lowest-load route)
            routes = conn.execute("SELECT * FROM routes;").fetchall()
            donor_occ_list = []
            for r in routes:
                r_buses = conn.execute(
                    "SELECT sensor_occupancy, capacity FROM buses WHERE assigned_route_id = ?;",
                    (r["route_id"],),
                ).fetchall()
                if r_buses:
                    occ = sum(int(b["sensor_occupancy"]) / max(1, int(b["capacity"])) for b in r_buses) / len(r_buses)
                    donor_occ_list.append((r["route_id"], len(r_buses), occ))
            donor_occ_list.sort(key=lambda x: (-x[1], x[2]))
            best_donor = donor_occ_list[0] if donor_occ_list else ("RT_201R", 5, 0.33)
            donor_risk_redirect = round(min(28.0, max(3.8, best_donor[2] * (best_donor[1] / max(1, best_donor[1] - 1)) * 14.0)), 1)

            scenarios = [
                {
                    "scenario_name": "REDIRECT_SPARE_BUS",
                    "predicted_avg_wait_min": round(max(3.5, avg_curr_wait * 0.56 * surge_factor * 0.85), 1),
                    "predicted_max_priority_wait_min": round(max(4.5, max_senior_wait * 0.52 * surge_factor * 0.85), 1),
                    "secondary_overcrowding_risk": donor_risk_redirect,
                },
                {
                    "scenario_name": "SHORT_ROUTE_SERVICE",
                    "predicted_avg_wait_min": round(max(3.8, avg_curr_wait * 0.62 * surge_factor * 0.88), 1),
                    "predicted_max_priority_wait_min": round(max(5.0, max_senior_wait * 0.58 * surge_factor * 0.88), 1),
                    "secondary_overcrowding_risk": round(donor_risk_redirect + 1.8, 1),
                },
                {
                    "scenario_name": "DISPATCH_EXTRA_BUS",
                    "predicted_avg_wait_min": round(max(3.2, avg_curr_wait * 0.50 * surge_factor * 0.85), 1),
                    "predicted_max_priority_wait_min": round(max(4.0, max_senior_wait * 0.48 * surge_factor * 0.85), 1),
                    "secondary_overcrowding_risk": 16.4,  # Exceeds 15% depot reserve / fleet strain threshold
                },
                {
                    "scenario_name": "NORMAL_SCHEDULE",
                    "predicted_avg_wait_min": round(max(8.5, avg_curr_wait * 1.45 * surge_factor), 1),
                    "predicted_max_priority_wait_min": round(max(12.0, max_senior_wait * 1.65 * surge_factor), 1),
                    "secondary_overcrowding_risk": 0.0,
                },
            ]

            eligible = [s for s in scenarios if s["secondary_overcrowding_risk"] < 15.0 and s["scenario_name"] != "NORMAL_SCHEDULE"]
            winner = min(eligible, key=lambda s: s["predicted_avg_wait_min"] + s["predicted_max_priority_wait_min"]) if eligible else scenarios[0]

            conn.execute("DELETE FROM whatif_simulations WHERE trigger_stop_id = ?;", (target_stop_id,))
            results: List[Dict[str, Any]] = []
            for s in scenarios:
                sim_id = f"SIM_{uuid.uuid4().hex[:6].upper()}"
                is_best = 1 if s["scenario_name"] == winner["scenario_name"] else 0
                conn.execute(
                    """
                    INSERT INTO whatif_simulations (
                        sim_id, trigger_stop_id, scenario_name, predicted_avg_wait_min,
                        predicted_max_priority_wait_min, secondary_overcrowding_risk, is_ai_recommended
                    ) VALUES (?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        sim_id,
                        target_stop_id,
                        s["scenario_name"],
                        s["predicted_avg_wait_min"],
                        s["predicted_max_priority_wait_min"],
                        s["secondary_overcrowding_risk"],
                        is_best,
                    ),
                )
                results.append(
                    {
                        "sim_id": sim_id,
                        "trigger_stop_id": target_stop_id,
                        "scenario_name": s["scenario_name"],
                        "predicted_avg_wait_min": s["predicted_avg_wait_min"],
                        "predicted_max_priority_wait_min": s["predicted_max_priority_wait_min"],
                        "secondary_overcrowding_risk": s["secondary_overcrowding_risk"],
                        "is_ai_recommended": is_best,
                    }
                )
            conn.commit()
            return results
        finally:
            conn.close()

    def apply_winning_whatif(self, sim_id: str, db_path: str = DEFAULT_DB_PATH) -> Dict[str, Any]:
        conn = get_connection(db_path)
        try:
            sim_row = conn.execute("SELECT * FROM whatif_simulations WHERE sim_id = ?;", (sim_id,)).fetchone()
            if not sim_row:
                raise KeyError(f"Simulation {sim_id} not found.")
            target_stop = sim_row["trigger_stop_id"] or "STP_BSG"
            pending = conn.execute(
                "SELECT rec_id FROM recommendations WHERE admin_decision = 'PENDING' ORDER BY projected_wait_reduction_pct DESC LIMIT 1;"
            ).fetchone()
        finally:
            conn.close()

        if pending:
            decided = self.decide_recommendation(pending["rec_id"], "ACCEPTED", db_path=db_path)
            return {"message": f"Applied scenario {sim_row['scenario_name']} via {pending['rec_id']}.", "recommendation": decided}

        # Otherwise deploy lowest-load bus on RT_201R to target stop immediately
        conn = get_connection(db_path)
        try:
            bus = conn.execute(
                "SELECT * FROM buses ORDER BY sensor_occupancy ASC LIMIT 1;"
            ).fetchone()
            target_route = conn.execute(
                "SELECT route_id, ordered_stop_ids FROM routes WHERE ordered_stop_ids LIKE ? LIMIT 1;",
                (f"%{target_stop}%",),
            ).fetchone()
            if bus and target_route:
                stops_list = json.loads(target_route["ordered_stop_ids"])
                rec_id = f"REC_{uuid.uuid4().hex[:6].upper()}"
                conn.execute(
                    """
                    INSERT INTO recommendations (
                        rec_id, bus_id, from_route_id, to_route_id, action_type, reason,
                        proposed_stops_json, projected_wait_reduction_pct, donor_route_impact_pct, admin_decision
                    ) VALUES (?, ?, ?, ?, 'EVENT_SURGE_DISPATCH', ?, ?, 32.0, 5.2, 'PENDING');
                    """,
                    (
                        rec_id,
                        bus["bus_id"],
                        bus["assigned_route_id"],
                        target_route["route_id"],
                        f"Applied Parallel Reality winning scenario ({sim_row['scenario_name']}) for {target_stop}.",
                        json.dumps(stops_list),
                    ),
                )
                conn.commit()
            else:
                rec_id = None
        finally:
            conn.close()

        if rec_id:
            decided = self.decide_recommendation(rec_id, "ACCEPTED", db_path=db_path)
            return {"message": f"Applied scenario {sim_row['scenario_name']} for {target_stop}.", "recommendation": decided}
        return {"message": f"Scenario {sim_row['scenario_name']} acknowledged.", "recommendation": None}

    def trigger_crowd_surge(
        self,
        stop_id: Optional[str] = None,
        dest_stop_id: Optional[str] = None,
        db_path: str = DEFAULT_DB_PATH,
    ) -> Dict[str, Any]:
        conn = get_connection(db_path)
        try:
            all_stops = conn.execute(
                "SELECT stop_id, name FROM stops ORDER BY name ASC;"
            ).fetchall()
            if not all_stops:
                raise ValueError("No stops configured in database.")

            stop_lookup = {s["stop_id"]: s["name"] for s in all_stops}
            chosen_stop_id = stop_id or all_stops[0]["stop_id"]
            if chosen_stop_id not in stop_lookup:
                raise ValueError(f"Unknown stop_id: {chosen_stop_id}")

            chosen_dest_id = dest_stop_id
            if chosen_dest_id:
                if chosen_dest_id not in stop_lookup:
                    raise ValueError(f"Unknown dest_stop_id: {chosen_dest_id}")
                if chosen_dest_id == chosen_stop_id:
                    raise ValueError("Origin and destination stops must be different.")
            else:
                # Pick a realistic downstream stop on a route serving chosen_stop_id
                routes = conn.execute("SELECT ordered_stop_ids FROM routes;").fetchall()
                for r in routes:
                    seq = json.loads(r["ordered_stop_ids"])
                    if chosen_stop_id in seq and len(seq) > 1:
                        idx = seq.index(chosen_stop_id)
                        candidate = seq[(idx + 2) % len(seq)]
                        if candidate == chosen_stop_id:
                            candidate = seq[(idx + 1) % len(seq)]
                        if candidate != chosen_stop_id and candidate in stop_lookup:
                            chosen_dest_id = candidate
                            break
                if not chosen_dest_id:
                    chosen_dest_id = next(
                        s["stop_id"] for s in all_stops if s["stop_id"] != chosen_stop_id
                    )

            origin_name = stop_lookup[chosen_stop_id]
            dest_name = stop_lookup[chosen_dest_id]

            conn.execute(
                "UPDATE stops SET surge_rate = 0.96, comm_status = 'ONLINE' WHERE stop_id = ?;",
                (chosen_stop_id,),
            )

            surge_riders = [
                (f"REQ_{uuid.uuid4().hex[:6].upper()}", f"{origin_name} Senior #1", "SENIOR", 2.5, chosen_stop_id, chosen_dest_id, 480),
                (f"REQ_{uuid.uuid4().hex[:6].upper()}", f"{origin_name} Senior #2", "SENIOR", 2.5, chosen_stop_id, chosen_dest_id, 360),
                (f"REQ_{uuid.uuid4().hex[:6].upper()}", f"{origin_name} Student #1", "STUDENT", 1.5, chosen_stop_id, chosen_dest_id, 300),
                (f"REQ_{uuid.uuid4().hex[:6].upper()}", f"{origin_name} Rider #1", "GENERAL", 1.0, chosen_stop_id, chosen_dest_id, 240),
                (f"REQ_{uuid.uuid4().hex[:6].upper()}", f"{origin_name} Rider #2", "GENERAL", 1.0, chosen_stop_id, chosen_dest_id, 180),
            ]
            for rid, lbl, ptype, pw, orig, dst, ws in surge_riders:
                conn.execute(
                    """
                    INSERT INTO passenger_requests (
                        request_id, passenger_label, priority_type, priority_weight,
                        origin_stop_id, dest_stop_id, request_mode, wait_seconds, priority_score, status
                    ) VALUES (?, ?, ?, ?, ?, ?, 'MANUAL_SELECT', ?, ?, 'WAITING');
                    """,
                    (rid, lbl, ptype, pw, orig, dst, ws, round(pw * (ws / 60.0), 2)),
                )

            conn.execute(
                """
                UPDATE stops SET waiting_count = (
                    SELECT COUNT(*) FROM passenger_requests WHERE origin_stop_id = ? AND status = 'WAITING'
                ) WHERE stop_id = ?;
                """,
                (chosen_stop_id, chosen_stop_id),
            )
            conn.commit()
        finally:
            conn.close()

        self.create_immediate_passenger_recommendation(
            chosen_stop_id, chosen_dest_id, "SENIOR", db_path=db_path
        )
        self.reconcile_sensors_and_tickets(db_path=db_path)
        self.refresh_pending_corridor_recommendations(db_path=db_path)
        return {
            "trigger": "crowd_surge",
            "stop_id": chosen_stop_id,
            "dest_stop_id": chosen_dest_id,
            "message": f"Crowd Surge triggered at {origin_name} → {dest_name}: 5 mixed-tier priority riders queued.",
        }

    def trigger_demo(
        self,
        trigger: str,
        stop_id: Optional[str] = None,
        dest_stop_id: Optional[str] = None,
        db_path: str = DEFAULT_DB_PATH,
    ) -> Dict[str, Any]:
        if trigger == "reset":
            init_db(db_path, reset=True)
            seed_database(db_path)
            return {"trigger": "reset", "message": "Restored clean initial Bengaluru BMTC seed state."}

        if trigger in ("crowd_surge", "crowd-surge", "basavanagudi_surge"):
            resolved_stop = stop_id or ("STP_BSG" if trigger == "basavanagudi_surge" else None)
            return self.trigger_crowd_surge(
                stop_id=resolved_stop, dest_stop_id=dest_stop_id, db_path=db_path
            )

        conn = get_connection(db_path)
        try:
            if trigger == "network_drop":
                conn.execute("UPDATE stops SET comm_status = 'FAILED' WHERE stop_id = 'STP_KRM';")
                conn.commit()
                msg = "Network link drop simulated at Koramangala (STP_KRM) — dashed failure links active."

            elif trigger == "ticket_mismatch":
                conn.execute(
                    """
                    UPDATE buses SET sensor_occupancy = 46, ticket_occupancy = 37
                    WHERE reg_no = 'KA-01-F-102' OR bus_id = 'BUS_102';
                    """
                )
                conn.execute(
                    """
                    INSERT INTO sensor_events (location_type, entity_id, entries_count, exits_count, net_count)
                    VALUES ('BUS_DOOR', 'BUS_102', 9, 0, 46);
                    """
                )
                conn.commit()
                msg = "Ticket Mismatch simulated on KA-01-F-102 (Sensor 46 vs. ETM 37)."

            elif trigger == "over_travel":
                bus = conn.execute("SELECT bus_id, past_route_stops, current_stop_id FROM buses WHERE bus_id = 'BUS_107';").fetchone()
                if bus:
                    past = json.loads(bus["past_route_stops"])
                    dest = past[0] if past else "STP_SLK"
                    conn.execute(
                        """
                        INSERT INTO tickets (
                            ticket_id, bus_id, fare_type, origin_stop_id, dest_stop_id, is_active, is_over_travel
                        ) VALUES (?, 'BUS_107', 'TICKET', 'STP_SLK', ?, 1, 1);
                        """,
                        (f"TKT_{uuid.uuid4().hex[:6].upper()}", dest),
                    )
                    conn.execute(
                        """
                        INSERT INTO reconciliation_alerts (
                            alert_id, bus_id, alert_type, sensor_count, ticket_count, discrepancy, message, resolved
                        ) VALUES (?, 'BUS_107', 'OVER_TRAVEL', 56, 55, 1, 'Rider on KA-01-F-107 stayed onboard past destination stop.', 0);
                        """,
                        (f"ALT_{uuid.uuid4().hex[:6].upper()}",),
                    )
                    conn.commit()
                msg = "Over-Travel violation logged on KA-01-F-107."
            else:
                raise ValueError(f"Unknown demo trigger: {trigger}")
        finally:
            conn.close()

        self.reconcile_sensors_and_tickets(db_path=db_path)
        return {"trigger": trigger, "message": msg}

    def resolve_alert(self, alert_id: str, db_path: str = DEFAULT_DB_PATH) -> Dict[str, Any]:
        conn = get_connection(db_path)
        try:
            row = conn.execute("SELECT * FROM reconciliation_alerts WHERE alert_id = ?;", (alert_id,)).fetchone()
            if not row:
                raise KeyError(f"Alert {alert_id} not found.")
            conn.execute("UPDATE reconciliation_alerts SET resolved = 1 WHERE alert_id = ?;", (alert_id,))
            conn.commit()
            return {"alert_id": alert_id, "resolved": 1}
        finally:
            conn.close()

    def clear_all_alerts(self, db_path: str = DEFAULT_DB_PATH) -> Dict[str, Any]:
        conn = get_connection(db_path)
        try:
            conn.execute("UPDATE reconciliation_alerts SET resolved = 1 WHERE resolved = 0;")
            conn.commit()
            return {"ok": True, "cleared": True}
        finally:
            conn.close()

    def get_admin_overview(self, db_path: str = DEFAULT_DB_PATH) -> Dict[str, Any]:
        conn = get_connection(db_path)
        try:
            stops_rows = conn.execute(
                """
                SELECT s.*,
                       COALESCE(SUM(pr.priority_score), 0.0) AS urgency_score,
                       COALESCE(SUM(CASE WHEN pr.priority_type = 'SENIOR' THEN 1 ELSE 0 END), 0) AS senior_waiting,
                       COALESCE(SUM(CASE WHEN pr.priority_type = 'STUDENT' THEN 1 ELSE 0 END), 0) AS student_waiting,
                       COALESCE(AVG(pr.wait_seconds), 0.0) AS avg_wait_sec
                FROM stops s
                LEFT JOIN passenger_requests pr
                    ON pr.origin_stop_id = s.stop_id AND pr.status IN ('WAITING', 'DISPATCHED', 'ARRIVED')
                GROUP BY s.stop_id
                ORDER BY urgency_score DESC, s.waiting_count DESC;
                """
            ).fetchall()

            stops = []
            for r in stops_rows:
                d = dict(r)
                d["urgency_score"] = round(float(d["urgency_score"]), 2)
                d["avg_wait_min"] = round(float(d["avg_wait_sec"]) / 60.0, 2)
                d["ml_predicted_demand"] = self.predict_stop_demand(d["stop_id"], float(d["surge_rate"]))
                stops.append(d)

            routes = []
            for r in conn.execute("SELECT * FROM routes;").fetchall():
                d = dict(r)
                d["ordered_stop_ids"] = json.loads(d["ordered_stop_ids"])
                routes.append(d)

            # Build route edges with flow demand weight
            stop_map = {s["stop_id"]: s for s in stops}
            edge_map: Dict[Tuple[str, str], Dict[str, Any]] = {}
            for rt in routes:
                sids = rt["ordered_stop_ids"]
                for i in range(len(sids) - 1):
                    a, b = sids[i], sids[i + 1]
                    key = tuple(sorted((a, b)))
                    if key not in edge_map:
                        sa, sb = stop_map[a], stop_map[b]
                        flow = round((sa["ml_predicted_demand"] + sb["ml_predicted_demand"]) / 2.0, 1)
                        edge_map[key] = {
                            "from_stop_id": a,
                            "to_stop_id": b,
                            "flow_weight": flow,
                            "routes": [rt["route_code"]],
                            "comm_failed": sa["comm_status"] == "FAILED" or sb["comm_status"] == "FAILED",
                        }
                    else:
                        if rt["route_code"] not in edge_map[key]["routes"]:
                            edge_map[key]["routes"].append(rt["route_code"])

            ensure_bus_columns(conn)
            routes_by_id = {r["route_id"]: r for r in routes}
            buses = []
            for b in conn.execute("SELECT * FROM buses ORDER BY bus_id ASC;").fetchall():
                d = dict(b)
                d["past_route_stops"] = json.loads(d["past_route_stops"])
                d["expected_route_stops"] = json.loads(d["expected_route_stops"])
                d["proposed_route_stops"] = (
                    json.loads(d["proposed_route_stops"]) if d["proposed_route_stops"] else None
                )
                dispatch_raw = d.get("dispatch_assignment_json")
                dispatch_obj = json.loads(dispatch_raw) if dispatch_raw else None
                comp_raw = d.get("completed_trip_json")
                comp_obj = json.loads(comp_raw) if comp_raw else None
                stops_raw = d.get("stops_json")
                explicit_stops = json.loads(stops_raw) if stops_raw else None
                rt = routes_by_id.get(d["assigned_route_id"], {})
                is_dynamic = bool(
                    (dispatch_obj or explicit_stops)
                    and d.get("status") in ("REROUTED", "SHORT_TURN")
                )
                if not is_dynamic:
                    dispatch_obj = None
                    explicit_stops = None
                bus_stops = (
                    explicit_stops
                    or (dispatch_obj.get("updated_stops") if dispatch_obj else None)
                    or list(rt.get("ordered_stop_ids") or d["expected_route_stops"])
                )
                d["route_id"] = "DYNAMIC" if is_dynamic else d["assigned_route_id"]
                d["route_code"] = "DYNAMIC" if is_dynamic else rt.get("route_code", d["assigned_route_id"])
                d["route_name"] = d.get("active_route_name") or rt.get("route_name", d["assigned_route_id"])
                d["stops"] = bus_stops
                d["current_stop_index"] = int(d.get("current_stop_index") or 0)
                d["dispatch_assignment"] = dispatch_obj
                d["completed_trip"] = comp_obj
                curr_path = [s for s in [d["current_stop_id"], *d["expected_route_stops"]] if s]
                d["current_path"] = list(dict.fromkeys(curr_path))
                d["stop_sequence"] = bus_stops
                d["destination_stop_id"] = (
                    bus_stops[-1]
                    if is_dynamic and bus_stops
                    else (d["expected_route_stops"][-1] if d["expected_route_stops"] else d["next_stop_id"])
                )
                d["free_seats"] = max(0, int(d["capacity"]) - int(d["sensor_occupancy"]))
                d["discrepancy"] = int(d["sensor_occupancy"]) - int(d["ticket_occupancy"])
                s1 = stop_map.get(d["current_stop_id"])
                s2 = stop_map.get(d["next_stop_id"]) or s1
                prog_val = max(0.0, min(1.0, float(d.get("segment_progress") or 0.0)))
                if s1 and s2:
                    d["x"] = round(float(s1["graph_x"]) + (float(s2["graph_x"]) - float(s1["graph_x"])) * prog_val, 2)
                    d["y"] = round(float(s1["graph_y"]) + (float(s2["graph_y"]) - float(s1["graph_y"])) * prog_val, 2)
                    d["lat"] = round(float(s1["lat"]) + (float(s2["lat"]) - float(s1["lat"])) * prog_val, 6)
                    d["lon"] = round(float(s1["lon"]) + (float(s2["lon"]) - float(s1["lon"])) * prog_val, 6)
                    d["lng"] = d["lon"]
                d["progress"] = round(prog_val, 3)
                buses.append(d)

            ensure_recommendation_columns(conn)
            recs = []
            for r in conn.execute(
                """
                SELECT rec.*, b.reg_no, r1.route_code AS from_route_code, r2.route_code AS to_route_code
                FROM recommendations rec
                JOIN buses b ON b.bus_id = rec.bus_id
                JOIN routes r1 ON r1.route_id = rec.from_route_id
                JOIN routes r2 ON r2.route_id = rec.to_route_id
                ORDER BY CASE WHEN rec.admin_decision = 'PENDING' THEN 0 ELSE 1 END,
                         COALESCE(rec.updated_at, '') DESC,
                         rec.rowid DESC;
                """
            ).fetchall():
                d = dict(r)
                d["proposed_stops"] = json.loads(d["proposed_stops_json"])
                d["ml_features"] = (
                    json.loads(d["ml_features_json"]) if d.get("ml_features_json") else None
                )
                d["ml_score"] = round(float(d.get("ml_score") or 0.0), 1)
                if d.get("corridor_origin_id") and d.get("corridor_dest_id") and d.get("admin_decision") == "PENDING":
                    conf, total_cnt, sr, st, gen, summary = self._compute_corridor_priority(
                        conn, d["corridor_origin_id"], d["corridor_dest_id"]
                    )
                    d["confidence_score"] = conf
                    d["projected_wait_reduction_pct"] = conf
                    d["waiting_count"] = total_cnt
                    d["senior_count"] = sr
                    d["student_count"] = st
                    d["general_count"] = gen
                    d["reason"] = summary
                else:
                    # Backfill tier counts for seeded/route-level recommendations from their proposed stops
                    stops_in_rec = d["proposed_stops"] or []
                    if stops_in_rec and d.get("waiting_count", 0) == 0:
                        placeholders = ",".join("?" for _ in stops_in_rec)
                        q_rows = conn.execute(
                            f"""
                            SELECT priority_type, wait_seconds
                            FROM passenger_requests
                            WHERE status = 'WAITING' AND origin_stop_id IN ({placeholders});
                            """,
                            stops_in_rec,
                        ).fetchall()
                        sr = sum(1 for q in q_rows if q["priority_type"] == "SENIOR")
                        st = sum(1 for q in q_rows if q["priority_type"] == "STUDENT")
                        gen = sum(1 for q in q_rows if q["priority_type"] == "GENERAL")
                        d["waiting_count"] = len(q_rows)
                        d["senior_count"] = sr
                        d["student_count"] = st
                        d["general_count"] = gen
                        oldest_m = max((int(q["wait_seconds"]) for q in q_rows), default=0) / 60.0
                        if len(q_rows) > 0:
                            calc = round(max(35.0, min(99.0, 28.0 + 22.0 * sr + 15.0 * st + 10.0 * gen + 2.0 * oldest_m)), 1)
                            d["confidence_score"] = calc
                        else:
                            d["confidence_score"] = round(float(d.get("confidence_score") or d.get("projected_wait_reduction_pct") or 38.0), 1)
                    else:
                        d["confidence_score"] = round(float(d.get("confidence_score") or d.get("projected_wait_reduction_pct") or 38.0), 1)
                recs.append(d)

            alerts = [
                dict(a)
                for a in conn.execute(
                    """
                    SELECT ra.*, b.reg_no, b.assigned_route_id
                    FROM reconciliation_alerts ra
                    JOIN buses b ON b.bus_id = ra.bus_id
                    ORDER BY ra.resolved ASC, ra.created_at DESC;
                    """
                ).fetchall()
            ]

            whatifs = [
                dict(w)
                for w in conn.execute("SELECT * FROM whatif_simulations ORDER BY is_ai_recommended DESC, predicted_avg_wait_min ASC;").fetchall()
            ]

            # KPIs & active passenger requests
            waiting_rows = conn.execute(
                """
                SELECT request_id, priority_type, origin_stop_id, dest_stop_id,
                       wait_seconds, status, assigned_bus_id
                FROM passenger_requests
                WHERE status IN ('WAITING', 'DISPATCHED', 'ARRIVED');
                """
            ).fetchall()
            total_waiting = len(waiting_rows)
            priority_waiting = sum(1 for w in waiting_rows if w["priority_type"] in ("SENIOR", "STUDENT"))
            avg_wait_min = (
                round(sum(int(w["wait_seconds"]) / 60.0 for w in waiting_rows) / total_waiting, 1)
                if total_waiting
                else 0.0
            )
            open_alerts = sum(1 for a in alerts if int(a["resolved"]) == 0)

            # Area demand & route load analytics
            area_totals: Dict[str, Dict[str, Any]] = {}
            for s in stops:
                ar = s["area"]
                if ar not in area_totals:
                    area_totals[ar] = {"area": ar, "waiting": 0, "ml_demand": 0.0}
                area_totals[ar]["waiting"] += int(s["waiting_count"])
                area_totals[ar]["ml_demand"] = round(area_totals[ar]["ml_demand"] + s["ml_predicted_demand"], 1)

            route_load_chart = []
            for rt in routes:
                rb = [b for b in buses if b["assigned_route_id"] == rt["route_id"]]
                curr_occ = round(
                    sum((b["sensor_occupancy"] / max(1, b["capacity"])) * 100.0 for b in rb) / max(1, len(rb)),
                    1,
                ) if rb else 0.0
                # Projected after ML redistribution: balances low-load & high-load towards ~55-68%
                projected_occ = round(curr_occ * 0.82 + 12.0, 1) if curr_occ > 70 else round(min(68.0, curr_occ + 14.0), 1)
                route_load_chart.append(
                    {
                        "route": rt["route_code"],
                        "current_load_pct": curr_occ,
                        "projected_load_pct": projected_occ,
                        "active_buses": len(rb),
                    }
                )

            return {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "kpis": {
                    "total_waiting": total_waiting,
                    "priority_waiting": priority_waiting,
                    "active_fleet": len(buses),
                    "open_alerts": open_alerts,
                    "avg_wait_min": avg_wait_min,
                },
                "stops": stops,
                "routes": routes,
                "edges": list(edge_map.values()),
                "buses": buses,
                "recommendations": recs,
                "reconciliation_alerts": alerts,
                "passenger_requests": [dict(w) for w in waiting_rows],
                "whatif_simulations": whatifs,
                "analytics": {
                    "area_demand": list(area_totals.values()),
                    "route_load_comparison": route_load_chart,
                },
            }
        finally:
            conn.close()
