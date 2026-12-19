from fastapi import APIRouter, Request

from backend.schemas import TriageRequest

router = APIRouter(tags=["triage desk"])


@router.post("/triage/{patient_id}", summary="Nurse sets the priority level")
async def set_priority(patient_id: int, body: TriageRequest, request: Request):
    state = request.app.state
    patient = state.service.triage(patient_id, body.priority, body.est_consult_mins)
    await state.hub.broadcast(
        {
            "type": "triaged",
            "event": {"token": patient["token"], "department": patient["department"]},
            "state": state.service.display_state(),
        }
    )
    return patient
