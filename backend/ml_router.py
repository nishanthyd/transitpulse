from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

from database import DEFAULT_DB_PATH, ensure_dispatch_training_table, get_connection

try:
    from sklearn.ensemble import RandomForestRegressor

    _HAS_SKLEARN = True
except ImportError:  # pragma: no cover - pure NumPy ridge fallback for minimal envs
    RandomForestRegressor = None
    _HAS_SKLEARN = False


FEATURE_NAMES = [
    "distance_to_origin",
    "route_overlap",
    "detour_hops",
    "seat_headroom",
    "urgency_score",
    "is_idle_or_low_load",
]


class _RidgeFallback:
    """Pure-NumPy ridge regression fallback if scikit-learn is unavailable."""

    def __init__(self, alpha: float = 1.0) -> None:
        self.alpha = alpha
        self.weights: Optional[np.ndarray] = None
        self.bias: float = 50.0

    def fit(self, X: np.ndarray, y: np.ndarray) -> None:
        n_samples, n_features = X.shape
        if n_samples == 0:
            self.weights = np.zeros(n_features, dtype=float)
            self.bias = 50.0
            return
        X_aug = np.column_stack([X, np.ones(n_samples)])
        reg = np.eye(n_features + 1) * self.alpha
        reg[-1, -1] = 0.0
        sol = np.linalg.solve(X_aug.T @ X_aug + reg, X_aug.T @ y)
        self.weights = sol[:-1]
        self.bias = float(sol[-1])

    def predict(self, X: np.ndarray) -> np.ndarray:
        if self.weights is None:
            return np.full(X.shape[0], self.bias, dtype=float)
        return X @ self.weights + self.bias


