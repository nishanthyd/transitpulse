from __future__ import annotations

import heapq
from dataclasses import dataclass, field
from typing import Dict, List, Literal, Tuple

from models import PassengerCategory, SimulationConfig


@dataclass(order=True)
class QueuedPassenger:
    """
    Priority-ordered passenger in stop queue Q_r(t).
    heapq pops smallest tuple first: senior (0) -> student (1) -> regular (2),
    then earliest arrival_sec (longest wait) first.
    """

    sort_key: Tuple[int, float, int]
    passenger_id: int = field(compare=False)
    category: PassengerCategory = field(compare=False)
    route_id: str = field(compare=False)
    stop_id: str = field(compare=False)
    arrival_sec: float = field(compare=False)
    wait_minutes: float = field(default=0.0, compare=False)


CATEGORY_PRIORITY_RANK: Dict[PassengerCategory, int] = {
    "senior": 0,
    "student": 1,
    "regular": 2,
}


class ServiceDebtEngine:
    """
    Continuous-time Weighted Service Debt Engine:
        SD_r(t) = U(t) * sum(alpha_i * w_i(t) for i in Q_r(t))
    Advances w_i(t) by dt_sec / 60.0 on each physics sub-step (no double-counting).
    """

    def __init__(self, config: SimulationConfig) -> None:
        self.config = config
        self._next_passenger_id = 1
        self.stop_queues: Dict[str, List[QueuedPassenger]] = {}
        self.total_boarded_by_cat: Dict[PassengerCategory, int] = {
            "senior": 0,
            "student": 0,
            "regular": 0,
        }
        self.total_arrived_by_cat: Dict[PassengerCategory, int] = {
            "senior": 0,
            "student": 0,
            "regular": 0,
        }
        self.denied_boardings_by_route: Dict[str, int] = {}

    def update_config(self, config: SimulationConfig) -> None:
        self.config = config

    def get_category_weight(self, category: PassengerCategory) -> float:
        if category == "senior":
            return self.config.senior_weight
        if category == "student":
            return self.config.student_weight
        return self.config.regular_weight

    def get_context_urgency(self) -> float:
        if self.config.last_bus_mode:
            return 2.5
        if self.config.weather_mode == "heavy_rain":
            return 1.5
        return 1.0

    def add_arrivals(
        self,
        stop_id: str,
        route_id: str,
        sim_time_sec: float,
        counts: Dict[PassengerCategory, int],
        initial_wait_min: float = 0.0,
    ) -> None:
        heap = self.stop_queues.setdefault(stop_id, [])
        for category in ("senior", "student", "regular"):
            n = int(counts.get(category, 0))
            for _ in range(n):
                pid = self._next_passenger_id
                self._next_passenger_id += 1
                rank = CATEGORY_PRIORITY_RANK[category]
                item = QueuedPassenger(
                    sort_key=(rank, sim_time_sec - initial_wait_min * 60.0, pid),
                    passenger_id=pid,
                    category=category,
                    route_id=route_id,
                    stop_id=stop_id,
                    arrival_sec=sim_time_sec,
                    wait_minutes=initial_wait_min,
                )
                heapq.heappush(heap, item)
                self.total_arrived_by_cat[category] += 1

    def advance_wait_times(self, dt_sec: float) -> None:
        dt_min = dt_sec / 60.0
        for heap in self.stop_queues.values():
            for passenger in heap:
                passenger.wait_minutes += dt_min

    def board_bus(
        self,
        stop_id: str,
        route_id: str,
        available_seats: int,
        mode: Literal["weighted", "fifo"] = "weighted",
    ) -> Dict[str, int]:
        heap = self.stop_queues.get(stop_id, [])
        if not heap:
            return {"boarded": 0, "senior": 0, "student": 0, "regular": 0, "left_behind": 0}

        route_candidates: List[QueuedPassenger] = []
        other_riders: List[QueuedPassenger] = []
        for p in heap:
            if p.route_id == route_id:
                route_candidates.append(p)
            else:
                other_riders.append(p)

        if not route_candidates:
            return {"boarded": 0, "senior": 0, "student": 0, "regular": 0, "left_behind": 0}

        if mode == "weighted":
            heapq.heapify(route_candidates)
        else:
            route_candidates.sort(key=lambda p: (p.arrival_sec, p.passenger_id))

        boarded_counts = {"boarded": 0, "senior": 0, "student": 0, "regular": 0, "left_behind": 0}
        seats = max(0, available_seats)

        if mode == "weighted":
            while seats > 0 and route_candidates:
                p = heapq.heappop(route_candidates)
                boarded_counts["boarded"] += 1
                boarded_counts[p.category] += 1
                self.total_boarded_by_cat[p.category] += 1
                seats -= 1
            remaining = route_candidates
        else:
            to_board = route_candidates[:seats]
            remaining = route_candidates[seats:]
            for p in to_board:
                boarded_counts["boarded"] += 1
                boarded_counts[p.category] += 1
                self.total_boarded_by_cat[p.category] += 1

        left_behind = len(remaining)
        boarded_counts["left_behind"] = left_behind
        if left_behind > 0:
            self.denied_boardings_by_route[route_id] = (
                self.denied_boardings_by_route.get(route_id, 0) + left_behind
            )

        merged = other_riders + remaining
        heapq.heapify(merged)
        self.stop_queues[stop_id] = merged
        return boarded_counts

    def compute_stop_metrics(self, stop_id: str) -> Dict[str, float]:
        heap = self.stop_queues.get(stop_id, [])
        urgency = self.get_context_urgency()
        total = len(heap)
        if total == 0:
            return {
                "queue_total": 0,
                "queue_senior": 0,
                "queue_student": 0,
                "queue_regular": 0,
                "service_debt": 0.0,
                "avg_wait_min": 0.0,
                "max_wait_min": 0.0,
            }

        senior = sum(1 for p in heap if p.category == "senior")
        student = sum(1 for p in heap if p.category == "student")
        regular = total - senior - student
        debt_sum = sum(self.get_category_weight(p.category) * p.wait_minutes for p in heap)
        waits = [p.wait_minutes for p in heap]
        return {
            "queue_total": total,
            "queue_senior": senior,
            "queue_student": student,
            "queue_regular": regular,
            "service_debt": round(urgency * debt_sum, 2),
            "avg_wait_min": round(sum(waits) / total, 2),
            "max_wait_min": round(max(waits), 2),
        }

    def compute_route_metrics(self, route_id: str) -> Dict[str, float]:
        urgency = self.get_context_urgency()
        riders = [
            p
            for heap in self.stop_queues.values()
            for p in heap
            if p.route_id == route_id
        ]
        total = len(riders)
        if total == 0:
            return {
                "total_waiting": 0,
                "senior_waiting": 0,
                "student_waiting": 0,
                "regular_waiting": 0,
                "service_debt": 0.0,
                "avg_wait_min": 0.0,
                "max_wait_min": 0.0,
                "denied_boardings_total": self.denied_boardings_by_route.get(route_id, 0),
            }

        senior = sum(1 for p in riders if p.category == "senior")
        student = sum(1 for p in riders if p.category == "student")
        regular = total - senior - student
        debt = urgency * sum(self.get_category_weight(p.category) * p.wait_minutes for p in riders)
        waits = [p.wait_minutes for p in riders]
        return {
            "total_waiting": total,
            "senior_waiting": senior,
            "student_waiting": student,
            "regular_waiting": regular,
            "service_debt": round(debt, 2),
            "avg_wait_min": round(sum(waits) / total, 2),
            "max_wait_min": round(max(waits), 2),
            "denied_boardings_total": self.denied_boardings_by_route.get(route_id, 0),
        }

    def compute_system_summary(self) -> Dict[str, float]:
        urgency = self.get_context_urgency()
        all_riders = [p for heap in self.stop_queues.values() for p in heap]
        total_waiting = len(all_riders)
        priority_waiting = sum(1 for p in all_riders if p.category in ("senior", "student"))
        total_debt = urgency * sum(
            self.get_category_weight(p.category) * p.wait_minutes for p in all_riders
        )
        avg_wait = (
            sum(p.wait_minutes for p in all_riders) / total_waiting if total_waiting > 0 else 0.0
        )
        max_wait = max((p.wait_minutes for p in all_riders), default=0.0)

        priority_arrived = (
            self.total_arrived_by_cat["senior"] + self.total_arrived_by_cat["student"]
        )
        priority_boarded = (
            self.total_boarded_by_cat["senior"] + self.total_boarded_by_cat["student"]
        )
        priority_rescue_pct = (
            (priority_boarded / priority_arrived) * 100.0 if priority_arrived > 0 else 100.0
        )

        return {
            "total_service_debt": round(total_debt, 2),
            "total_waiting": total_waiting,
            "priority_riders_waiting": priority_waiting,
            "avg_wait_min": round(avg_wait, 2),
            "max_passenger_wait_min": round(max_wait, 2),
            "priority_rescue_rate_pct": round(priority_rescue_pct, 1),
            "denied_boardings_total": sum(self.denied_boardings_by_route.values()),
        }
