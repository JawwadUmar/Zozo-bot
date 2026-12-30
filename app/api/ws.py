import asyncio

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from app.services.log_service import broadcaster

router = APIRouter()


@router.websocket("/ws/events")
async def websocket_events(
    websocket: WebSocket,
    after_id: int | None = Query(default=None),
) -> None:
    await websocket.accept()
    broadcaster.bind_loop(asyncio.get_running_loop())
    replay, queue = broadcaster.subscribe(after_id=after_id)

    async def _sender() -> None:
        for event in replay:
            await websocket.send_json(event)
        while True:
            event = await queue.get()
            await websocket.send_json(event)

    sender_task = asyncio.create_task(_sender())
    try:
        while True:
            msg = await websocket.receive_text()
            if msg.strip().lower() == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        pass
    finally:
        sender_task.cancel()
        broadcaster.unsubscribe(queue)
