"""Telephony media WebSocket routes."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from app.core.exceptions import UnauthorizedError
from app.telephony.tokens import decode_media_token
from app.telephony.twilio_bridge import TwilioMediaBridge

logger = logging.getLogger(__name__)

router = APIRouter()


@router.websocket("/telephony/twilio/media")
async def twilio_media_stream(
    websocket: WebSocket,
    token: str | None = Query(default=None),
) -> None:
    if not token:
        await websocket.close(code=4401)
        return

    try:
        claims = decode_media_token(token)
    except UnauthorizedError:
        await websocket.close(code=4401)
        return

    await websocket.accept()
    bridge = TwilioMediaBridge(websocket, claims)
    try:
        await bridge.run()
    except WebSocketDisconnect:
        logger.info("Twilio media disconnected call_id=%s", claims.get("call_id"))
    finally:
        await bridge.cleanup()
