from __future__ import annotations

import copy
import math
import uuid
from dataclasses import dataclass
from typing import Dict, List, Literal, Optional, Set, Tuple
import numpy as np

from database import DatabaseManager
from forecaster import DemandForecaster
from models import (
    AuditLogEntry,
    BusSnapshot,
    DecisionResponse,
    HistoryPoint,
    OperationMode,
    PassengerCategory,
    Recommendation,
    RouteSnapshot,
    SimulationConfig,
    SimulationState,
    StopSnapshot,
    WorldMetrics,
)
from network_data import (
    ROUTE_DEMAND_MULTIPLIER,
    ROUTES_CATALOG,
    STOPS_CATALOG,
    create_initial_fleet,
    get_stop_routes_map,
    split_etm_tickets,
)
from optimizer import RecoveryOptimizer
from service_debt import ServiceDebtEngine
from telemetry_net import TelemetryNetwork


@dataclass
class SimBus:
    bus_id: str
    route_id: str
    original_route_id: str
    segment_idx: int
    segment_progress: float
    lat: float
    lon: float
    heading_deg: float
    speed_kmh: float
    capacity: int
    paid_tickets: int
    zero_value_shakti_tickets: int
    pass_taps: int
    true_onboard: int
    dwell_sec: float = 0.0
    dwell_remaining_sec: float = 0.0
    is_dwelling: bool = False
    new_etm_tickets_last_stop: int = 0
    reported_crowded: bool = False
    verified_spare_capacity: bool = False
    etm_sync_warning: bool = False
    telemetry_status: Literal["ONLINE", "TELEMETRY_STALE"] = "ONLINE"
    last_heartbeat_age_sec: float = 0.0
    last_known_lat: float = 0.0
    last_known_lon: float = 0.0
    dead_reckoned_lat: Optional[float] = None
    dead_reckoned_lon: Optional[float] = None
    hold_remaining_sec: float = 0.0
    detour_active: bool = False
    detour_stop_id: Optional[str] = None
    detour_path_coords: Optional[List[Tuple[float, float]]] = None
    detour_remaining_sec: float = 0.0
    short_turn_stops: Optional[List[str]] = None
    headway_prev_min: float = 10.0
    traffic_slowdown_factor: float = 1.0
    traffic_slowdown_remaining_sec: float = 0.0

    @property
    def total_etm_load(self) -> int:
        return self.paid_tickets + self.zero_value_shakti_tickets + self.pass_taps

    @property
    def occupancy_pct(self) -> float:
        return round((self.total_etm_load / max(1, self.capacity)) * 100.0, 1)


