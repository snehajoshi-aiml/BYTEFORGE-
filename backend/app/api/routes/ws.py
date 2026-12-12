"""Authenticated WebSocket endpoint for real-time disaster operations updates."""

from __future__ import annotations

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from app.services.auth_service import get_user_from_token
from app.services.realtime_manager import realtime_manager

router = APIRouter(tags=["realtime"])


@router.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    token: str | None = Query(default=None),
) -> None:
    """Authenticate WebSocket connection via bearer token and stream real-time events."""
    if not token:
        await websocket.close(code=1008, reason="Authentication token required")
        return

    try:
        user, _ = get_user_from_token(token)
    except ValueError as exc:
        await websocket.close(code=1008, reason=str(exc))
        return

    await realtime_manager.connect(websocket, user)
    await websocket.send_json(
        realtime_manager.build_event(
            "system.connected",
            user.id,
            {"role": user.role, "active_clients": realtime_manager.active_count()},
            simulated=False,
        )
    )

    try:
        while True:
            message = await websocket.receive_text()
            if message.strip().lower() == "ping":
                await websocket.send_json(
                    realtime_manager.build_event(
                        "system.heartbeat",
                        None,
                        {"status": "alive"},
                        simulated=False,
                    )
                )
    except WebSocketDisconnect:
        realtime_manager.disconnect(websocket)
    except Exception:
        realtime_manager.disconnect(websocket)