class MLBusRouter:
    """
    Scikit-learn (RandomForestRegressor with NumPy ridge fallback) dispatch selector
    trained on historical & live BMTC fleet telemetry in `dispatch_training_logs`.
    """

    def __init__(self) -> None:
        self._model: Any = None
        self._trained_samples: int = 0

    def retrain_model(self, db_path: str = DEFAULT_DB_PATH) -> int:
        conn = get_connection(db_path)
        try:
            ensure_dispatch_training_table(conn)
            conn.commit()
            rows = conn.execute(
                """
                SELECT distance_to_origin, route_overlap, detour_hops,
                       seat_headroom, urgency_score, is_idle_or_low_load,
                       reward_score
                FROM dispatch_training_logs;
                """
            ).fetchall()
        finally:
            conn.close()

        if not rows:
            return 0

        X = np.array(
            [
                [
                    float(r["distance_to_origin"]),
                    float(r["route_overlap"]),
                    float(r["detour_hops"]),
                    float(r["seat_headroom"]),
                    float(r["urgency_score"]),
                    float(r["is_idle_or_low_load"]),
                ]
                for r in rows
            ],
            dtype=float,
        )
        y = np.array([float(r["reward_score"]) for r in rows], dtype=float)

        if _HAS_SKLEARN and RandomForestRegressor is not None:
            model = RandomForestRegressor(
                n_estimators=64,
                max_depth=8,
                min_samples_leaf=1,
                random_state=42,
                n_jobs=1,
            )
            model.fit(X, y)
        else:
            model = _RidgeFallback(alpha=1.0)
            model.fit(X, y)

        self._model = model
        self._trained_samples = len(rows)
        return self._trained_samples

    def _ensure_trained(self, db_path: str = DEFAULT_DB_PATH) -> None:
        if self._model is None:
            self.retrain_model(db_path=db_path)

    def record_training_sample(
        self,
        bus_id: str,
        origin_stop_id: str,
        dest_stop_id: str,
        features: Dict[str, float],
        reward_score: float,
        source: str = "DISPATCH",
        db_path: str = DEFAULT_DB_PATH,
    ) -> None:
        conn = get_connection(db_path)
        try:
            ensure_dispatch_training_table(conn)
            conn.execute(
                """
                INSERT INTO dispatch_training_logs (
                    bus_id, origin_stop_id, dest_stop_id,
                    distance_to_origin, route_overlap, detour_hops,
                    seat_headroom, urgency_score, is_idle_or_low_load,
                    reward_score, source
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    bus_id,
                    origin_stop_id,
                    dest_stop_id,
                    round(float(features.get("distance_to_origin", 2.0)), 3),
                    round(float(features.get("route_overlap", 0.0)), 3),
                    round(float(features.get("detour_hops", 2.5)), 3),
                    round(float(features.get("seat_headroom", 0.5)), 3),
                    round(float(features.get("urgency_score", 50.0)), 2),
                    round(float(features.get("is_idle_or_low_load", 0.0)), 2),
                    round(float(max(5.0, min(99.0, reward_score))), 2),
                    source,
                ),
            )
            conn.commit()
        finally:
            conn.close()
        self.retrain_model(db_path=db_path)


_router_singleton = MLBusRouter()


def retrain_model(db_path: str = DEFAULT_DB_PATH) -> int:
    return _router_singleton.retrain_model(db_path=db_path)


def record_training_sample(
    bus_id: str,
    origin_stop_id: str,
    dest_stop_id: str,
    features: Dict[str, float],
    reward_score: float,
    source: str = "DISPATCH",
    db_path: str = DEFAULT_DB_PATH,
) -> None:
    _router_singleton.record_training_sample(
        bus_id=bus_id,
        origin_stop_id=origin_stop_id,
        dest_stop_id=dest_stop_id,
        features=features,
        reward_score=reward_score,
        source=source,
        db_path=db_path,
    )


def _live_bus_xy(bus: Dict[str, Any], stop_map: Dict[str, Dict[str, Any]]) -> Tuple[float, float]:
    if bus.get("x") is not None and bus.get("y") is not None:
        return float(bus["x"]), float(bus["y"])
    s1 = stop_map.get(bus.get("current_stop_id"))
    s2 = stop_map.get(bus.get("next_stop_id")) or s1
    if not s1 or not s2:
        return 440.0, 260.0
    prog = max(0.0, min(1.0, float(bus.get("segment_progress") or 0.0)))
    bx = float(s1["graph_x"]) + (float(s2["graph_x"]) - float(s1["graph_x"])) * prog
    by = float(s1["graph_y"]) + (float(s2["graph_y"]) - float(s1["graph_y"])) * prog
    return bx, by


def select_best_bus_and_route(
    origin_stop: Dict[str, Any],
    dest_stop: Dict[str, Any],
    waiting_requests: List[Dict[str, Any]],
    buses: List[Dict[str, Any]],
    stops: List[Dict[str, Any]],
    routes: List[Dict[str, Any]],
    exclude_bus_ids: Optional[set] = None,
    db_path: str = DEFAULT_DB_PATH,
) -> Dict[str, Any]:
    """
    Evaluate all candidate buses using trained RandomForestRegressor (or ridge fallback)
    across Euclidean proximity, native route overlap, detour cost, seat headroom,
    and rider urgency. Returns the top-scoring bus, optimal stop sequence, ML score,
    feature vector, and concise human-readable reasoning.
    """
    _router_singleton._ensure_trained(db_path=db_path)

    stop_map = {s["stop_id"]: s for s in stops}
    route_stops_map: Dict[str, List[str]] = {}
    route_code_map: Dict[str, str] = {}
    for r in routes:
        sids = r.get("ordered_stop_ids")
        if isinstance(sids, str):
            import json
            sids = json.loads(sids)
        route_stops_map[r["route_id"]] = list(sids or [])
        route_code_map[r["route_id"]] = r.get("route_code", r["route_id"])

    origin_id = origin_stop["stop_id"]
    dest_id = dest_stop["stop_id"]
    ox, oy = float(origin_stop["graph_x"]), float(origin_stop["graph_y"])
    dx, dy = float(dest_stop["graph_x"]), float(dest_stop["graph_y"])
    direct_km = max(0.5, math.hypot(dx - ox, dy - oy) / 45.0)

    sr = sum(1 for w in waiting_requests if w.get("priority_type") == "SENIOR")
    st = sum(1 for w in waiting_requests if w.get("priority_type") == "STUDENT")
    gen = sum(1 for w in waiting_requests if w.get("priority_type") == "GENERAL")
    wait_min = max((int(w.get("wait_seconds") or 0) for w in waiting_requests), default=0) / 60.0
    demand_urgency = min(99.0, 28.0 + 22.0 * sr + 15.0 * st + 10.0 * gen + 2.0 * wait_min)
    needed_seats = max(1, len(waiting_requests))

    # Candidate filtering: skip buses mid-DYNAMIC dispatch or with FAILED/dropped GPS at current stop
    excluded = exclude_bus_ids or set()
    eligible: List[Dict[str, Any]] = []
    for b in buses:
        is_dynamic = (
            b.get("route_id") == "DYNAMIC"
            or bool(b.get("dispatch_assignment"))
            or b.get("status") in ("REROUTED", "SHORT_TURN")
        )
        curr_stop_obj = stop_map.get(b.get("current_stop_id"))
        gps_dropped = (
            b.get("gps_status") == "DROPPED"
            or (curr_stop_obj and curr_stop_obj.get("comm_status") == "FAILED")
        )
        if is_dynamic or gps_dropped:
            continue
        eligible.append(b)

    # Prefer buses not already assigned to another PENDING recommendation
    unassigned = [b for b in eligible if b["bus_id"] not in excluded]
    pool = unassigned if unassigned else (eligible if eligible else list(buses))

    candidates: List[Dict[str, Any]] = []
    feature_matrix: List[List[float]] = []

    for b in pool:
        bx, by = _live_bus_xy(b, stop_map)
        dist_km = round(max(0.2, math.hypot(bx - ox, by - oy) / 45.0), 2)

        native_stops = route_stops_map.get(b.get("assigned_route_id"), [])
        serves_origin = 1.0 if origin_id in native_stops else 0.0
        serves_dest = 1.0 if dest_id in native_stops else 0.0
        route_overlap = round(0.5 * serves_origin + 0.5 * serves_dest, 2)

        detour_hops = round(dist_km + (0.0 if serves_origin else 1.1) + (0.0 if serves_dest else 0.9), 2)
        cap = max(1, int(b.get("capacity") or 60))
        occ = int(b.get("sensor_occupancy") or 0)
        free_seats = max(0, cap - occ)
        seat_headroom = round(free_seats / cap, 3)
        is_idle_or_low = 1.0 if (occ / cap <= 0.45 or b.get("status") == "AT_STOP") else 0.0

        feat_vec = [
            dist_km,
            route_overlap,
            detour_hops,
            seat_headroom,
            round(demand_urgency, 2),
            is_idle_or_low,
        ]
        feature_matrix.append(feat_vec)
        candidates.append(
            {
                "bus": b,
                "distance_to_origin": dist_km,
                "serves_origin": bool(serves_origin),
                "serves_dest": bool(serves_dest),
                "route_overlap": route_overlap,
                "detour_hops": detour_hops,
                "seat_headroom": seat_headroom,
                "free_seats": free_seats,
                "urgency_score": round(demand_urgency, 2),
                "is_idle_or_low_load": is_idle_or_low,
                "direct_km": direct_km,
            }
        )

    X_pred = np.array(feature_matrix, dtype=float)
    raw_preds = _router_singleton._model.predict(X_pred)

    for cand, pred in zip(candidates, raw_preds):
        score = float(pred)
        # Penalize buses that cannot accommodate all waiting passengers
        if cand["free_seats"] < needed_seats:
            score -= 35.0
        # Prefer buses already operating on the requested origin -> destination corridor
        if cand["serves_origin"] and cand["serves_dest"]:
            score += 6.0
        elif cand["serves_origin"]:
            score += 2.5
        # Slight physics precision tie-breaker on exact live distance & seat margin
        score += max(0.0, 4.0 - cand["distance_to_origin"] * 0.45) + cand["route_overlap"] * 3.0
        cand["ml_score"] = round(max(10.0, min(99.0, score)), 1)

    candidates.sort(
        key=lambda c: (-c["ml_score"], c["distance_to_origin"], -c["free_seats"], c["bus"]["bus_id"])
    )
    best = candidates[0]
    best_bus = best["bus"]

    # Compute optimal stop sequence (origin_stop -> [optional intermediate native stop] -> dest_stop)
    best_native = route_stops_map.get(best_bus.get("assigned_route_id"), [])
    optimal_stops: List[str] = [origin_id]
    if origin_id in best_native and dest_id in best_native:
        oi, di = best_native.index(origin_id), best_native.index(dest_id)
        if oi < di:
            for sid in best_native[oi + 1 : di]:
                if sid not in optimal_stops:
                    optimal_stops.append(sid)
        elif oi > di:
            for sid in reversed(best_native[di + 1 : oi]):
                if sid not in optimal_stops:
                    optimal_stops.append(sid)
    if dest_id not in optimal_stops:
        optimal_stops.append(dest_id)

    curr_sid = best_bus.get("current_stop_id")
    proposed_stops = (
        [curr_sid] + [s for s in optimal_stops if s != curr_sid]
        if curr_sid and curr_sid != origin_id
        else list(optimal_stops)
    )

    origin_name = origin_stop.get("name", origin_id)
    dest_name = dest_stop.get("name", dest_id)
    if best["serves_origin"] and best["serves_dest"]:
        fit_note = f"Serves {origin_name} & {dest_name} ({best['distance_to_origin']:.1f} km away)"
    elif best["serves_origin"]:
        fit_note = f"Already near {origin_name} ({best['distance_to_origin']:.1f} km away)"
    else:
        fit_note = f"Closest available bus ({best['distance_to_origin']:.1f} km from {origin_name})"

    ml_reason = f"ML Match {round(best['ml_score'])}% • {fit_note} • {best['free_seats']} seats free"

    features_dict = {
        "distance_to_origin": best["distance_to_origin"],
        "route_overlap": best["route_overlap"],
        "detour_hops": best["detour_hops"],
        "seat_headroom": best["seat_headroom"],
        "urgency_score": best["urgency_score"],
        "is_idle_or_low_load": best["is_idle_or_low_load"],
    }

    return {
        "bus_id": best_bus["bus_id"],
        "reg_no": best_bus["reg_no"],
        "from_route_id": best_bus["assigned_route_id"],
        "from_route_code": route_code_map.get(best_bus["assigned_route_id"], best_bus["assigned_route_id"]),
        "optimal_stops": optimal_stops,
        "proposed_stops": proposed_stops,
        "ml_score": best["ml_score"],
        "ml_reason": ml_reason,
        "features": features_dict,
        "candidate_rankings": [
            {
                "bus_id": c["bus"]["bus_id"],
                "reg_no": c["bus"]["reg_no"],
                "ml_score": c["ml_score"],
                "distance_km": c["distance_to_origin"],
                "free_seats": c["free_seats"],
            }
            for c in candidates[:3]
        ],
    }
