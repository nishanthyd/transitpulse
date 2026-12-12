from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from models import BusSnapshot, Recommendation, SimulationConfig
from network_data import (
    INTER_ROUTE_DEADHEAD_MIN,
    PARALLEL_DETOUR_CORRIDORS,
    ROUTES_CATALOG,
    STOPS_CATALOG,
)
from no_harm import CandidateAction, NoHarmValidator


class RecoveryOptimizer:
    """
    3-Tier Proactive Recovery Optimizer:
      Tier 1: BUNCHING_HOLD (hold trailing bus 3 min when headway < 2.0m)
      Tier 2: CORRIDOR_DETOUR (parallel 500-CA bus <= 65% via Bellandur -> 500-D)
      Tier 3: SHORT_TURN_EXPRESS / FULL_REALLOCATION
    """

    def __init__(self, validator: Optional[NoHarmValidator] = None) -> None:
        self.validator = validator or NoHarmValidator()

    def generate_recommendations(
        self,
        sim_time_sec: float,
        config: SimulationConfig,
        buses: List[BusSnapshot],
        route_metrics: Dict[str, Dict[str, float]],
        stop_metrics: Dict[str, Dict[str, float]],
        route_expected_arrivals_per_min: Dict[str, float],
        urgency_multiplier: float,
        rejected_rec_ids: Optional[set] = None,
        forced_bad_donor_route: Optional[str] = None,
    ) -> Tuple[List[Recommendation], List[Recommendation]]:
        rejected_rec_ids = rejected_rec_ids or set()
        current_system_debt = sum(m["service_debt"] for m in route_metrics.values())
        if current_system_debt <= 1.0:
            return [], []

        buses_by_route: Dict[str, List[BusSnapshot]] = {rid: [] for rid in ROUTES_CATALOG}
        for bus in buses:
            buses_by_route.setdefault(bus.route_id, []).append(bus)

        sorted_routes = sorted(
            ROUTES_CATALOG.keys(),
            key=lambda rid: route_metrics[rid]["service_debt"],
            reverse=True,
        )

        target_routes = [
            rid
            for rid in sorted_routes
            if route_metrics[rid]["service_debt"] >= 35.0
            or route_metrics[rid]["max_wait_min"] >= config.wait_threshold_min
        ]
        if not target_routes:
            target_routes = [sorted_routes[0]]

        approved_recs: List[Recommendation] = []
        rejected_recs: List[Recommendation] = []
        seen_signatures = set()
        bucket = int(sim_time_sec // 10)

        def _evaluate(candidate: CandidateAction, seq: int, forced_bad: bool = False) -> None:
            sig = (candidate.action_type, candidate.target_route_id, candidate.donor_route_id, candidate.bus.bus_id)
            if sig in seen_signatures:
                return
            seen_signatures.add(sig)

            rec_id = f"rec-b{bucket}-t{candidate.tier}-{seq}-{candidate.bus.bus_id}"
            if rec_id in rejected_rec_ids:
                return

            t_metrics = route_metrics[candidate.target_route_id]
            d_id = candidate.donor_route_id
            if d_id:
                d_metrics = route_metrics[d_id]
                d_buses = buses_by_route.get(d_id, [])
                d_occ = sum(b.occupancy_pct / 100.0 for b in d_buses) / max(1, len(d_buses))
                d_waiting = int(d_metrics["total_waiting"])
                d_avg_wait = float(d_metrics["avg_wait_min"])
                d_count = len(d_buses)
                d_exp = route_expected_arrivals_per_min.get(d_id, 2.0)
            else:
                d_occ = candidate.bus.occupancy_pct / 100.0
                d_waiting = 0
                d_avg_wait = 0.0
                d_count = len(buses_by_route.get(candidate.target_route_id, []))
                d_exp = 0.0

            rec = self.validator.evaluate(
                rec_id=rec_id,
                sim_time_sec=sim_time_sec,
                candidate=candidate,
                config=config,
                current_system_debt=current_system_debt,
                target_route_debt=float(t_metrics["service_debt"]),
                target_route_waiting=int(t_metrics["total_waiting"]),
                target_expected_arrivals_per_min=route_expected_arrivals_per_min.get(candidate.target_route_id, 3.0),
                donor_route_waiting=d_waiting,
                donor_route_avg_wait=d_avg_wait,
                donor_active_buses=d_count,
                donor_avg_occupancy=d_occ,
                donor_expected_arrivals_per_min=d_exp,
                urgency_multiplier=urgency_multiplier,
                forced_bad_test=forced_bad,
            )
            if rec.status == "APPROVED":
                approved_recs.append(rec)
            else:
                rejected_recs.append(rec)

        seq = 1

        if forced_bad_donor_route and target_routes:
            tgt = target_routes[0]
            if forced_bad_donor_route != tgt:
                d_buses = sorted(
                    buses_by_route.get(forced_bad_donor_route, []),
                    key=lambda b: b.occupancy_pct,
                    reverse=True,
                )
                if d_buses:
                    cand = CandidateAction(
                        tier=3,
                        action_type="FULL_REALLOCATION",
                        target_route_id=tgt,
                        donor_route_id=forced_bad_donor_route,
                        bus=d_buses[0],
                        deadhead_transfer_min=INTER_ROUTE_DEADHEAD_MIN.get((forced_bad_donor_route, tgt), 9.0),
                        remaining_peak_window_min=ROUTES_CATALOG[tgt].peak_window_remaining_min,
                    )
                    _evaluate(cand, seq, forced_bad=True)
                    seq += 1

        # TIER 1: Space Out Bunched Buses (headway < 2.0 min)
        for rid in target_routes:
            for bus in buses_by_route.get(rid, []):
                if bus.headway_prev_min < 2.0 and bus.hold_remaining_sec <= 0.0:
                    cand = CandidateAction(
                        tier=1,
                        action_type="BUNCHING_HOLD",
                        target_route_id=rid,
                        donor_route_id=None,
                        bus=bus,
                        deadhead_transfer_min=0.0,
                        remaining_peak_window_min=ROUTES_CATALOG[rid].peak_window_remaining_min,
                    )
                    _evaluate(cand, seq)
                    seq += 1

        # TIER 2: Quick Corridor Detour (500-CA bus <= 65% via Bellandur -> 500-D)
        for rid in target_routes:
            for donor_rid, tgt_rid, _up, detour_sid, _down, penalty_min in PARALLEL_DETOUR_CORRIDORS:
                if tgt_rid != rid:
                    continue
                if stop_metrics.get(detour_sid, {}).get("service_debt", 0.0) <= 10.0:
                    continue
                eligible = [
                    b
                    for b in buses_by_route.get(donor_rid, [])
                    if (b.occupancy_pct / 100.0) <= 0.65
                    and b.telemetry_status == "ONLINE"
                    and not b.etm_sync_warning
                    and not b.detour_active
                ]
                eligible.sort(key=lambda b: (0 if b.verified_spare_capacity else 1, b.occupancy_pct))
                if eligible:
                    cand = CandidateAction(
                        tier=2,
                        action_type="CORRIDOR_DETOUR",
                        target_route_id=rid,
                        donor_route_id=donor_rid,
                        bus=eligible[0],
                        deadhead_transfer_min=penalty_min,
                        remaining_peak_window_min=ROUTES_CATALOG[rid].peak_window_remaining_min,
                        detour_stop_id=detour_sid,
                        detour_stop_name=STOPS_CATALOG[detour_sid].name,
                        detour_penalty_min=penalty_min,
                    )
                    _evaluate(cand, seq)
                    seq += 1

        # TIER 3: Short-Turn Express & Full Swap
        for rid in target_routes:
            route_spec = ROUTES_CATALOG[rid]
            top_stops = sorted(
                route_spec.stop_ids,
                key=lambda sid: stop_metrics.get(sid, {}).get("service_debt", 0.0),
                reverse=True,
            )[:3]
            top_stop_names = [STOPS_CATALOG[sid].name for sid in top_stops]

            donor_routes = [
                d_rid
                for d_rid in ROUTES_CATALOG.keys()
                if d_rid != rid and len(buses_by_route.get(d_rid, [])) > 1
            ]
            donor_routes.sort(
                key=lambda d_rid: sum(b.occupancy_pct for b in buses_by_route[d_rid]) / max(1, len(buses_by_route[d_rid]))
            )

            for d_rid in donor_routes:
                d_buses = list(buses_by_route[d_rid])
                # Prefer online, verified spare capacity, lowest occupancy
                d_buses.sort(
                    key=lambda b: (
                        0 if (b.telemetry_status == "ONLINE" and not b.etm_sync_warning) else 1,
                        0 if b.verified_spare_capacity else 1,
                        b.occupancy_pct,
                    )
                )
                if not d_buses:
                    continue
                bus = d_buses[0]
                deadhead = INTER_ROUTE_DEADHEAD_MIN.get((d_rid, rid), 8.5)

                cand_st = CandidateAction(
                    tier=3,
                    action_type="SHORT_TURN_EXPRESS",
                    target_route_id=rid,
                    donor_route_id=d_rid,
                    bus=bus,
                    deadhead_transfer_min=deadhead,
                    remaining_peak_window_min=route_spec.peak_window_remaining_min,
                    short_turn_stop_ids=top_stops,
                    short_turn_stop_names=top_stop_names,
                )
                _evaluate(cand_st, seq)
                seq += 1

                cand_full = CandidateAction(
                    tier=3,
                    action_type="FULL_REALLOCATION",
                    target_route_id=rid,
                    donor_route_id=d_rid,
                    bus=bus,
                    deadhead_transfer_min=deadhead,
                    remaining_peak_window_min=route_spec.peak_window_remaining_min,
                )
                _evaluate(cand_full, seq)
                seq += 1

        approved_recs.sort(key=lambda r: (r.tier, -r.debt_reduction))
        return approved_recs, rejected_recs