class DualWorldSimEngine:
    """
    Continuous-time dual-world BMTC simulation engine:
      - baseline_world: standard fixed-schedule FIFO boarding, no interventions.
      - transitpulse_world: weighted priority boarding, sensorless ETM verification,
        MQTT+HMAC edge telemetry, Dead-Zone dead-reckoning, and 3-Tier No-Harm recovery.
    """

    PHYSICS_SUBSTEP_SEC = 5.0
    DEAD_ZONE_STOPS = {"BLD", "ECO", "IBL"}

    def __init__(self, db: Optional[DatabaseManager] = None, seed: int = 42) -> None:
        self.db = db or DatabaseManager()
        self.forecaster = DemandForecaster(seed=seed)
        self.optimizer = RecoveryOptimizer()
        self.telemetry = TelemetryNetwork()
        self.seed = seed
        self.stop_routes_map = get_stop_routes_map()
        self.reset(SimulationConfig())

    def reset(self, config: Optional[SimulationConfig] = None) -> SimulationState:
        self.config = config or SimulationConfig()
        self.run_id = f"run-{uuid.uuid4().hex[:8]}"
        self.sim_time_sec = 0.0
        self.start_hour = 8
        self.start_minute = 15  # 08:15 AM Bengaluru morning peak
        self.is_playing = False
        self.speed_multiplier = 5
        self.operation_mode: OperationMode = "auto"

        self.rng = np.random.default_rng(self.seed)
        self.active_chaos_flags: List[str] = []
        self.rain_surge_active = False
        self.dead_zone_active = False
        self.forced_bad_donor_route: Optional[str] = None
        self.alerts: List[str] = []

        self.telemetry.reset()
        self.baseline_debt = ServiceDebtEngine(self.config)
        self.tp_debt = ServiceDebtEngine(self.config)

        self.baseline_buses: List[SimBus] = []
        self.tp_buses: List[SimBus] = []
        self._init_fleets()

        self.stop_expected_per_min: Dict[str, float] = {}
        self.stop_inferred_left_behind: Dict[str, int] = {sid: 0 for sid in STOPS_CATALOG}
        self._arrival_accumulators: Dict[Tuple[str, str], float] = {}

        self.rejected_rec_ids: Set[str] = set()
        self.approved_recs: List[Recommendation] = []
        self.rejected_recs: List[Recommendation] = []
        self.history: List[HistoryPoint] = []
        self._last_history_sec = -999.0
        self._last_rec_eval_sec = -999.0

        self.db.create_run(self.run_id, self.config.model_dump())
        self._seed_initial_queues()
        self._recompute_recommendations()
        self._record_history_point(force=True)
        return self.get_state()

    def _init_fleets(self) -> None:
        for bp in create_initial_fleet():
            route = ROUTES_CATALOG[bp.route_id]
            s1 = STOPS_CATALOG[route.stop_ids[bp.segment_idx]]
            s2 = STOPS_CATALOG[route.stop_ids[(bp.segment_idx + 1) % len(route.stop_ids)]]
            lat = s1.lat + (s2.lat - s1.lat) * bp.segment_progress
            lon = s1.lon + (s2.lon - s1.lon) * bp.segment_progress
            heading = self._bearing_deg(s1.lat, s1.lon, s2.lat, s2.lon)
            paid, shakti, passes = split_etm_tickets(
                bp.initial_onboard, s1.senior_share, s1.student_share, self.rng
            )
            bus = SimBus(
                bus_id=bp.bus_id,
                route_id=bp.route_id,
                original_route_id=bp.route_id,
                segment_idx=bp.segment_idx,
                segment_progress=bp.segment_progress,
                lat=round(lat, 6),
                lon=round(lon, 6),
                heading_deg=heading,
                speed_kmh=route.base_speed_kmh[bp.segment_idx],
                capacity=60,
                paid_tickets=paid,
                zero_value_shakti_tickets=shakti,
                pass_taps=passes,
                true_onboard=bp.initial_onboard,
                last_known_lat=round(lat, 6),
                last_known_lon=round(lon, 6),
                headway_prev_min=8.0,
            )
            self.baseline_buses.append(bus)
            self.tp_buses.append(copy.deepcopy(bus))

    def _seed_initial_queues(self) -> None:
        seeds: Dict[str, Tuple[str, Dict[PassengerCategory, int], float]] = {
            "BLD": ("500-D", {"senior": 4, "student": 5, "regular": 9}, 11.0),
            "HSR": ("500-D", {"senior": 3, "student": 4, "regular": 7}, 9.5),
            "ECO": ("500-D", {"senior": 2, "student": 3, "regular": 5}, 8.0),
            "SLK": ("V-500C", {"senior": 2, "student": 4, "regular": 6}, 7.5),
            "MRT": ("335-E", {"senior": 1, "student": 2, "regular": 4}, 6.0),
            "KRM": ("500-CA", {"senior": 1, "student": 1, "regular": 2}, 4.0),
        }
        for sid, (rid, counts, wait_min) in seeds.items():
            self.baseline_debt.add_arrivals(sid, rid, 0.0, counts, initial_wait_min=wait_min)
            self.tp_debt.add_arrivals(sid, rid, 0.0, counts, initial_wait_min=wait_min)

        hour = self._current_hour()
        is_rain = self.config.weather_mode == "heavy_rain"
        for sid in STOPS_CATALOG:
            self.stop_expected_per_min[sid] = self.forecaster.predict_stop_arrivals_per_min(
                sid, hour=hour, is_rain=is_rain
            )

    def _current_hour(self) -> int:
        total_min = self.start_minute + int(self.sim_time_sec // 60)
        return (self.start_hour + total_min // 60) % 24

    def _sim_time_label(self) -> str:
        total_sec = int(self.start_minute * 60 + self.sim_time_sec)
        hour = (self.start_hour + total_sec // 3600) % 24
        minute = (total_sec % 3600) // 60
        sec = total_sec % 60
        suffix = "AM" if hour < 12 else "PM"
        disp_h = hour % 12 or 12
        return f"{disp_h:02d}:{minute:02d}:{sec:02d} {suffix}"

    @staticmethod
    def _bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        y = math.sin(math.radians(lon2 - lon1)) * math.cos(math.radians(lat2))
        x = (
            math.cos(math.radians(lat1)) * math.sin(math.radians(lat2))
            - math.sin(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.cos(math.radians(lon2 - lon1))
        )
        return round((math.degrees(math.atan2(y, x)) + 360.0) % 360.0, 1)

    def advance(self, sim_dt_sec: float) -> SimulationState:
        """Advance continuous simulation by sim_dt_sec using fine physics sub-steps."""
        remaining = max(0.0, sim_dt_sec)
        while remaining > 0.0:
            step_dt = min(self.PHYSICS_SUBSTEP_SEC, remaining)
            self._substep(step_dt)
            remaining -= step_dt

        if self.sim_time_sec - self._last_rec_eval_sec >= 10.0:
            self._recompute_recommendations()
            self._last_rec_eval_sec = self.sim_time_sec
            if self.operation_mode == "auto" and self.approved_recs:
                top = self.approved_recs[0]
                if top.tier in (1, 2) and top.debt_reduction > 25.0:
                    self._execute_recommendation(top, auto=True)
                    self._recompute_recommendations()

        if self.sim_time_sec - self._last_history_sec >= 15.0:
            self._record_history_point()
            self._last_history_sec = self.sim_time_sec

        return self.get_state()

    def _substep(self, dt_sec: float) -> None:
        self.sim_time_sec += dt_sec
        self._generate_continuous_arrivals(dt_sec)

        self.baseline_debt.advance_wait_times(dt_sec)
        self.tp_debt.advance_wait_times(dt_sec)

        self._advance_buses(self.baseline_buses, self.baseline_debt, dt_sec, mode="fifo", emit_telemetry=False)
        self._advance_buses(self.tp_buses, self.tp_debt, dt_sec, mode="weighted", emit_telemetry=True)

        self._update_headways(self.baseline_buses)
        self._update_headways(self.tp_buses)

    def _generate_continuous_arrivals(self, dt_sec: float) -> None:
        hour = self._current_hour()
        is_rain = self.config.weather_mode == "heavy_rain"
        dt_min = dt_sec / 60.0

        for rid, route in ROUTES_CATALOG.items():
            route_mult = ROUTE_DEMAND_MULTIPLIER[rid]
            if self.rain_surge_active and rid == "500-D":
                route_mult *= 2.2
            elif is_rain:
                route_mult *= 1.25

            for sid in route.stop_ids:
                stop_spec = STOPS_CATALOG[sid]
                exp_per_min = self.forecaster.predict_stop_arrivals_per_min(
                    sid, hour=hour, is_rain=is_rain
                )
                self.stop_expected_per_min[sid] = exp_per_min
                share_div = max(1, len(self.stop_routes_map[sid]))
                lam = (exp_per_min / share_div) * route_mult * 0.55 * dt_min

                key = (sid, rid)
                acc = self._arrival_accumulators.get(key, 0.0) + float(self.rng.poisson(lam))
                whole = int(acc)
                self._arrival_accumulators[key] = acc - whole
                if whole <= 0:
                    continue

                senior_n = int(self.rng.binomial(whole, min(0.45, stop_spec.senior_share)))
                rem = whole - senior_n
                student_n = int(self.rng.binomial(rem, min(0.45, stop_spec.student_share)))
                regular_n = rem - student_n
                counts: Dict[PassengerCategory, int] = {
                    "senior": senior_n,
                    "student": student_n,
                    "regular": regular_n,
                }
                self.baseline_debt.add_arrivals(sid, rid, self.sim_time_sec, counts)
                self.tp_debt.add_arrivals(sid, rid, self.sim_time_sec, counts)

    def _advance_buses(
        self,
        buses: List[SimBus],
        debt_engine: ServiceDebtEngine,
        dt_sec: float,
        mode: Literal["fifo", "weighted"],
        emit_telemetry: bool,
    ) -> None:
        rain_speed_factor = 0.70 if self.config.weather_mode == "heavy_rain" else 1.0
        time_label = self._sim_time_label()

        for bus in buses:
            if bus.traffic_slowdown_remaining_sec > 0:
                bus.traffic_slowdown_remaining_sec = max(0.0, bus.traffic_slowdown_remaining_sec - dt_sec)
                if bus.traffic_slowdown_remaining_sec == 0.0:
                    bus.traffic_slowdown_factor = 1.0

            if bus.detour_active and bus.detour_remaining_sec > 0:
                bus.detour_remaining_sec = max(0.0, bus.detour_remaining_sec - dt_sec)
                if bus.detour_remaining_sec == 0.0:
                    bus.detour_active = False
                    bus.detour_stop_id = None
                    bus.detour_path_coords = None

            # Bunching hold pause
            if bus.hold_remaining_sec > 0:
                bus.hold_remaining_sec = max(0.0, bus.hold_remaining_sec - dt_sec)
                bus.speed_kmh = 0.0
                if emit_telemetry:
                    self._update_bus_telemetry(bus, time_label, dt_sec)
                continue

            # Stop boarding dwell countdown
            if bus.is_dwelling:
                bus.dwell_remaining_sec = max(0.0, bus.dwell_remaining_sec - dt_sec)
                bus.speed_kmh = 0.0
                if bus.dwell_remaining_sec <= 0.0:
                    bus.is_dwelling = False
                if emit_telemetry:
                    self._update_bus_telemetry(bus, time_label, dt_sec)
                continue

            route = ROUTES_CATALOG[bus.route_id]
            stop_list = bus.short_turn_stops or route.stop_ids
            n_stops = len(stop_list)
            s_idx = bus.segment_idx % n_stops
            next_idx = (s_idx + 1) % n_stops

            curr_stop = STOPS_CATALOG[stop_list[s_idx]]
            next_stop = STOPS_CATALOG[stop_list[next_idx]]

            # Segment speed modulated by rain & traffic slowdown
            base_spd = (
                route.base_speed_kmh[s_idx % len(route.base_speed_kmh)]
                if not bus.short_turn_stops
                else 22.0
            )
            eff_speed_kmh = max(6.0, base_spd * rain_speed_factor * bus.traffic_slowdown_factor)
            bus.speed_kmh = round(eff_speed_kmh, 1)

            seg_km = (
                route.segment_km[s_idx % len(route.segment_km)]
                if not bus.short_turn_stops
                else 1.8
            )
            dist_step_km = (eff_speed_kmh / 3600.0) * dt_sec
            bus.segment_progress += dist_step_km / max(0.4, seg_km)

            if bus.segment_progress >= 1.0:
                # Arrived at next_stop
                bus.segment_idx = next_idx
                bus.segment_progress = 0.0
                bus.lat = next_stop.lat
                bus.lon = next_stop.lon
                self._handle_stop_arrival(
                    bus=bus,
                    stop_id=next_stop.stop_id,
                    debt_engine=debt_engine,
                    mode=mode,
                    record_inference=emit_telemetry,
                )
            else:
                bus.lat = round(curr_stop.lat + (next_stop.lat - curr_stop.lat) * bus.segment_progress, 6)
                bus.lon = round(curr_stop.lon + (next_stop.lon - curr_stop.lon) * bus.segment_progress, 6)
                bus.heading_deg = self._bearing_deg(curr_stop.lat, curr_stop.lon, next_stop.lat, next_stop.lon)

            if emit_telemetry:
                self._update_bus_telemetry(bus, time_label, dt_sec)

    def _handle_stop_arrival(
        self,
        bus: SimBus,
        stop_id: str,
        debt_engine: ServiceDebtEngine,
        mode: Literal["fifo", "weighted"],
        record_inference: bool,
    ) -> None:
        stop_spec = STOPS_CATALOG[stop_id]
        alight_rate = 0.28 if stop_spec.is_hub else 0.16
        alighting = int(round(bus.true_onboard * alight_rate))
        bus.true_onboard = max(0, bus.true_onboard - alighting)

        if not bus.etm_sync_warning:
            paid, shakti, passes = split_etm_tickets(
                bus.true_onboard, stop_spec.senior_share, stop_spec.student_share, self.rng
            )
            bus.paid_tickets = paid
            bus.zero_value_shakti_tickets = shakti
            bus.pass_taps = passes

        available_seats = (
            max(0, bus.capacity - bus.true_onboard)
            if bus.etm_sync_warning
            else max(0, bus.capacity - bus.total_etm_load)
        )

        res = debt_engine.board_bus(
            stop_id=stop_id,
            route_id=bus.route_id,
            available_seats=available_seats,
            mode=mode,
        )
        boarded = res["boarded"]
        bus.true_onboard = min(bus.capacity, bus.true_onboard + boarded)

        if not bus.etm_sync_warning:
            b_paid, b_shakti, b_pass = split_etm_tickets(
                boarded, stop_spec.senior_share, stop_spec.student_share, self.rng
            )
            bus.paid_tickets += b_paid
            bus.zero_value_shakti_tickets += b_shakti
            bus.pass_taps += b_pass
            bus.new_etm_tickets_last_stop = boarded
        else:
            bus.new_etm_tickets_last_stop = 0

        # Physical dwell equation: 4s door time + 1.5s per rider + crowding friction
        crowd_friction = 6.0 if res["left_behind"] > 0 else 0.0
        dwell_sec = 4.0 + (1.5 * boarded) + crowd_friction
        bus.dwell_sec = round(dwell_sec, 1)
        bus.dwell_remaining_sec = dwell_sec
        bus.is_dwelling = True

        if record_inference:
            exp_win = self.stop_expected_per_min.get(stop_id, 2.0) * 3.0
            inf = self.forecaster.infer_etm_and_left_behind(
                expected_arrivals_window=exp_win,
                observed_boardings=bus.new_etm_tickets_last_stop,
                available_seats=available_seats,
                dwell_sec=bus.dwell_sec,
                reported_crowded=bus.reported_crowded,
                paid_tickets=bus.paid_tickets,
                zero_value_shakti_tickets=bus.zero_value_shakti_tickets,
                pass_taps=bus.pass_taps,
                capacity=bus.capacity,
            )
            bus.verified_spare_capacity = bool(inf["verified_spare_capacity"])
            if inf["etm_sync_warning"]:
                bus.etm_sync_warning = True
            self.stop_inferred_left_behind[stop_id] = int(inf["inferred_left_behind"])

    def _update_bus_telemetry(self, bus: SimBus, time_label: str, dt_sec: float) -> None:
        route = ROUTES_CATALOG[bus.route_id]
        stop_list = bus.short_turn_stops or route.stop_ids
        curr_sid = stop_list[bus.segment_idx % len(stop_list)]
        in_dead_zone = self.dead_zone_active and (curr_sid in self.DEAD_ZONE_STOPS)

        if in_dead_zone:
            bus.last_heartbeat_age_sec += dt_sec
            if bus.last_heartbeat_age_sec > TelemetryNetwork.DEAD_ZONE_THRESHOLD_SEC:
                bus.telemetry_status = "TELEMETRY_STALE"
                dr_lat, dr_lon = TelemetryNetwork.dead_reckon_position(
                    bus.last_known_lat,
                    bus.last_known_lon,
                    bus.heading_deg,
                    max(14.0, bus.speed_kmh),
                    bus.last_heartbeat_age_sec,
                )
                bus.dead_reckoned_lat = dr_lat
                bus.dead_reckoned_lon = dr_lon
            return

        was_stale = bus.telemetry_status == "TELEMETRY_STALE"
        bus.last_heartbeat_age_sec = 0.0
        bus.telemetry_status = "ONLINE"
        bus.last_known_lat = bus.lat
        bus.last_known_lon = bus.lon
        bus.dead_reckoned_lat = None
        bus.dead_reckoned_lon = None

        self.telemetry.evaluate_bus_edge_telemetry(
            sim_time_sec=self.sim_time_sec,
            sim_time_label=time_label,
            bus_id=bus.bus_id,
            route_id=bus.route_id,
            lat=bus.lat,
            lon=bus.lon,
            occupancy=bus.total_etm_load / max(1, bus.capacity),
            dwell_sec=bus.dwell_sec,
            headway_min=bus.headway_prev_min,
            verified_spare=bus.verified_spare_capacity,
            etm_sync_warning=bus.etm_sync_warning,
            in_dead_zone=False,
            last_heartbeat_age_sec=0.0,
            was_stale=was_stale,
        )

    @staticmethod
    def _update_headways(buses: List[SimBus]) -> None:
        by_route: Dict[str, List[SimBus]] = {}
        for b in buses:
            by_route.setdefault(b.route_id, []).append(b)
        for rid, r_buses in by_route.items():
            route = ROUTES_CATALOG[rid]
            n = len(route.stop_ids)
            total_km = sum(route.segment_km)
            avg_spd = sum(route.base_speed_kmh) / max(1, len(route.base_speed_kmh))

            def _pos_km(b: SimBus) -> float:
                idx = b.segment_idx % n
                prior = sum(route.segment_km[:idx])
                return prior + route.segment_km[idx] * b.segment_progress

            r_buses.sort(key=_pos_km)
            for idx, b in enumerate(r_buses):
                prev_b = r_buses[idx - 1]
                gap_km = (_pos_km(b) - _pos_km(prev_b)) % max(1.0, total_km)
                hw_min = (gap_km / max(10.0, avg_spd)) * 60.0
                b.headway_prev_min = round(hw_min, 1)

    def _recompute_recommendations(self) -> None:
        route_metrics = {rid: self.tp_debt.compute_route_metrics(rid) for rid in ROUTES_CATALOG}
        stop_metrics = {sid: self.tp_debt.compute_stop_metrics(sid) for sid in STOPS_CATALOG}
        route_exp: Dict[str, float] = {}
        for rid, spec in ROUTES_CATALOG.items():
            route_exp[rid] = (
                sum(
                    self.stop_expected_per_min.get(sid, 1.5) / max(1, len(self.stop_routes_map[sid]))
                    for sid in spec.stop_ids
                )
                * ROUTE_DEMAND_MULTIPLIER[rid]
            )

        approved, rejected = self.optimizer.generate_recommendations(
            sim_time_sec=self.sim_time_sec,
            config=self.config,
            buses=self._build_bus_snapshots(self.tp_buses),
            route_metrics=route_metrics,
            stop_metrics=stop_metrics,
            route_expected_arrivals_per_min=route_exp,
            urgency_multiplier=self.tp_debt.get_context_urgency(),
            rejected_rec_ids=self.rejected_rec_ids,
            forced_bad_donor_route=self.forced_bad_donor_route,
        )
        self.approved_recs = approved
        self.rejected_recs = rejected

    def _execute_recommendation(self, rec: Recommendation, auto: bool = False) -> None:
        bus = next((b for b in self.tp_buses if b.bus_id == rec.bus_id), None)
        if not bus:
            return

        if rec.action_type == "BUNCHING_HOLD":
            bus.hold_remaining_sec = 180.0  # 3 simulated minutes
            bus.is_dwelling = False
            self._relieve_route_backlog(rec.target_route_id, seats=10)
        elif rec.action_type == "CORRIDOR_DETOUR" and rec.detour_stop_id:
            det_stop = STOPS_CATALOG[rec.detour_stop_id]
            slk = STOPS_CATALOG["SLK"]
            mrt = STOPS_CATALOG["MRT"]
            bus.detour_active = True
            bus.detour_stop_id = rec.detour_stop_id
            bus.detour_remaining_sec = 240.0
            bus.detour_path_coords = [
                (slk.lat, slk.lon),
                (det_stop.lat, det_stop.lon),
                (mrt.lat, mrt.lon),
            ]
            seats = max(8, bus.capacity - bus.total_etm_load)
            res = self.tp_debt.board_bus(rec.detour_stop_id, rec.target_route_id, seats, mode="weighted")
            bus.true_onboard = min(bus.capacity, bus.true_onboard + res["boarded"])
            p, s, t = split_etm_tickets(bus.true_onboard, det_stop.senior_share, det_stop.student_share, self.rng)
            bus.paid_tickets, bus.zero_value_shakti_tickets, bus.pass_taps = p, s, t
        elif rec.action_type == "SHORT_TURN_EXPRESS":
            bus.route_id = rec.target_route_id
            if rec.short_turn_stop_names:
                name_map = {s.name: s.stop_id for s in STOPS_CATALOG.values()}
                bus.short_turn_stops = [name_map[n] for n in rec.short_turn_stop_names if n in name_map]
            bus.segment_idx = 0
            bus.segment_progress = 0.0
            self._relieve_route_backlog(rec.target_route_id, seats=max(12, bus.capacity - bus.total_etm_load))
        elif rec.action_type == "FULL_REALLOCATION":
            bus.route_id = rec.target_route_id
            bus.short_turn_stops = None
            bus.segment_idx = 0
            bus.segment_progress = 0.0
            self._relieve_route_backlog(rec.target_route_id, seats=max(12, bus.capacity - bus.total_etm_load))

        if not auto:
            self.alerts.append(f"Executed {rec.action_type} ({rec.bus_id} -> {rec.target_route_id})")

    def _relieve_route_backlog(self, route_id: str, seats: int) -> None:
        stops = ROUTES_CATALOG[route_id].stop_ids
        best_stop = max(stops, key=lambda sid: self.tp_debt.compute_stop_metrics(sid)["service_debt"])
        self.tp_debt.board_bus(best_stop, route_id, seats, mode="weighted")

    def trigger_chaos(self, scenario: str) -> SimulationState:
        label = self._sim_time_label()
        if scenario == "rain_surge":
            self.rain_surge_active = True
            self.config.weather_mode = "heavy_rain"
            self.baseline_debt.update_config(self.config)
            self.tp_debt.update_config(self.config)
            if "RAIN_SURGE" not in self.active_chaos_flags:
                self.active_chaos_flags.append("RAIN_SURGE")
            for sid in ("HSR", "AGR", "BLD", "ECO"):
                spike = {"senior": 4, "student": 5, "regular": 9}
                self.baseline_debt.add_arrivals(sid, "500-D", self.sim_time_sec, spike, initial_wait_min=8.0)
                self.tp_debt.add_arrivals(sid, "500-D", self.sim_time_sec, spike, initial_wait_min=8.0)
            self.alerts.append("Rainstorm Surge: 2.2x arrivals on 500-D, traffic slowed 30%, 1.5x rain urgency active.")

        elif scenario == "bus_bunching":
            if "BUS_BUNCHING" not in self.active_chaos_flags:
                self.active_chaos_flags.append("BUS_BUNCHING")
            d_buses = [b for b in self.tp_buses if b.route_id == "500-D"]
            b_buses = [b for b in self.baseline_buses if b.route_id == "500-D"]
            for grp in (d_buses, b_buses):
                if len(grp) >= 2:
                    grp[0].traffic_slowdown_factor = 0.45
                    grp[0].traffic_slowdown_remaining_sec = 180.0
                    grp[1].segment_idx = grp[0].segment_idx
                    grp[1].segment_progress = max(0.0, grp[0].segment_progress - 0.12)
                    grp[1].lat = grp[0].lat - 0.0008
                    grp[1].lon = grp[0].lon - 0.0008
                    grp[1].hold_remaining_sec = 0.0
            self._update_headways(self.tp_buses)
            self._update_headways(self.baseline_buses)
            if len(d_buses) >= 2:
                d_buses[1].headway_prev_min = min(d_buses[1].headway_prev_min, 1.3)
                self.telemetry.emit_packet(
                    self.sim_time_sec,
                    label,
                    "500-D",
                    d_buses[1].bus_id,
                    "HEADWAY_ALERT",
                    {"headway_min": d_buses[1].headway_prev_min, "lead_bus": d_buses[0].bus_id},
                )
            self.alerts.append("Bus Bunching on 500-D: Lead bus delayed in traffic, trailing bus within <2.0 min headway.")

        elif scenario == "dead_zone":
            self.dead_zone_active = True
            if "DEAD_ZONE_BLD" not in self.active_chaos_flags:
                self.active_chaos_flags.append("DEAD_ZONE_BLD")
            # Put buses in Bellandur sector immediately past 90s silence so Safe Mode triggers cleanly
            for b in self.tp_buses:
                stop_list = b.short_turn_stops or ROUTES_CATALOG[b.route_id].stop_ids
                curr_sid = stop_list[b.segment_idx % len(stop_list)]
                if curr_sid in self.DEAD_ZONE_STOPS or b.route_id == "500-D":
                    b.last_heartbeat_age_sec = 96.0
                    b.telemetry_status = "TELEMETRY_STALE"
                    dr_lat, dr_lon = TelemetryNetwork.dead_reckon_position(
                        b.last_known_lat, b.last_known_lon, b.heading_deg, max(16.0, b.speed_kmh), 96.0
                    )
                    b.dead_reckoned_lat = dr_lat
                    b.dead_reckoned_lon = dr_lon
                    break
            self.alerts.append("Mobile Signal Dead Zone in Bellandur sector: TELEMETRY_STALE Safe Mode & dead-reckoning active.")

        elif scenario == "force_bad_transfer":
            if "FORCE_BAD_SWAP" not in self.active_chaos_flags:
                self.active_chaos_flags.append("FORCE_BAD_SWAP")
            self.forced_bad_donor_route = "335-E"
            for b in self.tp_buses:
                if b.route_id == "335-E":
                    b.true_onboard = 50
                    b.paid_tickets = 26
                    b.zero_value_shakti_tickets = 14
                    b.pass_taps = 10
            self.baseline_debt.add_arrivals("BLD", "500-D", self.sim_time_sec, {"senior": 3, "student": 4, "regular": 8}, initial_wait_min=13.0)
            self.tp_debt.add_arrivals("BLD", "500-D", self.sim_time_sec, {"senior": 3, "student": 4, "regular": 8}, initial_wait_min=13.0)
            self.alerts.append("Unsafe Swap tested: 335-E is 83.3% full — No-Harm sandbox evaluated and blocked overload.")

        elif scenario == "etm_anomaly":
            if "ETM_ANOMALY" not in self.active_chaos_flags:
                self.active_chaos_flags.append("ETM_ANOMALY")
            ca_buses = [b for b in self.tp_buses if b.route_id == "500-CA"]
            r_buses = [b for b in self.tp_buses if b.route_id == "201-R"]
            if ca_buses:
                b = ca_buses[0]
                b.reported_crowded = True
                b.true_onboard = 18
                b.paid_tickets = 9
                b.zero_value_shakti_tickets = 5
                b.pass_taps = 4
                b.dwell_sec = 18.0
                b.verified_spare_capacity = True
                b.etm_sync_warning = False
                self.telemetry.emit_packet(
                    self.sim_time_sec,
                    label,
                    b.route_id,
                    b.bus_id,
                    "ETM_MISMATCH",
                    {"reported_crowded": True, "etm_tickets": 18, "flag": "VERIFIED_SPARE_CAPACITY"},
                )
            if r_buses:
                b2 = r_buses[0]
                b2.reported_crowded = False
                b2.true_onboard = 24
                b2.paid_tickets = 12
                b2.zero_value_shakti_tickets = 6
                b2.pass_taps = 6
                b2.dwell_sec = 43.0
                b2.new_etm_tickets_last_stop = 0
                b2.etm_sync_warning = True
                b2.verified_spare_capacity = False
                self.telemetry.emit_packet(
                    self.sim_time_sec,
                    label,
                    b2.route_id,
                    b2.bus_id,
                    "ETM_MISMATCH",
                    {"dwell_sec": 43.0, "new_tickets": 0, "flag": "ETM_SYNC_WARNING"},
                )
            self.alerts.append("Ticket Mismatch detected: 500-CA unlocked as VERIFIED_SPARE_CAPACITY (18/60); 201-R flagged ETM_SYNC_WARNING.")

        elif scenario == "spoof_packet":
            self.telemetry.emit_packet(
                self.sim_time_sec,
                label,
                "500-D",
                "KA-01-F-1001",
                "BUS_FULL",
                {"occ_pct": 100.0, "spoofed": True},
                override_signature="deadbeef00001111",
            )
            self.alerts.append("HMAC verification rejected a spoofed telemetry packet.")

        else:
            raise ValueError(f"Unknown scenario: {scenario}")

        self._recompute_recommendations()
        return self.get_state()

    def apply_operator_decision(
        self,
        rec_id: str,
        decision: Literal["APPROVE", "REJECT"],
        reason: Optional[str] = None,
    ) -> DecisionResponse:
        target = next((r for r in self.approved_recs if r.rec_id == rec_id), None)
        if not target:
            target = next((r for r in self.rejected_recs if r.rec_id == rec_id), None)
        if not target:
            raise KeyError(f"Recommendation {rec_id} not found")

        label = self._sim_time_label()
        if decision == "APPROVE":
            if target.status == "REJECTED":
                raise ValueError(f"Cannot approve a No-Harm REJECTED move: {target.rejection_reason}")
            self._execute_recommendation(target, auto=False)
            target.status = "EXECUTED"
            target.operator_decision = "APPROVED"
            target.operator_reason = reason or "Approved by operator"
            self.db.log_decision(
                self.run_id, self.sim_time_sec, label, target.model_dump(), "APPROVED", target.operator_reason
            )
            self.rejected_rec_ids.add(rec_id)
            self._recompute_recommendations()
            msg = f"Executed {target.action_type} ({target.bus_id} -> {target.target_route_id}) and saved to SQLite."
        else:
            self.rejected_rec_ids.add(rec_id)
            target.status = "OPERATOR_REJECTED"
            target.operator_decision = "REJECTED"
            target.operator_reason = reason or "Rejected by operator"
            self.db.log_decision(
                self.run_id, self.sim_time_sec, label, target.model_dump(), "REJECTED", target.operator_reason
            )
            self._recompute_recommendations()
            next_msg = (
                f"Next safe option: {self.approved_recs[0].action_type} ({self.approved_recs[0].bus_id})."
                if self.approved_recs
                else "No further valid moves available under No-Harm constraints."
            )
            msg = f"Rejected {rec_id}. {next_msg}"

        return DecisionResponse(rec_id=rec_id, decision=decision, message=msg, state=self.get_state())

    def update_config(self, config: SimulationConfig) -> SimulationState:
        self.config = config
        self.baseline_debt.update_config(config)
        self.tp_debt.update_config(config)
        self._recompute_recommendations()
        return self.get_state()

    def _record_history_point(self, force: bool = False) -> None:
        b = self.baseline_debt.compute_system_summary()
        t = self.tp_debt.compute_system_summary()
        pt = HistoryPoint(
            sim_time_sec=round(self.sim_time_sec, 1),
            sim_time_label=self._sim_time_label(),
            baseline_debt=b["total_service_debt"],
            transitpulse_debt=t["total_service_debt"],
            baseline_avg_wait=b["avg_wait_min"],
            transitpulse_avg_wait=t["avg_wait_min"],
            baseline_max_wait=b["max_passenger_wait_min"],
            transitpulse_max_wait=t["max_passenger_wait_min"],
            baseline_priority_rescue_pct=b["priority_rescue_rate_pct"],
            transitpulse_priority_rescue_pct=t["priority_rescue_rate_pct"],
        )
        self.history.append(pt)
        if len(self.history) > 120:
            self.history = self.history[-120:]

        if not force:
            state_b = self._build_world_metrics(self.baseline_buses, self.baseline_debt)
            state_t = self._build_world_metrics(self.tp_buses, self.tp_debt)
            self.db.save_world_snapshots(
                self.run_id, self.sim_time_sec, pt.sim_time_label, "baseline_world",
                [r.model_dump() for r in state_b.routes],
            )
            self.db.save_world_snapshots(
                self.run_id, self.sim_time_sec, pt.sim_time_label, "transitpulse_world",
                [r.model_dump() for r in state_t.routes],
            )

    def _build_bus_snapshots(self, buses: List[SimBus]) -> List[BusSnapshot]:
        out: List[BusSnapshot] = []
        for b in buses:
            stop_list = b.short_turn_stops or ROUTES_CATALOG[b.route_id].stop_ids
            n = len(stop_list)
            c_sid = stop_list[b.segment_idx % n]
            n_sid = stop_list[(b.segment_idx + 1) % n]

            badge = None
            if b.telemetry_status == "TELEMETRY_STALE":
                badge = "TELEMETRY_STALE"
            elif b.etm_sync_warning:
                badge = "ETM_SYNC_WARNING"
            elif b.verified_spare_capacity:
                badge = "VERIFIED_SPARE_CAPACITY"
            elif b.hold_remaining_sec > 0:
                badge = "BUNCHING_HOLD"
            elif b.detour_active and b.detour_stop_id:
                badge = f"DETOUR->{b.detour_stop_id}"
            elif b.short_turn_stops:
                badge = "SHORT_TURN_EXPRESS"

            out.append(
                BusSnapshot(
                    bus_id=b.bus_id,
                    route_id=b.route_id,
                    original_route_id=b.original_route_id,
                    segment_idx=b.segment_idx,
                    segment_progress=round(b.segment_progress, 3),
                    current_stop_id=c_sid,
                    current_stop_name=STOPS_CATALOG[c_sid].name,
                    next_stop_id=n_sid,
                    next_stop_name=STOPS_CATALOG[n_sid].name,
                    lat=b.lat,
                    lon=b.lon,
                    dead_reckoned_lat=b.dead_reckoned_lat,
                    dead_reckoned_lon=b.dead_reckoned_lon,
                    heading_deg=b.heading_deg,
                    speed_kmh=b.speed_kmh,
                    capacity=b.capacity,
                    paid_tickets=b.paid_tickets,
                    zero_value_shakti_tickets=b.zero_value_shakti_tickets,
                    pass_taps=b.pass_taps,
                    total_etm_load=b.total_etm_load,
                    true_onboard=b.true_onboard,
                    occupancy_pct=b.occupancy_pct,
                    dwell_sec=b.dwell_sec,
                    dwell_remaining_sec=round(b.dwell_remaining_sec, 1),
                    is_dwelling=b.is_dwelling,
                    new_etm_tickets_last_stop=b.new_etm_tickets_last_stop,
                    reported_crowded=b.reported_crowded,
                    verified_spare_capacity=b.verified_spare_capacity,
                    etm_sync_warning=b.etm_sync_warning,
                    telemetry_status=b.telemetry_status,
                    last_heartbeat_age_sec=round(b.last_heartbeat_age_sec, 1),
                    status_badge=badge,
                    hold_remaining_sec=round(b.hold_remaining_sec, 1),
                    detour_active=b.detour_active,
                    detour_stop_id=b.detour_stop_id,
                    detour_path_coords=b.detour_path_coords,
                    short_turn_stops=b.short_turn_stops,
                    headway_prev_min=b.headway_prev_min,
                )
            )
        return out

    def _build_world_metrics(self, buses: List[SimBus], debt_engine: ServiceDebtEngine) -> WorldMetrics:
        summary = debt_engine.compute_system_summary()
        routes_out: List[RouteSnapshot] = []
        for rid, spec in ROUTES_CATALOG.items():
            rm = debt_engine.compute_route_metrics(rid)
            r_buses = [b for b in buses if b.route_id == rid]
            avg_occ = sum(b.occupancy_pct for b in r_buses) / max(1, len(r_buses)) if r_buses else 0.0
            debt_val = float(rm["service_debt"])
            if debt_val >= 250.0 or rm["max_wait_min"] >= 20.0:
                health = "critical"
            elif debt_val >= 90.0 or rm["max_wait_min"] >= 12.0:
                health = "strained"
            else:
                health = "healthy"

            routes_out.append(
                RouteSnapshot(
                    route_id=rid,
                    name=spec.name,
                    color=spec.color,
                    stops=spec.stop_ids,
                    stop_names=[STOPS_CATALOG[sid].name for sid in spec.stop_ids],
                    polyline_coords=[(STOPS_CATALOG[sid].lat, STOPS_CATALOG[sid].lon) for sid in spec.stop_ids],
                    active_buses=len(r_buses),
                    avg_occupancy_pct=round(avg_occ, 1),
                    total_waiting=int(rm["total_waiting"]),
                    senior_waiting=int(rm["senior_waiting"]),
                    student_waiting=int(rm["student_waiting"]),
                    regular_waiting=int(rm["regular_waiting"]),
                    service_debt=debt_val,
                    avg_wait_min=float(rm["avg_wait_min"]),
                    max_wait_min=float(rm["max_wait_min"]),
                    denied_boardings_total=int(rm["denied_boardings_total"]),
                    health_status=health,
                )
            )

        return WorldMetrics(
            total_service_debt=summary["total_service_debt"],
            total_waiting=int(summary["total_waiting"]),
            priority_riders_waiting=int(summary["priority_riders_waiting"]),
            avg_wait_min=summary["avg_wait_min"],
            max_passenger_wait_min=summary["max_passenger_wait_min"],
            priority_rescue_rate_pct=summary["priority_rescue_rate_pct"],
            denied_boardings_total=int(summary["denied_boardings_total"]),
            active_fleet_count=len(buses),
            routes=routes_out,
        )

    def get_state(self) -> SimulationState:
        stops_out: List[StopSnapshot] = []
        for sid, spec in STOPS_CATALOG.items():
            sm = self.tp_debt.compute_stop_metrics(sid)
            stops_out.append(
                StopSnapshot(
                    stop_id=sid,
                    name=spec.name,
                    lat=spec.lat,
                    lon=spec.lon,
                    routes=self.stop_routes_map[sid],
                    is_hub=spec.is_hub,
                    queue_total=int(sm["queue_total"]),
                    queue_senior=int(sm["queue_senior"]),
                    queue_student=int(sm["queue_student"]),
                    queue_regular=int(sm["queue_regular"]),
                    service_debt=float(sm["service_debt"]),
                    avg_wait_min=float(sm["avg_wait_min"]),
                    max_wait_min=float(sm["max_wait_min"]),
                    expected_arrivals_per_min=self.stop_expected_per_min.get(sid, 0.0),
                    inferred_left_behind=self.stop_inferred_left_behind.get(sid, 0),
                )
            )

        audit_rows = [
            AuditLogEntry(**row) for row in self.db.get_audit_log(run_id=self.run_id, limit=30)
        ]

        return SimulationState(
            run_id=self.run_id,
            sim_time_sec=round(self.sim_time_sec, 1),
            sim_time_label=self._sim_time_label(),
            is_playing=self.is_playing,
            speed_multiplier=self.speed_multiplier,
            operation_mode=self.operation_mode,
            urgency_multiplier=self.tp_debt.get_context_urgency(),
            active_chaos_flags=list(self.active_chaos_flags),
            dead_zone_active=self.dead_zone_active,
            config=self.config,
            fleet_total=len(self.tp_buses),
            baseline_world=self._build_world_metrics(self.baseline_buses, self.baseline_debt),
            transitpulse_world=self._build_world_metrics(self.tp_buses, self.tp_debt),
            stops=stops_out,
            buses=self._build_bus_snapshots(self.tp_buses),
            baseline_buses=self._build_bus_snapshots(self.baseline_buses),
            recommendations=self.approved_recs,
            rejected_recommendations=self.rejected_recs,
            telemetry_feed=self.telemetry.feed[:40],
            history=self.history,
            audit_log=audit_rows,
            alerts=self.alerts[-6:],
        )
