from fastapi import APIRouter, Depends, WebSocket

from .dependencies import get_websocket_manager
from ..voice.websocket_manager import WebSocketManager

router = APIRouter(
    prefix="/api/v1/voice",
    tags=["Voice"],
)


@router.websocket("/ws")
async def voice_stream(
    websocket: WebSocket,
    language: str = "en",
    manager: WebSocketManager = Depends(get_websocket_manager),
) -> None:
    """FastAPI WebSocket endpoint for real-time bi-directional audio streaming.

    Accepts the client connection and delegates all network loop, session
    lifecycle, and pipeline processing to the injected WebSocketManager.
    """
    if not language:
        language = "en"
    await manager.handle(websocket, language=language)
