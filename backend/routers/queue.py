from fastapi import APIRouter, Request

router = APIRouter(tags=["queue"])


@router.get("/queue", summary="Current queue state")
def get_queue(request: Request):
    return request.app.state.service.queue_state()
