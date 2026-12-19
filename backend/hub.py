"""Pushes live updates to every hall screen that is connected."""

from typing import Any, Dict, Set

from fastapi import WebSocket


class DisplayHub:
    def __init__(self) -> None:
        self._clients: Set[WebSocket] = set()

    @property
    def client_count(self) -> int:
        return len(self._clients)

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self._clients.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self._clients.discard(ws)

    async def broadcast(self, message: Dict[str, Any]) -> None:
        """Send to everyone. A screen that has gone away is dropped quietly,
        it must never stop the others from getting the update."""
        for ws in list(self._clients):
            try:
                await ws.send_json(message)
            except Exception:
                self._clients.discard(ws)
