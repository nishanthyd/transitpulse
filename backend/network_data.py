from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Tuple
import numpy as np
import pandas as pd


@dataclass(frozen=True)
class StopSpec:
    stop_id: str
    name: str
    lat: float
    lon: float
    base_arrivals_per_min: float
    senior_share: float
    student_share: float
    is_hub: bool = False


@dataclass(frozen=True)
class RouteSpec:
    route_id: str
    name: str
    color: str
    stop_ids: List[str]
    segment_km: List[float]
    base_speed_kmh: List[float]
    peak_window_remaining_min: float = 35.0


# 25 real Bengaluru BMTC stops across the 5 overlapping corridors
STOPS_CATALOG: Dict[str, StopSpec] = {
    "SLK": StopSpec("SLK", "Central Silk Board", 12.9177, 77.6238, 2.8, 0.14, 0.22, is_hub=True),
    "HSR": StopSpec("HSR", "HSR Layout BDA", 12.9121, 77.6446, 2.5, 0.19, 0.24, is_hub=True),
    "AGR": StopSpec("AGR", "Agara Junction", 12.9225, 77.6495, 2.1, 0.21, 0.20, is_hub=False),
    "IBL": StopSpec("IBL", "Iblur Junction", 12.9218, 77.6650, 2.0, 0.16, 0.19, is_hub=False),
    "BLD": StopSpec("BLD", "Bellandur", 12.9279, 77.6762, 3.2, 0.16, 0.22, is_hub=True),
    "ECO": StopSpec("ECO", "Ecospace", 12.9285, 77.6845, 2.9, 0.11, 0.18, is_hub=True),
    "MRT": StopSpec("MRT", "Marathahalli Bridge", 12.9592, 77.6974, 3.3, 0.13, 0.20, is_hub=True),
    "DDK": StopSpec("DDK", "Doddanekkundi", 12.9718, 77.6935, 1.9, 0.14, 0.20, is_hub=False),
    "TNF": StopSpec("TNF", "Tin Factory", 12.9964, 77.6695, 2.4, 0.15, 0.23, is_hub=True),
    "KRM": StopSpec("KRM", "Koramangala Water Tank", 12.9352, 77.6245, 1.6, 0.13, 0.28, is_hub=True),
    "DML": StopSpec("DML", "Domlur Flyover", 12.9610, 77.6387, 1.8, 0.16, 0.22, is_hub=True),
    "HAL": StopSpec("HAL", "HAL Old Airport", 12.9585, 77.6650, 1.4, 0.18, 0.16, is_hub=False),
    "MAJ": StopSpec("MAJ", "Majestic", 12.9767, 77.5713, 2.7, 0.20, 0.24, is_hub=True),
    "RCH": StopSpec("RCH", "Richmond Circle", 12.9660, 77.5960, 1.6, 0.19, 0.21, is_hub=False),
    "TRN": StopSpec("TRN", "Trinity Circle", 12.9732, 77.6194, 1.5, 0.17, 0.20, is_hub=False),
    "KND": StopSpec("KND", "Kundalahalli", 12.9675, 77.7160, 1.9, 0.11, 0.19, is_hub=False),
    "BRK": StopSpec("BRK", "Brookefield", 12.9647, 77.7280, 1.7, 0.12, 0.19, is_hub=False),
    "ITP": StopSpec("ITP", "ITPL Whitefield", 12.9850, 77.7366, 2.3, 0.09, 0.20, is_hub=True),
    "BSK": StopSpec("BSK", "Banashankari", 12.9255, 77.5468, 2.2, 0.23, 0.25, is_hub=True),
    "JPN": StopSpec("JPN", "JP Nagar 6th Phase", 12.9063, 77.5780, 1.8, 0.21, 0.24, is_hub=False),
    "JYD": StopSpec("JYD", "Jayadeva", 12.9165, 77.5998, 2.1, 0.19, 0.24, is_hub=True),
    "BTM": StopSpec("BTM", "BTM Layout", 12.9166, 77.6115, 2.3, 0.15, 0.28, is_hub=False),
    "JYN": StopSpec("JYN", "Jayanagar 4th Block", 12.9295, 77.5838, 1.6, 0.24, 0.22, is_hub=False),
    "ULS": StopSpec("ULS", "Ulsoor", 12.9805, 77.6286, 1.2, 0.22, 0.18, is_hub=False),
    "IND": StopSpec("IND", "Indiranagar", 12.9784, 77.6408, 1.7, 0.15, 0.23, is_hub=True),
}


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return max(0.8, 2 * r * math.asin(math.sqrt(a)) * 1.25)  # 1.25x road curvature factor


