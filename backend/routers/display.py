from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter(tags=["waiting hall screen"])


@router.websocket("/ws/display")
async def display_socket(ws: WebSocket):
    """Live feed for the waiting hall TV.

    The first message is a full snapshot, so a screen that connects late (or
    reconnects after a network drop) is correct straight away. After that a
    message arrives for every token issued, triage and call. Each one carries
    the new full state, so the screen never has to merge changes. Names are
    never sent on this channel.
    """
    state = ws.app.state
    await state.hub.connect(ws)
    try:
        await ws.send_json({"type": "snapshot", "state": state.service.display_state()})
        while True:
            text = await ws.receive_text()
            if text == "ping":  # lets a client check the link is alive
                await ws.send_json({"type": "pong"})
    except WebSocketDisconnect:
        pass
    finally:
        state.hub.disconnect(ws)
