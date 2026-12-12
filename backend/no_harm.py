from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from models import (
    ActionType,
    BusSnapshot,
    ConstraintCheck,
    Recommendation,
    SimulationConfig,
)


@dataclass
class CandidateAction:
    tier: int
    action_type: ActionType
    target_route_id: str
    donor_route_id: Optional[str]
    bus: BusSnapshot
    deadhead_transfer_min: float
    remaining_peak_window_min: float
    detour_stop_id: Optional[str] = None
    detour_stop_name: Optional[str] = None
    detour_penalty_min: float = 0.0
    short_turn_stop_ids: Optional[List[str]] = None
    short_turn_stop_names: Optional[List[str]] = None


class NoHarmValidator:
    """
    30-minute No-Harm Validation sandbox for Tier 1/2/3 recommendations.
    Mandatory checks for Tier 2 & Tier 3:
      1. Citywide Service Debt strictly decreases
      2. Donor route occupancy <= max_donor_occupancy (default 85%)
      3. Donor route avg wait increases <= max_donor_wait_increase (default 10%)
      4. Deadhead travel time < remaining peak rush window (Transfer-Time Decay)
      5. Donor bus signal is ONLINE & ETM load is verified (not TELEMETRY_STALE / ETM_SYNC_WARNING)
    """

    HORIZON_MIN = 30.0

    def evaluate(
        self,
        rec_id: str,
        sim_time_sec: float,
        candidate: CandidateAction,
        config: SimulationConfig,
        current_system_debt: float,
        target_route_debt: float,
        target_route_waiting: int,
        target_expected_arrivals_per_min: float,
        donor_route_waiting: int,
        donor_route_avg_wait: float,
        donor_active_buses: int,
        donor_avg_occupancy: float,
        donor_expected_arrivals_per_min: float,
        urgency_multiplier: float,
        forced_bad_test: bool = False,
    ) -> Recommendation:
        bus = candidate.bus
        checks: List[ConstraintCheck] = []
        rejection_reasons: List[str] = []
        has_donor = candidate.donor_route_id is not None

        # Signal & ETM integrity check
        signal_ok = True
        if has_donor:
            if bus.telemetry_status != "ONLINE":
                signal_ok = False
                rejection_reasons.append(
                    f"Blocked: Donor bus {bus.bus_id} signal is TELEMETRY_STALE (silent {bus.last_heartbeat_age_sec:.0f}s > 90s)"
                )
            if bus.etm_sync_warning:
                signal_ok = False
                rejection_reasons.append(
                    f"Blocked: Donor bus {bus.bus_id} has ETM_SYNC_WARNING (ticket load unreliable)"
                )

        if candidate.action_type == "BUNCHING_HOLD":
            effective_relief_ratio = 0.24 if target_route_debt > 0 else 0.0
            debt_reduction = round(
                min(target_route_debt * effective_relief_ratio, max(45.0, target_route_debt * 0.28)),
                2,
            )
            projected_debt = round(max(0.0, current_system_debt - debt_reduction), 2)
            donor_current_occ_pct = round(bus.occupancy_pct, 1)
            donor_proj_occ_pct = donor_current_occ_pct
            donor_wait_delta_pct = 0.0
            deadhead_min = 0.0

        elif candidate.action_type == "CORRIDOR_DETOUR":
            spare_seats = max(0, bus.capacity - bus.total_etm_load)
            relief_riders = min(max(4, target_route_waiting), max(6, spare_seats))
            avg_target_wait_est = (
                target_route_debt / max(1.0, target_route_waiting * urgency_multiplier)
                if target_route_waiting > 0
                else 8.0
            )
            debt_reduction = round(
                relief_riders * max(5.0, avg_target_wait_est) * urgency_multiplier * 1.15,
                2,
            )
            donor_current_occ_pct = round(donor_avg_occupancy * 100.0, 1)
            extra_donor_wait_min = (candidate.detour_penalty_min * 0.5) / max(1, donor_active_buses)
            base_wait = max(11.5, donor_route_avg_wait)
            donor_wait_delta_pct = round((extra_donor_wait_min / base_wait) * 100.0, 1)
            onboard_delay_factor = candidate.detour_penalty_min / 60.0
            donor_proj_occ = min(
                0.99,
                donor_avg_occupancy
                + (donor_expected_arrivals_per_min * 5.0 * onboard_delay_factor * 0.35) / max(1, bus.capacity),
            )
            donor_proj_occ_pct = round(donor_proj_occ * 100.0, 1)
            projected_debt = round(max(0.0, current_system_debt - debt_reduction), 2)
            deadhead_min = round(candidate.deadhead_transfer_min, 1)

        else:
            # Tier 3: SHORT_TURN_EXPRESS / FULL_REALLOCATION
            remaining_buses = max(1, donor_active_buses - 1)
            capacity_reduction_factor = donor_active_buses / remaining_buses

            effective_window = max(0.0, self.HORIZON_MIN - candidate.deadhead_transfer_min)
            window_fraction = effective_window / self.HORIZON_MIN
            trips_factor = 1.35 if candidate.action_type == "SHORT_TURN_EXPRESS" else 1.0

            seats_available_for_target = bus.capacity * trips_factor * window_fraction
            target_served = min(
                target_route_waiting + target_expected_arrivals_per_min * 10.0,
                seats_available_for_target,
            )
            avg_target_wait_est = (
                target_route_debt / max(1.0, target_route_waiting * urgency_multiplier)
                if target_route_waiting > 0
                else 9.0
            )
            target_debt_saved = target_served * max(6.0, avg_target_wait_est) * urgency_multiplier

            donor_current_occ_pct = round(donor_avg_occupancy * 100.0, 1)
            donor_proj_occ = min(0.99, donor_avg_occupancy * capacity_reduction_factor)
            if forced_bad_test:
                donor_proj_occ = max(donor_proj_occ, min(0.96, donor_avg_occupancy * 1.12))
            donor_proj_occ_pct = round(donor_proj_occ * 100.0, 1)

            base_donor_wait = max(10.0, donor_route_avg_wait)
            added_headway_wait = (
                (capacity_reduction_factor - 1.0)
                * base_donor_wait
                * (0.14 + 0.36 * donor_avg_occupancy)
            )
            donor_wait_delta_pct = round((added_headway_wait / base_donor_wait) * 100.0, 1)

            donor_new_debt = (
                donor_expected_arrivals_per_min
                * 5.0
                * max(0.0, donor_proj_occ - 0.72)
                * 15.0
                * urgency_multiplier
            )
            net_delta = target_debt_saved - donor_new_debt
            projected_debt = round(max(0.0, current_system_debt - net_delta), 2)
            deadhead_min = round(candidate.deadhead_transfer_min, 1)

        debt_reduction = round(current_system_debt - projected_debt, 2)
        debt_reduction_pct = (
            round((debt_reduction / current_system_debt) * 100.0, 1)
            if current_system_debt > 0
            else 0.0
        )

        # Rule 1: Net Debt Reduction
        rule1_pass = projected_debt < current_system_debt
        checks.append(
            ConstraintCheck(
                rule="NET_DEBT_REDUCTION",
                label="City Waiting Burden",
                actual_value=f"{projected_debt:.0f} (< {current_system_debt:.0f})",
                threshold_value="Must drop",
                passed=rule1_pass,
            )
        )
        if not rule1_pass:
            rejection_reasons.append(
                f"Blocked: Total waiting burden would not drop ({projected_debt:.0f} vs {current_system_debt:.0f})"
            )

        # Rule 2: Donor Occupancy <= max_donor_occupancy (85%)
        max_occ_pct = round(config.max_donor_occupancy * 100.0, 1)
        rule2_pass = True if not has_donor else (donor_proj_occ_pct <= max_occ_pct)
        checks.append(
            ConstraintCheck(
                rule="DONOR_OCCUPANCY_CAP",
                label="Helper Route Load",
                actual_value=f"{donor_proj_occ_pct:.0f}% full" if has_donor else "0% impact",
                threshold_value=f"<= {max_occ_pct:.0f}%",
                passed=rule2_pass,
            )
        )
        if not rule2_pass and has_donor:
            rejection_reasons.append(
                f"Blocked: Pulling a bus from {candidate.donor_route_id} pushes it to {donor_proj_occ_pct:.1f}% full (above {max_occ_pct:.0f}% limit)"
            )

        # Rule 3: Donor Wait Delta <= max_donor_wait_increase (10%)
        max_wait_pct = round(config.max_donor_wait_increase * 100.0, 1)
        rule3_pass = True if not has_donor else (donor_wait_delta_pct <= max_wait_pct)
        checks.append(
            ConstraintCheck(
                rule="DONOR_WAIT_CAP",
                label="Helper Wait Impact",
                actual_value=f"+{donor_wait_delta_pct:.1f}%" if has_donor else "+0.0%",
                threshold_value=f"<= +{max_wait_pct:.0f}%",
                passed=rule3_pass,
            )
        )
        if not rule3_pass and has_donor:
            rejection_reasons.append(
                f"Blocked: {candidate.donor_route_id} wait times would rise +{donor_wait_delta_pct:.1f}% (above +{max_wait_pct:.0f}% limit)"
            )

        # Rule 4: Transfer-Time Decay
        peak_win = round(candidate.remaining_peak_window_min, 1)
        rule4_pass = deadhead_min < peak_win
        checks.append(
            ConstraintCheck(
                rule="TRANSFER_TIME_DECAY",
                label="Travel vs Rush Window",
                actual_value=f"{deadhead_min:.0f}m",
                threshold_value=f"< {peak_win:.0f}m rush",
                passed=rule4_pass,
            )
        )
        if not rule4_pass:
            rejection_reasons.append(
                f"Blocked: Travel time ({deadhead_min:.1f}m) outlasts remaining rush window ({peak_win:.0f}m)"
            )

        # Rule 5: Signal Health
        if has_donor:
            checks.append(
                ConstraintCheck(
                    rule="TELEMETRY_ONLINE",
                    label="Bus Signal Health",
                    actual_value=bus.telemetry_status if not bus.etm_sync_warning else "ETM_WARN",
                    threshold_value="ONLINE",
                    passed=signal_ok,
                )
            )

        all_passed = (
            signal_ok and rule1_pass and rule2_pass and rule3_pass and rule4_pass
        )
        status = "APPROVED" if all_passed else "REJECTED"
        rejection_reason = " | ".join(rejection_reasons) if rejection_reasons else None

        explanation = self._build_plain_english_explanation(
            candidate=candidate,
            status=status,
            debt_reduction=debt_reduction,
            debt_reduction_pct=debt_reduction_pct,
            donor_proj_occ_pct=donor_proj_occ_pct,
            donor_wait_delta_pct=donor_wait_delta_pct,
            deadhead_min=deadhead_min,
            peak_win=peak_win,
            rejection_reason=rejection_reason,
        )

        return Recommendation(
            rec_id=rec_id,
            sim_time_sec=round(sim_time_sec, 1),
            tier=candidate.tier,
            action_type=candidate.action_type,
            target_route_id=candidate.target_route_id,
            donor_route_id=candidate.donor_route_id,
            bus_id=bus.bus_id,
            detour_stop_id=candidate.detour_stop_id,
            detour_stop_name=candidate.detour_stop_name,
            short_turn_stop_names=candidate.short_turn_stop_names,
            status=status,
            current_system_debt=round(current_system_debt, 2),
            projected_system_debt=projected_debt,
            debt_reduction=debt_reduction,
            debt_reduction_pct=debt_reduction_pct,
            donor_current_occupancy_pct=donor_current_occ_pct,
            donor_projected_occupancy_pct=donor_proj_occ_pct,
            donor_wait_delta_pct=donor_wait_delta_pct,
            deadhead_transfer_min=deadhead_min,
            remaining_peak_window_min=peak_win,
            constraint_checks=checks,
            rejection_reason=rejection_reason,
            explanation=explanation,
        )

    @staticmethod
    def _build_plain_english_explanation(
        candidate: CandidateAction,
        status: str,
        debt_reduction: float,
        debt_reduction_pct: float,
        donor_proj_occ_pct: float,
        donor_wait_delta_pct: float,
        deadhead_min: float,
        peak_win: float,
        rejection_reason: Optional[str],
    ) -> str:
        bus_id = candidate.bus.bus_id
        target = candidate.target_route_id
        donor = candidate.donor_route_id

        if status == "REJECTED":
            return f"Blocked moving {bus_id} from {donor} to {target}: {rejection_reason}."

        if candidate.action_type == "BUNCHING_HOLD":
            return (
                f"Hold bus {bus_id} on {target} for 3 minutes so bunched buses space out "
                f"(gap is {candidate.bus.headway_prev_min:.1f}m < 2.0m). Cuts city waiting burden by "
                f"{debt_reduction:.0f} ({debt_reduction_pct:.1f}%) without touching any other route."
            )

        if candidate.action_type == "CORRIDOR_DETOUR":
            stop_label = candidate.detour_stop_name or candidate.detour_stop_id
            return (
                f"Detour under-loaded bus {bus_id} on {donor} via {stop_label} to pick up stranded {target} riders "
                f"while keeping all {donor} stops served. Cuts burden by {debt_reduction:.0f} ({debt_reduction_pct:.1f}%); "
                f"{donor} stays {donor_proj_occ_pct:.0f}% full (+{donor_wait_delta_pct:.1f}% wait, {deadhead_min:.0f}m detour)."
            )

        if candidate.action_type == "SHORT_TURN_EXPRESS":
            stops_txt = ", ".join(candidate.short_turn_stop_names or [])
            return (
                f"Send helper bus {bus_id} from {donor} to loop across the busiest {target} stops ({stops_txt}). "
                f"Cuts burden by {debt_reduction:.0f} ({debt_reduction_pct:.1f}%); {donor} stays {donor_proj_occ_pct:.0f}% full "
                f"(+{donor_wait_delta_pct:.1f}% wait, {deadhead_min:.0f}m transfer < {peak_win:.0f}m rush)."
            )

        return (
            f"Reassign bus {bus_id} from {donor} to {target}. Cuts burden by {debt_reduction:.0f} ({debt_reduction_pct:.1f}%); "
            f"{donor} stays {donor_proj_occ_pct:.0f}% full (+{donor_wait_delta_pct:.1f}% wait, {deadhead_min:.0f}m transfer)."
        )
