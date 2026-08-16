"""Voice WebSocket router — authenticated realtime sessions."""

from __future__ import annotations

import json
import logging
from typing import Any

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from app.core.exceptions import UnauthorizedError
from app.core.jwt import decode_access_token
from app.voice import protocol as P
from app.voice.engine import RealtimeVoiceEngine
from app.voice.schemas import SessionStartPayload, ws_message

logger = logging.getLogger(__name__)

router = APIRouter()


async def _send_json(websocket: WebSocket, message: dict[str, Any]) -> None:
    await websocket.send_text(json.dumps(message))


@router.websocket("/voice/ws")
async def voice_websocket(
    websocket: WebSocket,
    token: str | None = Query(default=None),
) -> None:
    await websocket.accept()
    engine: RealtimeVoiceEngine | None = None

    if not token:
        await _send_json(
            websocket,
            ws_message(P.ERROR, code="UNAUTHORIZED", message="Missing token query parameter"),
        )
        await websocket.close(code=4401)
        return

    try:
        claims = decode_access_token(token)
    except UnauthorizedError as exc:
        await _send_json(websocket, ws_message(P.ERROR, code="UNAUTHORIZED", message=exc.message))
        await websocket.close(code=4401)
        return

    tenant_id = str(claims["tenant_id"])
    user_id = str(claims["sub"])

    async def send(message: dict[str, Any]) -> None:
        await _send_json(websocket, message)

    engine = RealtimeVoiceEngine(tenant_id=tenant_id, user_id=user_id, send=send)

    try:
        while True:
            raw = await websocket.receive_text()
            if len(raw) > 512_000:
                await send(ws_message(P.ERROR, code="VALIDATION_ERROR", message="Message too large"))
                continue
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                await send(ws_message(P.ERROR, code="VALIDATION_ERROR", message="Invalid JSON"))
                continue

            msg_type = data.get("type")
            if msg_type == P.PING:
                await send(ws_message(P.PONG))
                continue

            if msg_type == P.SESSION_START:
                payload = SessionStartPayload(**{k: v for k, v in data.items() if k != "type"})
                await engine.start_session(payload)
                continue

            if msg_type == P.AUDIO_INPUT:
                await engine.handle_audio_input(data.get("data", ""))
                continue

            if msg_type == P.AUDIO_END:
                await engine.handle_audio_end()
                continue

            if msg_type == P.BARGE_IN:
                await engine.handle_barge_in()
                continue

            if msg_type == P.SESSION_END:
                await engine.end_session()
                break

            await send(ws_message(P.ERROR, code="VALIDATION_ERROR", message=f"Unknown type: {msg_type}"))

    except WebSocketDisconnect:
        logger.info("Voice WebSocket disconnected tenant=%s user=%s", tenant_id, user_id)
    finally:
        if engine:
            await engine.cleanup()
