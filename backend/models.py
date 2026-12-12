from __future__ import annotations

from typing import Dict, List, Literal, Optional, Tuple
from pydantic import BaseModel, Field


PassengerCategory = Literal["senior", "student", "regular"]
WeatherMode = Literal["normal", "heavy_rain"]
OperationMode = Literal["auto", "manual"]
TelemetryStatus = Literal["ONLINE", "TELEMETRY_STALE"]
ActionType = Literal[
    "BUNCHING_HOLD",
    "CORRIDOR_DETOUR",
    "SHORT_TURN_EXPRESS",
    "FULL_REALLOCATION",
]
RecStatus = Literal["APPROVED", "REJECTED", "EXECUTED", "OPERATOR_REJECTED"]


class SimulationConfig(BaseModel):
    senior_weight: float = Field(default=2.0, ge=1.0, le=5.0)
    student_weight: float = Field(default=1.25, ge=1.0, le=3.0)
    regular_weight: float = Field(default=1.0, ge=0.5, le=2.0)
    max_donor_occupancy: float = Field(default=0.85, ge=0.50, le=0.98)
    max_donor_wait_increase: float = Field(default=0.10, ge=0.01, le=0.50)
    wait_threshold_min: float = Field(default=15.0, ge=5.0, le=60.0)
    weather_mode: WeatherMode = "normal"
    last_bus_mode: bool = False


class StopSnapshot(BaseModel):
    stop_id: str
    name: str
    lat: float
    lon: float
    routes: List[str]
    is_hub: bool = False
    queue_total: int = 0
    queue_senior: int = 0
    queue_student: int = 0
    queue_regular: int = 0
    service_debt: float = 0.0
    avg_wait_min: float = 0.0
    max_wait_min: float = 0.0
    expected_arrivals_per_min: float = 0.0
    inferred_left_behind: int = 0


class BusSnapshot(BaseModel):
    bus_id: str
    route_id: str
    original_route_id: str
    segment_idx: int
    segment_progress: float
    current_stop_id: str
    current_stop_name: str
    next_stop_id: str
    next_stop_name: str
    lat: float
    lon: float
    dead_reckoned_lat: Optional[float] = None
    dead_reckoned_lon: Optional[float] = None
    heading_deg: float = 0.0
    speed_kmh: float = 24.0
    capacity: int = 60
    paid_tickets: int = 0
    zero_value_shakti_tickets: int = 0
    pass_taps: int = 0
    total_etm_load: int = 0
    true_onboard: int = 0
    occupancy_pct: float = 0.0
    dwell_sec: float = 0.0
    dwell_remaining_sec: float = 0.0
    is_dwelling: bool = False
    new_etm_tickets_last_stop: int = 0
    reported_crowded: bool = False
    verified_spare_capacity: bool = False
    etm_sync_warning: bool = False
    telemetry_status: TelemetryStatus = "ONLINE"
    last_heartbeat_age_sec: float = 0.0
    status_badge: Optional[str] = None
    hold_remaining_sec: float = 0.0
    detour_active: bool = False
    detour_stop_id: Optional[str] = None
    detour_path_coords: Optional[List[Tuple[float, float]]] = None
    short_turn_stops: Optional[List[str]] = None
    headway_prev_min: float = 10.0


class RouteSnapshot(BaseModel):
    route_id: str
    name: str
    color: str
    stops: List[str]
    stop_names: List[str]
    polyline_coords: List[Tuple[float, float]]
    active_buses: int
    avg_occupancy_pct: float
    total_waiting: int
    senior_waiting: int
    student_waiting: int
    regular_waiting: int
    service_debt: float
    avg_wait_min: float
    max_wait_min: float
    denied_boardings_total: int
    health_status: Literal["healthy", "strained", "critical"]