def _build_route(
    route_id: str,
    name: str,
    color: str,
    stop_ids: List[str],
    speeds: List[float],
    peak_window: float,
) -> RouteSpec:
    segs: List[float] = []
    for i in range(len(stop_ids)):
        s1 = STOPS_CATALOG[stop_ids[i]]
        s2 = STOPS_CATALOG[stop_ids[(i + 1) % len(stop_ids)]]
        segs.append(round(_haversine_km(s1.lat, s1.lon, s2.lat, s2.lon), 2))
    return RouteSpec(
        route_id=route_id,
        name=name,
        color=color,
        stop_ids=stop_ids,
        segment_km=segs,
        base_speed_kmh=speeds,
        peak_window_remaining_min=peak_window,
    )


ROUTES_CATALOG: Dict[str, RouteSpec] = {
    "500-D": _build_route(
        "500-D",
        "500-D · ORR Mainline (Silk Board → Tin Factory)",
        "#ef4444",
        ["SLK", "HSR", "AGR", "IBL", "BLD", "ECO", "MRT", "DDK", "TNF"],
        [20.0, 22.0, 19.0, 18.0, 19.0, 21.0, 22.0, 24.0, 23.0],
        35.0,
    ),
    "500-CA": _build_route(
        "500-CA",
        "500-CA · Parallel Relief (Silk Board → Tin Factory)",
        "#3b82f6",
        ["SLK", "KRM", "DML", "HAL", "MRT", "TNF"],
        [27.0, 28.0, 29.0, 26.0, 27.0, 28.0],
        32.0,
    ),
    "335-E": _build_route(
        "335-E",
        "335-E · East-West IT Corridor (Majestic → ITPL)",
        "#10b981",
        ["MAJ", "RCH", "TRN", "DML", "HAL", "MRT", "KND", "BRK", "ITP"],
        [23.0, 24.0, 25.0, 26.0, 22.0, 24.0, 23.0, 25.0, 24.0],
        30.0,
    ),
    "V-500C": _build_route(
        "V-500C",
        "V-500C · South-East Loop (Banashankari → Marathahalli)",
        "#f59e0b",
        ["BSK", "JPN", "JYD", "BTM", "SLK", "BLD", "MRT"],
        [25.0, 24.0, 23.0, 22.0, 20.0, 21.0, 24.0],
        34.0,
    ),
    "201-R": _build_route(
        "201-R",
        "201-R · Inner Cross-Link (Banashankari → Indiranagar)",
        "#8b5cf6",
        ["BSK", "JYN", "KRM", "DML", "ULS", "IND"],
        [27.0, 26.0, 28.0, 29.0, 28.0, 27.0],
        28.0,
    ),
}


ROUTE_DEMAND_MULTIPLIER: Dict[str, float] = {
    "500-D": 1.45,
    "500-CA": 0.50,
    "335-E": 0.96,
    "V-500C": 1.15,
    "201-R": 0.54,
}


# (donor_route, target_route, anchor_upstream, detour_stop, anchor_downstream, detour_penalty_min)
PARALLEL_DETOUR_CORRIDORS: List[Tuple[str, str, str, str, str, float]] = [
    ("500-CA", "500-D", "SLK", "BLD", "MRT", 4.0),
    ("500-CA", "500-D", "SLK", "HSR", "KRM", 3.5),
    ("500-CA", "V-500C", "SLK", "BLD", "MRT", 4.0),
]


