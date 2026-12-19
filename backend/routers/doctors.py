from fastapi import APIRouter, Request

router = APIRouter(tags=["doctor panel"])


@router.get("/doctors", summary="All doctors with their current patient")
def list_doctors(request: Request):
    return request.app.state.service.list_doctors()


@router.post("/doctors/{doctor_id}/next", summary="Doctor calls the next patient")
async def call_next(doctor_id: int, request: Request):
    state = request.app.state
    result = state.service.call_next(doctor_id)
    patient = result["patient"]
    doctor = result["doctor"]
    if patient is not None:
        message = {
            "type": "called",
            "event": {
                "token": patient["token"],
                "room": doctor["room"],
                "doctor": doctor["name"],
                "department": doctor["department"],
            },
        }
    else:
        message = {
            "type": "room_idle",
            "event": {"room": doctor["room"], "department": doctor["department"]},
        }
    message["state"] = state.service.display_state()
    await state.hub.broadcast(message)
    return result
