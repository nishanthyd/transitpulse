from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import Literal, Optional, Set

from fastapi import Body, FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import metro_fallback
import ml_router
import passenger_service as ps
from ml_admin_engine import AdminMLEngine


class LocateRequest(BaseModel):
    lat: Optional[float] = None
    lon: Optional[float] = None


class PassengerCreateRequest(BaseModel):
    passenger_label: str = ""
    priority_type: Literal["SENIOR", "STUDENT", "GENERAL"]
    origin_stop_id: str
    dest_stop_id: str
    request_mode: Literal["LIVE_GPS", "MANUAL_SELECT"] = "MANUAL_SELECT"


class RecommendationDecisionRequest(BaseModel):
    decision: Optional[str] = None
    action: Optional[str] = None


class WhatIfRequest(BaseModel):
    target_stop_id: str = "STP_BSG"


class BoardConfirmRequest(BaseModel):
    boarded: bool = True


class CrowdSurgeRequest(BaseModel):
    stop_id: Optional[str] = None
    dest_stop_id: Optional[str] = None


admin_engine = AdminMLEngine()
connected_clients: Set[WebSocket] = set()
_db_lock = asyncio.Lock()


def _build_ws_payload() -> dict:
    snap = ps.get_live_snapshot()
    overview = admin_engine.get_admin_overview()
    snap["recommendations"] = overview["recommendations"]
    snap["metrics"] = overview["kpis"]
    snap["metro_stations"] = metro_fallback.get_metro_catalog()
    snap["admin_overview"] = overview
    return snap


async def broadcast_live() -> None:
    if not connected_clients:
        return
    async with _db_lock:
        snapshot = _build_ws_payload()
    stale: list[WebSocket] = []
    for ws in list(connected_clients):
        try:
            await ws.send_json(snapshot)
        except Exception:
            stale.append(ws)
    for ws in stale:
        connected_clients.discard(ws)


async def queue_ticker_loop() -> None:
    """Every 1s: advance waiting timers, move buses smoothly & broadcast (never auto-spawn requests/recommendations)."""
    tick_count = 0
    while True:
        await asyncio.sleep(1.0)
        tick_count += 1
        async with _db_lock:
            ps.tick_waiting_queues()
            admin_engine.advance_buses_step(step_progress=0.05, dynamic_step_progress=0.22)
            if tick_count % 5 == 0:
                admin_engine.reconcile_sensors_and_tickets()
            snapshot = _build_ws_payload() if connected_clients else None
        if snapshot and connected_clients:
            stale: list[WebSocket] = []
            for ws in list(connected_clients):
                try:
                    await ws.send_json(snapshot)
                except Exception:
                    stale.append(ws)
            for ws in stale:
                connected_clients.discard(ws)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ps.ensure_db_initialized()
    ml_router.retrain_model()
    admin_engine.reconcile_sensors_and_tickets()
    task = asyncio.create_task(queue_ticker_loop())
    try:
        yield
    finally:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title="TransitPulse — Passenger & Admin Command Center API",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/live-state")
@app.get("/api/state")
async def get_live_state() -> dict:
    async with _db_lock:
        ps.ensure_db_initialized()
        return _build_ws_payload()


# ---------------------------------------------------------------------------
# Health & Passenger Endpoints (Intact)
# ---------------------------------------------------------------------------

@app.get("/api/health")
def health() -> dict:
    ps.ensure_db_initialized()
    return {"status": "ok", "db": "transit_core.db"}


@app.get("/api/stops")
async def get_stops(origin_stop_id: Optional[str] = None) -> list[dict]:
    async with _db_lock:
        if origin_stop_id:
            return ps.list_reachable_stops(origin_stop_id)
        return ps.list_stops_with_urgency()


@app.get("/api/routes")
async def get_routes(origin_stop_id: Optional[str] = None) -> list[dict]:
    async with _db_lock:
        ps.ensure_db_initialized()
        return ps.list_routes_for_origin(origin_stop_id)


@app.post("/api/passenger/locate")
async def locate_stop(payload: LocateRequest) -> dict:
    async with _db_lock:
        return ps.locate_nearest_stop(payload.lat, payload.lon)


@app.get("/api/metro")
@app.get("/api/metro/stations")
async def get_metro_stations(
    from_station: Optional[str] = None,
    line: Optional[str] = None,
) -> dict:
    return metro_fallback.get_metro_catalog(from_station=from_station, line=line)


@app.get("/api/metro/check")
async def check_metro_alternative(
    origin: str,
    dest: str,
    include_even_if_uncrowded: bool = False,
) -> dict:
    async with _db_lock:
        ps.ensure_db_initialized()
        crowded_alt = metro_fallback.get_metro_alternative_from_db(
            origin,
            dest,
            include_even_if_uncrowded=False,
        )
        full_alt = (
            crowded_alt
            if crowded_alt is not None
            else metro_fallback.get_metro_alternative_from_db(
                origin,
                dest,
                include_even_if_uncrowded=True,
            )
        )
        alt = full_alt if include_even_if_uncrowded else crowded_alt
        return {
            "available": bool(crowded_alt),
            "crowded": bool(crowded_alt),
            "metro_eligible": bool(full_alt),
            "metro_alternative": alt,
        }


@app.post("/api/passenger/request")
async def create_request(payload: PassengerCreateRequest) -> dict:
    async with _db_lock:
        try:
            result = ps.create_passenger_request(
                passenger_label=payload.passenger_label,
                priority_type=payload.priority_type,
                origin_stop_id=payload.origin_stop_id,
                dest_stop_id=payload.dest_stop_id,
                request_mode=payload.request_mode,
            )
            rec = admin_engine.create_immediate_passenger_recommendation(
                origin_stop_id=payload.origin_stop_id,
                dest_stop_id=payload.dest_stop_id,
                priority_type=payload.priority_type,
            )
            result["recommendation"] = rec
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    await broadcast_live()
    return result


