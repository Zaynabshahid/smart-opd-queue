from typing import Optional

from fastapi import APIRouter, Query, Request

from backend.errors import InvalidInput
from backend.hospital import build_hospital_graph
from backend.schemas import FollowupRequest, SimulateRequest
from engine import STRATEGIES

router = APIRouter(tags=["simulation and planning"])


@router.post("/simulate", summary="Run the OPD day simulator")
def simulate(body: SimulateRequest, request: Request):
    """Runs one strategy, or all five on the same simulated day."""
    run = request.app.state.integrations.run_simulation
    names = list(STRATEGIES) if body.strategy == "all" else [body.strategy]
    try:
        results = {
            name: run(name, body.num_doctors, body.num_patients, body.seed) for name in names
        }
    except ValueError as err:
        raise InvalidInput(str(err))
    return {
        "num_doctors": body.num_doctors,
        "num_patients": body.num_patients,
        "seed": body.seed,
        "results": results,
    }


@router.get("/bottleneck", summary="Max flow and min cut of the hospital")
def bottleneck(
    request: Request,
    parchi: Optional[int] = Query(None, ge=1, description="Try a different parchi capacity"),
    triage: Optional[int] = Query(None, ge=1, description="Try a different triage capacity"),
    lab: Optional[int] = Query(None, ge=1, description="Try a different lab capacity"),
    pharmacy: Optional[int] = Query(None, ge=1, description="Try a different pharmacy capacity"),
):
    """The hospital graph is built from the real doctors. The optional
    capacities (patients per hour) let a screen ask what would happen if a
    stage were widened or narrowed."""
    state = request.app.state
    overrides = {
        name: value
        for name, value in (("parchi", parchi), ("triage", triage), ("lab", lab), ("pharmacy", pharmacy))
        if value is not None
    }
    stages, edges = build_hospital_graph(state.service.db.list_doctors(), state.settings, overrides)
    result = state.integrations.find_bottleneck(stages, edges)
    return {**result, "stages": stages, "edges": edges}


@router.post("/followups", summary="Plan follow up slots")
def plan_followups(body: FollowupRequest, request: Request):
    state = request.app.state
    try:
        bookings = state.integrations.plan_followups(body.requests, body.free_slots, body.method)
    except ValueError as err:
        raise InvalidInput(str(err))
    service = state.service
    booking_id = service.db.insert_booking(
        service.session_id, body.method, service.clock.now(), bookings
    )
    return {"id": booking_id, "method": body.method, "bookings": bookings}


@router.get("/followups", summary="Follow up plans saved today")
def saved_followups(request: Request):
    service = request.app.state.service
    return service.db.list_bookings(service.session_id)