class TelemetryPacket(BaseModel):
    packet_id: str
    sim_time_sec: float
    sim_time_label: str
    topic: str
    bus_id: str
    route_id: str
    event_type: Literal[
        "BUS_FULL",
        "DWELL_ANOMALY_40S",
        "HEADWAY_ALERT",
        "ETM_MISMATCH",
        "DEAD_ZONE_RECOVERY",
        "HEARTBEAT_PING",
        "SPOOF_REJECTED",
    ]
    hmac_signature: str
    hmac_verified: bool
    payload: Dict[str, object]


class ConstraintCheck(BaseModel):
    rule: str
    label: str
    actual_value: str
    threshold_value: str
    passed: bool


class Recommendation(BaseModel):
    rec_id: str
    sim_time_sec: float
    tier: int
    action_type: ActionType
    target_route_id: str
    donor_route_id: Optional[str] = None
    bus_id: str
    detour_stop_id: Optional[str] = None
    detour_stop_name: Optional[str] = None
    short_turn_stop_names: Optional[List[str]] = None
    status: RecStatus
    current_system_debt: float
    projected_system_debt: float
    debt_reduction: float
    debt_reduction_pct: float
    donor_current_occupancy_pct: float
    donor_projected_occupancy_pct: float
    donor_wait_delta_pct: float
    deadhead_transfer_min: float
    remaining_peak_window_min: float
    constraint_checks: List[ConstraintCheck]
    rejection_reason: Optional[str] = None
    explanation: str
    operator_decision: Optional[Literal["APPROVED", "REJECTED"]] = None
    operator_reason: Optional[str] = None


class WorldMetrics(BaseModel):
    total_service_debt: float
    total_waiting: int
    priority_riders_waiting: int
    avg_wait_min: float
    max_passenger_wait_min: float
    priority_rescue_rate_pct: float
    denied_boardings_total: int
    active_fleet_count: int
    routes: List[RouteSnapshot]


class HistoryPoint(BaseModel):
    sim_time_sec: float
    sim_time_label: str
    baseline_debt: float
    transitpulse_debt: float
    baseline_avg_wait: float
    transitpulse_avg_wait: float
    baseline_max_wait: float
    transitpulse_max_wait: float
    baseline_priority_rescue_pct: float
    transitpulse_priority_rescue_pct: float


class AuditLogEntry(BaseModel):
    id: int
    run_id: str
    sim_time_sec: float
    sim_time_label: str
    rec_id: str
    action_type: str
    target_route_id: str
    donor_route_id: Optional[str]
    bus_id: str
    solver_status: str
    operator_decision: str
    operator_reason: Optional[str]
    explanation: str
    created_at: str


class SimulationState(BaseModel):
    run_id: str
    sim_time_sec: float
    sim_time_label: str
    is_playing: bool
    speed_multiplier: int
    operation_mode: OperationMode
    urgency_multiplier: float
    active_chaos_flags: List[str]
    dead_zone_active: bool
    config: SimulationConfig
    fleet_total: int
    baseline_world: WorldMetrics
    transitpulse_world: WorldMetrics
    stops: List[StopSnapshot]
    buses: List[BusSnapshot]
    baseline_buses: List[BusSnapshot]
    recommendations: List[Recommendation]
    rejected_recommendations: List[Recommendation]
    telemetry_feed: List[TelemetryPacket]
    history: List[HistoryPoint]
    audit_log: List[AuditLogEntry]
    alerts: List[str]


class ControlRequest(BaseModel):
    action: Literal["play", "pause", "toggle_play", "set_speed", "step", "reset", "set_mode"]
    speed_multiplier: Optional[Literal[1, 5, 15]] = None
    step_minutes: float = 1.0
    operation_mode: Optional[OperationMode] = None
    config: Optional[SimulationConfig] = None


class DecisionRequest(BaseModel):
    decision: Literal["APPROVE", "REJECT"]
    reason: Optional[str] = None


class DecisionResponse(BaseModel):
    rec_id: str
    decision: Literal["APPROVE", "REJECT"]
    message: str
    state: SimulationState