INTER_ROUTE_DEADHEAD_MIN: Dict[Tuple[str, str], float] = {
    ("500-CA", "500-D"): 5.5,
    ("201-R", "500-D"): 8.5,
    ("335-E", "500-D"): 9.0,
    ("V-500C", "500-D"): 6.5,
    ("500-CA", "V-500C"): 7.0,
    ("201-R", "V-500C"): 8.0,
    ("335-E", "V-500C"): 11.0,
    ("500-CA", "335-E"): 8.0,
    ("201-R", "335-E"): 9.0,
}


def get_stop_routes_map() -> Dict[str, List[str]]:
    mapping: Dict[str, List[str]] = {sid: [] for sid in STOPS_CATALOG}
    for route_id, route in ROUTES_CATALOG.items():
        for sid in route.stop_ids:
            if route_id not in mapping[sid]:
                mapping[sid].append(route_id)
    return mapping


def generate_historical_training_data(seed: int = 42, days: int = 21) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows: List[Dict[str, float]] = []
    stops = list(STOPS_CATALOG.values())

    for day in range(days):
        is_weekend = 1 if (day % 7) in (5, 6) else 0
        for hour in range(6, 24):
            morning_peak = np.exp(-0.5 * ((hour - 8.5) / 1.4) ** 2)
            evening_peak = np.exp(-0.5 * ((hour - 18.5) / 1.6) ** 2)
            time_factor = 0.45 + 0.85 * max(morning_peak, evening_peak)
            if is_weekend:
                time_factor *= 0.72
            is_rain = 1 if rng.random() < 0.18 else 0
            rain_factor = 1.25 if is_rain else 1.0

            for idx, stop in enumerate(stops):
                expected = stop.base_arrivals_per_min * time_factor * rain_factor
                observed = max(0.3, rng.poisson(lam=max(0.5, expected * 5.0)) / 5.0)
                rows.append(
                    {
                        "stop_idx": float(idx),
                        "is_hub": 1.0 if stop.is_hub else 0.0,
                        "base_demand": stop.base_arrivals_per_min,
                        "hour": float(hour),
                        "is_weekend": float(is_weekend),
                        "is_rain": float(is_rain),
                        "arrivals_per_min": float(observed),
                    }
                )
    return pd.DataFrame(rows)


@dataclass
class InitialBusBlueprint:
    bus_id: str
    route_id: str
    segment_idx: int
    segment_progress: float
    initial_onboard: int


def create_initial_fleet() -> List[InitialBusBlueprint]:
    """Exactly 20 buses (4 per route), evenly staggered along their corridors."""
    fleet: List[InitialBusBlueprint] = []
    bus_num = 1
    initial_load = {
        "500-D": 44,
        "500-CA": 18,
        "335-E": 38,
        "V-500C": 34,
        "201-R": 19,
    }
    for route_id, route in ROUTES_CATALOG.items():
        n = len(route.stop_ids)
        for slot in range(4):
            seg_idx = int((slot * n) / 4) % n
            prog = ((slot * n) / 4.0) - int((slot * n) / 4.0)
            fleet.append(
                InitialBusBlueprint(
                    bus_id=f"KA-01-F-{1000 + bus_num}",
                    route_id=route_id,
                    segment_idx=seg_idx,
                    segment_progress=round(prog, 2),
                    initial_onboard=initial_load[route_id] + (slot % 3) * 2,
                )
            )
            bus_num += 1
    assert len(fleet) == 20
    return fleet


def split_etm_tickets(
    total_passengers: int,
    senior_share: float,
    student_share: float,
    rng: np.random.Generator,
) -> Tuple[int, int, int]:
    if total_passengers <= 0:
        return 0, 0, 0
    shakti_prob = 0.28
    pass_prob = min(0.42, senior_share * 0.4 + student_share * 0.85)
    paid_prob = max(0.15, 1.0 - shakti_prob - pass_prob)
    probs = np.array([paid_prob, shakti_prob, pass_prob], dtype=float)
    probs /= probs.sum()
    counts = rng.multinomial(total_passengers, probs)
    return int(counts[0]), int(counts[1]), int(counts[2])