@app.get("/api/passenger/status/{request_id}")
async def get_status(request_id: str) -> dict:
    async with _db_lock:
        try:
            return ps.get_passenger_status(request_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/passenger/board/{request_id}")
@app.post("/api/passenger/request/{request_id}/board")
@app.post("/api/passenger/request/{request_id}/confirm-boarding")
async def board_bus(
    request_id: str,
    payload: Optional[BoardConfirmRequest] = Body(default=None),
) -> dict:
    boarded = payload.boarded if payload is not None else True
    async with _db_lock:
        try:
            result = ps.board_passenger(request_id, boarded=boarded)
            if not boarded:
                admin_engine.create_immediate_passenger_recommendation(
                    origin_stop_id=result["origin_stop_id"],
                    dest_stop_id=result["dest_stop_id"],
                    priority_type=result["priority_type"],
                )
            else:
                admin_engine.reconcile_sensors_and_tickets()
                admin_engine.refresh_pending_corridor_recommendations()
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    await broadcast_live()
    return result


@app.post("/api/passenger/cancel/{request_id}")
@app.post("/api/passenger/request/{request_id}/cancel")
async def cancel_request(request_id: str) -> dict:
    async with _db_lock:
        try:
            result = ps.cancel_passenger(request_id)
            admin_engine.refresh_pending_corridor_recommendations()
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    await broadcast_live()
    return result


# ---------------------------------------------------------------------------
# Admin Command Center, ML Redistribution & Parallel Reality Endpoints
# ---------------------------------------------------------------------------

@app.get("/api/admin/overview")
async def get_admin_overview() -> dict:
    async with _db_lock:
        ps.ensure_db_initialized()
        return admin_engine.get_admin_overview()


@app.post("/api/recommendations/{rec_id}/decide")
@app.post("/api/admin/recommendations/{rec_id}/decide")
@app.post("/api/recommendations/{rec_id}")
async def decide_recommendation(rec_id: str, payload: RecommendationDecisionRequest) -> dict:
    raw_choice = payload.decision if payload.decision is not None else payload.action
    if not raw_choice:
        raise HTTPException(status_code=422, detail="Missing 'decision' or 'action' field")
    async with _db_lock:
        try:
            updated = admin_engine.decide_recommendation(rec_id, raw_choice)
            overview = admin_engine.get_admin_overview()
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    await broadcast_live()
    return {
        "ok": True,
        "rec_id": rec_id,
        "decision": updated["admin_decision"],
        "recommendation": updated,
        "overview": overview,
    }


@app.post("/api/simulate-whatif")
async def simulate_whatif(payload: WhatIfRequest) -> dict:
    async with _db_lock:
        try:
            sims = admin_engine.run_whatif_simulation(payload.target_stop_id)
            overview = admin_engine.get_admin_overview()
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    await broadcast_live()
    return {"simulations": sims, "overview": overview}


@app.post("/api/simulate-whatif/apply/{sim_id}")
async def apply_whatif(sim_id: str) -> dict:
    async with _db_lock:
        try:
            res = admin_engine.apply_winning_whatif(sim_id)
            overview = admin_engine.get_admin_overview()
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    await broadcast_live()
    return {**res, "overview": overview}


@app.post("/api/admin/alerts/clear-all")
@app.post("/api/alerts/clear-all")
async def clear_all_alerts() -> dict:
    async with _db_lock:
        res = admin_engine.clear_all_alerts()
        overview = admin_engine.get_admin_overview()
    await broadcast_live()
    return {**res, "overview": overview}


@app.post("/api/alerts/{alert_id}/resolve")
@app.post("/api/admin/alerts/{alert_id}/resolve")
async def resolve_alert(alert_id: str) -> dict:
    async with _db_lock:
        try:
            res = admin_engine.resolve_alert(alert_id)
            overview = admin_engine.get_admin_overview()
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    await broadcast_live()
    return {**res, "overview": overview}


@app.post("/api/simulate-crowd-surge")
async def simulate_crowd_surge(payload: CrowdSurgeRequest) -> dict:
    async with _db_lock:
        try:
            res = admin_engine.trigger_crowd_surge(
                stop_id=payload.stop_id, dest_stop_id=payload.dest_stop_id
            )
            overview = admin_engine.get_admin_overview()
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    await broadcast_live()
    return {**res, "overview": overview}


@app.post("/api/demo/{trigger}")
async def run_demo_trigger(
    trigger: str,
    stop_id: Optional[str] = None,
    dest_stop_id: Optional[str] = None,
    payload: Optional[CrowdSurgeRequest] = Body(default=None),
) -> dict:
    resolved_stop = (payload.stop_id if payload and payload.stop_id else None) or stop_id
    resolved_dest = (payload.dest_stop_id if payload and payload.dest_stop_id else None) or dest_stop_id
    async with _db_lock:
        try:
            res = admin_engine.trigger_demo(
                trigger,
                stop_id=resolved_stop,
                dest_stop_id=resolved_dest,
            )
            overview = admin_engine.get_admin_overview()
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    await broadcast_live()
    return {**res, "overview": overview}


# ---------------------------------------------------------------------------
# WebSocket Live Stream
# ---------------------------------------------------------------------------

@app.websocket("/ws/live")
@app.websocket("/ws")
async def websocket_live(ws: WebSocket) -> None:
    await ws.accept()
    connected_clients.add(ws)
    try:
        async with _db_lock:
            initial = _build_ws_payload()
        await ws.send_json(initial)
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        connected_clients.discard(ws)
    except Exception:
        connected_clients.discard(ws)
