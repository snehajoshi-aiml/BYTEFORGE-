"""WebSocket connection manager and role-aware real-time event broadcasting."""

from __future__ import annotations

import asyncio
import threading
import uuid
from dataclasses import dataclass

from fastapi import WebSocket

from app.db.database import utc_now_iso
from app.schemas.auth import UserProfile


@dataclass(slots=True)
class ConnectedClient:
    websocket: WebSocket
    user_id: int
    role: str


class ConnectionManager:
    """Tracks authenticated WebSocket clients and broadcasts structured events."""

    def __init__(self) -> None:
        self._clients: dict[WebSocket, ConnectedClient] = {}
        self._lock = threading.Lock()
        self._seq = 0

    async def connect(self, websocket: WebSocket, user: UserProfile) -> None:
        await websocket.accept()
        with self._lock:
            self._clients[websocket] = ConnectedClient(
                websocket=websocket,
                user_id=user.id,
                role=user.role,
            )

    def disconnect(self, websocket: WebSocket) -> None:
        with self._lock:
            self._clients.pop(websocket, None)

    def active_count(self) -> int:
        with self._lock:
            return len(self._clients)

    def build_event(
        self,
        event_type: str,
        entity_id: int | str | None,
        payload: dict[str, object],
        *,
        simulated: bool = True,
    ) -> dict[str, object]:
        with self._lock:
            self._seq += 1
            seq = self._seq
        return {
            "event_id": str(uuid.uuid4()),
            "seq": seq,
            "event_type": event_type,
            "entity_id": entity_id,
            "timestamp": utc_now_iso(),
            "simulated": simulated,
            "payload": payload,
        }

    async def broadcast_event(
        self,
        event_type: str,
        entity_id: int | str | None,
        payload: dict[str, object],
        *,
        allowed_roles: tuple[str, ...] | None = None,
        simulated: bool = True,
    ) -> dict[str, object]:
        event = self.build_event(event_type, entity_id, payload, simulated=simulated)
        with self._lock:
            targets = [
                client
                for client in self._clients.values()
                if allowed_roles is None or client.role in allowed_roles
            ]

        stale: list[WebSocket] = []
        for client in targets:
            try:
                await client.websocket.send_json(event)
            except Exception:
                stale.append(client.websocket)

        for ws in stale:
            self.disconnect(ws)

        return event

    def broadcast_from_sync(
        self,
        event_type: str,
        entity_id: int | str | None,
        payload: dict[str, object],
        *,
        allowed_roles: tuple[str, ...] | None = None,
        simulated: bool = True,
    ) -> None:
        """Schedule a broadcast from synchronous FastAPI handlers when an event loop is active."""
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return

        if loop.is_running():
            loop.create_task(
                self.broadcast_event(
                    event_type,
                    entity_id,
                    payload,
                    allowed_roles=allowed_roles,
                    simulated=simulated,
                )
            )


realtime_manager = ConnectionManager()
