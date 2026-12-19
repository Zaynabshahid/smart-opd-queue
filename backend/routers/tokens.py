from fastapi import APIRouter, Request

from backend.schemas import TokenRequest

router = APIRouter(tags=["token desk"])


@router.post("/tokens", status_code=201, summary="Issue a new token")
async def issue_token(body: TokenRequest, request: Request):
    state = request.app.state
    patient = state.service.issue_token(body.name, body.department, body.est_consult_mins)
    await state.hub.broadcast(
        {
            "type": "token_issued",
            "event": {"token": patient["token"], "department": patient["department"]},
            "state": state.service.display_state(),
        }
    )
    return patient


@router.get("/tokens/{token}", summary="Where is this token now")
def token_status(token: int, request: Request):
    return request.app.state.service.patient_by_token(token)
