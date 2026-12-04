from collections import defaultdict
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from fastapi import WebSocket


class KDSConnectionManager:
    """Manages active WebSocket connections per restaurant for real-time KDS/POS events."""

    def __init__(self) -> None:
        self._connections: dict[UUID, list[WebSocket]] = defaultdict(list)

    async def connect(self, restaurant_id: UUID, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections[restaurant_id].append(websocket)

    def disconnect(self, restaurant_id: UUID, websocket: WebSocket) -> None:
        conns = self._connections.get(restaurant_id)
        if not conns:
            return
        if websocket in conns:
            conns.remove(websocket)
        if not conns:
            self._connections.pop(restaurant_id, None)

    async def broadcast(
        self, restaurant_id: UUID, event: str, data: dict[str, Any]
    ) -> None:
        conns = list(self._connections.get(restaurant_id, []))
        if not conns:
            return
        payload = {
            "event": event,
            "restaurant_id": str(restaurant_id),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data": data,
        }
        dead: list[WebSocket] = []
        for ws in conns:
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(restaurant_id, ws)


kds_ws_manager = KDSConnectionManager()
